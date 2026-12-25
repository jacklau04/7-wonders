"""The C rules for every expansion must agree with the Python engine at every decision."""
import ctypes
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "training"), str(ROOT)]

import tables  # noqa: E402
from seven_wonders import expert as neural  # noqa: E402
from seven_wonders.expert import BUILD, DECISIONS, FREE, LAY, PICK, STAGE, TRACKS  # noqa: E402
from seven_wonders.table import BONUS, EXPERT  # noqa: E402
from seven_wonders.engine.cards.content import load_content  # noqa: E402
from seven_wonders.engine.rules.armada import SHIPYARDS  # noqa: E402
from seven_wonders.engine.session import Deal, PlayerSetup  # noqa: E402

COMPILER = shutil.which("cc")
MATH = ["-framework", "Accelerate"] if sys.platform == "darwin" else ["-lm"]
GAMES = int(os.environ.get("NATIVE_GAMES", 160))
MODULES, CARDS, ISLANDS = tables.MODULES, {n: k for k, n in enumerate(tables.names)}, [c.name for c in tables.islands]
TEAMS, WITH_EXPERT, WITH_BONUS = 1, 2, 4
COLUMNS = ("military", "treasury", "wonders", "civilian", "commercial", "guilds", "science", "leaders", "cities", "fleet", "naval",
           "islands", "babel", "edifices", "total")
MASK = (1 << 64) - 1
NO_PART = sum(1 for _ in tables.names) * 2 + 56 + 16 + 25 + 25 + 4 + 4 + 27 + 16 + 4 + 16 + 16 + 2 + 2


class Move(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint8) for n in ("kind", "card", "option", "flags")]


class Price(ctypes.Structure):
    _fields_ = [("cost", ctypes.c_int16), ("left", ctypes.c_int8), ("right", ctypes.c_int8), ("far", ctypes.c_int8 * 2), ("free", ctypes.c_int8)]


class Setup(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint8), ("modules", ctypes.c_uint8), ("options", ctypes.c_uint8), ("wonder", ctypes.c_uint8 * 7),
                ("night", ctypes.c_uint8 * 7), ("leader", ctypes.c_uint8 * 4 * 7), ("box", ctypes.c_uint8), ("leader_box", ctypes.c_uint8 * 80),
                ("project", ctypes.c_uint8 * 3), ("yard", ctypes.c_uint8 * 7), ("isles", ctypes.c_uint8 * 3), ("isle", ctypes.c_uint8 * 9 * 3),
                ("tile", ctypes.c_uint8 * 3 * 7), ("hands", ctypes.c_uint8), ("deck", ctypes.c_uint8 * 63 * 3), ("rng", ctypes.c_uint64)]


class Shuffler:
    """The random numbers of the C rules, so that both games shuffle the islands alike."""

    def __init__(self, seed):
        self.state = seed

    def shuffle(self, items):
        for i in range(len(items) - 1, 0, -1):
            self.state = self.state + 0x9E3779B97F4A7C15 & MASK
            z = self.state
            z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9 & MASK
            z = (z ^ z >> 27) * 0x94D049BB133111EB & MASK
            j = (z ^ z >> 31) * (i + 1) >> 64
            items[i], items[j] = items[j], items[i]


def exact_key(game, kind, i, cost, waivers):
    """The engine remembers a payment for any order of the same resources. Equal prices then depend on
    which card it looked at first, so the test keeps the orders apart."""
    versions = tuple(game.players[(i + k) % game.n].version for k in (-2, -1, 0, 1, 2))
    return kind, i, versions, tuple(cost.resources.items()), waivers


def state(player):
    t = player.tokens
    return [player.coins, player.debt, t.count(-1), t.count(1), t.count(3), t.count(5), player.diplomacy, len(player.cards),
            player.wonder_stages_built, player.tiles_laid, *(player.fleets[k] for k in TRACKS), len(player.islands), len(player.leaders_hand)]


RARE = [CARDS[n] for n in ("Stevie", "Wil", "Courtesans Guild")]  # what they do together almost never happens by chance


def choose(rng, legal, rare):
    """Random, but more often a build, a stage or a power, which is where the rules are."""
    codes = sorted(legal)
    if rare and (wanted := [c for c in codes if c[1] in RARE and c[0] in (BUILD, PICK)]):
        return rng.choice(wanted)
    good = [c for c in codes if c[0] in (BUILD, FREE, STAGE, LAY, PICK)]
    special = [c for c in good if c[3]]
    if special and rng.random() < 0.4:
        return rng.choice(special)
    return rng.choice(good if good and rng.random() < 0.9 else codes)


def fill(array, values):
    for k, v in enumerate(values):
        array[k] = v


NETS = {}


def play(job):
    """Play one game in Python, then the same moves in C. Returns what differs, and what came up."""
    path, weights, seed = job
    net, parts = NETS.setdefault(weights, neural.Network(weights)) if weights not in NETS else NETS[weights], neural.starts()
    rng = random.Random(seed)
    n = 3 + seed % 5
    picked = MODULES if seed % 3 == 0 else [m for m in MODULES if rng.random() < 0.5]
    options = WITH_BONUS * (rng.random() < 0.8) | WITH_EXPERT * (rng.random() < 0.8) | TEAMS * (n in (4, 6) and rng.random() < 0.4)
    content = load_content("base", *picked)
    content.cards = [c for c in content.cards if (options & WITH_EXPERT or c.name not in EXPERT) and (options & WITH_BONUS or c.name not in BONUS)]
    boards = rng.sample(list(dict.fromkeys(w.name for w in content.wonders)), n)
    env = Deal([PlayerSetup(f"P{i}", w, rng.choice("AB")) for i, w in enumerate(boards)], ("base", *picked), content, seed)
    g = env.game
    g._payment_key = lambda *a: exact_key(g, *a)
    g.player_choices, g.teams = True, bool(options & TEAMS)
    setup = Setup(n=n, modules=tables.bit(picked), options=options, rng=seed)
    fill(setup.wonder, [tables.boards.index(p.wonder.name) for p in g.players])
    fill(setup.night, [p.wonder.side == "B" for p in g.players])
    if "leaders" in picked:
        for i in range(n):
            fill(setup.leader[i], [CARDS[c.name] for c in env.options(i)])
        setup.box = len(g.leader_box)
        fill(setup.leader_box, [CARDS[c.name] for c in g.leader_box])
    fill(setup.project, [[e.name for e in tables.edifices].index(p.edifice.name) for p in g.projects])
    log, known, tiled = [], False, False
    while not env.done:
        if g.island_decks and not known:
            known = True
            fill(setup.yard, [SHIPYARDS.index(p.shipyard) for p in g.players])
            for level, deck in g.island_decks.items():
                setup.isles[level - 1] = len(deck)
                fill(setup.isle[level - 1], [ISLANDS.index(c.name) for c in deck])
            g._rng = Shuffler(seed)
        decision = env.decision.value
        if decision == "tile" and not tiled:
            tiled = True
            for i in range(n):
                fill(setup.tile[i], [int(c.name) for c in env.options(i)])
        legal = {i: neural.legal_moves(g, i, env.options(i)) for i in env.acting}
        views = {}
        for i, moves in legal.items() if seed % 4 == 0 else ():
            x, of = neural.look(g, i, moves), [neural.parts(g, i, m, paid, parts) for m, (_, paid) in moves.items()]
            views[i] = x, of, net.scores(x, of)[0]
        chosen = {i: choose(rng, moves, seed % 4 == 2) for i, moves in legal.items()}
        ask = DECISIONS.index(neural.question(g))
        log.append((ask, {i: {k: p for k, (_, p) in moves.items()} for i, moves in legal.items()}, chosen, [state(p) for p in g.players], views))
        actions = {i: legal[i][code][0] for i, code in chosen.items()}
        env._point = send(env, actions)
    for age, deck in env.decks.items():
        setup.hands = len(deck) // n
        fill(setup.deck[age - 1], [CARDS[c] for c in deck[:setup.hands * n]])
    scores = [[g.score(i).as_dict()[c] for c in COLUMNS] for i in range(n)]
    winner = g.winner()

    lib = ctypes.CDLL(path)
    game, moves, prices, out = ctypes.create_string_buffer(lib.rules_size()), (Move * 1024)(), (Price * 1024)(), (ctypes.c_int * 16)()
    view, pieces, scored = (ctypes.c_float * 4096)(), (ctypes.c_uint16 * 6144)(), (ctypes.c_float * 1024)()
    where = f"seed {seed}, {n} players, {'+'.join(picked) or 'base'}, options {options}"
    lib.rules_start(game, ctypes.byref(setup))
    seen = set()
    for at, (ask, legal, chosen, states, views) in enumerate(log):
        spot = f"{where}, decision {at}"
        if (lib.rules_ask(game), lib.rules_asked(game)) != (ask, sum(1 << i for i in legal)):
            return f"{spot}: C asks {lib.rules_ask(game), lib.rules_asked(game)}, Python {ask, sum(1 << i for i in legal)}", seen
        for i in range(n):
            lib.rules_state(game, i, out)
            if ask == 0:  # Python hands out the drafted Leaders at the end of the draft
                out[15] = 0
            if list(out) != states[i]:
                return f"{spot}, seat {i} ({g.players[i].wonder.name}): C has {list(out)}, Python {states[i]}; before: {log[at - 1][0], log[at - 1][2]}", seen
        for i, options in legal.items():
            count = lib.rules_moves(game, i, moves, prices)
            mine = {(m.kind, m.card, m.option, m.flags): (p.cost, p.left, p.right, *p.far, p.free) for m, p in zip(moves[:count], prices)}
            if len(mine) != count or mine != options:
                name = tables.names
                wrong = {k: (mine.get(k), options.get(k), name[k[1]] if k[0] < PICK and k[1] < len(name) else "") for k in {*mine, *options} if mine.get(k) != options.get(k)}
                return f"{spot}, ask {ask}, seat {i} ({g.players[i].wonder.name} {g.players[i].wonder.side}): (C, Python) {dict(list(wrong.items())[:6])}", seen
            if i in views:
                x, of, wanted = views[i]
                lib.rules_think(game, i, weights.encode(), view, pieces, scored)
                if wrong := [k for k, v in enumerate(x) if abs(v - view[k]) > 1e-4]:
                    return f"{spot}, ask {ask}, seat {i}: the network sees something else at {[(k, view[k], x[k]) for k in wrong[:6]]}", seen
                there = {(m.kind, m.card, m.option, m.flags): k for k, m in enumerate(moves[:count])}
                for move, mine, score in zip(options, of, wanted):
                    k = there[move]
                    if sorted(mine) != sorted(v for v in pieces[6 * k:6 * k + 6] if v != NO_PART) or abs(score - scored[k]) > 1e-2:
                        return f"{spot}, ask {ask}, seat {i}: move {move} is {mine} worth {score}, in C {pieces[6 * k:6 * k + 6]} worth {scored[k]}", seen
            if seed % 4 == 1:
                # The search plays on with other hidden cards. This seat must not be able to tell the difference.
                other = ctypes.create_string_buffer(game.raw, len(game))
                sights = []
                for table in (game, other):
                    if table is other:
                        lib.imagine(other, i, ctypes.c_uint64(seed * 1000 + at))
                    lib.rules_think(table, i, weights.encode(), view, pieces, scored)
                    sights.append((view[:], pieces[:6 * count]))
                if sights[0] != sights[1]:
                    return f"{spot}, ask {ask}, seat {i}: an imagined game looks different", seen
            seen.update((ask, k[0], k[3]) for k in options)
            seen.add(("ask", ask))
            if chosen[i][0] in (BUILD, FREE):
                seen.add(("card", chosen[i][1]))
        step = (Move * 7)(*(Move(*chosen.get(i, (0, 0, 0, 0))) for i in range(n)))
        lib.rules_step(game, step)
    if lib.rules_asked(game):
        return f"{where}: the C game goes on", seen
    for i in range(n):
        points = (ctypes.c_int * 15)()
        lib.rules_score(game, i, points)
        if list(points) != scores[i]:
            return f"{where}, seat {i}: " + ", ".join(f"{c} C {a} Python {b}" for c, a, b in zip(COLUMNS, points, scores[i]) if a != b), seen
    if lib.rules_place(game, winner):
        return f"{where}: another winner", seen
    return None, seen


def send(env, actions):
    try:
        return env._steps.send(actions)
    except StopIteration:
        return None


@unittest.skipUnless(COMPILER, "needs a C compiler")
class NativeRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.path = str(Path(cls.folder.name) / "rules.so")
        subprocess.run([COMPILER, "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover", "-shared", "-fPIC",
                        "-o", cls.path, *(ROOT / "training/src" / f for f in ("rules.c", "network.c", "api.c")), *MATH], check=True)
        cls.weights = str(Path(cls.folder.name) / "random.net")
        assert ctypes.CDLL(cls.path).rules_random_net(cls.weights.encode(), 16, ctypes.c_uint64(5))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_tables_are_current(self):
        self.assertEqual((ROOT / "training/src/cards.h").read_text(), tables.main())

    def test_every_decision_matches(self):
        with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
            results = list(pool.map(play, [(self.path, self.weights, seed) for seed in (*range(GAMES), 499)], chunksize=4))  # Stevie builds a stage in game 499
        wrong = [r for r, _ in results if r]
        self.assertEqual(wrong[:8], [], f"{len(wrong)} of {GAMES} games differ")
        if GAMES >= 160:
            seen = set().union(*(s for _, s in results))
            self.assertEqual({k for k in range(19)} - {s[1] for s in seen if s[0] == "ask"} - {3}, set(), "a kind of decision never came up")


if __name__ == "__main__":
    unittest.main()
