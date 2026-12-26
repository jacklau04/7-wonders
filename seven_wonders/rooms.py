"""Rooms: accounts at the table, every action in a game, saves, and the lobby with its leaderboards.

``api`` answers the requests of a browser. A room is one JSON file, written after every move.
"""

import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import traceback
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from weakref import WeakValueDictionary

from seven_wonders import accounts, arena
from seven_wonders.engine.bots.characters import CHARACTERS
from seven_wonders.lobby import (
    TEAM_SEATS, add_bot, always_ready, assign_packet, board_pools, change_options, check,
    deal_wonders, draft_offer, draft_seats, free_portrait, offered_boards, reset_draft,
    room_options, seat_teams, shuffle_seats, start_draft,
)
from seven_wonders.ratings import RANKED, RANKED_MODES, counted, elo, game_key, is_ranked, keep_rules, mode_of, places, ranked_mode
from seven_wonders.review import habits, hints
from seven_wonders.table import Table, automatic, deserted, lobby_boards, past_points

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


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
# The account number of whoever runs this server. Without it every admin counts as the owner.
OWNER = os.environ.get("OWNER", "").strip()
# A waiting room closes after this many seconds with nobody in it.
EMPTY = 600
# Tables opened by AI agents: how many can exist, and the idle seconds before one is erased.
AGENT_TABLES = 40
AGENT_TABLES_KEPT = 86400
STARTED = time.time()
# Bump with web/js/app.js when the browser protocol changes.
CLIENT_PROTOCOL = 2
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE = "[A-Z2-9]{5}"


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


def saved_room(code, missing="No game found with that code."):
    """The file of a room and what it holds."""
    path = DATA / f"{code}.json"
    check(re.fullmatch(CODE, code) and has_save(path), missing)
    return path, json.loads(path.read_text())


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
    with only_table(code):
        path, room = saved_room(code, "Room not found.")
        check(room["phase"] not in ("closed", "finished"), "This room is already over.")
        room.update(phase="closed", closed="admin", before=[room["phase"], time.time()])
        games.pop(code, None)
        store_room(path, room)


def reopen_room(q, user):
    """Undo close_room. The game goes on where it stopped, with the time that was left."""
    check(user["admin"], "Only an admin can reopen a room.")
    code = str(q.get("code", ""))
    with only_table(code):
        path, room = saved_room(code, "Room not found.")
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


def may_use_expert(user):
    """EXPERT_BOT names who can add the trained bot: "everyone" (the default) or account ids such as "1,4"."""
    return EXPERT_BOT == "everyone" or str(user["id"]) in EXPERT_BOT.replace(" ", "").split(",")


def owns_server(user):
    """Only the owner sees what was said in the lobby while they were away."""
    return str(user["id"]) == OWNER if OWNER else bool(user["admin"])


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
    with only_table(code):
        path, room = saved_room(code, "This room no longer exists.")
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
            everything = owns_server(user)
            limit = 1 if q.get("latest") is True else 500 if everything and not channel else 60
            return dict(messages=accounts.chat(db, user, channel, q.get("message"), limit=limit, everything=everything), everything=everything)
    if op == "branch":
        return play_from(q, user)
    code = new_code() if op in ("create", "practice") else room_code(q)
    with only_table(code):
        return room_action(dict(q, code=code), user)


def play_from(q, user):
    """A practice game that starts at one of your own choices in a finished game. Bots take the other seats."""
    source, step = room_code(q), q.get("step")
    with only_table(source):
        _, old = saved_room(source)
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
    _, room = saved_room(code)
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


@dataclass
class Turn:
    """One request at a table: what was asked, by whom, and the room it changes."""

    q: dict
    user: dict
    code: str
    path: Path
    room: dict
    seat: int
    now: float

    @property
    def people(self):
        return self.room["players"]

    @property
    def me(self):
        return self.people[self.seat]

    def named_seat(self, first=1):
        """The seat the host pointed at. Its name must match, because seats can move meanwhile."""
        j = self.q["seat"]
        check(first <= j < len(self.people) and self.people[j]["name"] == self.q["name"])
        return j


# Each of these does one action. It changes the room, or returns an answer of its own that saves nothing.


def react(t):
    check(t.room["phase"] in ("playing", "finished"))
    check(t.q.get("symbol") in ("👏", "🔥", "😮", "😂", "🤝", "🏆"))
    recent = [r for r in t.room.get("reactions", []) if r["time"] > t.now - 4]
    check(
        not any(r["seat"] == t.seat and r["time"] > t.now - 1.5 for r in recent),
        "Give it a moment before reacting again.",
    )
    t.room["reactions"] = [r for r in recent if r["seat"] != t.seat] + [dict(seat=t.seat, symbol=t.q["symbol"], time=t.now)]


def ping(t):
    j = t.q.get("seat")
    check(j != t.seat and j in undecided(t.code, t.room), "Already done.")
    pings = t.room.setdefault("pings", {})
    last = pings.get(str(j), {}).get("time", 0)
    check(last < t.now - PING_PAUSE, "Pinged a moment ago. Give it a little time.")
    pings[str(j)] = dict(by=t.me["name"], time=t.now)


def leave(t):
    room = t.room
    check(not room.get("entry"), "A ranked game cannot be left. Play it to the end.")
    if room.get("solo"):
        # Nobody else plays here, so leaving a practice game ends it.
        room["phase"] = "closed"
    elif room["phase"] in ("setup", "playing"):
        t.me["away"] = "left"
        carry_on(t.code, room)
    elif room["phase"] != "lobby":
        check(False, "This game is over.")
    elif t.seat == 0:
        room["phase"] = "closed"
    else:
        t.people.pop(t.seat)
        if room.get("deal"):
            reset_draft(room)
    note_turns(t.code, room)
    store_room(t.path, room)
    return dict(left=True)


def shuffle(t):
    check(len(t.people) > 2 and not t.room.get("deal"))
    before = list(t.people)
    shuffle_seats(t.room)
    if t.people == before:
        t.people.append(t.people.pop(1))


def move_up(t):
    """Partners sit side by side, so this is how a host makes the teams."""
    check(not t.room.get("deal"))
    j = t.named_seat(first=2)
    t.people[j - 1 : j + 1] = t.people[j], t.people[j - 1]
    t.room.update(reactions=[], pings={})


def change_settings(t):
    keep_rules(t.room)
    change_options(t.room, room_options(t.q))
    if t.q.get("password") or t.q.get("unlock") is True:
        t.room["password"] = secret(t.q.get("password", ""), t.code)


def change_bot(t):
    j = t.named_seat()
    check(t.people[j]["bot"])
    t.people[j]["strategy"] = strategy(t.q, t.user)


def remove(t):
    t.people.pop(t.named_seat())
    if t.room.get("deal"):
        reset_draft(t.room)


def take_wonder(t):
    room, me, name, side = t.room, t.me, t.q["wonder"], t.q.get("side")
    boards = lobby_boards(tuple(room["expansions"]))
    check(side is None or (side in ("A", "B") and room["sides"] in ("free", side)))
    if name != me["wonder"]:
        check(room["mode"] != "random")
        if room["mode"] == "choice":
            check(name in offered_boards(room, me, boards), "That Wonder is unavailable. Choose from your current offer.")
        if room["mode"] == "draft":
            offer = draft_offer(room, t.seat)
            check(offer, "Wait for your Wonder pick.")
            check(name in offer, "Pick one of the Wonders you were dealt.")
    check(
        not name or name in boards and all(p is me or p["wonder"] != name for p in t.people),
        "Wonder already taken.",
    )
    me.update(wonder=name, side=None if room["sides"] == "free" else room["sides"])
    if not room.get("deal"):
        me["ready"] = always_ready(me)
    elif not draft_seats(room):
        assign_wonders(t.code, room)


def ready(t):
    check(t.room["mode"] != "choice" or t.me["wonder"], "Pick a Wonder first.")
    t.me["ready"] = bool(t.q["ready"])


def start(t):
    if t.room["mode"] == "choice":
        check(all(p["bot"] or p["wonder"] for p in t.people), "Everyone must choose a Wonder before starting.")
    check(
        len(t.people) >= 3 and all(p["ready"] for p in t.people[1:]),
        "Wait for at least three players and all guests to be ready.",
    )
    check(not t.room.get("teams") or len(t.people) in TEAM_SEATS, "Teams need 4 or 6 players.")
    begin(t.code, t.room)


def choose_side(t):
    q = t.q
    check(
        t.room["phase"] == "setup"
        and q.get("round") == t.room["round"]
        and q.get("wonder") == t.me["wonder"]
        and q.get("side") in ("A", "B"),
        "Choose a side of your current Wonder.",
    )
    t.me["side"] = q["side"]
    carry_on(t.code, t.room)


def check_review(t):
    check(t.room["phase"] == "finished", "The review opens when the game is over.")
    check(may_use_expert(t.user), "The review uses the Expert bot, which is not open to everyone on this server.")
    check(may_check_choices(t.room, t.user), "A siege is played together, so there is no rival to compare your choices with.")


def costly(t):
    check_review(t)
    return dict(costly=choices_checked(t.code, t.room, t.seat), code=t.code)


def turns_to_see_again(t):
    check_review(t)
    return dict(hints=quick_look(t.code, t.room, t.seat), code=t.code)


def rematch(t):
    room = t.room
    check(room["phase"] == "finished")
    keep_rules(room)
    room.setdefault("ranked", False)  # an older room can have any rules
    room.pop("purse", None)  # coins from a campaign, which the game had for a while
    room.update(phase="lobby", reactions=[], log=[], pending={}, round=room["round"] + 1)
    t.people[:] = [p for p in t.people if p.get("away") != "left"]
    for p in t.people:
        p.pop("away", None)
        p.update(ready=always_ready(p), wonder="", side=None if room["sides"] == "free" else room["sides"])
    if room["mode"] == "choice":
        deal_wonders(room)
    games.pop(t.code, None)
    if room.get("solo"):
        assign_wonders(t.code, room)


def this_turn(t):
    """The table, if the request is about the turn that is being played now."""
    check(t.room["phase"] == "playing" and t.room["round"] == t.q["round"] and t.q["step"] == len(t.room["log"]))
    return live_table(t.code, t.room)


def pick(t):
    table, k = this_turn(t), t.q["index"]
    # A new pick replaces the old one until the last player has chosen.
    check(type(k) is int and 0 <= k < len(table.options(t.seat)))
    t.room["pending"][str(t.seat)] = k
    carry_on(t.code, t.room)


def undo(t):
    this_turn(t)
    check(str(t.seat) in t.room["pending"])
    del t.room["pending"][str(t.seat)]


def nothing_more(t):
    """The request only asks for the table, or its work is already done."""


ACTIONS = dict(
    bot=lambda t: add_bot(t.room), shuffle=shuffle, up=move_up, settings=change_settings, strategy=change_bot, remove=remove,
    seat=take_wonder, ready=ready, start=start, side=choose_side, pick=pick, undo=undo, rematch=rematch,
    react=react, ping=ping, leave=leave, costly=costly, hints=turns_to_see_again,
    create=nothing_more, join=nothing_more, sync=nothing_more, portrait=nothing_more, back=nothing_more,
)
HOST_ONLY = {"bot", "remove", "shuffle", "up", "strategy", "settings", "start", "rematch"}
WAITING_ONLY = {"bot", "remove", "shuffle", "up", "strategy", "settings", "start", "seat", "ready"}
BEFORE_DRAFT = {"bot", "settings", "start", "ready"}


def practice_options(q):
    """The form of Play against bots, as a request to create a room."""
    seats, expansions, network = q.get("capacity", 3), q.get("expansions", []), q.get("network")
    check(type(seats) is int and 3 <= seats <= 7)
    title = "Practice against bots"
    if network is not None:
        with accounts.database(DATA) as db:
            title = f"Practice against {arena.name_of(db, network)}"[:36]
    return dict(
        op="create", code=q["code"], title=title, capacity=seats, mode="random", seating="fixed", bots=seats - 1,
        sides="free" if expansions else "A", strategy=q.get("strategy", "greedy"), expansions=expansions, network=network,
        variants=q.get("variants", []),
    )


def new_room(q, user, code):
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
    return room


def saved_replay(code, room, user, number):
    """The replay of one finished game, for the people who played it."""
    check(
        type(number) is int
        and any(
            result["round"] == number and result.get("review") and any(p.get("uid") == user["id"] for p in result["scores"])
            for result in room.get("results", [])
        ),
        "No replay is available for you.",
    )
    path = DATA / "reviews" / f"{code}-{number}.json"
    check(path.is_file(), "This replay was not saved.")
    saved = json.loads(path.read_text())
    # Logs saved before version 1.9 have no points for each step.
    if "points" not in saved["journal"][-1]:
        try:
            rebuilt = past_points(saved) or []
        except (LookupError, ValueError, StopIteration):
            rebuilt = []  # An old log can name something that has changed since.
        for event, points in zip(saved["journal"], rebuilt):
            event["points"] = points
    return dict(review=saved)


def claim_old_seat(room, user, key):
    """Bind a browser from before accounts to its own seat. Returns the seat, or None."""
    for j, p in enumerate(room["players"]):
        if p.get("key") and secrets.compare_digest(p["key"], digest(key)):
            p.pop("key")
            p["uid"] = user["id"]
            return j


def take_seat(room, user):
    people, name = room["players"], user["name"]
    check(room["phase"] == "lobby" and not room.get("deal") and len(people) < room["capacity"], "This game has started or is full.")
    check(user.get("agent") or not room.get("agents_only"), "This game is only for AI agents.")
    check(name and all(p["name"].casefold() != name.casefold() for p in people), "Choose a unique player name.")
    for p in people:
        if p["bot"] and p.get("avatar") == user["avatar"]:
            p["avatar"] = free_portrait(people)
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
    assign_packet(room, people[-1])


def first_bots(room, q, user, practice):
    """The bots that a new room starts with."""
    check(type(q["bots"]) is int and 0 < q["bots"] < room["capacity"])
    for k in range(q["bots"]):
        if user.get("entry"):
            add_bot(room, **user["rivals"][k])
        elif practice and q["network"]:
            add_bot(room, strategy="neural", network=q["network"])
        else:
            add_bot(room, strategy=strategy(q, user))


def cover_absent(t):
    """Let bots play for those who went quiet while the table waits for them."""
    room = t.room
    # A game over several days waits for its players until the clock runs out.
    if room["pace"] == "days" and room["phase"] == "playing":
        return
    gone = [j for j in waiting_for(t.code, room) if t.now - seen[t.code, t.people[j].get("uid")] > AWAY]
    if gone:
        for j in gone:
            t.people[j]["away"] = "offline"
        carry_on(t.code, room)
        store_room(t.path, room)


def end_overdue_turn(t):
    """Choose for everyone who let the clock run out. Returns whether it did."""
    room = t.room
    if room["phase"] != "playing" or not room["deadline"] or room["deadline"] > t.now:
        return False
    table = live_table(t.code, room)
    timed_out = waiting_for(t.code, room)
    for j in timed_out:
        room["pending"][str(j)] = table.on_timeout(j)
    if timed_out:
        room.setdefault("timeouts", {})[str(len(table.log))] = timed_out
        table.timeouts = room["timeouts"]
    carry_on(t.code, room)
    note_turns(t.code, room)
    store_room(t.path, room)
    return True


def room_action(q, user):
    """One action at the table ``q["code"]``. Hold that table's lock."""
    practice = q["op"] == "practice"
    if practice:
        q = practice_options(q)
    op = q["op"]
    code = room_code(q)
    check(re.fullmatch(CODE, code), "Enter the five-character room code.")
    if op == "create":
        path = DATA / f"{code}.json"
        check(not has_save(path), "Could not open a room. Try again.")
        room = new_room(q, user, code)
    else:
        path, room = saved_room(code)
    check("deleted_at" not in room, "This game was deleted.")
    if "created" not in room:
        room.update(created=path.stat().st_mtime, capacity=7, mode="pick", sides="free", pace="off", deadline=None)
    if op == "review":
        return saved_replay(code, room, user, q.get("round"))
    check(
        room["phase"] != "closed",
        {
            "empty": "This room closed because nobody was in it for 10 minutes.",
            "admin": "An admin closed this room.",
        }.get(room.get("closed"), "The host closed this game."),
    )
    seat = membership(room, user)
    if seat is None and q.get("legacy"):
        seat = claim_old_seat(room, user, q["legacy"])
        if seat is not None:
            store_room(path, room)
    check(not room.get("solo") or seat is not None or user["admin"], "This is a practice game against bots.")
    if op == "inspect":
        return dict(room=summarize(room, code, user))
    if op in ("join", "watch") and seat is not None:
        op = "sync"
    if op == "watch":
        return watch_game(q, code, room, user)
    if op in ("create", "join"):
        if op == "join":
            check(secrets.compare_digest(secret(q.get("password", ""), code), room["password"]), "Incorrect room password.")
        take_seat(room, user)
        if practice:
            room["solo"] = True
        if op == "create" and q.get("bots"):
            first_bots(room, q, user, practice)
        # With only bots or agents in the other seats there is nobody to wait for.
        if len(room["players"]) == room["capacity"] and (op == "create" or room.get("agents_only")):
            begin(code, room)
        seat = membership(room, user)  # the seats may have just been drawn
    check(seat is not None, "You no longer have a seat here. Return to the lobby.")
    turn = Turn(q, user, code, path, room, seat, time.time())
    me = turn.me
    note_contact(code, room["players"], user, turn.now)
    # An open page polls with its version. Opening the room again sends none.
    if me.get("away") and (me["away"] == "offline" or q.get("version") is None):
        paused = deserted(room)
        del me["away"]
        if paused:
            if room["phase"] == "playing":
                clock_start(room, live_table(code, room))
            carry_on(code, room)
        op = "back" if op == "sync" else op
    cover_absent(turn)
    if end_overdue_turn(turn):
        op = "sync"
    if op == "sync" and me.get("avatar") != user["avatar"]:
        me["avatar"] = user["avatar"]
        op = "portrait"
    if op == "sync" and q.get("version") == room["version"]:
        return dict(unchanged=True, deadline=room["deadline"])
    check(op in ACTIONS)
    check(op not in HOST_ONLY or seat == 0, "Only the host can do this.")
    check(op not in WAITING_ONLY or room["phase"] == "lobby")
    check(op not in BEFORE_DRAFT or not room.get("deal"), "The Wonder draft has started.")
    answer = ACTIONS[op](turn)
    if answer is not None:
        return answer
    if op != "sync":
        note_turns(code, room)
        store_room(path, room)
    return room_view(code, room, seat, user, op)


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
