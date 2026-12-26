"""Private LAN tables with atomic room saves and replay on restart."""

import argparse
import atexit
import gzip
import hashlib
import json
import os
import random
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from collections import Counter, OrderedDict
from contextlib import contextmanager
from functools import lru_cache
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from itertools import combinations
from pathlib import Path
from urllib.parse import parse_qsl
from weakref import WeakValueDictionary

from seven_wonders import accounts, agents, arena
from seven_wonders.engine.bots.characters import CHARACTERS
from seven_wonders.engine.rules.variants import CLASHES, VARIANTS
from seven_wonders.review import habits, hints
from seven_wonders.table import EXPANSIONS, Table, automatic, deserted, lobby_boards, past_points

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
APP = sys.modules[__name__]


class Visits:
    """Let many requests in together, or one job that must have every room to itself."""

    def __init__(self):
        self.door = threading.Lock()
        self.count = threading.Condition()
        self.inside = 0

    @contextmanager
    def shared(self):
        with self.door, self.count:
            self.inside += 1
        try:
            yield
        finally:
            with self.count:
                self.inside -= 1
                self.count.notify()

    @contextmanager
    def alone(self):
        with self.door:
            with self.count:
                self.count.wait_for(lambda: not self.inside)
            yield


# Take locks in this order: ROOMS, then one room with only_table, then LOCK. None can be
# taken twice by one request. LOCK guards the memory below and is never held for slow work.
ROOMS = Visits()
LOCK = threading.Lock()
table_locks = WeakValueDictionary()
games = OrderedDict()
MAX_TABLES = 64
# Changes when a room visible in the lobby is saved or removed.
directory_epoch = secrets.token_hex(8)
# Requests that wait for a change share a condition, which exists while one of them waits.
waiters = WeakValueDictionary()
attempts = {}
# The newest version of each room saved since the start.
versions = {}
# Finished reads of room files, so that the lobby only opens files that changed.
saved_rooms = {}
# When each player last contacted each room. A bot covers for them after AWAY seconds.
seen = {}
# Who watches each game without a seat, and when their page last asked.
watchers = {}
AWAY = 180
# The longest a browser's request waits for a change, in seconds.
HOLD = 20
# Seconds before the same player can be pinged again.
PING_PAUSE = 10
EXPERT_BOT = os.environ.get("EXPERT_BOT", "everyone")
# A waiting room closes after this many seconds with nobody in it.
EMPTY = 600
# Tables opened by AI agents: how many can exist, and the idle seconds before one is erased.
AGENT_TABLES = 40
AGENT_TABLES_KEPT = 86400
STARTED = time.time()
# Bump with web/js/app.js when the browser protocol changes.
CLIENT_PROTOCOL = 2
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def build_id():
    """Hash every file the game runs from. Open pages reload when it changes."""
    files = [
        p
        for folder in ("seven_wonders", "web")
        for p in sorted((ROOT / folder).rglob("*"))
        if p.is_file() and p.name[0] != "." and p.parent.name != "__pycache__"
    ]
    total = hashlib.sha256()
    for p in files:
        total.update(p.relative_to(ROOT).as_posix().encode() + p.read_bytes())
    return total.hexdigest()[:12]


BUILD = build_id()
WEB = ROOT / "web"
MEDIA = ("/art/", "/pieces/", "/sounds/", "/rulebooks/", "/voices/", "/videos/", "/preview.jpg", "/logo.png", "/favicon.png", "/touch-icon.png")
TEXT = {".js": "text/javascript", ".css": "text/css", ".json": "application/json"}
# Inline styles place the art. Scripts only ever come from this server.
POLICY = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "font-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
)


@lru_cache(maxsize=256)
def packed(path, changed):
    """A script or style sheet as ``(bytes, gzipped, version)``. ``changed`` is its modification time."""
    raw = path.read_bytes()
    return raw, gzip.compress(raw, 9), hashlib.sha256(raw).hexdigest()[:12]


def asset(name):
    path = WEB / name
    return packed(path, path.stat().st_mtime_ns)


# Every page of the site has its own address. The page itself reads which one to show, see pagePaths in web/js/app.js.
PAGES = re.compile(r"/(?:index\.html|create|leaderboard(?:/[\w-]+){0,2}|games|rulebooks|how-to-play(?:/\w+)?|train-an-ai|credits|profile|room/[A-Za-z2-9]{5})?/?")


def page(site=""):
    """The page with versioned links, so browsers keep every file until that file changes.

    ``site`` is its own address. Link previews need the full one."""
    html = asset("index.html")[0].decode().replace("<html", f'<html data-build="{BUILD}"', 1)
    # Links start at the root, because the page also opens at addresses such as /leaderboard/agents.
    return re.sub(
        r'(href|src)="([\w-]+\.\w+|(?:css|js)/[\w-]+\.(?:css|js))"',
        lambda link: f'{link[1]}="/{link[2]}' + (f'?v={asset(link[2])[2]}"' if "/" in link[2] else '"'),
        html.replace("{site}", site),
    ).encode()


def check(ok, message="That did not work, because something changed. Look again and choose."):
    if not ok:
        raise ValueError(message)


def throttle(client):
    """Limit sign-ins per address, since each one runs scrypt and they take turns."""
    now = time.time()
    with LOCK:
        for key in [k for k, times in attempts.items() if times[-1] < now - 600]:
            del attempts[key]
        recent = [t for t in attempts.get(client, []) if t > now - 600]
        check(len(recent) < 20, "Too many sign-in attempts. Try again in ten minutes.")
        attempts[client] = recent + [now]


@contextmanager
def only_table(code):
    """Let one request at a time change this room. Enter ROOMS first."""
    with LOCK:
        lock = table_locks.setdefault(code, threading.Lock())
    with lock:
        try:
            yield
        except ValueError:
            raise
        except Exception:
            # The table may be ahead of its save, so read it from the save next time.
            games.pop(code, None)
            raise


@contextmanager
def at_table(code):
    with ROOMS.shared(), only_table(code):
        yield


def secret(value, code):
    return (
        hashlib.pbkdf2_hmac("sha256", value.encode(), code.encode(), 300000).hex()
        if value
        else ""
    )


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def room_changed(code, version, *, listed):
    global directory_epoch
    with LOCK:
        versions[code] = version
        if listed:
            directory_epoch = secrets.token_hex(8)
        if changed := waiters.pop(code, None):
            changed.notify_all()


def write_save(path, data):
    """Write a file in full before it takes the place of the old one.

    On a network drive the swap can fail while someone else reads the old file, and even remove it.
    So try again for a moment. If it never works, ``has_save`` finds the new copy.
    """
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    for pause in (0.05, 0.1, 0.2, 0.4, 0.8, None):
        try:
            return os.replace(tmp, path)
        except OSError:
            if path.is_file() and not tmp.exists():
                return  # has_save was faster
            if pause is None:
                raise
            time.sleep(pause)


def has_save(path):
    """Whether a room is saved. Puts back a save that got lost in a swap."""
    if path.is_file():
        return True
    tmp = path.with_suffix(".tmp")
    try:
        json.loads(tmp.read_text())
        os.replace(tmp, path)
    except (OSError, ValueError):  # there is none, it is not complete, or someone else just put it back
        return path.is_file()
    print(f"Put back the save of room {path.stem}.", file=sys.stderr, flush=True)
    return True


def store_room(path, room):
    review = room.pop("_review", None)
    if review is not None:
        folder = path.parent / "reviews"
        folder.mkdir(exist_ok=True, mode=0o700)
        write_save(folder / f"{path.stem}-{room['round']}.json", review)
    room["version"] += 1
    write_save(path, room)
    room_changed(path.stem, room["version"], listed=not room.get("agents_only"))


def wait_for_change(code, version, seconds, deadline=None):
    """Wait until the room has a newer version, its clock runs out or the time is up.

    Call it without any lock, so that others can act.
    """
    if deadline:
        # A game that everyone left stays past its deadline, so always wait a moment.
        seconds = min(seconds, max(1, deadline - time.time()))
    end = time.monotonic() + seconds
    with LOCK:
        changed = waiters.setdefault(code, threading.Condition(LOCK))
        while versions.get(code, version) == version and (left := end - time.monotonic()) > 0:
            changed.wait(left)


def every_room():
    """Yield ``(code, room)`` for each save. Only for reading, since unchanged rooms are shared.

    Enter ROOMS first, so that no file disappears meanwhile.
    """
    found = {}
    for lost in DATA.glob("?????.tmp"):
        has_save(lost.with_suffix(".json"))
    # Sorted, so that games that ended in the same second always count in the same order.
    for path in sorted(DATA.glob("?????.json")):
        info = path.stat()
        stamp = info.st_ino, info.st_mtime_ns, info.st_size
        known = saved_rooms.get(path)
        found[path] = known if known and known[0] == stamp else (stamp, json.loads(path.read_text()))
        yield path.stem, found[path][1]
    saved_rooms.clear()
    saved_rooms.update(found)


def membership(room, user):
    return next(
        (j for j, p in enumerate(room["players"]) if p.get("uid") == user["id"]), None
    )


def summarize(room, code, user):
    players = room["players"]
    seat = membership(room, user)
    status = room["phase"]
    if status == "setup":
        status = "playing"
    if status == "lobby":
        status = "full" if len(players) >= room["capacity"] else "open"
        if room.get("deal"):
            status = "playing"
    info = {
        k: room[k]
        for k in ("title", "created", "capacity", "expansions", "mode", "sides", "pace")
    }
    return dict(
        **info,
        code=code,
        host=players[0]["name"],
        count=len(players),
        mine=seat is not None,
        manage=(
            dict(version=room["version"], results=len(room.get("results", [])), reopen="before" in room)
            if user["admin"] else None
        ),
        locked=bool(room["password"]),
        status=status,
        solo=room.get("solo", False),
        teams=room.get("teams", False),
        variants=room.get("variants", []),
        ranked=ranked_mode(room),
        **(dict(
            people=[p["name"] for p in players if p.get("uid") is not None and p["uid"] != user["id"]],
            bots=sum(bool(p.get("bot")) for p in players),
            round=room.get("round", 1),
            finished=len(room.get("results", [])),
            closed=room.get("closed"),
            # To five minutes, so that the page is not drawn again after every move.
            active=int((DATA / f"{code}.json").stat().st_mtime // 300 * 300),
        ) if seat is not None or user["admin"] else {}),
        turn=seat is not None and seat in room.get("turn_of", ()),
    )


def empty(code, room):
    """Nobody has had this room open for a while. A restart counts as a visit.

    An AI agent only counts at a table that an agent opened.
    """
    visits = [
        seen.get((code, p.get("uid")), STARTED)
        for p in room["players"]
        if room.get("agents_only") or not p.get("agent")
    ]
    return time.time() - max(visits, default=STARTED) > EMPTY


def close_empty_rooms():
    def abandoned(code, room):
        return "deleted_at" not in room and room["phase"] == "lobby" and empty(code, room)

    with ROOMS.shared():
        for code in [code for code, room in every_room() if abandoned(code, room)]:
            path = DATA / f"{code}.json"
            with only_table(code):
                # Someone may have come back since.
                room = json.loads(path.read_text())
                if abandoned(code, room):
                    store_room(path, dict(room, phase="closed", closed="empty"))


def erase_room(path, db, *, listed=True):
    """Remove a room for good, with its reviews and chat. Call it with every room to yourself."""
    db.execute("DELETE FROM messages WHERE channel=? OR channel LIKE ?", (path.stem, path.stem + ":%"))
    with LOCK:
        for file, process in checking.items():
            if file.name.startswith(path.stem + "-"):
                process.kill()
                process.wait()
    for review in (DATA / "reviews").glob(path.stem + "-*.json*"):
        review.unlink()
    path.unlink()
    path.with_suffix(".tmp").unlink(missing_ok=True)
    games.pop(path.stem, None)
    room_changed(path.stem, None, listed=listed)


def erase_old_agent_tables():
    """Agents can open any number of tables over time, and nobody comes back to an old one."""
    def old():
        paths = [DATA / f"{code}.json" for code, room in every_room() if room.get("agents_only")]
        return [p for p in paths if time.time() - p.stat().st_mtime > AGENT_TABLES_KEPT]

    with ROOMS.shared():
        found = old()
    if found:
        with ROOMS.alone(), accounts.database(DATA) as db:
            for path in old():
                room = json.loads(path.read_text())
                if room.get("entry") and room["phase"] != "finished":
                    arena.count_abandoned(db, room)
                erase_room(path, db, listed=False)


def close_room(q, user):
    check(user["admin"], "Only an admin can close other rooms.")
    code = str(q.get("code", ""))
    path = DATA / (code + ".json")
    check(re.fullmatch("[A-Z2-9]{5}", code) and has_save(path), "Room not found.")
    with only_table(code):
        room = json.loads(path.read_text())
        check(room["phase"] not in ("closed", "finished"), "This room is already over.")
        room.update(phase="closed", closed="admin", before=[room["phase"], time.time()])
        games.pop(code, None)
        store_room(path, room)


def reopen_room(q, user):
    """Undo close_room. The game goes on where it stopped, with the time that was left."""
    check(user["admin"], "Only an admin can reopen a room.")
    code = str(q.get("code", ""))
    path = DATA / (code + ".json")
    check(re.fullmatch("[A-Z2-9]{5}", code) and has_save(path), "Room not found.")
    with only_table(code):
        room = json.loads(path.read_text())
        check(room["phase"] == "closed" and "before" in room and "deleted_at" not in room, "This room cannot be reopened.")
        room["phase"], stopped = room.pop("before")
        del room["closed"]
        if room.get("deadline") is not None:
            room["deadline"] = time.time() + max(0, room["deadline"] - stopped)
        for p in room["players"]:
            seen[code, p.get("uid")] = time.time()  # time to come back before an empty room closes
        games.pop(code, None)
        store_room(path, room)


def keep_closing_empty_rooms():
    while True:
        time.sleep(30)
        try:
            close_empty_rooms()
            erase_old_agent_tables()
        except Exception:
            traceback.print_exc()


def sides(scores):
    """The scores that count together, for each player: their team's, or only their own."""
    return [[q for q in scores if q is p or q.get("team", -1) == p.get("team")] for p in scores]


def places(scores):
    """Each player's place in one game, shared by partners. Coins break ties."""
    teams = sides(scores)
    ranks = [(sum(p["vp"] for p in side), sum(p.get("coins", 0) for p in side)) for side in teams]
    return [1 + sum(r > mine for r in ranks) // len(side) for mine, side in zip(ranks, teams)]


def rated_as(score):
    """Who a result counts for. Bots of one level play alike, so they share a fixed rating."""
    if score.get("uid") is not None:
        return score["uid"]
    if score["name"] in BOT_NAMES:
        return "bot " + score.get("strategy", "adaptive")
    return "agent " + score["name"]


BOT_RATINGS = {"bot " + level: rating for level, rating in arena.BOT_RATINGS.items()}


@lru_cache
def reference():
    """What bots of known strength score, see tools/benchmark.py."""
    return json.loads((WEB / "benchmark.json").read_text())["points"]


def expected_points(expansions, players, rating):
    """The points that someone with this rating scores on average in a game with these expansions and players."""
    strength = (rating - 1700) / 400
    parts = [1, *(int(m in expansions) for m in arena.neural.MODULES), players - 5, strength, strength * len(expansions) / len(arena.neural.MODULES)]
    return sum(a * b for a, b in zip(reference(), parts))


def elo(results):
    """Yield each game, oldest first, with every player's Elo rating after it and the change.

    A third of each rating is who finished ahead, a third is by how many points, which is full at 40% of the
    table average, and a third is how the points compare with ``expected_points``. The first two are a match against
    each opponent. The last one tells how strong a group is that only plays each other. It is left out when
    house rules or teams change what points mean. Beating a stronger
    opponent moves both ratings more. A new rating moves fast to find its level, and
    each game moves it less, down to a fifth of that. Bots keep their measured rating, so
    a loss to the Expert costs little and a win brings a lot. tools/check_rating.py shows
    how well this finds the true order. Partners share one result: their team's place, average points and
    average rating count, and they do not play against each other.
    """
    ratings, games = {}, Counter()
    for result in sorted(results, key=lambda r: r["ended"]):
        scores = result["scores"]
        keys = [rated_as(p) for p in scores]
        order = places(scores)
        reach = 0.8 * max(1, sum(p["vp"] for p in scores) / len(scores))
        ratings.update({key: BOT_RATINGS.get(key, 1500) for key in keys if key not in ratings})
        teams = sides(scores)
        rated = dict(zip(map(id, scores), keys))
        before = [sum(ratings[rated[id(p)]] for p in side) / len(side) for side in teams]
        points = [sum(p["vp"] for p in side) / len(side) for side in teams]
        changes = []
        for i, key in enumerate(keys):
            if key in BOT_RATINGS:
                changes.append(0)
                continue
            surplus = 0
            for j in range(len(keys)):
                if any(p is scores[j] for p in teams[i]):
                    continue
                won = (1 + (order[i] < order[j]) - (order[i] > order[j])) / 2
                margin = 0.5 + (points[i] - points[j]) / reach
                expected = 1 / (1 + 10 ** ((before[j] - before[i]) / 400))
                surplus += (won + min(1, max(0, margin))) / 2 - expected
            speed = max(16, 800 / (10 + games[key]))
            surplus /= max(1, len(keys) - len(teams[i]))
            if "expansions" in result and not result.get("variants") and len(teams) == len(scores):
                above = (points[i] - expected_points(result["expansions"], len(scores), before[i])) / reach
                surplus = (2 * surplus + min(0.5, max(-0.5, above))) / 3
            changes.append(speed * surplus)
        for key, change in zip(keys, changes):
            ratings[key] += change
            games[key] += 1
        yield result, order, [ratings[key] for key in keys], changes


def counted(room, since, mode=None):
    """The results of a room that move the ratings: of all games, or only of the ranked ones of one mode.

    In a siege everyone wins or loses together, so it says nothing about who plays better.
    """
    if room.get("solo") or room.get("agents_only") or "created" not in room or "deleted_at" in room:
        return []
    # Before version 1.41 a game did not save its rules, so the room tells them.
    rules = dict(expansions=room["expansions"][1:], variants=room.get("variants", []))
    return [
        dict(rules, **r) for r in room.get("results", [])
        if r["ended"] > since and not together(r["scores"]) and (mode is None or mode == mode_of(room, r))
    ]


def keep_rules(room):
    """Write the rules of the finished games into their results, before the room gets other rules."""
    for result in room.get("results", []):
        if "expansions" not in result:
            result.update(expansions=room["expansions"][1:], variants=room.get("variants", []), mode=mode_of(room, result))


def mode_of(room, result):
    """The ranked mode of one finished game, or None. Before version 1.41 a game did not save it."""
    return None if result.get("unranked") else result.get("mode", ranked_mode(room))


def together(scores):
    return len(scores) > 1 and len({p.get("won") for p in scores}) == 1


def game_key(result):
    return result["ended"], result["round"], *(p["name"] for p in result["scores"])


def ranking(results):
    """The leaderboard of people after these games, and each game's ``{account: [rating before, after]}`` by when it ended and who won."""
    leaders, moved = {}, {}
    for result, order, ratings, changes in elo(results):
        moved[game_key(result)] = {
            p["uid"]: [round(r - c), round(r)]
            for p, r, c in zip(result["scores"], ratings, changes) if p.get("uid") is not None
        }
        for score, place, rating, change in zip(result["scores"], order, ratings, changes):
            if score.get("uid") is None:
                continue
            row = leaders.setdefault(score["uid"], dict(wins=0, played=[]))
            row.update(name=score["name"], avatar=score.get("avatar", 0), links=social_links().get(score["uid"], {}), agent=score["uid"] in agent_accounts(), rating=round(rating), change=round(change))
            row["wins"] += int(score["won"])
            row["played"].append([place, len(order) // (2 if "team" in score else 1), score["vp"]])
    for row in leaders.values():
        played = row.pop("played")[::-1]
        row["games"] = len(played)
        row["best"] = max(vp for _, _, vp in played)
        row["average"] = round(sum(vp for _, _, vp in played) / len(played))
        row["recent"] = played[:5]
    return sorted(leaders.values(), key=lambda p: (-p["rating"], -p["wins"], -p["average"])), moved


@lru_cache(64)
def rating_changes(code, ended, since):
    """``{name: [rating before, after]}`` for the game that ended then in this room. Enter ROOMS first."""
    results = []
    for other, room in every_room():
        for result in counted(room, since):
            if result["ended"] <= ended:
                results.append(dict(result, here=other == code and result["ended"] == ended))
    for result, _, ratings, changes in elo(results):
        if result["here"]:
            return {p["name"]: [round(r - c), round(r)] for p, r, c in zip(result["scores"], ratings, changes)}


def directory(user, stats, since=0):
    """Rooms and rankings. The leaderboards count games that ended after ``since``."""
    rooms = []
    deleted = []
    records = []
    rated, ranked = [], {mode: [] for mode in RANKED_MODES}
    for code, room in every_room():
        # Tables without people do not belong in the lobby.
        if "created" not in room or room.get("agents_only"):
            continue
        info = summarize(room, code, user)
        if room.get("solo") and not (info["mine"] or user["admin"]):
            continue
        if "deleted_at" in room:
            if info["manage"]:
                deleted.append(dict(info, deleted_at=room["deleted_at"]))
            continue
        if room["phase"] == "closed":
            if info["manage"] and (room.get("results") or "before" in room):
                rooms.append(info)
        elif info["mine"] or user["admin"] or (room["phase"] != "finished" and not empty(code, room)):
            rooms.append(info)
        for result in room.get("results", []):
            if any(p.get("uid") == user["id"] for p in result["scores"]):
                records.append((result, dict(title=room["title"], code=code, solo=room.get("solo", False), ranked=mode_of(room, result), **result)))
        rated += counted(room, since)
        for mode in RANKED_MODES:
            ranked[mode] += counted(room, since, mode)
    leaders, moved = ranking(rated)
    for result, record in records:
        record["rating"] = moved.get(game_key(result), {}).get(user["id"])
    return dict(
        name=user["name"],
        admin=bool(user["admin"]),
        board_pools=board_pools(),
        ranked_rules={mode: dict(RANKED, expansions=expansions) for mode, expansions in RANKED_MODES.items()},
        rooms=sorted(rooms, key=lambda r: -r["created"]),
        deleted=sorted(deleted, key=lambda r: -r["deleted_at"]),
        records=sorted((record for _, record in records), key=lambda r: -r["ended"]),
        leaders=leaders,
        ranked_leaders={mode: ranking(results)[0] for mode, results in ranked.items()},
        ranks_since=since,
        **stats,
    )


def record_result(room, t):
    game = t.env.game
    scores = [
        dict(
            name=p["name"],
            # Only accounts are ranked.
            uid=None if p.get("agent") else p.get("uid"),
            **({"strategy": p["strategy"]} if p["bot"] and "strategy" in p else {}),
            vp=game.score(i).as_dict()["total"],
            wonder=game.players[i].wonder.name,
            side=game.players[i].wonder.side,
            breakdown=game.score(i).as_dict(),
            science=game.science_detail(i),
            debt=game.players[i].debt,
            edifice_debt=sum(game.players[i].edifice_debt),
            avatar=p.get("avatar", i),
            coins=game.players[i].coins,
            **({"team": i // 2} if game.teams else {}),
        )
        for i, p in enumerate(room["players"])
    ]
    scores.sort(key=lambda p: (-p["vp"], -p["coins"]))
    for score, place in zip(scores, places(scores)):
        score["won"] = game.siege_won() if "siege" in game.variants else place == 1
    if game.teams:
        order = dict(zip((p["team"] for p in scores), places(scores)))
        scores.sort(key=lambda p: (order[p["team"]], p["team"]))
    room["_review"] = t.review([dict(name=p["name"], avatar=p.get("avatar", i)) for i, p in enumerate(room["players"])])
    room.setdefault("results", []).append(
        dict(
            scores=scores, ended=int(time.time()), round=room["round"], review=True,
            expansions=room["expansions"][1:], variants=room.get("variants", []),
            **(dict(mode=ranked_mode(room)) if is_ranked(room) else dict(unranked=True)),
        )
    )


# Reading the cards for the first time is not safe in two requests at once.
lobby_boards(("base", *EXPANSIONS))
BOT_NAMES = "Athena Atlas Helios Iris Hermes Gaia Apollo".split()


@lru_cache
def board_pools():
    """Report the available boards, including boards that need multiple expansions."""
    return {
        ",".join(sorted(modules)): list(lobby_boards(("base", *modules)))
        for size in range(len(EXPANSIONS) + 1)
        for modules in combinations(EXPANSIONS, size)
    }


def deal_wonders(room):
    """Reserve an exclusive packet for every seat, including open seats."""
    boards = list(lobby_boards(tuple(room["expansions"])))
    width = room["choice_count"]
    check(
        len(boards) >= width * room["capacity"],
        "Not enough Wonders. Reduce seats or choices, or enable more expansions.",
    )
    secrets.SystemRandom().shuffle(boards)
    room["packets"] = [
        boards[i * width : (i + 1) * width] for i in range(room["capacity"])
    ]
    for slot, player in enumerate(room["players"]):
        assign_packet(room, player, slot)


TEAM_SEATS = (4, 6)  # partners sit in seats 1-2, 3-4 and 5-6


# Every ranked game has these rules, so that ratings compare like with like. The host still chooses
# the name, the password, the number of players and the timer.
RANKED = dict(mode="draft", sides="free", seating="random", expert=True, bonus=True, teams=False, variants=[])
RANKED_MODES = dict(base=["base"], all=["base", *EXPANSIONS])


def ranked_mode(room):
    """The leaderboard that the games of this room count for: "base", "all" or None. Older rooms had any mix of expansions."""
    if is_ranked(room):
        return next((mode for mode, expansions in RANKED_MODES.items() if set(expansions) == set(room["expansions"])), None)


def is_ranked(room):
    """Whether the games of this room move the ratings. Rooms from before this option were ranked without house rules."""
    if room.get("solo") or room.get("agents_only"):
        return False
    return room.get("ranked", not room.get("variants"))


def room_options(q):
    """Read the options of the create form, which the host can also change later."""
    ranked = "all" if q.get("ranked") is True else q.get("ranked") or None  # programs from before the base game was ranked send true
    if ranked:
        check(ranked in RANKED_MODES, "Choose the base game or all expansions.")
        q = dict(q, **RANKED, expansions=RANKED_MODES[ranked])
    check(q.get("mode", "pick") in ("random", "pick", "draft", "choice"))
    check(q.get("sides", "free") in ("free", "A", "B"))
    check(q.get("pace", "off") in ("off", "blitz", "normal", "casual", "days"))
    check(q.get("seating", "random") in ("random", "fixed"))
    check(q.get("capacity", 7) in range(3, 8))
    options = dict(
        title=str(q.get("title", "")).strip()[:36] or "Family game",
        ranked=ranked is not None,
        capacity=q.get("capacity", 7),
        mode=q.get("mode", "pick"),
        expert=q.get("expert", True) is True,
        bonus=q.get("bonus", True) is True,
        sides=q.get("sides", "free"),
        pace=q.get("pace", "off"),
        seating=q.get("seating", "random"),
        expansions=["base"] + [x for x in EXPANSIONS if x in q.get("expansions", [])],
    )
    if options["mode"] == "choice":
        count = q.get("choice_count", 2)
        check(type(count) is int and count in (2, 3), "Choose two or three Wonders.")
        options["choice_count"] = count
        if "capacity" not in q:
            boards = lobby_boards(tuple(options["expansions"]))
            options["capacity"] = min(7, len(boards) // count)
    options["teams"] = q.get("teams", False) is True
    check(
        not options["teams"] or "armada" in options["expansions"] and options["capacity"] in TEAM_SEATS,
        "Teams need Armada and 4 or 6 seats.",
    )
    options["variants"] = [v for v in VARIANTS if v in q.get("variants", [])]
    for variant in options["variants"]:
        check(not set(CLASHES.get(variant, ())) & set(options["expansions"]), "One of the house rules does not work with these expansions.")
    return options


def shuffle_seats(room):
    """Give everyone new neighbors. The host stays first, which changes nothing in a circle."""
    others = room["players"][1:]
    secrets.SystemRandom().shuffle(others)
    room["players"][1:] = others
    # Both name seats by number.
    room.update(reactions=[], pings={})


def seat_teams(room):
    """Move whole teams around the table, so that partners still sit side by side."""
    people = room["players"]
    teams = [people[k : k + 2] for k in range(2, len(people), 2)]
    dice = secrets.SystemRandom()
    for team in teams:
        dice.shuffle(team)
    dice.shuffle(teams)
    people[2:] = [p for team in teams for p in team]
    room.update(reactions=[], pings={})


def may_use_expert(user):
    """EXPERT_BOT names who can add the trained bot: "everyone" (the default) or account ids such as "1,4"."""
    return EXPERT_BOT == "everyone" or str(user["id"]) in EXPERT_BOT.replace(" ", "").split(",")


def may_ask_expert(room, user):
    """The coach. The network has never seen the house rules."""
    return may_use_expert(user) and not room.get("variants")


def may_check_choices(room, user):
    """After a game its turns are played out under its own rules, so house rules are fine. A siege has no rival to compare with."""
    return may_use_expert(user) and "siege" not in room.get("variants", [])


checking = {}  # the one review that is being worked out: its file and its process


def choices_file(code, room, seat):
    return DATA / "reviews" / f"{code}-{room['round']}-choices-{seat}.json"


def quick_look(code, room, seat):
    """The turns of a seat that are worth another look. Worked out once, in well under a second."""
    path = DATA / "reviews" / f"{code}-{room['round']}-hints-{seat}.json"
    if not path.is_file():
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(hints(room, seat), separators=(",", ":")))
    return json.loads(path.read_text())


PLAYED = 20  # the page about how someone plays looks at this many of their latest games


def played_lately(user):
    """What this person did in each of their latest games, newest first."""
    games = []
    with ROOMS.shared():
        for code, room in every_room():
            if "deleted_at" in room:
                continue
            for result in room.get("results", []):
                seat = next((p for p in result["scores"] if p.get("uid") == user["id"]), None)
                if seat and result.get("review") and not result.get("variants"):
                    games.append((result["ended"], code, result, seat))
    found = []
    for ended, code, result, seat in sorted(games, key=lambda g: -g[0])[:PLAYED]:
        try:
            saved = json.loads((DATA / "reviews" / f"{code}-{result['round']}.json").read_text())
            name = next(i for i, p in enumerate(saved["players"]) if p["name"] == seat["name"])
            found.append(dict(habits(saved)[name], ended=ended, points=seat["vp"], expansions=result.get("expansions")))
        except (OSError, LookupError, StopIteration):
            continue  # a log from an older version can lack something
    return found


def choices_checked(code, room, seat):
    """What is known so far about a seat's choices. The first call starts the work, which goes on in its own process."""
    path = choices_file(code, room, seat)
    with LOCK:
        for other, process in list(checking.items()):
            if process.poll() is not None:
                del checking[other]
        known = json.loads(path.read_text()) if path.is_file() else None
        if (known and known["done"]) or path in checking:
            return known or dict(done=False)
        if checking:
            return dict(done=False, waiting=True)
        path.parent.mkdir(exist_ok=True)
        process = subprocess.Popen(
            [sys.executable, "-S", "-m", "seven_wonders.review", str(path.resolve())],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True,
        )
        checking[path] = process
    with process.stdin as pipe:
        json.dump([room, seat], pipe)
    return dict(done=False)


def strategy(q, user):
    level = q.get("strategy", "adaptive")
    check(level in ("random", "greedy", "adaptive", "neural", *CHARACTERS))
    check(level != "neural" or may_use_expert(user), "The Expert bot is not open to everyone on this server. Choose another level.")
    return level


def arena_request(q, user, db):
    """Show how all networks do, one of them, or a game they played. Or withdraw one."""
    if q["op"] == "network":
        return dict(network=arena.profile(db, user, q.get("id")))
    if q["op"] == "match":
        return dict(review=arena.replay(db, q.get("id")))
    if q["op"] == "withdraw":
        arena.withdraw(db, DATA, user, q.get("id"))
        db.commit()
    return dict(arena=arena.standings(db, user))


def agent_request(q, user, db):
    """Give someone's AI agent a place on the board, or a new pass."""
    word = arena.renew(db, user, q["id"]) if "id" in q else arena.enter(db, user, q.get("name", ""))
    db.commit()
    return {"pass": word, "arena": arena.standings(db, user)}


def receive_network(token, name, data):
    """Someone sends a network file to the arena."""
    with accounts.database(DATA) as db:
        user = accounts.identify(db, token)
        if user is None:
            return dict(signedOut=True)
        number = arena.submit(db, DATA, user, name, data)
        db.commit()
        referee_bell.set()
        return dict(sent=number, arena=arena.standings(db, user))


referee_bell = threading.Event()  # rings when a network arrives


def keep_playing_networks():
    """Let the arena play in a program of its own, so that it never slows down the people here."""
    while True:
        referee_bell.clear()
        try:
            while arena.waiting(DATA):
                subprocess.run([sys.executable, "-S", "-m", "seven_wonders.arena", str(DATA.resolve())], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, timeout=1800)
        except Exception:
            traceback.print_exc()
            time.sleep(60)
            continue
        referee_bell.wait()


def free_portrait(people):
    """A portrait that nobody at this table has."""
    used = {p.get("avatar") for p in people}
    return next(n for n in ((len(people) * 9 + 2 + k) % 55 for k in range(55)) if n not in used)


def add_bot(room, **strategy):
    people = room["players"]
    check(len(people) < room["capacity"])
    taken = [p["name"].casefold() for p in people]
    people.append(
        dict(
            name=next(n for n in BOT_NAMES if n.casefold() not in taken),
            bot=True,
            avatar=free_portrait(people),
            wonder="",
            side=secrets.choice("AB") if room["sides"] == "free" else room["sides"],
            ready=True,
            **strategy,
        )
    )
    assign_packet(room, people[-1])


def always_ready(player):
    """Bots and AI agents never have to press Ready."""
    return bool(player["bot"] or player.get("agent"))


def change_options(room, options):
    """Apply new options to a waiting room, keeping the choices that still hold."""
    people = room["players"]
    room.setdefault("teams", False)  # rooms from before these options
    room.setdefault("variants", [])
    check(
        options["capacity"] >= len(people),
        f"{len(people)} players are here. Remove someone before lowering the seats.",
    )
    changed = {
        k
        for k in options.keys() | {"choice_count"}
        if options.get(k) != room.get(k)
    }
    room.pop("choice_count", None)
    room.update(options)
    boards = lobby_boards(tuple(room["expansions"]))
    for p in people:
        if "mode" in changed or p["wonder"] not in boards:
            p["wonder"] = ""
        if "sides" in changed:
            free = secrets.choice("AB") if p["bot"] else None
            p["side"] = free if room["sides"] == "free" else room["sides"]
        # Guests agreed to the old rules, so ask them again.
        if changed - {"title", "capacity"}:
            p["ready"] = always_ready(p)
    if room["mode"] != "choice":
        room.pop("packets", None)
        for p in people:
            p.pop("packet", None)
    elif changed & {"mode", "expansions", "choice_count", "capacity"}:
        for p in people:
            p.update(wonder="", ready=always_ready(p))
        deal_wonders(room)


def assign_packet(room, player, slot=None):
    # Reuse a vacated slot without shifting anyone else's choices.
    if room["mode"] == "choice":
        if slot is None:
            used = {p["packet"] for p in room["players"] if p is not player}
            slot = next(i for i in range(room["capacity"]) if i not in used)
        player["packet"] = slot
        if player["bot"]:
            player["wonder"] = room["packets"][slot][0]


def offered_boards(room, player, boards):
    if room["mode"] != "choice":
        return boards
    return {name: boards[name] for name in room["packets"][player["packet"]]}


def start_draft(room):
    """Deal every person their own Wonders, so that all can choose at the same time.

    With fewer than two Wonders per person, players choose one after another instead.
    """
    reset_draft(room, deal=secrets.token_hex(8))
    seats = [i for i, p in enumerate(room["players"]) if not p["bot"]]
    boards = list(lobby_boards(tuple(room["expansions"])))
    width = min(3, len(boards) // len(seats))
    if width > 1:
        secrets.SystemRandom().shuffle(boards)
        room["hands"] = {
            str(i): boards[k * width : (k + 1) * width] for k, i in enumerate(seats)
        }


def draft_seats(room):
    """The seats choosing a Wonder now, or None. room["deal"] is set only during a draft."""
    if room.get("deal"):
        left = [
            i for i, p in enumerate(room["players"]) if not p["bot"] and not p["wonder"]
        ]
        return left if room.get("hands") else left[:1]


def draft_offer(room, seat):
    """The Wonders this seat can keep now, the same on every request."""
    if room.get("hands"):
        return room["hands"].get(str(seat), [])
    if seat not in (draft_seats(room) or ()):
        return []
    deal = sorted(lobby_boards(tuple(room["expansions"])))
    random.Random(f"{room['deal']}:{seat}").shuffle(deal)
    taken = {p["wonder"] for p in room["players"]}
    return [w for w in deal if w not in taken][:3]


def reset_draft(room, deal=None):
    room.update(deal=deal, hands=None, pings={})
    for p in room["players"]:
        p["wonder"] = ""


def assign_wonders(code, room):
    """Deal the Wonders nobody picked, then let players choose sides if they may."""
    people = room["players"]
    boards = lobby_boards(tuple(room["expansions"]))
    remaining = [w for w in boards if all(p["wonder"] != w for p in people)]
    secrets.SystemRandom().shuffle(remaining)
    free = room["sides"] == "free"
    for p in people:
        p["wonder"] = p["wonder"] or remaining.pop()
        p["side"] = room["sides"]
        if free:
            p["side"] = secrets.choice("AB") if p["bot"] or room.get("entry") else None
    if free and not room.get("entry"):
        room.update(phase="setup", deal=None, hands=None, pings={}, deadline=None)
    else:
        start_play(code, room)


def begin(code, room):
    """Draw the seats and go on to the Wonders."""
    # Rooms from before this option also get new seats.
    if room.get("seating", "random") == "random":
        (seat_teams if room.get("teams") else shuffle_seats)(room)
    if room["mode"] == "draft":
        start_draft(room)
    else:
        assign_wonders(code, room)


def clock_start(room, t):
    room["deadline"] = None
    if room["phase"] == "finished":
        record_result(room, t)
        if room.get("entry"):
            arena.count_ranked(DATA, room, t)
    elif room["pace"] == "days":
        room["deadline"] = time.time() + 86400
    elif room["pace"] != "off":
        base, per = {"blitz": (5, 3), "normal": (10, 5), "casual": (30, 15)}[
            room["pace"]
        ]
        room["deadline"] = (
            time.time() + base + per * max(len(t.env.options(i)) for i in t.env.acting)
        )


def start_play(code, room):
    room.update(
        phase="playing",
        deal=None,
        hands=None,
        pings={},
        reactions=[],
        rules_revision=7,
        timeouts={},
        covered={},
        seed=secrets.randbits(31),
        log=[],
        pending={},
    )
    clock_start(room, live_table(code, room))


def live_table(code, room):
    with LOCK:
        table = games.get(code)
        if table:
            games.move_to_end(code)
            return table
    # Replaying a long game is slow, so only this room waits for it.
    table = Table(room)
    table.networks = arena.seated(DATA, room["players"])
    with LOCK:
        games[code] = table
        if len(games) > MAX_TABLES:
            games.popitem(last=False)
    return table


def waiting_for(code, room):
    """Seats whose player still has to decide something."""
    people = room["players"]
    if room["phase"] == "setup":
        return [j for j, p in enumerate(people) if not automatic(p) and not p["side"]]
    if room["phase"] != "playing":
        return []
    return [
        j
        for j in live_table(code, room).env.acting
        if not automatic(people[j]) and str(j) not in room["pending"]
    ]


def undecided(code, room):
    """Everyone the table waits for, also before the game. These seats can be pinged."""
    if room.get("deal"):
        return draft_seats(room)
    if room["phase"] == "lobby":
        return [
            j for j, p in enumerate(room["players"])
            if j and (not p["ready"] or (room["mode"] == "choice" and not p["wonder"]))
        ]
    return waiting_for(code, room)


def note_contact(code, people, user, now):
    """After a quiet spell or a restart, everyone gets the full time to return."""
    keys = [(code, p.get("uid")) for p in people]
    quiet = all(now - seen.get(k, 0) > AWAY for k in keys)
    seen.update({k: now for k in keys if quiet or k[1] == user["id"]})


def note_watcher(code, name=None):
    """Who watches this game now. Every page asks again within HOLD seconds."""
    now = time.time()
    here = {n: last for n, last in watchers.get(code, {}).items() if now - last < HOLD + 15}
    if name:
        here[name] = now
    if here:
        watchers[code] = here
    else:
        watchers.pop(code, None)
    return sorted(here)


def carry_on(code, room):
    """Move on if nobody present still has to decide. Bots cover absent players."""
    people = room["players"]
    if waiting_for(code, room) or deserted(room):
        return
    if room["phase"] == "setup":
        for p in people:
            p["side"] = p["side"] or secrets.choice("AB")
        start_play(code, room)
    t = live_table(code, room)
    steps = len(t.log)
    t.resolve(room)
    room["pings"] = {}
    if len(t.log) != steps:
        clock_start(room, t)


def manage_room(q, user, db):
    """Only an admin can remove a room. Reject confirmations from stale tabs."""
    check(user["admin"], "Only an admin can delete or restore games.")
    code = str(q.get("code", ""))
    check(re.fullmatch("[A-Z2-9]{5}", code))
    path = DATA / (code + ".json")
    with only_table(code):
        check(has_save(path), "This room no longer exists.")
        room = json.loads(path.read_text())
        check(
            room.get("created") == q.get("created") and room["version"] == q.get("version"),
            "This room changed. Close this dialog and try again.",
        )
        op = q["op"]
        check(op == "restore" or q.get("confirm") == "DELETE", "Type DELETE to confirm.")
        if op == "delete":
            check("deleted_at" not in room)
            room["deleted_at"] = time.time()
            store_room(path, room)
        else:
            check("deleted_at" in room, "Only deleted games can be restored or erased.")
            if op == "restore":
                removed = room.pop("deleted_at")
                if room.get("deadline") is not None:
                    room["deadline"] = time.time() + max(0, room["deadline"] - removed)
                store_room(path, room)
            else:
                erase_room(path, db)
        games.pop(code, None)


social = {}  # everyone's profile links and which accounts are agents, by data folder. Read once and again after a change


def about_accounts():
    if DATA not in social:
        with accounts.database(DATA) as db:
            social[DATA] = accounts.all_links(db), accounts.agents(db)
    return social[DATA]


def social_links():
    return about_accounts()[0]


def agent_accounts():
    """The accounts that an AI agent plays with."""
    return about_accounts()[1]


def save_profile(q, user, db):
    """A new name or portrait also replaces the old one at every table and in finished games.

    Call it with every room to yourself.
    """
    name = accounts.player_name(q)
    mine = []
    for code, room in every_room():
        path = DATA / f"{code}.json"
        room = json.loads(json.dumps(room))  # every_room keeps the original
        seats = [p for p in room["players"] if p.get("uid") == user["id"]]
        scores = [
            (result["round"], p)
            for result in room.get("results", [])
            for p in result["scores"]
            if p.get("uid") == user["id"]
        ]
        taken = [p["name"].casefold() for p in room["players"] if p not in seats]
        check(
            not seats or room["phase"] == "closed" or name.casefold() not in taken,
            f"Someone in room {path.stem} already uses that name.",
        )
        if seats or scores:
            mine.append((path, room, seats, scores))
    accounts.rename(db, user, name)
    avatar = accounts.set_portrait(db, user, q)
    if "links" in q:  # programs written before the links existed leave them out
        accounts.set_links(db, user, q["links"])
    if type(q.get("agent")) is bool:
        accounts.set_agent(db, user, q["agent"])
    if (name, avatar) == (user["name"], user["avatar"]):
        return
    for path, room, seats, scores in mine:
        for number, score in scores:
            review = DATA / "reviews" / f"{path.stem}-{number}.json"
            if review.is_file():
                saved = json.loads(review.read_text())
                for player, city in zip(saved["players"], saved["cities"]):
                    if player["name"] == score["name"]:
                        player.update(name=name, avatar=avatar)
                        city["name"] = name
                review.write_text(json.dumps(saved))
        for p in seats + [score for _, score in scores]:
            p.update(name=name, avatar=avatar)
        store_room(path, room)
        games.pop(path.stem, None)


def api(q, token=""):
    DATA.mkdir(mode=0o700, exist_ok=True, parents=True)
    op = q["op"]
    # Pre-side-picker browsers read the selected side while drawing a new
    # lobby, when that side can still be null. Stop before saving a room.
    legacy_form = op == "create" and "as" in q and "expert" not in q
    if legacy_form or q.get("clientProtocol", CLIENT_PROTOCOL) != CLIENT_PROTOCOL:
        return dict(error="The game was updated. Refresh this tab to continue.", refresh=True)
    if op in ("register", "login", "logout"):
        with accounts.database(DATA) as db:
            if op != "logout":
                fresh = accounts.sign_in(db, q)
            db.execute(
                "DELETE FROM sessions WHERE hash=?", (accounts.session_id(token),)
            )
        social.pop(DATA, None)  # a new account can be an agent
        if op == "logout":
            return {"signedOut": True, "_cookie": ""}
        token = fresh
    # The first changes a name at every table and the second removes files that others read.
    with ROOMS.alone() if op in ("profile", "purge") else ROOMS.shared():
        return signed_in(q, token)


def signed_in(q, token):
    """Answer a request that needs an account."""
    op = q["op"]
    with accounts.database(DATA) as db:
        user = accounts.identify(db, token)
        if user is None:
            return dict(signedOut=True)
        # Pages from an older version also reload, so screens match the rules.
        if q.get("as") and (q["as"] != user["name"] or q.get("build") != BUILD):
            return {"accountChanged": True}
        listing = op in ("directory", "login", "register", "profile", "password", "close", "reopen", "ranks", "delete", "restore", "purge")
        stats = accounts.presence(
            db, token, op in ("sync", "pick", "undo", "chat") and q.get("playing") is True,
            counts=listing,
        )
        # Others cannot write to the accounts until this is saved.
        db.commit()
        user = accounts.with_portrait(db, user)
        if op == "profile":
            save_profile(q, user, db)
            db.commit()
            social.pop(DATA, None)
            user = accounts.with_portrait(db, accounts.identify(db, token))
        if op == "password":
            accounts.change_password(db, user, token, q)
        if op == "close":
            close_room(q, user)
        if op == "reopen":
            reopen_room(q, user)
        if op == "ranks":
            check(user["admin"], "Only an admin can reset the leaderboard.")
            accounts.put(db, "ranks_since", 0 if q.get("undo") is True else int(time.time()))
        if op in ("delete", "restore", "purge"):
            manage_room(q, user, db)
        if listing:
            db.commit()
            since = accounts.get(db, "ranks_since", 0)
            # Empty rooms can age out without a save. Recheck them at least every 30s.
            version = digest(json.dumps([directory_epoch, user, since, social_links(), sorted(agent_accounts()), int(time.time() // 30)]))[:20]
            if op == "directory" and q.get("directoryVersion") == version:
                return dict(unchanged=True, **stats)
            result = directory(user, stats, since)
            result["directoryVersion"] = version
            result["expert_bot"] = may_use_expert(user)
            result["avatar"] = user["avatar"]
            result["links"] = social_links().get(user["id"], {})
            result["agent"] = user["id"] in agent_accounts()
            if op in ("login", "register"):
                result["_cookie"] = token
            return result
        if op == "portraits":
            names = q.get("names")
            check(isinstance(names, list) and len(names) <= 7 and all(isinstance(n, str) for n in names))
            return dict(portraits=accounts.portraits(db, names))
        if op in ("arena", "withdraw", "network", "match"):
            return arena_request(q, user, db)
        if op == "agent":
            return agent_request(q, user, db)
        if op == "played":
            return dict(played=played_lately(user))
        if op == "chat":
            channel = str(q.get("code", ""))
            if channel:
                channel = chat_channel(channel, user, q.get("team") is True)
            limit = 1 if q.get("latest") is True else 60
            return dict(messages=accounts.chat(db, user, channel, q.get("message"), limit=limit))
    if op == "branch":
        return play_from(q, user)
    code = new_code() if op in ("create", "practice") else room_code(q)
    with only_table(code):
        return room_action(dict(q, code=code), user)


def play_from(q, user):
    """A practice game that starts at one of your own choices in a finished game. Bots take the other seats."""
    source, step = room_code(q), q.get("step")
    check(re.fullmatch("[A-Z2-9]{5}", source))
    with only_table(source):
        path = DATA / (source + ".json")
        check(has_save(path), "No game found with that code.")
        old = json.loads(path.read_text())
    seat = membership(old, user)
    check("deleted_at" not in old and old["phase"] == "finished" and seat is not None, "You can only replay your own finished games.")
    check(type(step) is int and 0 <= step < len(old["log"]) and str(seat) in old["log"][step]["moves"], "You had nothing to choose at that moment.")
    kept = ("capacity", "mode", "sides", "expert", "bonus", "expansions", "seating", "teams", "variants", "purse", "rules_revision", "seed", "password")
    players = []
    for i, p in enumerate(old["players"]):
        seated = {k: p[k] for k in ("name", "avatar", "wonder", "side")} | dict(ready=True, bot=i != seat)
        if i == seat:
            seated["uid"] = user["id"]
        else:
            seated["strategy"] = p.get("strategy", "adaptive") if p["bot"] else "adaptive"
            if p.get("network"):
                seated["network"] = p["network"]
        players.append(seated)
    room = {k: old[k] for k in kept if k in old} | dict(
        title="Another try", created=time.time(), deadline=None, phase="playing", players=players, version=0, round=1, pace="off", solo=True,
        deal=None, hands=None, pings={}, reactions=[], timeouts={}, covered={}, log=old["log"][:step], pending={},
    )
    code = new_code()
    with only_table(code):
        store_room(DATA / (code + ".json"), room)
        return room_action(dict(op="sync", code=code, version=None), user)


def chat_channel(code, user, team=False):
    """The room's chat, or the one two partners share for one game. Only seated people and agents can use them."""
    check(re.fullmatch("[A-Z2-9]{5}", code))
    path = DATA / (code + ".json")
    check(has_save(path))
    room = json.loads(path.read_text())
    seat = membership(room, user)
    check("deleted_at" not in room and seat is not None)
    if not team:
        return code
    # Seats can still change in the lobby, and a rematch can make new teams.
    check(room.get("teams") and room["phase"] in ("setup", "playing", "finished"), "Only partners in a team game can use this chat.")
    return f"{code}:{room['round']}:{seat // 2}"


def new_code():
    while True:
        code = "".join(secrets.choice(ALPHABET) for _ in range(5))
        if not (DATA / (code + ".json")).exists():
            return code


def room_code(q):
    return str(q.get("code", "")).strip().upper()


def room_action(q, user):
    """One action at the table ``q["code"]``. Hold that table's lock."""
    practice = q["op"] == "practice"
    if practice:
        seats, expansions = q.get("capacity", 3), q.get("expansions", [])
        check(type(seats) is int and 3 <= seats <= 7)
        q = dict(op="create", code=q["code"], title="Practice against bots", capacity=seats, mode="random", seating="fixed", bots=seats - 1,
                 sides="free" if expansions else "A", strategy=q.get("strategy", "greedy"), expansions=expansions, network=q.get("network"), variants=q.get("variants", []))
        if q["network"] is not None:
            with accounts.database(DATA) as db:
                q["title"] = f"Practice against {arena.name_of(db, q['network'])}"[:36]
    op = q["op"]
    code = room_code(q)
    check(re.fullmatch("[A-Z2-9]{5}", code), "Enter the five-character room code.")
    path = DATA / (code + ".json")
    if op == "create":
        check(not has_save(path), "Could not open a room. Try again.")
        room = dict(
            created=time.time(),
            deadline=None,
            phase="lobby",
            players=[],
            version=0,
            round=1,
            password=secret(q.get("password", ""), code),
            **room_options(q),
            **(dict(agents_only=True) if user.get("agent") else {}),
            **(dict(entry=user["entry"]) if user.get("entry") else {}),
        )
        if room["mode"] == "choice":
            deal_wonders(room)
    else:
        check(has_save(path), "No game found with that code.")
        room = json.loads(path.read_text())
    check("deleted_at" not in room, "This game was deleted.")
    if "created" not in room:
        room.update(
            created=path.stat().st_mtime,
            capacity=7,
            mode="pick",
            sides="free",
            pace="off",
            deadline=None,
        )
    if op == "review":
        rnd = q.get("round")
        check(
            type(rnd) is int
            and any(
                result["round"] == rnd
                and result.get("review")
                and any(p.get("uid") == user["id"] for p in result["scores"])
                for result in room.get("results", [])
            ),
            "No replay is available for you.",
        )
        review = DATA / "reviews" / f"{code}-{rnd}.json"
        check(review.is_file(), "This replay was not saved.")
        saved = json.loads(review.read_text())
        # Logs saved before version 1.9 have no points for each step.
        if "points" not in saved["journal"][-1]:
            try:
                rebuilt = past_points(saved) or []
            except (LookupError, ValueError, StopIteration):
                rebuilt = []  # An old log can name something that has changed since.
            for event, points in zip(saved["journal"], rebuilt):
                event["points"] = points
        return dict(review=saved)
    check(
        room["phase"] != "closed",
        {
            "empty": "This room closed because nobody was in it for 10 minutes.",
            "admin": "An admin closed this room.",
        }.get(room.get("closed"), "The host closed this game."),
    )
    people = room["players"]
    i = membership(room, user)
    if i is None and q.get("legacy"):
        # A saved pre-account browser can bind only its own seat.
        for j, p in enumerate(people):
            if p.get("key") and secrets.compare_digest(p["key"], digest(q["legacy"])):
                p.pop("key")
                p["uid"] = user["id"]
                i = j
                store_room(path, room)
                break
    if room.get("solo") and i is None and not user["admin"]:
        raise ValueError("This is a practice game against bots.")
    if op == "inspect":
        return dict(room=summarize(room, code, user))
    if op in ("join", "watch") and i is not None:
        op = "sync"
    if op == "watch":
        return watch_game(q, code, room, user)
    lobby = room["phase"] == "lobby"
    selection = lobby_boards(tuple(room["expansions"]))
    if op in ("create", "join"):
        if op == "join":
            check(
                secrets.compare_digest(
                    secret(q.get("password", ""), code), room["password"]
                ),
                "Incorrect room password.",
            )
        check(
            lobby and not room.get("deal") and len(people) < room["capacity"],
            "This game has started or is full.",
        )
        check(user.get("agent") or not room.get("agents_only"), "This game is only for AI agents.")
        name = user["name"]
        check(
            name and all(p["name"].casefold() != name.casefold() for p in people),
            "Choose a unique player name.",
        )
        for p in people:
            if p["bot"] and p.get("avatar") == user["avatar"]:
                p["avatar"] = free_portrait(people)
        i = len(people)
        people.append(
            dict(
                name=name,
                uid=user["id"],
                avatar=user["avatar"],
                bot=False,
                wonder="",
                side=None if room["sides"] == "free" else room["sides"],
                ready=bool(user.get("agent")),
                **(dict(agent=True) if user.get("agent") else {}),
            )
        )
        assign_packet(room, people[i])
        if practice:
            room["solo"] = True
        if op == "create" and q.get("bots"):
            check(type(q["bots"]) is int and 0 < q["bots"] < room["capacity"])
            for k in range(q["bots"]):
                add_bot(room, **(user["rivals"][k] if user.get("entry") else dict(strategy="neural", network=q["network"]) if practice and q["network"] else dict(strategy=strategy(q, user))))
        # With only bots or agents in the other seats there is nobody to wait for.
        if len(people) == room["capacity"] and (op == "create" or room.get("agents_only")):
            begin(code, room)
            i = membership(room, user)  # the seats were just drawn
    check(i is not None, "You no longer have a seat here. Return to the lobby.")
    me = people[i]
    now = time.time()
    note_contact(code, people, user, now)
    # An open page polls with its version. Opening the room again sends none.
    if me.get("away") and (me["away"] == "offline" or q.get("version") is None):
        paused = deserted(room)
        del me["away"]
        if paused:
            if room["phase"] == "playing":
                clock_start(room, live_table(code, room))
            carry_on(code, room)
        op = "back" if op == "sync" else op
    gone = [
        j
        for j in waiting_for(code, room)
        # A game over several days waits for its players until the clock runs out.
        if not (room["pace"] == "days" and room["phase"] == "playing") and now - seen[code, people[j].get("uid")] > AWAY
    ]
    if gone:
        for j in gone:
            people[j]["away"] = "offline"
        carry_on(code, room)
        store_room(path, room)
    if room["phase"] == "playing" and room["deadline"] and room["deadline"] <= now:
        t = live_table(code, room)
        timed_out = waiting_for(code, room)
        for j in timed_out:
            room["pending"][str(j)] = t.on_timeout(j)
        if timed_out:
            room.setdefault("timeouts", {})[str(len(t.log))] = timed_out
            t.timeouts = room["timeouts"]
        carry_on(code, room)
        note_turns(code, room)
        store_room(path, room)
        op = "sync"
    if op == "react":
        check(room["phase"] in ("playing", "finished"))
        check(q.get("symbol") in ("👏", "🔥", "😮", "😂", "🤝", "🏆"))
        reactions = [r for r in room.get("reactions", []) if r["time"] > now - 4]
        check(
            not any(r["seat"] == i and r["time"] > now - 1.5 for r in reactions),
            "Give it a moment before reacting again.",
        )
        room["reactions"] = [r for r in reactions if r["seat"] != i] + [
            dict(seat=i, symbol=q["symbol"], time=now)
        ]
    if op == "ping":
        j = q.get("seat")
        check(j != i and j in undecided(code, room), "Already done.")
        pings = room.setdefault("pings", {})
        last = pings.get(str(j), {}).get("time", 0)
        check(last < now - PING_PAUSE, "Pinged a moment ago. Give it a little time.")
        pings[str(j)] = dict(by=me["name"], time=now)
    if op == "leave":
        check(not room.get("entry"), "A ranked game cannot be left. Play it to the end.")
        if room.get("solo"):
            # Nobody else plays here, so leaving a practice game ends it.
            room["phase"] = "closed"
        elif room["phase"] in ("setup", "playing"):
            me["away"] = "left"
            carry_on(code, room)
        elif not lobby:
            check(False, "This game is over.")
        elif i == 0:
            room["phase"] = "closed"
        else:
            people.pop(i)
            if room.get("deal"):
                reset_draft(room)
        note_turns(code, room)
        store_room(path, room)
        return dict(left=True)
    if op == "sync" and me.get("avatar") != user["avatar"]:
        me["avatar"] = user["avatar"]
        op = "portrait"
    if op == "sync" and q.get("version") == room["version"]:
        return dict(unchanged=True, deadline=room["deadline"])
    if op in ("bot", "remove", "shuffle", "up", "strategy", "settings", "start", "rematch"):
        check(i == 0, "Only the host can do this.")
    if op in (
        "bot",
        "remove",
        "shuffle",
        "up",
        "strategy",
        "settings",
        "start",
        "seat",
        "ready",
    ):
        check(lobby)
    if op in ("bot", "settings", "start", "ready"):
        check(not room.get("deal"), "The Wonder draft has started.")
    if op == "bot":
        add_bot(room)
    elif op == "shuffle":
        check(len(people) > 2 and not room.get("deal"))
        before = list(people)
        shuffle_seats(room)
        if people == before:
            people.append(people.pop(1))
    elif op == "up":
        # Partners sit side by side, so this is how a host makes the teams.
        j = q["seat"]
        check(not room.get("deal") and 1 < j < len(people) and people[j]["name"] == q["name"])
        people[j - 1 : j + 1] = people[j], people[j - 1]
        room.update(reactions=[], pings={})
    elif op == "settings":
        keep_rules(room)
        change_options(room, room_options(q))
        if q.get("password") or q.get("unlock") is True:
            room["password"] = secret(q.get("password", ""), code)
    elif op == "strategy":
        j = q["seat"]
        check(
            0 < j < len(people) and people[j]["bot"] and people[j]["name"] == q["name"]
        )
        people[j]["strategy"] = strategy(q, user)
    elif op == "remove":
        j = q["seat"]
        check(0 < j < len(people) and people[j]["name"] == q["name"])
        people.pop(j)
        if room.get("deal"):
            reset_draft(room)
    elif op == "seat":
        name = q["wonder"]
        check(
            q.get("side") is None
            or (q["side"] in ("A", "B") and room["sides"] in ("free", q["side"]))
        )
        if name != me["wonder"]:
            check(room["mode"] != "random")
            if room["mode"] == "choice":
                check(
                    name in offered_boards(room, me, selection),
                    "That Wonder is unavailable. Choose from your current offer.",
                )
            if room["mode"] == "draft":
                offer = draft_offer(room, i)
                check(offer, "Wait for your Wonder pick.")
                check(name in offer, "Pick one of the Wonders you were dealt.")
        check(
            not name
            or name in selection
            and all(p is me or p["wonder"] != name for p in people),
            "Wonder already taken.",
        )
        me.update(
            wonder=name, side=None if room["sides"] == "free" else room["sides"]
        )
        if not room.get("deal"):
            me["ready"] = always_ready(me)
        elif not draft_seats(room):
            assign_wonders(code, room)
    elif op == "ready":
        check(room["mode"] != "choice" or me["wonder"], "Pick a Wonder first.")
        me["ready"] = bool(q["ready"])
    elif op == "start":
        if room["mode"] == "choice":
            check(
                all(p["bot"] or p["wonder"] for p in people),
                "Everyone must choose a Wonder before starting.",
            )
        check(
            len(people) >= 3 and all(p["ready"] for p in people[1:]),
            "Wait for at least three players and all guests to be ready.",
        )
        check(not room.get("teams") or len(people) in TEAM_SEATS, "Teams need 4 or 6 players.")
        begin(code, room)
    elif op == "side":
        check(
            room["phase"] == "setup"
            and q.get("round") == room["round"]
            and q.get("wonder") == me["wonder"]
            and q.get("side") in ("A", "B"),
            "Choose a side of your current Wonder.",
        )
        me["side"] = q["side"]
        carry_on(code, room)
    elif op in ("costly", "hints"):
        check(room["phase"] == "finished", "The review opens when the game is over.")
        check(may_use_expert(user), "The review uses the Expert bot, which is not open to everyone on this server.")
        check(may_check_choices(room, user), "A siege is played together, so there is no rival to compare your choices with.")
        return dict(costly=choices_checked(code, room, i), code=code) if op == "costly" else dict(hints=quick_look(code, room, i), code=code)
    elif op == "rematch":
        check(room["phase"] == "finished")
        keep_rules(room)
        room.setdefault("ranked", False)  # an older room can have any rules
        room.pop("purse", None)  # coins from a campaign, which the game had for a while
        room.update(
            phase="lobby", reactions=[], log=[], pending={}, round=room["round"] + 1
        )
        people[:] = [p for p in people if p.get("away") != "left"]
        for p in people:
            p.pop("away", None)
            p.update(
                ready=always_ready(p),
                wonder="",
                side=None if room["sides"] == "free" else room["sides"],
            )
        if room["mode"] == "choice":
            deal_wonders(room)
        games.pop(code, None)
        if room.get("solo"):
            assign_wonders(code, room)
    elif op in ("pick", "undo"):
        check(
            room["phase"] == "playing"
            and room["round"] == q["round"]
            and q["step"] == len(room["log"])
        )
        t = live_table(code, room)
        if op == "pick":
            k = q["index"]
            # A new pick replaces the old one until the last player has chosen.
            check(type(k) is int and 0 <= k < len(t.options(i)))
            room["pending"][str(i)] = k
            carry_on(code, room)
        else:
            check(str(i) in room["pending"])
            del room["pending"][str(i)]
    else:
        check(op in ("create", "join", "sync", "react", "ping", "portrait", "back"))
    if op != "sync":
        note_turns(code, room)
        store_room(path, room)
    return room_view(code, room, i, user, op)


def note_turns(code, room):
    """Keep whose turn it is with the room, so that the lobby can say so without opening every game."""
    if room["pace"] == "days":
        room["turn_of"] = waiting_for(code, room) if room["phase"] in ("setup", "playing") else []


def watch_game(q, code, room, user):
    """The table as everyone sees it, for someone without a seat. It never shows a hand."""
    check(
        secrets.compare_digest(secret(q.get("password", ""), code), room["password"]),
        "Incorrect room password.",
    )
    check(room["phase"] in ("playing", "finished"), "Nobody is playing here yet. Try again when the game has started.")
    seat = q.get("seat", 0)
    check(type(seat) is int and 0 <= seat < len(room["players"]))
    note_watcher(code, user["name"])
    if q.get("version") == room["version"]:
        return dict(unchanged=True, deadline=room["deadline"])
    return room_view(code, room, seat, user, "watch")


def room_view(code, room, i, user, op):
    """Everything the page of seat i shows."""
    people = room["players"]
    me = people[i]
    waiting = undecided(code, room)
    response = {
        k: room[k]
        for k in (
            "title",
            "phase",
            "expansions",
            "version",
            "round",
            "capacity",
            "mode",
            "sides",
            "pace",
            "deadline",
        )
    }
    response.update(
        code=code,
        me=i,
        back=op == "back",
        solo=room.get("solo", False),
        waiting=waiting,
        ping=room.get("pings", {}).get(str(i)) if i in waiting and op != "watch" else None,
        watching=op == "watch",
        watchers=note_watcher(code),
        drafting=draft_seats(room),
        # The others only learn which Wonder was kept, never what was passed over.
        offer=draft_offer(room, i),
        together=bool(room.get("hands")),
        expert=room.get("expert", True),
        expert_bot=may_use_expert(user),
        bonus=room.get("bonus", True),
        seating=room.get("seating", "random"),
        teams=room.get("teams", False),
        variants=room.get("variants", []),
        ranked=ranked_mode(room),
        reviewable=room["phase"] == "finished" and op != "watch" and may_check_choices(room, user),
        choices_started=room["phase"] == "finished" and op != "watch" and choices_file(code, room, i).is_file(),
        agents_only=bool(room.get("agents_only")),
        now=time.time(),
        reactions=[r for r in room.get("reactions", []) if r["time"] > time.time() - 4],
        players=[
            {k: v for k, v in p.items() if k not in ("key", "uid", "packet")}
            | dict(links=social_links().get(p.get("uid"), {}))
            for p in people
        ],
    )
    if room["phase"] == "lobby":
        response["locked"] = bool(room["password"])
        response["wonders"] = offered_boards(
            room, me, lobby_boards(tuple(room["expansions"]))
        )
        if room["mode"] == "choice":
            response["choice_count"] = room["choice_count"]
        # Picks made at the same time stay private while they can still change.
        if room["mode"] == "choice" or room.get("hands"):
            for j, seat in enumerate(response["players"]):
                if j != i:
                    seat.update(wonder="", side=None)
    elif room["phase"] == "setup":
        response["wonders"] = {me["wonder"]: lobby_boards(tuple(room["expansions"]))[me["wonder"]]}
        response["chosen"] = [j for j, p in enumerate(people) if p["side"]]
        for j, seat in enumerate(response["players"]):
            if j != i:
                seat["side"] = None
    else:
        table = live_table(code, room)
        if op == "watch":
            response.update(table.public_view(i, room["pending"]))
        else:
            response.update(table.view(i, room["pending"], cache=True))
        if room["phase"] == "finished":
            response["habits"] = habits(response)
        if op == "watch":
            return response
        if room["phase"] == "finished" and room.get("results"):
            with accounts.database(DATA) as db:
                since = accounts.get(db, "ranks_since", 0)
            changes = rating_changes(code, room["results"][-1]["ended"], since) or {}
            response["ratings"] = [changes.get(p["name"]) for p in people]
        # Practice games only, so that nobody has help against other people.
        if response["solo"] and response["hand"] and response["actions"]:
            if may_ask_expert(room, user):
                response["coach"] = table.coach(i)
                response["suggestion"] = response["coach"]["moves"][0]["index"]
            elif response["decision"] in ("play", "last_card", "discard_build"):
                response["suggestion"] = table.practice_hint(i)
    return response


class Server(ThreadingHTTPServer):
    request_queue_size = 128


class Handler(SimpleHTTPRequestHandler):
    # Keep connections open. Azure's proxy returned 502s when each request closed one.
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 600

    def __init__(self, *args, **kw):
        super().__init__(*args, directory=str(WEB), **kw)

    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, *args):
        pass

    def address(self):
        """The caller's address and the address of this site, also behind Azure's proxy."""
        forwarded = self.headers.get("X-Forwarded-For")
        # The proxy appends the real "address:port" last.
        client = forwarded.split(",")[-1].strip().rsplit(":", 1)[0] if forwarded else ""
        scheme = "https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"
        return client, f"{scheme}://{self.headers['Host']}"

    def site(self):
        """This site's address for the page. A visitor can send any name, so odd ones are left out."""
        return self.address()[1] if re.fullmatch(r"[\w.\-:\[\]]+", self.headers["Host"] or "") else ""

    def accepts_gzip(self):
        for entry in self.headers.get("Accept-Encoding", "").lower().split(","):
            coding, _, params = entry.partition(";")
            if coding.strip() == "gzip":
                return not re.fullmatch(r"\s*q\s*=\s*0(?:\.0*)?\s*", params)
        return False

    def reply(self, status, body, kind="application/json", headers={}, zipped=None):
        """Send a whole body, gzipped if that helps and the caller can read it."""
        data = body.encode() if isinstance(body, str) else body
        headers = {"Content-Type": kind + "; charset=utf-8", "Cache-Control": "no-store", **headers}
        if len(data) > 1000 and self.accepts_gzip():
            data = zipped or gzip.compress(data, 5)
            headers["Content-Encoding"] = "gzip"
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def handle(self):
        try:
            super().handle()
        except ConnectionError:
            pass  # The browser went away, for example while its request was waiting.

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if agents.handles(path):
            return self.reply(*agents.respond(APP, path, dict(parse_qsl(query)), *self.address()))
        if path.startswith("/photo/"):
            return self.photo(path.removeprefix("/photo/"))
        if not self.text_file() and not self.part(path):
            super().do_GET()

    def part(self, path):
        """Send the part of a video that the browser asks for. Safari plays nothing without this."""
        asked = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        video = WEB / path.removeprefix("/")
        if not (asked and re.fullmatch(r"/videos/[\w-]+\.mp4", path) and video.is_file()):
            return False
        size = video.stat().st_size
        first, last = int(asked[1]), min(int(asked[2] or size), size - 1)
        if first > last:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return True
        self.send_response(206)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Content-Length", str(last - first + 1))
        self.end_headers()
        with video.open("rb") as file:
            file.seek(first)
            left = last - first + 1
            while left:
                block = file.read(min(left, 1 << 16))
                self.wfile.write(block)
                left -= len(block)
        return True

    def health(self):
        try:
            if not os.access(DATA, os.W_OK | os.X_OK):
                raise PermissionError
            with accounts.database(DATA) as db:
                db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        except (OSError, sqlite3.Error):
            return self.reply(503, '{"status":"unavailable"}')
        self.reply(200, json.dumps(dict(status="ok", build=BUILD)))

    def photo(self, key):
        """A player's own photo. A new photo gets a new address, so browsers can keep it."""
        with accounts.database(DATA) as db:
            image = accounts.photo(db, key)
        if not image:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Cache-Control", "private, max-age=31536000, immutable")
        self.send_header("Content-Length", str(len(image)))
        self.end_headers()
        self.wfile.write(image)

    def do_HEAD(self):
        if not self.text_file():
            super().do_HEAD()

    def text_file(self):
        """Serve the page, scripts, styles and the health check. Returns whether the address was one of them."""
        path, _, query = self.path.partition("?")
        if path == "/healthz":
            self.health()
            return True
        if PAGES.fullmatch(path):
            self.reply(200, page(self.site()), "text/html", {"Cache-Control": "no-cache", "Content-Security-Policy": POLICY})
            return True
        name = path.removeprefix("/")
        kind = TEXT.get(Path(name).suffix)
        if not (kind and re.fullmatch(r"(?:(?:css|js)/)?[\w-]+\.\w+", name) and (WEB / name).is_file()):
            return False
        raw, zipped, version = asset(name)
        fresh = "public, max-age=31536000, immutable" if query == "v=" + version else "no-cache"
        headers = {"Cache-Control": fresh, "ETag": f'W/"{version}"'}
        if self.headers.get("If-None-Match") == headers["ETag"]:
            self.send_response(304)
            for item in headers.items():
                self.send_header(*item)
            self.end_headers()
        else:
            self.reply(200, raw, kind, headers, zipped)
        return True

    status = None  # curl asks "Expect: 100-continue" before a large file, and that answer has no send_response

    def send_response(self, code, message=None):
        self.status = code
        super().send_response(code, message)

    def end_headers(self):
        self.send_header("X-Robots-Tag", "noindex")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        path = getattr(self, "path", "").split("?")[0]
        # Art, sounds and fonts rarely change. After a day a browser shows its copy and checks for a new one.
        if self.status in (200, 206, 304) and path.startswith(MEDIA):
            self.send_header("Cache-Control", "public, max-age=86400, stale-while-revalidate=2592000")
        super().end_headers()

    def session(self):
        """The name of this server's cookie, and the caller's sign-in from it."""
        name = "table7_" + str(self.server.server_port)
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        return name, cookies[name].value if name in cookies else ""

    def receive_network(self, size, origin):
        """A network file for the arena: POST /api/network?name=..., with the file as the body."""
        if self.headers.get_content_type() != "application/octet-stream" or self.headers.get("Origin", origin) != origin:
            return self.send_error(403)
        if not 0 < size <= arena.largest():
            # The file stays unread, so this connection cannot carry another request.
            self.close_connection = True
            return self.reply(200, json.dumps(dict(error=f"This file is not a network, or its layers are wider than {arena.WIDEST}.")))
        data = self.rfile.read(size)
        try:
            check(len(data) == size, "The file did not arrive completely. Try again.")
            result = receive_network(self.session()[1], dict(parse_qsl(self.path.partition("?")[2])).get("name", ""), data)
        except ValueError as e:
            result = dict(error=str(e))
        except Exception:
            traceback.print_exc()
            result = dict(error="Could not save the network. Try again.")
        self.reply(200, json.dumps(result, separators=(",", ":")))

    def do_POST(self):
        # Azure terminates HTTPS and passes the original scheme and address on.
        client, origin = self.address()
        https = origin.startswith("https")
        path = self.path.partition("?")[0]
        try:
            size = int(self.headers.get("Content-Length", 0))
        except ValueError:
            return self.send_error(400)
        if agents.handles(path):
            if self.headers.get("Origin", origin) != origin:
                return self.send_error(403)
            if not 0 < size <= 8192:
                return self.send_error(400)
            return self.reply(*agents.respond(APP, path, self.rfile.read(size), client, origin))
        if path == "/api/network":
            return self.receive_network(size, origin)
        if (
            self.path != "/api"
            or self.headers.get_content_type() != "application/json"
            or self.headers.get("Origin", origin) != origin
        ):
            return self.send_error(403)
        if not 0 < size <= 65536:
            return self.send_error(400)
        raw = self.rfile.read(size)
        cookie_name, token = self.session()
        try:
            q = json.loads(raw)
            check(isinstance(q, dict) and isinstance(q.get("op"), str), "Send an action.")
            if client and q["op"] in ("register", "login", "password"):
                throttle(client)
            result = api(q, token)
            wait = q.get("wait")
            if q["op"] in ("sync", "watch") and result.get("unchanged") and type(wait) in (int, float) and wait > 0:
                wait_for_change(room_code(q), q["version"], min(wait, HOLD), result["deadline"])
                result = api(q, token)
        except ValueError as e:
            result = dict(error=str(e))
        except Exception:
            traceback.print_exc()
            result = dict(error="Could not process that move. Refresh to reconnect.")
        cookie = result.pop("_cookie", None)
        headers = {}
        if cookie is not None:
            headers["Set-Cookie"] = (
                f"{cookie_name}={cookie}; Path=/api; HttpOnly; SameSite=Strict; Max-Age={accounts.TTL if cookie else 0}"
                + ("; Secure" if https else "")
            )
        self.reply(200, json.dumps(result, separators=(",", ":")), headers=headers)


def tailscale(*command):
    """Run the Tailscale program. Its Mac app keeps it out of the usual places."""
    program = shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    return subprocess.run([program, *command], check=True, capture_output=True, text=True, timeout=30).stdout


def share_on_tailscale(port):
    """Give the devices on the owner's Tailscale network an HTTPS address for this server. Returns the address."""
    try:
        name = json.loads(tailscale("status", "--json"))["Self"]["DNSName"].rstrip(".")
        if json.loads(tailscale("serve", "status", "--json") or "{}"):
            sys.exit("Tailscale already shares something on this computer. Look at it with: tailscale serve status")
        tailscale("serve", "--bg", str(port))
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        reason = (getattr(error, "stderr", "") or str(error)).strip()
        sys.exit(f"Tailscale could not share the game. Is it installed and connected?\n{reason}")
    atexit.register(stop_sharing)
    return f"https://{name}/"


def stop_sharing():
    try:
        tailscale("serve", "--https=443", "off")
    except (OSError, subprocess.SubprocessError):
        print("Stop sharing with: tailscale serve --https=443 off")


def main():
    """The command line: python3 -m seven_wonders [--lan] [--tailscale] [--port N] [--open] [--data FOLDER]"""
    global DATA
    parser = argparse.ArgumentParser(description="Serve the game. Without options only this computer can open it.")
    parser.add_argument("--lan", action="store_true", help="let everyone on this network open it")
    parser.add_argument("--tailscale", action="store_true", help="let your Tailscale network open it, over HTTPS")
    parser.add_argument("--port", type=int)
    parser.add_argument("--open", action="store_true", help="open it in the browser")
    parser.add_argument("--data", type=Path, help="folder for accounts and saves")
    args = parser.parse_args()
    shared = args.lan or args.tailscale
    if shared:
        DATA = ROOT / "data" / "family"
    DATA = args.data or DATA
    DATA.mkdir(mode=0o700, exist_ok=True, parents=True)
    args.port = args.port or (4174 if shared else 4173)
    address = "127.0.0.1"
    board_pools()  # takes a moment, so do it before the first visitor
    server = Server(
        ("0.0.0.0" if args.lan else "127.0.0.1", args.port), Handler
    )
    print(f"Open http://127.0.0.1:{args.port}/ on this computer.", flush=True)
    if args.tailscale:
        print(f"On your Tailscale network: {share_on_tailscale(args.port)}", flush=True)
    if args.lan:
        try:
            hosts = socket.gethostbyname_ex(socket.gethostname())[2]
        except OSError:
            hosts = []
        if sys.platform == "darwin":
            for adapter in ("en0", "en1"):
                ip = subprocess.run(
                    ["/usr/sbin/ipconfig", "getifaddr", adapter],
                    capture_output=True,
                    text=True,
                ).stdout.strip()
                if ip:
                    hosts.append(ip)
        for host in dict.fromkeys(reversed(hosts)):
            if not host.startswith("127."):
                if address == "127.0.0.1":
                    address = host
                print(f"Same Wi-Fi: http://{host}:{args.port}/")
        print("Use a trusted home network. Press Control-C to stop.")
    if args.open:
        import webbrowser

        webbrowser.open(f"http://{address}:{args.port}/")
    threading.Thread(target=keep_closing_empty_rooms, daemon=True).start()
    threading.Thread(target=keep_playing_networks, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
