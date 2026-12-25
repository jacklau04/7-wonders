"""Let networks, bots and your own Python bot play real online games against each other.

usage: python3 match.py PLAYER [PLAYER ...] [--games 100] [--expansions all] [--output games.jsonl]
A player is a network file, a Python file with a bot (see my_bot.py), or expert, hard, medium or easy.
The first one sits at every table and the others fill the rest. Without others it plays Hard bots.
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
from seven_wonders import expert as neural  # noqa: E402
from seven_wonders.table import Table  # noqa: E402

LEVELS = dict(expert="neural", hard="adaptive", medium="greedy", easy="random")


@lru_cache
def network(path):
    return neural.Network(path)


@lru_cache
def own_bot(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.choose


def modules(wanted, rng):
    if wanted == "mixed":
        return [m for m in neural.MODULES if rng.random() < 0.5]
    return dict(all=neural.MODULES, base=[]).get(wanted, wanted.split(","))


def play(job):
    """One game. Returns the players in seat order, what each reached, and the whole game if it is wanted."""
    names, seed, wanted, whole = job
    rng = random.Random(seed)
    n = 3 + seed % 5
    seats = [names[0]] + [rng.choice(names[1:]) for _ in range(n - 1)]
    rng.shuffle(seats)
    # The first seat is the host's, where Medium and Easy bots play like Hard ones. Seats go in a circle, so turning it changes nothing.
    while seats[0] in ("medium", "easy"):
        seats.append(seats.pop(0))
    players = [dict(name=f"P{i}", wonder="", side=rng.choice("AB"), bot=True, strategy=LEVELS.get(name, "neural")) for i, name in enumerate(seats)]
    table = Table(dict(seed=seed, log=[], pending={}, phase="playing", expansions=["base", *modules(wanted, rng)], players=players))
    own = {i: own_bot(name) for i, name in enumerate(seats) if name.endswith(".py")}
    table.networks = {i: network(name) for i, name in enumerate(seats) if name not in LEVELS and i not in own}
    while not table.done:
        moves = {}
        for i in table.env.acting:
            if i in own:
                options = table.options(i)
                moves[i] = options[own[i]([move for _, move in options], table.env.game, i)][0]
            else:
                moves[i] = table._choose(i)
        table._step(moves)
        table.choices.clear()
    game = table.env.game
    record = table.review([dict(name=Path(name).name) for name in seats]) if whole else None
    return seats, [(game.score(i).total, p.coins) for i, p in enumerate(game.players)], record


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("players", nargs="+", metavar="PLAYER")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--expansions", default="all", help='"all", "base", "mixed", or names such as leaders,cities')
    parser.add_argument("--output", metavar="FILE", help="also write every game, with all its moves and scores, as one line of JSON")
    args = parser.parse_args()
    names = args.players if len(args.players) > 1 else [*args.players, "hard"]
    for name in names:
        if name not in LEVELS and not Path(name).is_file():
            parser.error(f"{name} is neither a file nor expert, hard, medium or easy.")
    with ProcessPoolExecutor(3) as pool:
        results = list(pool.map(play, [(names, seed, args.expansions, bool(args.output)) for seed in range(args.games)], chunksize=5))
    if args.output:
        with open(args.output, "w") as file:
            file.writelines(json.dumps(record) + "\n" for _, _, record in results)
    me, wins, fair, points, ahead = names[0], 0, 0, 0, defaultdict(list)
    for seats, reached, _ in results:
        mine = reached[seats.index(me)]
        others = [(name, other) for i, (name, other) in enumerate(zip(seats, reached)) if i != seats.index(me)]
        wins, fair, points = wins + all(mine >= other for _, other in others), fair + 1 / len(seats), points + mine[0]
        for name, other in others:
            ahead[name].append((mine > other) + (mine == other) / 2)
    games = len(results)
    print(f"{me} won {wins} of {games} games ({wins / games:.0%}, an equal player would win {fair / games:.0%}), with {points / games:.1f} points on average.")
    for name, seen in ahead.items():
        print(f"  finished ahead of {name} {sum(seen) / len(seen):.0%} of the time")


if __name__ == "__main__":
    main()
