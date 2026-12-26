"""Armada: naval construction, taxes, pirates, boardings, islands and naval conflicts."""

from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders.table import Action, Game, Player, Table, load_content
from seven_wonders.engine.cards.base import Cost, Resource
from seven_wonders.engine.rules.actions import DecisionKind
from seven_wonders.engine.rules.armada import EARLY_SHIPYARDS, SHIPYARDS, TRACKS
from seven_wonders.engine.rules.phase import Phase

ALL = ("base", "cities", "leaders", "armada")
CONTENT = load_content(*ALL)
ISLANDS = {c.name: c for c in CONTENT.islands}


def game(n=4, age=1, expansions=("base", "armada")):
    board = next(w for w in CONTENT.wonders if w.name.endswith("Rhodes") and w.side == "A")
    g = Game([Player.starting(str(i), board, 20) for i in range(n)], expansions)
    g.age, g.phase, g.player_choices = age, Phase.for_age(age), True
    g.set_shipyards(CONTENT.islands, random.Random(1))
    for p in g.players:
        p.shipyard = SHIPYARDS[0]
    return g


def play(g, actions, answers=None):
    """One simultaneous turn. ``answers`` maps a question to each seat's picks, in order."""
    g.decision = DecisionKind.PLAY
    g._resolve({i: actions.get(i, Action.discard(CONTENT.card("Altar"))) for i in range(g.n)})
    steps, asked = g._end_turn(), []
    try:
        point = next(steps)
        while True:
            asked.append((g.question, {i: [c.name for c in cards] for i, cards in point.options.items()}))
            picks = {}
            for i, cards in point.options.items():
                queue = (answers or {}).get(g.question, [])
                name = queue.pop(0) if queue else cards[0].name
                picks[i] = Action.free(next(c for c in cards if c.name == name))
            point = steps.send(picks)
    except StopIteration:
        return asked


def build(name):
    return Action.build(CONTENT.card(name))


class Fleets(unittest.TestCase):
    def test_deck_and_boards(self):
        self.assertEqual((len(CONTENT.islands), sum(c.expansion == "armada" for c in CONTENT.cards)), (27, 24))
        for board in SHIPYARDS:
            self.assertEqual({t: len(board.costs[t]) for t in TRACKS}, dict.fromkeys(TRACKS, 6))
        self.assertEqual(len({str(b) for b in SHIPYARDS}), 7)

    def test_printed_boards(self):
        raw = {Resource.WOOD, Resource.STONE, Resource.BRICKS, Resource.ORE}
        for board in SHIPYARDS:
            steps = [board.costs[t] for t in TRACKS]
            self.assertEqual({s[0][0] for s in steps}, raw)
            self.assertEqual([s[1::2] for s in steps if isinstance(s[1], int)], [(2, 3, 4)])
            for step in steps:
                self.assertEqual({*step[2], *step[4]}, raw)
        self.assertEqual(sorted(b.linked for b in SHIPYARDS), sorted(["red", "green", "blue"] * 2 + ["yellow"]))

    def test_saved_games_keep_their_boards(self):
        room = dict(seed=5, log=[], pending={}, phase="playing", expansions=["base", "armada"],
                    players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(7)])
        for revision, boards in ((5, EARLY_SHIPYARDS), (6, SHIPYARDS)):
            table = Table(dict(room, rules_revision=revision))
            self.assertCountEqual([str(p.shipyard) for p in table.env.game.players], map(str, boards))

    def test_both_costs_are_paid_together(self):
        g = game()
        g.players[2].add_card(CONTENT.card("Clay Pool"))  # not a neighbor of seat 0
        self.assertEqual(g.payment_options(0, build("Altar").sailing()), [])  # needs clay for the blue fleet
        g.players[1].add_card(CONTENT.card("Clay Pool"))
        play(g, {0: build("Altar").sailing()})
        self.assertEqual((g.players[0].fleets["blue"], g.players[0].coins, g.players[1].coins), (1, 18, 25))
        self.assertEqual(g.score(0).fleet, 1)

    def test_a_chain_still_pays_for_the_ship(self):
        g = game(age=3)
        g.players[0].add_card(CONTENT.card("Altar"))
        g.players[0].add_card(CONTENT.card("Clay Pool"))
        play(g, {0: build("Pantheon").sailing()})
        self.assertEqual((g.players[0].fleets["blue"], g.players[0].coins), (1, 20))

    def test_wonder_stage_moves_the_linked_fleet(self):
        g = game()
        for name in ("Lumber Yard", "Sawmill"):
            g.players[0].add_card(CONTENT.card(name))
        action = Action.wonder(CONTENT.card("Altar")).staged(0).sailing()
        play(g, {0: action})
        self.assertEqual(g.players[0].fleets["red"], 1)
        self.assertEqual(g.players[0].wonder_stages_built, 1)

    def test_selling_can_move_the_yellow_fleet(self):
        g = game()
        play(g, {0: Action.discard(CONTENT.card("Altar")).sailing()})
        self.assertEqual((g.players[0].fleets["yellow"], g.players[0].coins, g.players[1].coins), (1, 20, 23))

    def test_highest_tax_only_and_levels_protect(self):
        g = game()
        g.players[0].fleets["yellow"] = 3
        g.players[1].fleets["yellow"] = 1
        g.advance(0, "yellow")  # tax 2, 4 coins
        g.advance(1, "yellow")  # tax 1, 2 coins
        list(g._toll_steps())
        self.assertEqual([p.coins for p in g.players], [24, 21, 18, 18])

    def test_pirates(self):
        g = game()
        g.players[1].fleets["yellow"] = 6
        g.players[2].fleets["yellow"] = 6
        g.players[2].add_island(ISLANDS["Foggy Island"])
        play(g, {0: build("Pirate Hideout")})
        self.assertEqual([p.coins for p in g.players], [23, 19, 23, 23])

    def test_tax_can_become_debt_with_cities(self):
        g = game(expansions=ALL)
        g.advance(0, "yellow")
        g.advance(0, "yellow")
        point = next(g._toll_steps())
        self.assertEqual((point.kind, sorted(point.options)), (DecisionKind.LOSS, [1, 2, 3]))

    def test_a_loss_names_the_tax_and_each_pirate(self):
        g = game(expansions=ALL)
        g.players[0].fleets["yellow"] = 5
        g.players[2].fleets["yellow"] = 3
        g.advance(0, "yellow")  # tax 4
        g._activate(1, CONTENT.card("Pirate Crew").effects, card="Pirate Crew")
        next(g._toll_steps())
        self.assertEqual(g.losses[2], 4)
        self.assertEqual(g.loss_causes[2], [
            dict(seat=0, others=[], fleet="yellow", tax=4, level=2, coins=2),
            dict(seat=1, card="Pirate Crew", level=2, coins=2),
        ])

    def test_far_trade(self):
        g = game(5)
        g.players[0].add_card(CONTENT.card("Eastern Emporium"))
        g.players[3].add_card(CONTENT.card("Ore Vein"))
        g.players[3].add_card(CONTENT.card("Foundry"))
        pay = g.payment_for(0, Cost(resources={Resource.ORE: 2}))  # Rhodes makes one of them
        self.assertEqual((pay.total, pay.far), (1, (0, 1)))
        self.assertIsNone(g.payment_for(1, Cost(resources={Resource.ORE: 4})))


class IslandsAndWar(unittest.TestCase):
    def test_exploring_alone_and_together(self):
        for seats, offer in (((0,), 4), ((0, 1), 4), ((0, 1, 2), 3)):
            g = game()
            for i in seats:
                g.players[i].fleets["green"] = 1
                g.advance(i, "green")
            steps = g._fleet_steps()
            point = next(steps)
            self.assertEqual([len(point.options[i]) for i in seats], [offer] * len(seats))
            names = [c.name for cards in point.options.values() for c in cards]
            self.assertEqual(len(names), len(set(names)))

    def test_free_moves_of_different_fleets(self):
        g = game()
        g._settle_island(0, ISLANDS["Torrential Island"])
        asked = []
        steps = g._fleet_steps()
        point = next(steps)
        while True:
            asked.append(len(point.options[0]))
            try:
                point = steps.send({0: Action.free(point.options[0][-1])})
            except StopIteration:
                break
            if g.question != "fleet":
                break
        self.assertEqual(asked, [4, 3, 2])
        self.assertEqual(sorted(g.players[0].fleets.values()), [0, 1, 1, 1])

    def test_island_powers(self):
        g = game()
        p = g.players[0]
        p.add_island(ISLANDS["Ancient Island"])
        self.assertEqual(len(g.payment_options(0, build("Altar").sailing())), 1)  # clay is waived
        p.add_island(ISLANDS["Wonderous Island"])
        g.advance(0, "red")
        self.assertEqual(p.coins, 21)
        p.add_island(ISLANDS["Sheltered Island"])
        self.assertEqual(g.score(0).islands, 6)

    def test_science_majority(self):
        g = game()
        for name in ("Workshop", "Apothecary", "Dispensary", "Cabinet of Explorers"):
            g.players[0].add_card(CONTENT.card(name))
        self.assertEqual(g.score(0).science, 3 * 3 + 1)

    def test_guilds_stop_at_ten(self):
        g = game(3, age=3)
        for i in (1, 2):
            for name in ("Lumber Yard", "Stone Pit", "Clay Pool", "Ore Vein", "Sawmill", "Quarry", "Brickyard", "Foundry"):
                g.players[i].add_card(CONTENT.card(name))
        g.players[0].add_card(CONTENT.card("Workers Guild"))
        self.assertEqual(g.score(0).guilds, 10)

    def naval(self, *strength, age=2):
        g = game(len(strength), age)
        for p, s in zip(g.players, strength):
            p.fleets["red"] = s
        list(g._naval_steps(age))
        return [p.naval_tokens for p in g.players]

    def test_naval_places(self):
        self.assertEqual(self.naval(4, 2, 1, 0), [[5], [3], [], [-2]])
        self.assertEqual(self.naval(3, 3, 1, 0), [[3], [3], [], [-2]])
        self.assertEqual(self.naval(3, 1, 1, 0), [[5], [], [], [-2]])
        self.assertEqual(self.naval(3, 1, 0, 0), [[5], [3], [-2], [-2]])
        self.assertEqual(self.naval(2, 2, 2), [[], [], []])

    def test_boarding_adds_one_fight(self):
        g = game(5)
        g.players[1].add_card(CONTENT.card("Press"))
        play(g, {0: build("Pontoon")})
        g.players[3].diplomacy = 1  # does not help against a boarding
        g.resolve_conflict(1)
        self.assertEqual(g.conflicts[-1]["boardings"], [(0, 3)])
        self.assertEqual(g.players[3].tokens, [-1])

    def test_a_boarding_counts_even_between_neighbors_by_diplomacy(self):
        g = game(4)
        g.players[1].add_card(CONTENT.card("Press"))
        play(g, {0: build("Pontoon")})
        g.players[3].diplomacy = 1  # seats 0 and 2 now meet around the diplomat too
        g.resolve_conflict(1)
        self.assertEqual(g.players[2].tokens, [-1, -1])


class AtTheTable(unittest.TestCase):
    def room(self, seed, *expansions):
        return dict(seed=seed, log=[], pending={}, phase="playing", expansions=["base", *expansions, "armada"],
                    players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(4)])

    def test_a_saved_game_keeps_its_fleets(self):
        """Every kind of fleet move is offered, and a reload rebuilds the same table."""
        used, asked = set(), set()
        for seed in range(6):
            room = self.room(seed, *(["cities"] if seed % 2 else []))
            table, rng = Table(room), random.Random(seed)
            while not table.done:
                for i in table.env.acting:
                    moves = [a for _, a in table.options(i)]
                    sails = [k for k, a in enumerate(moves) if "sail" in a]
                    pick = rng.choice(sails or range(len(moves)))
                    room["pending"][str(i)] = pick
                    if sails:
                        used.add(moves[pick]["kind"])
                    if table.env.decision.value == "choice":
                        asked.add(table.env.game.question)
                table.resolve(room)
            again = Table(room)
            self.assertEqual([table.shipyard(i) for i in range(4)], [again.shipyard(i) for i in range(4)])
            self.assertEqual(table.view(0, {}), again.view(0, {}))
        self.assertLessEqual({"build", "wonder", "discard"}, used)
        self.assertLessEqual({"fleet", "island"}, asked)

    def test_only_the_explorer_sees_the_islands(self):
        room = self.room(3)
        table = Table(room)
        for seed in range(400):
            if table.env.decision.value == "choice" and table.env.game.question == "island":
                break
            for i in table.env.acting:
                moves = [a for _, a in table.options(i)]
                greens = [k for k, a in enumerate(moves) if a.get("sail") == "green"]
                room["pending"][str(i)] = (greens or [seed % len(moves)])[0]
            table.resolve(room)
        seat = table.env.acting[0]
        offered = {a["name"] for a in table.view(seat, {})["actions"]}
        self.assertTrue(offered)
        for other in set(range(4)) - set(table.env.acting):
            self.assertFalse(offered & set(table.view(other, {})["cards"]))

    def test_the_log_accounts_for_every_coin(self):
        """Tolls and far trades have their own lines, so they never show up as income."""
        room = self.room(11)
        table = Table(room)
        while not table.done:
            for i in table.env.acting:
                table_moves = table.options(i)
                room["pending"][str(i)] = max(range(len(table_moves)), key=lambda k: "sail" in table_moves[k][1])
            table.resolve(room)
        for event in table.journal:
            paid = {i for toll in event.get("fleets", []) for i, _ in toll.get("paid", [])}
            for change in event["changes"]:
                self.assertFalse(change["seat"] in paid and change.get("income", 0) < 0)


if __name__ == "__main__":
    unittest.main()
