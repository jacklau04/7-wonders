"""Let networks, bots and your own Python bot play real online games against each other.

usage: python3 match.py PLAYER [PLAYER ...] [--games 100] [--expansions all] [--output games.jsonl]
A player is a network file, a Python file with a function choose (like ../web/play_agent.py), or expert, hard, medium or easy.
The first one sits at every table and the others fill the rest. Without others it plays Hard bots.
The games are those of the site's leaderboard, unless --expansions says otherwise.
"""
import argparse
import importlib.util
import json
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from seven_wonders import arena  # noqa: E402
from seven_wonders.agents import LEVELS  # noqa: E402

KINDS = dict(base="base game", some="some expansions", all="all expansions", few="3-4 players", many="5-7 players")


@lru_cache
def player(name):
    """What arena.play needs for a network file, a Python file or a level."""
    if name in LEVELS:
        return LEVELS[name]
    if not name.endswith(".py"):
        arena.inspect(Path(name).read_bytes())  # the same check as on the site
        return arena.neural.Network(name)
    spec = importlib.util.spec_from_file_location(Path(name).stem, name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.choose


def play(job):
    """One game. Returns the players in seat order, what each reached, and the whole game if it is wanted."""
    names, seed, wanted, whole = job
    rng = random.Random(seed)
    seats = [names[0]] + [rng.choice(names[1:]) for _ in range(2 + seed % 5)]
    rng.shuffle(seats)
    mix = arena.draw_expansions(rng)
    expansions = dict(mixed=mix, all=arena.neural.MODULES, base=[]).get(wanted, wanted.split(","))
    table = arena.play([player(name) for name in seats], expansions, seed)
    record = table.review([dict(name=Path(name).name) for name in seats]) if whole else None
    return seats, arena.reached(table), record, arena.kinds(expansions, len(seats))


def share(seen):
    part = sum(seen) / len(seen)
    return f"{part:.0%} of the time, ±{196 * (part * (1 - part) / len(seen)) ** 0.5:.0f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("players", nargs="+", metavar="PLAYER")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--expansions", default="mixed", help='"mixed" (as on the leaderboard), "all", "base", or names such as leaders,cities')
    parser.add_argument("--output", metavar="FILE", help="also write every game, with all its moves and scores, as one line of JSON")
    args = parser.parse_args()
    names = args.players if len(args.players) > 1 else [*args.players, "hard"]
    for name in names:
        if name not in LEVELS and not Path(name).is_file():
            parser.error(f"{name} is neither a file nor expert, hard, medium or easy.")
        try:
            player(name)
        except ValueError as error:
            parser.error(f"{name}: {error}")
    with ProcessPoolExecutor(3) as pool:
        results = list(pool.map(play, [(names, seed, args.expansions, bool(args.output)) for seed in range(args.games)], chunksize=5))
    if args.output:
        with open(args.output, "w") as file:
            file.writelines(json.dumps(record) + "\n" for _, _, record, _ in results)
    me, wins, fair, points, ahead, kinds = names[0], 0, 0, 0, defaultdict(list), defaultdict(list)
    for seats, reached, _, both in results:
        mine = reached[seats.index(me)]
        others = [(name, other) for i, (name, other) in enumerate(zip(seats, reached)) if i != seats.index(me)]
        wins, fair, points = wins + all(mine >= other for _, other in others), fair + 1 / len(seats), points + mine[0]
        for name, other in others:
            ahead[name].append((mine > other) + (mine == other) / 2)
            for kind in both:
                kinds[kind].append(ahead[name][-1])
    games = len(results)
    print(f"{me} won {wins} of {games} games ({wins / games:.0%}, an equal player would win {fair / games:.0%}), with {points / games:.1f} points on average.")
    for name, seen in ahead.items():
        print(f"  finished ahead of {name} {share(seen)}")
    print("By kind of game, against all of them:")
    for kind, name in KINDS.items():
        if kinds[kind]:
            print(f"  {name:16} {share(kinds[kind])}")


if __name__ == "__main__":
    main()
