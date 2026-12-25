"""Check local room settings with real lobby actions, isolated temporary saves and bot seats."""

from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders import server
from seven_wonders.table import lobby_boards


def check_room(n, modules, mode, width, side, pace, trial, expert, bonus):
    user = dict(id=1, name="Host", avatar=2)
    code = server.new_code()

    def send(op, **kwargs):
        return server.room_action(dict(op=op, code=code, **kwargs), user)

    v = send(
        "create",
        capacity=n,
        mode=mode,
        expansions=modules,
        choice_count=width,
        sides=side,
        pace=pace,
        expert=expert,
        bonus=bonus,
    )
    if mode in ("pick", "choice"):
        v = send("seat", wonder=next(iter(v["wonders"])))
    for _ in range(n - 1):
        v = send("bot")
    for j, p in enumerate(v["players"][1:], 1):
        v = send(
            "strategy",
            seat=j,
            name=p["name"],
            strategy=("random", "greedy", "adaptive")[(j + trial) % 3],
        )
    prev = v["players"]
    v = send("shuffle")
    assert prev[0] == v["players"][0] and prev != v["players"]
    v = send("start")
    if mode == "draft":
        assert v["phase"] == "lobby" and v["drafting"] == [0]
        v = send("seat", wonder=v["offer"][0])
    if side == "free":
        assert v["phase"] == "setup" and "hand" not in v and not v["deadline"]
        v = send("side", wonder=v["players"][0]["wonder"], round=1, side="B")
    assert len({c["wonder"] for c in v["cities"]}) == n
    assert v["cities"][0]["wonder_side"] == ("B" if side == "free" else side)
    if side != "free":
        assert all(c["wonder_side"] == side for c in v["cities"])
    assert bool(v["deadline"]) == (pace != "off")
    assert v["decision"] == (
        "draft" if "leaders" in modules else "tile" if "babel" in modules else "play"
    )
    t = server.games.pop(code)
    if "leaders" in modules:
        promos = (5 + ("babel" in modules)) * ("promos" in modules)  # Nimrod needs Babel
        assert len(t.content.leaders()) == 34 + 15 * expert + 6 * bonus + promos
    path = server.DATA / (code + ".json")
    room = json.loads(path.read_text())
    path.unlink()
    if trial % 24 == 0:
        while not t.done:
            if 0 in t.env.acting:
                room["pending"]["0"] = 0
            t.resolve(room)
        assert t.view(0, {})["decision"] == "finished"
        return 1
    return 0


def run(flags):
    """Every setting for one set of expansions, in its own folder."""
    count = finished = 0
    modules = [k for k, f in zip(server.EXPANSIONS, flags) if f]
    boards = len(lobby_boards(("base", *modules)))
    folder = TemporaryDirectory()
    server.DATA = Path(folder.name)
    for n in range(3, 8):
        for (mode, width), side, pace in product(
            [("random", 0), ("pick", 0), ("draft", 0), ("choice", 2), ("choice", 3)],
            ["A", "B", "free"],
            # Babel and Armada change nothing about the clock, so their rooms try one pace.
            ["blitz"] if {"babel", "armada"} & set(modules) else ["off", "normal", "casual", "blitz"],
        ):
            if width * n > boards:
                continue
            for expert, bonus in product(
                [True, False] if "leaders" in modules else [False],
                [True, False]
                if "leaders" in modules and "cities" in modules
                else [False],
            ):
                finished += check_room(
                    n, modules, mode, width, side, pace, count, expert, bonus
                )
                count += 1
    folder.cleanup()
    return count, finished


if __name__ == "__main__":
    mixes = list(product([False, True], repeat=len(server.EXPANSIONS)))
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(run, mixes))
    print(
        sum(c for c, _ in results),
        "room setups,",
        sum(f for _, f in results),
        "finished bot games",
    )
