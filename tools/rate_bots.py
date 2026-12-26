"""How strong is each level of bot? Run after changing a bot, and copy the result to BOT_RATINGS in seven_wonders/arena.py.

    python3 -S tools/rate_bots.py [GAMES]

Bots of every level play at tables with the Expert, which has the rating 2000. The others get the
rating with which they gain as much as they lose under ``elo`` in seven_wonders/ratings.py.
"""
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent.parent)]
from seven_wonders import arena  # noqa: E402

LEVELS = list(arena.BOT_RATINGS)


def game(seed):
    rng = random.Random(seed)
    levels = ["neural", *rng.choices(LEVELS, k=rng.randint(2, 5))]
    rng.shuffle(levels)
    return list(zip(levels, arena.reached(arena.play(levels, arena.draw_expansions(rng), seed))))


def rate(games):
    met, won = Counter(), defaultdict(float)
    for table in games:
        reach = 0.8 * max(1, sum(points for _, (points, _) in table) / len(table))
        for i, (a, mine) in enumerate(table):
            for j, (b, other) in enumerate(table):
                if i != j:
                    margin = 0.5 + (mine[0] - other[0]) / reach
                    met[a, b] += 1
                    won[a] += ((1 + (mine > other) - (mine < other)) / 2 + min(1, max(0, margin))) / 2
    ratings = dict.fromkeys(LEVELS, arena.ANCHOR)
    for _ in range(500):
        for a in LEVELS[1:]:
            pairs = [(n, ratings[b]) for (x, b), n in met.items() if x == a]
            expected = sum(n / (1 + 10 ** ((r - ratings[a]) / 400)) for n, r in pairs)
            ratings[a] += 400 * (won[a] - expected) / sum(n for n, _ in pairs)
    return ratings


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        games = list(pool.map(game, range(int(sys.argv[1]) if len(sys.argv) > 1 else 1800), chunksize=8))
    for level, rating in sorted(rate(games).items(), key=lambda x: -x[1]):
        print(f"{level:10}{rating:6.0f}   now {arena.BOT_RATINGS[level]}")
