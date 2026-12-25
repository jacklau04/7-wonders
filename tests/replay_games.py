"""Play random games and print their logs with every city after each step, for replay.mjs."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders.table import Table

MODULES = ["leaders", "cities", "wonderpack", "edifice", "promos", "babel", "armada"]


def cities(game):
    return [
        dict(
            cards=[c.name for c in p.cards],
            coins=p.coins,
            debt=p.debt,
            edifice_debt=sum(p.edifice_debt),
            diplomacy=p.diplomacy,
            tokens=sorted(p.tokens),
            stages=sorted(slot + 1 for slot in p.built_slots),
            fleets=dict(p.fleets),
            islands=[c.name for c in p.islands],
            naval=list(p.naval_tokens),
        )
        for p in game.players
    ]


def play(seed):
    rng = random.Random(seed)
    room = dict(
        seed=seed,
        log=[],
        pending={},
        phase="playing",
        expansions=["base"] + [m for k, m in enumerate(MODULES) if seed % 3 == 0 or seed >> k & 1],
        players=[
            dict(name=f"P{i}", wonder="", side=rng.choice("AB"), bot=False)
            for i in range(3 + seed % 5)
        ],
    )
    # Teams only change even-sized Armada tables, so half of those play in teams.
    room["teams"] = "armada" in room["expansions"] and len(room["players"]) in (4, 6) and seed % 2 == 0
    table = Table(room)
    game = table.env.game
    after = []
    while not table.done:
        draft = table.env.decision.value in ("draft", "tile")
        for i in table.env.acting:
            room["pending"][str(i)] = rng.randrange(len(table.options(i)))
        table.resolve(room)
        if not draft:
            after.append(cities(game))
    view = table.view(0, {})
    keys = ("opening", "journal", "draft_direction", "cities")
    return dict(
        seed=seed,
        after=after,
        phase=room["phase"],
        players=room["players"],
        teams=room["teams"],
        **{k: view[k] for k in keys},
    )


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        json.dump(list(pool.map(play, range(int(sys.argv[1])))), sys.stdout)
