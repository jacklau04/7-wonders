"""What do good scores look like? Run after changing a bot, the Expert's network or a rule that changes points.

    python3 -S tools/benchmark.py [GAMES]

Bots play GAMES games (8000 by default, about ten minutes) and web/benchmark.json keeps what they show:
the points that each strength scores in each kind of game, which the ratings use as a reference
(see ``expected_points`` in seven_wonders/ratings.py), and what the page Leaderboard → Scores shows.
Three games in eight are between bots of all levels and the others between Experts only.
"""
import hashlib
import json
import os
import random
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import permutations
from pathlib import Path
from statistics import mean, quantiles

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT)]
from seven_wonders import arena  # noqa: E402
from seven_wonders.expert import MODULES, WEIGHTS  # noqa: E402
from seven_wonders.review import habits  # noqa: E402

LEVELS = ("neural", "adaptive", "greedy", "random")


def game(seed):
    rng = random.Random(seed)
    mixed, players, expansions = seed % 8 < 3, rng.randint(3, 7), arena.draw_expansions(rng)
    levels = [rng.choice(LEVELS) if mixed else "neural" for _ in range(players)]
    table = arena.play(levels, expansions, seed)
    seats = [
        dict(level=level, wonder=p.wonder.name, side=p.wonder.side, coins=p.coins, **table.env.game.score(i).as_dict())
        for i, (level, p) in enumerate(zip(levels, table.env.game.players))
    ]
    for seat, did in zip(seats, habits(table.review([]))):
        seat["habits"] = [did["sold"], did["chains"], did["trade"], *did["ages"][1:]]
    return dict(mixed=mixed, expansions=expansions, seats=seats)


def features(expansions, players, rating):
    """What the points of one player depend on. seven_wonders/ratings.py multiplies the same numbers."""
    strength = (rating - 1700) / 400
    return [1, *(int(m in expansions) for m in MODULES), players - 5, strength, strength * len(expansions) / len(MODULES)]


def least_squares(rows, values):
    size = len(rows[0])
    grid = [[sum(r[i] * r[j] for r in rows) + 1e-6 * (i == j) for j in range(size)] + [sum(r[i] * v for r, v in zip(rows, values))] for i in range(size)]
    for i in range(size):
        best = max(range(i, size), key=lambda r: abs(grid[r][i]))
        grid[i], grid[best] = grid[best], grid[i]
        for r in range(size):
            if r != i:
                factor = grid[r][i] / grid[i][i]
                grid[r] = [x - factor * y for x, y in zip(grid[r], grid[i])]
    return [grid[i][size] / grid[i][i] for i in range(size)]


def reached(seat):
    return seat["total"], seat["coins"]


def ahead(pairs):
    """``{name: [games, how often it finished ahead in percent]}`` from (name, mine, other)."""
    met, won = Counter(), defaultdict(float)
    for name, mine, other in pairs:
        met[name] += 1
        won[name] += arena.compare(reached(mine), reached(other))
    return {name: [n, round(100 * won[name] / n, 1)] for name, n in met.items()}


def typical(games):
    """What the Hard bot and the Expert do at tables of all levels: the averages of ``habits``, with Ages II and III."""
    seats = [s for g in games if g["mixed"] for s in g["seats"]]
    return {level: [round(mean(v), 1) for v in zip(*(s["habits"] for s in seats if s["level"] == level))] for level in ("adaptive", "neural")}


def summary(games):
    """What one kind of game shows: base games or games with every expansion."""
    mixed, expert = [g["seats"] for g in games if g["mixed"]], [g["seats"] for g in games if not g["mixed"]]
    points = {level: [s["total"] for seats in mixed for s in seats if s["level"] == level] for level in LEVELS}
    winners = [max(seats, key=reached) for seats in expert]
    others = [s for seats, winner in zip(expert, winners) for s in seats if s is not winner]
    sources = [k for k in winners[0] if k not in ("level", "wonder", "side", "coins", "total", "habits")]
    boards = ahead(((a["wonder"], a["side"]), a, b) for seats in expert for a, b in permutations(seats, 2))
    return dict(
        games=len(games),
        # The average score and the middle half of the scores.
        levels={level: [round(mean(p)), *(round(q) for q in quantiles(p, n=4)[::2])] for level, p in points.items()},
        ahead={f"{a} {b}": result for (a, b), result in ahead(((a["level"], b["level"]), a, b) for seats in mixed for a, b in permutations(seats, 2) if a["level"] != b["level"]).items()},
        winning={n: round(mean(w["total"] for w, seats in zip(winners, expert) if len(seats) == n)) for n in range(3, 8)},
        sources={k: [round(mean(s[k] for s in group), 1) for group in (winners, others)] for k in sources},
        wonders=[[name, side, *result] for (name, side), result in sorted(boards.items(), key=lambda x: -x[1][1])],
    )


def benchmark(games):
    seats = [(g, s) for g in games if g["mixed"] for s in g["seats"]]
    return dict(
        made=time.strftime("%Y-%m-%d"),
        network=hashlib.sha256(WEIGHTS.read_bytes()).hexdigest(),
        games=len(games),
        points=[round(x, 2) for x in least_squares(
            [features(g["expansions"], len(g["seats"]), arena.BOT_RATINGS[s["level"]]) for g, s in seats], [s["total"] for _, s in seats])],
        habits=dict(
            base=typical([g for g in games if not g["expansions"]]),
            some=typical([g for g in games if 0 < len(g["expansions"]) < len(MODULES)]),
            all=typical([g for g in games if len(g["expansions"]) == len(MODULES)]),
        ),
        base=summary([g for g in games if not g["expansions"]]),
        all=summary([g for g in games if len(g["expansions"]) == len(MODULES)]),
    )


if __name__ == "__main__":
    if hasattr(os, "nice"):
        os.nice(15)
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) * 6 // 10)) as pool:
        played = list(pool.map(game, range(int(sys.argv[1]) if len(sys.argv) > 1 else 8000), chunksize=8))
    (ROOT / "web" / "benchmark.json").write_text(json.dumps(benchmark(played), separators=(",", ":")) + "\n")
