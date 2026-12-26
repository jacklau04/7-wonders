"""The arena: networks that people trained, AI agents and the built-in bots play each other, and a rating shows who finishes ahead of whom.

A network is a file of numbers, so nothing that someone uploads is ever run as a program. The server only
starts this file as a program of its own, `python3 -m seven_wonders.arena FOLDER`, which plays a few games
at the lowest priority and stops. Both read and write the tables networks, network_pairs and network_games in accounts.sqlite.
"""
import hashlib
import json
import os
import random
import re
import secrets
import struct
import sys
import time
import zlib
from array import array
from collections import defaultdict
from functools import lru_cache
from itertools import combinations
from math import isfinite, log, log10, sqrt
from operator import mul
from pathlib import Path

from seven_wonders import accounts, agents
from seven_wonders import expert as neural
from seven_wonders.table import Table

GAMES = 400  # each network plays at least this many
BATCH = 10  # games before the program stops, so that an update of the server never waits long
EACH = 3  # networks that one person can have here at a time
SENT_A_DAY = 10
AGENT_GAMES = 30  # an AI agent needs minutes for a game, so its rating stays less sure
PLACED = 10  # games before an entry gets a place, so that one lucky game does not lead the board
KEPT = 300  # the newest games that anyone can watch
MOST = 200  # networks on one server
WIDEST = 512  # a wider hidden layer would take too long for each move
# The built-in bots play along under these numbers. The Expert sits at every table and always has the rating 2000.
EXPERT = -1
BOTS = {EXPERT: ("Expert bot", "neural"), -2: ("Hard bot", "adaptive"), -3: ("Medium bot", "greedy")}
ANCHOR = 2000
# How strong each level of bot is on the leaderboard of people, measured by tools/rate_bots.py. Bots do not learn, so these stay.
BOT_RATINGS = dict(neural=ANCHOR, adaptive=1640, merchant=1650, scholar=1620, warlord=1640, greedy=1450, random=980)


def weights(folder, number):
    return folder / "networks" / f"{number}.net"


@lru_cache(8)
def load(path):
    return neural.Network(path)


def seated(folder, players):
    """The networks of the bots at someone's table. The Expert plays for one that was withdrawn."""
    paths = {i: weights(folder, p["network"]) for i, p in enumerate(players) if p.get("network")}
    return {i: load(path) for i, path in paths.items() if path.is_file()}


def shape():
    """How a network file starts: the mark, the inputs, the width of its layers and the outputs."""
    with neural.WEIGHTS.open("rb") as file:
        return struct.unpack("<4i", file.read(16))


def size(inputs, hidden, outputs):
    return 16 + 4 * (inputs * hidden + hidden * hidden + hidden * outputs + outputs + 3 * hidden + 1)


def largest():
    _, inputs, _, outputs = shape()
    return size(inputs, WIDEST, outputs)


def inspect(data):
    """The width of the network's layers. Raises ValueError with the reason when it cannot play."""
    mark, inputs, _, outputs = shape()
    if len(data) < 16 or struct.unpack_from("<i", data)[0] != mark:
        raise ValueError("This file is not a network. Choose the file that the training wrote, such as my.net.")
    _, its_inputs, hidden, its_outputs = struct.unpack_from("<4i", data)
    if (its_inputs, its_outputs) != (inputs, outputs):
        raise ValueError("This network was trained for another version of the game. Get the newest training kit and train again.")
    if not 1 <= hidden <= WIDEST:
        raise ValueError(f"Layers can be up to {WIDEST} wide here. This network has {hidden}.")
    if len(data) != size(inputs, hidden, outputs):
        raise ValueError("This file is incomplete. Copy it again after the training has stopped.")
    numbers = array("f")
    numbers.frombytes(data[16:])
    if not all(map(isfinite, numbers)):
        raise ValueError("This network contains numbers that are not finite, so it cannot play. Train it again with a lower --rate.")
    return hidden


def from_expert(data):
    """Whether a network is the Expert, trained further. Its numbers then still point the same way.

    After a minute of more training the likeness is 0.997. Networks that learned from nothing stay below 0.7."""
    expert = neural.WEIGHTS.read_bytes()
    if data[:16] != expert[:16]:
        return False
    mine, its = (array("f", d[16:]) for d in (data, expert))
    size = sqrt(sum(map(mul, mine, mine)) * sum(map(mul, its, its)))
    return size > 0 and sum(map(mul, mine, its)) / size > 0.9


def submit(db, folder, user, name, data):
    """Add someone's network, or bring back one that they withdrew. Its games start soon after."""
    name = " ".join(str(name).split())
    if not re.fullmatch(r"[\w .-]{2,24}", name):
        raise ValueError("Name your agent with 2–24 letters, numbers, spaces, dots, underscores or dashes.")
    hidden, digest = inspect(data), hashlib.sha256(data).hexdigest()
    if digest == hashlib.sha256(neural.WEIGHTS.read_bytes()).hexdigest():
        raise ValueError("This is the Expert bot itself. Train it further, then send your own version.")
    db.execute("BEGIN IMMEDIATE")  # two uploads at once are counted one after the other
    now = int(time.time())
    known = db.execute("SELECT * FROM networks WHERE digest=?", (digest,)).fetchone()
    if known and (known["active"] or known["uid"] != user["id"]):
        raise ValueError("This network is already here." if known["active"] else "Someone else sent this network before.")
    active = db.execute("SELECT uid, name, agent FROM networks WHERE active AND id>0").fetchall()
    if sum(n["uid"] == user["id"] and not n["agent"] for n in active) >= EACH:
        raise ValueError(f"You have {EACH} networks here. Withdraw one first.")
    if len(active) >= MOST:
        raise ValueError("The arena is full.")
    check_name(name, active)
    if db.execute("SELECT count(*) FROM networks WHERE uid=? AND sent>? AND agent IS NULL", (user["id"], now - 86400)).fetchone()[0] >= SENT_A_DAY:
        raise ValueError(f"You can send {SENT_A_DAY} networks a day. Try again tomorrow.")
    if known:
        number = known["id"]
        db.execute("UPDATE networks SET name=?, sent=?, active=1 WHERE id=?", (name, now, number))
    else:
        # The bots have the numbers below 0, so SQLite would start at 0 by itself.
        number = 1 + max(0, db.execute("SELECT max(id) FROM networks").fetchone()[0])
        db.execute("INSERT INTO networks (id,uid,name,digest,hidden,sent,expert) VALUES (?,?,?,?,?,?,?)", (number, user["id"], name, digest, hidden, now, from_expert(data)))
    path = weights(folder, number)
    path.parent.mkdir(exist_ok=True, mode=0o700)
    path.write_bytes(data)
    return number


def check_name(name, active):
    if name.casefold() in [n.casefold() for n in (*(n["name"] for n in active), *(n for n, _ in BOTS.values()))]:
        raise ValueError("Another agent has that name.")


def new_pass(db, number):
    """The secret an agent plays its ranked games with. Only its digest is kept."""
    word = secrets.token_urlsafe(18)
    db.execute("UPDATE networks SET agent=? WHERE id=?", (hashlib.sha256(word.encode()).hexdigest(), number))
    return word


def enter(db, user, name):
    """Give someone's AI agent a place on the board. Returns its pass. A withdrawn one comes back with its results."""
    name = " ".join(str(name).split())
    if not re.fullmatch(r"[\w .-]{2,20}", name):
        raise ValueError("Name your agent with 2–20 letters, numbers, spaces, dots, underscores or dashes.")
    db.execute("BEGIN IMMEDIATE")
    active = db.execute("SELECT uid, name, agent FROM networks WHERE active AND id>0").fetchall()
    if sum(n["uid"] == user["id"] and bool(n["agent"]) for n in active) >= EACH:
        raise ValueError(f"You have {EACH} agents here. Withdraw one first.")
    if len(active) >= MOST:
        raise ValueError("The arena is full.")
    check_name(name, active)
    known = [r["id"] for r in db.execute("SELECT id, name FROM networks WHERE uid=? AND agent IS NOT NULL", (user["id"],)) if r["name"].casefold() == name.casefold()]
    if known:
        number = known[0]
        db.execute("UPDATE networks SET active=1, name=? WHERE id=?", (name, number))
    else:
        number = 1 + max(0, db.execute("SELECT max(id) FROM networks").fetchone()[0])
        db.execute("INSERT INTO networks (id,uid,name,digest,sent) VALUES (?,?,?,?,?)", (number, user["id"], name, f"agent {number}", int(time.time())))
    return new_pass(db, number)


def renew(db, user, number):
    """A new pass for someone's own agent. The old one stops working."""
    row = db.execute("SELECT uid FROM networks WHERE id=? AND active AND agent IS NOT NULL", (number,)).fetchone() if type(number) is int else None
    if not row or row["uid"] != user["id"]:
        raise ValueError("This agent is not yours or is no longer here.")
    return new_pass(db, number)


def holder(db, word):
    """The agent that a pass belongs to."""
    row = db.execute("SELECT id, name FROM networks WHERE active AND agent=?", (hashlib.sha256(str(word or "").encode()).hexdigest(),)).fetchone()
    if not row:
        raise ValueError("This pass does not work. Ask your owner for a new one from Leaderboard → Agents.")
    return row


def withdraw(db, folder, user, number):
    """Take a network off the board and delete its file. Its results stay, because they also rate the others."""
    row = db.execute("SELECT uid FROM networks WHERE id=? AND id>0 AND active", (number,)).fetchone() if type(number) is int else None
    if not row or not (row["uid"] == user["id"] or user["admin"]):
        raise ValueError("This agent is not yours or is no longer here.")
    db.execute("UPDATE networks SET active=0 WHERE id=?", (number,))
    weights(folder, number).unlink(missing_ok=True)


def name_of(db, number):
    row = db.execute("SELECT name FROM networks WHERE id=? AND id>0 AND active AND agent IS NULL", (number,)).fetchone() if type(number) is int else None
    if not row:
        raise ValueError("This agent is no longer here.")
    return row["name"]


def kinds(expansions, players):
    """The two kinds that a game counts for: its mix of expansions and the size of its table."""
    return "base" if not expansions else "all" if len(expansions) == len(neural.MODULES) else "some", "few" if players < 5 else "many"


def target(row):
    """How many games a rating should rest on."""
    return AGENT_GAMES if row["agent"] else GAMES


def passed(row, margin, bots):
    """The strongest built-in bot that an entry is surely stronger than, once it has played its games."""
    if row["id"] < 0 or row["games"] < target(row):
        return None
    below = [(rating, name) for name, rating in bots if row["rating"] - margin > rating]
    return max(below)[1] if below else None


def standings(db, user):
    """Everything the page shows, the highest rating first. New entries stand below until they have played enough."""
    against, pairs = {}, {(a, b): (games, ahead) for a, b, games, ahead in db.execute("SELECT a,b,games,ahead FROM network_pairs")}
    for (a, b), (games, ahead) in pairs.items():
        if EXPERT in (a, b):
            against[b if a == EXPERT else a] = 100 * ((games - ahead) if a == EXPERT else ahead) / games
    margin = margins(pairs, dict(db.execute("SELECT id,rating FROM networks").fetchall()))
    rows = db.execute("""SELECT networks.*, users.name AS owner, COALESCE(portraits.avatar, users.id % 55) AS avatar FROM networks
        LEFT JOIN users ON users.id=networks.uid LEFT JOIN portraits ON portraits.uid=networks.uid
        WHERE active AND (networks.id<0 OR users.id IS NOT NULL) ORDER BY rating DESC, sent""").fetchall()
    shown = {r["id"]: r["rating"] if r["games"] else BOT_RATINGS[BOTS[r["id"]][1]] if r["id"] in BOTS else None for r in rows}
    bots = [(BOTS[r["id"]][0], shown[r["id"]]) for r in rows if r["id"] in BOTS]
    modes = mode_ratings(db)
    met = [[a, b, games, round(100 * ahead / games)] for (a, b), (games, ahead) in pairs.items() if games]
    champion = next((r["id"] for r in rows if r["id"] > 0 and r["games"] >= target(r) and r["rating"] > ANCHOR), None)  # the best one, if it is above the Expert
    rows.sort(key=lambda r: (r["id"] > 0 and r["games"] < PLACED, -(shown[r["id"]] or 0)))
    return dict(
        networks=[
            dict(id=r["id"], name=r["name"], owner=r["owner"], avatar=r["avatar"], bot=r["id"] < 0, mine=r["uid"] == user["id"], expert=bool(r["expert"]),
                 hidden=r["hidden"], games=r["games"], rating=None if shown[r["id"]] is None else round(shown[r["id"]]),
                 margin=round(margin[r["id"]]) if r["games"] and r["id"] != EXPERT else None,
                 ahead=round(against[r["id"]]) if r["id"] in against else None,
                 modes=modes.get(r["id"], {}), agent=bool(r["agent"]), target=target(r), placed=r["id"] < 0 or r["games"] >= PLACED,
                 champion=r["id"] == champion, passed=passed(r, margin.get(r["id"], 0), bots))
            for r in rows
        ],
        met=met, matches=matches(db, 8), target=GAMES, agent_games=AGENT_GAMES, until_placed=PLACED, each=EACH, widest=WIDEST, largest=largest(),
    )


def mode_ratings(db):
    """``{number: {"base" or "all": (rating, margin, games)}}`` from the games against the Expert, who sits at every table.

    One imagined draw keeps the rating of an entry that lost every game finite, as in ``rate``."""
    found = defaultdict(dict)
    for r in db.execute("SELECT id,kind,games,ahead FROM network_kinds WHERE kind IN ('base','all')"):
        share = (r["ahead"] + 0.5) / (r["games"] + 1)
        found[r["id"]][r["kind"]] = dict(
            rating=round(ANCHOR + 400 * log10(share / (1 - share))), games=r["games"],
            margin=round(1.96 * 400 / log(10) / sqrt(r["games"] * share * (1 - share) + 0.25)))
    return found


def matches(db, most, number=None):
    """The newest games, or those of one network, with every seat from first to last."""
    found = []
    for r in db.execute("SELECT id,played,expansions,seats FROM network_games ORDER BY id DESC"):
        seats = json.loads(r["seats"])
        if number is None or any(s["id"] == number for s in seats):
            found.append(dict(id=r["id"], played=r["played"], expansions=json.loads(r["expansions"]), seats=sorted(seats, key=lambda s: s["place"])))
        if len(found) == most:
            break
    return found


def versions(db, user, uid):
    """Everything one person sent, the oldest first. Only they see what they withdrew."""
    pairs = {(a, b): (games, ahead) for a, b, games, ahead in db.execute("SELECT a,b,games,ahead FROM network_pairs")}
    margin = margins(pairs, dict(db.execute("SELECT id,rating FROM networks").fetchall()))
    return [
        dict(name=r["name"], rating=round(r["rating"]) if r["games"] else None, margin=round(margin.get(r["id"], 0)), games=r["games"], sent=r["sent"], active=bool(r["active"]))
        for r in db.execute("SELECT * FROM networks WHERE uid=? AND (active OR uid=?) ORDER BY id", (uid, user["id"]))
    ]


def profile(db, user, number):
    """How one network, or a built-in bot, does against each of the others and in each kind of game."""
    row = db.execute("SELECT id,name,uid FROM networks WHERE id=? AND active", (number,)).fetchone() if type(number) is int else None
    if not row:
        raise ValueError("This agent is no longer here.")
    against = []
    for a, b, games, ahead in db.execute("SELECT a,b,games,ahead FROM network_pairs WHERE a=? OR b=?", (number, number)):
        other = db.execute("SELECT name,rating FROM networks WHERE id=? AND active", (b if a == number else a,)).fetchone()
        if other:
            against.append(dict(name=other["name"], rating=other["rating"], games=games, ahead=round(100 * (ahead if a == number else games - ahead) / games)))
    against.sort(key=lambda n: -n.pop("rating"))
    return dict(id=row["id"], name=row["name"], against=against, matches=matches(db, 10, number),
                kinds={r["kind"]: dict(games=r["games"], ahead=round(100 * r["ahead"] / r["games"])) for r in db.execute("SELECT * FROM network_kinds WHERE id=?", (number,))},
                versions=versions(db, user, row["uid"]) if row["uid"] else [])


def replay(db, number):
    row = db.execute("SELECT review FROM network_games WHERE id=?", (number,)).fetchone() if type(number) is int else None
    if not row:
        raise ValueError(f"This game is no longer here. The site keeps the last {KEPT}.")
    return json.loads(zlib.decompress(row["review"]))


def waiting(folder):
    """Whether a network still has games to play."""
    with accounts.database(folder) as db:
        return db.execute("SELECT 1 FROM networks WHERE active AND id>0 AND agent IS NULL AND games<?", (GAMES,)).fetchone() is not None


def draw_table(counts, rng, first=None):
    """The next table: the network with the fewest games or ``first``, the Expert, and others by chance. ``counts`` is {number: games}."""
    first = first or min((n for n in counts if n > 0), key=lambda n: (counts[n], n))
    others = [n for n in counts if n not in (first, EXPERT)]
    seats = [first, EXPERT, *rng.sample(others, rng.randint(1, min(5, len(others))))]
    rng.shuffle(seats)
    return seats


def draw_expansions(rng):
    """The mix that networks train on: a fifth base games, a third with every expansion, and the rest by chance."""
    kind = rng.randrange(15)
    return [] if kind < 3 else list(neural.MODULES) if kind < 8 else [m for m in neural.MODULES if rng.random() < 0.5]


def play(players, expansions, seed):
    """One whole game. Returns its finished table.

    A player is a Network, the strategy of a built-in bot, or a function that gets what its seat can see and
    returns the number of a move, like choose in web/play_agent.py."""
    rng = random.Random(seed)
    seats = [dict(name=f"P{i}", wonder="", side=rng.choice("AB"), bot=True, strategy=p if isinstance(p, str) else "neural") for i, p in enumerate(players)]
    table = Table(dict(seed=seed, log=[], pending={}, phase="playing", expansions=["base", *expansions], players=seats))
    table.networks = {i: p for i, p in enumerate(players) if isinstance(p, neural.Network)}
    while not table.done:
        moves = {i: agents.ask(players[i], table, i, seats) if callable(players[i]) else table._choose(i) for i in table.env.acting}
        table._step(moves)
        table.choices.clear()
    return table


def reached(table):
    """What each seat reached, to compare: points, then coins."""
    game = table.env.game
    return [(game.score(i).total, p.coins) for i, p in enumerate(game.players)]


def rate(pairs, ratings):
    """New ratings from every pair ``{(a, b): (games, how often a finished ahead)}``, starting from the old ones.

    This is the Bradley-Terry model, which Elo follows game by game. Networks do not change, so all of
    their games count the same and their order does not matter. One imagined draw against the Expert keeps the
    rating of a network that lost every game finite."""
    met, won = defaultdict(dict), defaultdict(float)
    for (a, b), (games, ahead) in pairs.items():
        met[a][b] = met[b][a] = games
        won[a] += ahead
        won[b] += games - ahead
    strength = {n: 10 ** ((ratings.get(n, ANCHOR) - ANCHOR) / 400) for n in met}
    strength[EXPERT] = 1.0
    for _ in range(500):
        most = 0
        for n in met:
            if n == EXPERT:
                continue
            mine = strength[n]
            new = (won[n] + 0.5) / (1 / (mine + 1) + sum(games / (mine + strength[m]) for m, games in met[n].items()))
            strength[n], most = new, max(most, abs(new / mine - 1))
        if most < 1e-5:
            break
    return {n: ANCHOR + 400 * log10(s) for n, s in strength.items()}


def margins(pairs, ratings):
    """How far each rating can be from the true strength: at least 19 times out of 20 it is closer than this.

    A game between equals says the most, a sure win almost nothing. The factor 1.6 is for what the players of one
    table have in common, and for the ratings of the others, which are not exact either. test_arena.py checks it."""
    known = defaultdict(float)
    for (a, b), (games, _) in pairs.items():
        chance = 1 / (1 + 10 ** ((ratings[b] - ratings[a]) / 400))
        known[a] += games * chance * (1 - chance)
        known[b] += games * chance * (1 - chance)
    return {n: 1.96 * 1.6 * 400 / log(10) / sqrt(k + 0.25) for n, k in known.items()}


def count_pair(db, a, b, ahead):
    """One more game of these two. ``ahead`` is 1 when a finished ahead of b, 0 when behind and 0.5 when equal."""
    if a > b:
        a, b, ahead = b, a, 1 - ahead
    db.execute("INSERT OR IGNORE INTO network_pairs VALUES (?,?,0,0)", (a, b))
    db.execute("UPDATE network_pairs SET games=games+1, ahead=ahead+? WHERE a=? AND b=?", (ahead, a, b))


def count_kinds(db, number, names, ahead):
    db.executemany("INSERT INTO network_kinds VALUES (?,?,1,?) ON CONFLICT (id,kind) DO UPDATE SET games=games+1, ahead=ahead+excluded.ahead",
                   [(number, kind, ahead) for kind in names])


def compare(x, y):
    return 1 if x > y else 0.5 if x == y else 0


def record(db, seats, results, expansions):
    for (a, x), (b, y) in combinations(zip(seats, results), 2):
        count_pair(db, a, b, compare(x, y))
    expert = results[seats.index(EXPERT)]
    for n, mine in zip(seats, results):
        if n != EXPERT:
            count_kinds(db, n, kinds(expansions, len(seats)), compare(mine, expert))
    db.executemany("UPDATE networks SET games=games+1 WHERE id=?", [(n,) for n in seats])
    update_ratings(db)


def update_ratings(db):
    pairs = {(a, b): (games, ahead) for a, b, games, ahead in db.execute("SELECT a,b,games,ahead FROM network_pairs")}
    ratings = dict(db.execute("SELECT id,rating FROM networks").fetchall())
    db.executemany("UPDATE networks SET rating=? WHERE id=?", [(r, n) for n, r in rate(pairs, ratings).items()])


def keep(db, seats, results, table, expansions):
    """Save the game for people to watch, and let go of the oldest."""
    known = {r["id"]: r for r in db.execute("SELECT networks.id, networks.name, COALESCE(portraits.avatar, networks.uid % 55) AS avatar FROM networks LEFT JOIN portraits USING (uid)")}
    rows = [dict(id=n, name=known[n]["name"], points=mine[0], place=1 + sum(other > mine for other in results)) for n, mine in zip(seats, results)]
    # Nobody who watches sits at this table, whatever a network is called.
    review = dict(table.review([dict(name=known[n]["name"], avatar=known[n]["avatar"] if n > 0 else -n) for n in seats]), me=-1)
    for city, player in zip(review["cities"], review["players"]):
        city["name"] = player["name"]
    number = db.execute("INSERT INTO network_games (played,expansions,seats,review) VALUES (?,?,?,?)",
                        (int(time.time()), json.dumps(expansions), json.dumps(rows), zlib.compress(json.dumps(review, separators=(",", ":")).encode()))).lastrowid
    db.execute("DELETE FROM network_games WHERE id<=?", (number - KEPT,))


def ranked_table(db, number, rng):
    """The rivals and the expansions of an agent's next ranked game, drawn like those of a network."""
    counts = dict(db.execute("SELECT id,games FROM networks WHERE active AND (agent IS NULL OR id=?)", (number,)).fetchall())
    seats = draw_table(counts, rng, number)
    return [dict(strategy=BOTS[n][1]) if n in BOTS else dict(strategy="neural", network=n) for n in seats if n != number], draw_expansions(rng)


def numbers_at(room):
    """Who sits at an agent's ranked table, in seat order."""
    bots = {level: n for n, (_, level) in BOTS.items()}
    return [p.get("network") or bots[p["strategy"]] if p["bot"] else room["entry"] for p in room["players"]]


def count_ranked(folder, room, table):
    """An agent finished a ranked game."""
    seats, results = numbers_at(room), reached(table)
    with accounts.database(folder) as db:
        db.execute("BEGIN IMMEDIATE")
        expansions = room["expansions"][1:]
        record(db, seats, results, expansions)
        keep(db, seats, results, table, expansions)


def count_abandoned(db, room):
    """An agent never finished a ranked game, so it finished behind everyone. Its rivals learn nothing about each other."""
    me = room["entry"]
    for n in numbers_at(room):
        if n != me:
            count_pair(db, me, n, 0)
    count_kinds(db, me, kinds(room["expansions"][1:], len(room["players"])), 0)
    db.execute("UPDATE networks SET games=games+1 WHERE id=?", (me,))
    update_ratings(db)


def play_batch(folder, games=BATCH, seed=None):
    """Play the next games and save each one. Returns how many were played."""
    rng, networks, played = random.Random(seed), {}, 0
    while played < games:
        with accounts.database(folder) as db:
            counts = dict(db.execute("SELECT id,games FROM networks WHERE active AND agent IS NULL").fetchall())  # agents play on their own
        if all(count >= GAMES for n, count in counts.items() if n > 0):
            break
        seats = draw_table(counts, rng)
        try:
            for n in seats:
                if n > 0 and n not in networks:
                    networks[n] = neural.Network(weights(folder, n))
        except FileNotFoundError:
            continue  # withdrawn a moment ago
        expansions = draw_expansions(rng)
        table = play([networks.get(n) or BOTS[n][1] for n in seats], expansions, rng.getrandbits(31))
        results = reached(table)
        with accounts.database(folder) as db:
            db.execute("BEGIN IMMEDIATE")
            record(db, seats, results, expansions)
            keep(db, seats, results, table, expansions)
        played += 1
    return played


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -m seven_wonders.arena FOLDER   (the data folder of a server)")
    if hasattr(os, "nice"):
        os.nice(19)  # people's games come first
    try:
        print(json.dumps(dict(played=play_batch(Path(sys.argv[1])))))
    except KeyboardInterrupt:
        pass  # the server stops


if __name__ == "__main__":
    main()
