"""Play a trained network against the online bots, at real online tables.

usage: python3 training/match.py FILE [games] [bot] [expansions]
bot: adaptive (Hard, the default), greedy (Medium) or random (Easy)
expansions: "all" (the default), "base", "mixed", or names such as leaders,cities
"""
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from seven_wonders import expert as neural  # noqa: E402
from seven_wonders.table import Table  # noqa: E402


def modules(wanted, rng):
    if wanted == "mixed":
        return [m for m in neural.MODULES if rng.random() < 0.5]
    return dict(all=neural.MODULES, base=[]).get(wanted, wanted.split(","))


def play(job):
    path, seed, bot, wanted = job
    if path not in NETS:
        NETS[path] = neural.Network(path)
    neural.network = lambda: NETS[path]
    rng = random.Random(seed)
    n, expansions = 3 + seed % 5, modules(wanted, rng)
    seat = seed // 5 % n
    players = [dict(name=f"P{i}", wonder="", side=rng.choice("AB"), bot=True, strategy="neural" if i == seat else bot) for i in range(n)]
    table = Table(dict(seed=seed, log=[], pending={}, phase="playing", expansions=["base", *expansions], players=players))
    while not table.done:
        moves = {i: table._choose(i) for i in table.env.acting}
        table._step(moves)
        table.choices.clear()
    game = table.env.game
    result = [(game.score(i).total, p.coins) for i, p in enumerate(game.players)]
    others = [points for i, (points, _) in enumerate(result) if i != seat]
    return n, sum(r > result[seat] for r in result), result[seat][0], sum(others) / len(others)


NETS = {}
if __name__ == "__main__":
    path, games, bot, wanted = (sys.argv[1:] + [None, "400", "adaptive", "all"][len(sys.argv) - 1:])[:4]
    with ProcessPoolExecutor(3) as pool:
        results = list(pool.map(play, [(path, k, bot, wanted) for k in range(int(games))], chunksize=5))
    for n in (3, 4, 5, 6, 7, None):
        mine = [r for r in results if n in (None, r[0])]
        wins, size = sum(r[1] == 0 for r in mine), len(mine)
        fair = sum(1 / r[0] for r in mine) / size
        print(f"{n or 'all'} players: won {wins} of {size} ({wins / size:.0%}, an equal player would win {fair:.0%}), "
              f"{sum(r[2] for r in mine) / size:.1f} points against {sum(r[3] for r in mine) / size:.1f}")
