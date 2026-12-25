"""Deterministic game stress test. Run with python3 -S tests/playthroughs.py."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders.table import Table, load_content


def verify_scores(view):
    for city in view["cities"]:
        score = city["score_breakdown"]
        assert score["total"] == sum(v for k, v in score.items() if k != "total")
        science = city["science_detail"]
        assert science["points"] == score["science"]
        assert (
            score["science"]
            == sum(x * x for x in science["counts"].values())
            + science["sets"] * science["bonus"]
        )
        # Every symbol counted has a source: printed, copied, doubled or a free choice.
        extra = len(science.get("copied", [])) + ("doubled" in science) + len(science.get("free", []))
        assert sum(science["counts"].values()) >= extra
        if science.get("swap"):
            assert science["swap"][2] > 0 and science["swap"][0] != science["swap"][1]
        assert score["military"] == sum(city["tokens"])
        if "edifices" in score:
            assert score["edifices"] >= -city["edifice_debt"]
        assert score["treasury"] == city["coins"] // 3 - city["debt"]
        assert city["stages_built"] == sum(s["built"] for s in city["board"]["stages"])
        assert city["score"] == score["total"]


def run(seed, coverage):
    rng = random.Random(seed)
    seats = 3 + seed % 5
    modules = ["leaders", "cities", "wonderpack", "edifice", "promos", "babel", "armada"]
    expansions = ["base"] + [e for j, e in enumerate(modules) if seed // 5 & (1 << j)]
    room = dict(
        seed=seed,
        log=[],
        pending={},
        phase="playing",
        expansions=expansions,
        players=[
            dict(name=str(i), wonder="", side=rng.choice("AB"), bot=False)
            for i in range(seats)
        ],
    )
    table = Table(room)
    game = table.env.game
    coverage["boards"].update((p.wonder.name, p.wonder.side) for p in game.players)
    dealt = Counter()
    extra = ("cities" in expansions) + ("armada" in expansions)
    while not table.done:
        decision = table.env.decision.value
        assert len(table.log) < 200, "unexpected number of decisions"
        coverage["decisions"][decision] += 1
        if decision == "play":
            dealt[game.age] += 1
        for i in table.env.acting:
            options = table.options(i)
            assert options, (i, decision)
            hand = [c.name for c in table.env.options(i)]
            if decision == "penalty":
                # A penalty takes one of your cards, or a pair of tokens such as "3+5".
                cards = [name for name in hand if "+" not in name]
                assert table.view(i, {})["hand"] == cards
            elif decision not in ("loss", "victory", "choice", "tile"):
                coverage["cards"].update(hand)
            else:
                view = table.view(i, {})
                assert not view["hand"]
                if decision == "loss":
                    asked = view["actions"][0]
                    assert sum(c["coins"] for c in view["causes"]) == asked["value"] + asked["debt"]
            if decision == "play":
                assert len(hand) == 7 + extra - game.turn
                if len(hand) > len(set(hand)):
                    assert table.view(i, {})["hand"] == hand
                    coverage["checks"]["duplicate hands"] += 1
            # Exercise builds, stages, discards, powers and alternative trade splits.
            kind = rng.choices(["build", "wonder", "free", "discard", "tower"], [54, 22, 13, 4, 7])[
                0
            ]
            preferred = [j for j, (_, a) in enumerate(options) if a["kind"] == kind]
            keep = [j for j, (_, a) in enumerate(options) if a["kind"] not in ("discard", "tower")]
            index = rng.choice(preferred or keep or list(range(len(options))))
            room["pending"][str(i)] = index
            coverage["actions"][options[index][1]["kind"]] += 1
            coverage["checks"]["fleets built"] += "sail" in options[index][1]
            coverage["checks"]["projects joined"] += bool(options[index][1].get("join"))
        table.resolve(room)
        for p in game.players:
            assert p.coins >= 0
            assert len({c.name for c in p.cards}) == len(p.cards)
    assert dealt == {a: 6 + extra for a in (1, 2, 3)}
    view = table.view(0, {})
    assert room["phase"] == view["decision"] == "finished"
    verify_scores(view)
    if seed % 9 == 0:
        assert view == Table(room).view(0, {}), "replay diverged"
        coverage["checks"]["replays"] += 1


def run_all(seeds):
    coverage = dict(
        boards=set(),
        cards=set(),
        actions=Counter(),
        decisions=Counter(),
        checks=Counter(),
    )
    for seed in seeds:
        try:
            run(seed, coverage)
        except Exception:
            print("Reproduce with seed", seed, flush=True)
            raise
    return coverage


if __name__ == "__main__":
    # Each seed is independent, so the games run on several cores.
    with ProcessPoolExecutor(4) as pool:
        first, *rest = pool.map(run_all, [range(k, 400, 8) for k in range(8)])
    coverage = first
    for part in rest:
        for key, values in part.items():
            coverage[key].update(values)
    content = load_content("base", "cities", "leaders", "wonderpack", "edifice", "promos", "babel", "armada")
    assert coverage["decisions"]["penalty"] and coverage["checks"]["projects joined"]
    assert coverage["boards"] == {(w.name, w.side) for w in content.wonders}
    unseen = {c.name for c in content.cards} ^ coverage["cards"]
    assert not unseen, unseen
    for key, values in coverage.items():
        print(key, len(values) if isinstance(values, set) else dict(values))
