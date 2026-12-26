import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders.table import LATER_PROMOS, Table, load_content
from seven_wonders.engine.rules.actions import Action, DecisionKind
from seven_wonders.engine.rules.game import Game, drive
from seven_wonders.engine.rules.player import Player

ALL = ("base", "cities", "leaders", "wonderpack", "edifice", "promos")


class Promos(unittest.TestCase):
    def setUp(self):
        self.content = load_content(*ALL)
        names = [("The Island of Catan", "A"), ("The Colossus of Rhodes", "A"), ("The Pyramids of Giza", "A")]
        self.game = Game(
            [Player.starting(str(i), self.content.wonder(*w)) for i, w in enumerate(names)], expansions=ALL
        )
        self.game.revised_effects = True
        self.me, self.left, self.right = self.game.players

    def give(self, player, *names):
        for name in names:
            player.add_card(self.content.card(name))

    def test_cards_need_their_expansion(self):
        names = {c.name for c in load_content("base", "promos").cards}
        self.assertTrue({"Architects Guild", "Gamers Guild", "Mourners Guild"} <= names)
        self.assertIn("Societas Pictorium", names)
        self.assertFalse({"Shadow Guild", "Forgers Guild", "Diplomats Guild", "Engineers Guild", "Louis"} & names)
        self.assertFalse(LATER_PROMOS - {"Societas Pictorium"} & names)
        self.assertNotIn("Nimrod", {c.name for c in load_content("base", "leaders", "promos").cards})
        self.assertIn("Nimrod", {c.name for c in load_content("base", "leaders", "promos", "babel").cards})
        self.assertNotIn("The Island of Catan", {w.name for w in load_content("base", "promos").wonders})

    def test_harbor_works_beside_a_clandestine_wharf(self):
        self.give(self.me, "Sawmill", "West Clandestine Wharf")
        self.me.coins = 0
        self.assertTrue(self.game.can_build_card(0, self.content.card("Apothecary")))  # two wood for one loom

    def test_guild_points(self):
        self.give(self.left, "Workers Guild", "Sappho")
        self.give(self.right, "Spies Guild", "Mint")
        self.left.tokens, self.right.tokens = [1, 3, -1], [5]
        self.left.coins, self.right.coins = 40, 5
        self.me.pawns.update([1, 2])
        for name, points in {
            "Architects Guild": 6, "Mourners Guild": 3, "Gamers Guild": 10, "Shadow Guild": 1,
            "Diplomats Guild": 1, "Forgers Guild": 5, "Engineers Guild": 0,
        }.items():
            before = self.game.score(0).guilds
            self.give(self.me, name)
            self.assertEqual(self.game.score(0).guilds - before, points, name)
        found = {g["name"]: (g["counts"], g["points"]) for g in self.game.guild_detail(0)}
        self.assertEqual(found["Gamers Guild"], (14, 10))
        self.assertEqual(sum(points for _, points in found.values()), self.game.score(0).guilds)
        self.me.pawns[3] = 1
        self.assertEqual(self.me.cards[-1].effects[0].victory_points(self.game.context(0)), 7)

    def test_louis_loses_a_point_per_victory(self):
        self.give(self.me, "Louis")
        self.assertEqual(self.game.score(0).leaders, 7)
        self.me.tokens = [1, 5, -1]
        self.assertEqual(self.game.score(0).leaders, 5)

    def test_harbor_trades_two_equal_resources_once(self):
        glass = self.content.card("Baths"), self.content.card("Apothecary")
        self.me.coins = 0
        for card in glass:
            self.assertFalse(self.game.can_build_card(0, card))
        self.give(self.me, "Sawmill")  # two wood
        self.me.coins = 0
        self.assertTrue(self.game.can_build_card(0, self.content.card("Apothecary")))  # one loom
        # Four wood trade for one resource a turn, never two.
        self.give(self.me, "Tree Farm", "Forest Cave")
        self.assertFalse(self.game.can_build_card(0, self.content.card("Traders Guild")))

    def test_harbor_needs_brown_or_grey_cards(self):
        self.give(self.me, "Caravansery", "Lumber Yard")
        self.me.coins = 0
        self.assertFalse(self.game.can_build_card(0, self.content.card("Apothecary")))

    def test_harbor_payment_menu_matches_the_cheapest(self):
        self.give(self.me, "Sawmill")
        self.give(self.left, "Loom")
        self.me.coins = 9
        card = self.content.card("Apothecary")
        cheapest = self.game._card_payment(0, card)[1]
        self.assertEqual(cheapest.total, 0)
        self.assertEqual(self.game.payment_options(0, Action.build(card))[0].total, 0)


class LaterPromos(unittest.TestCase):
    """The Courtesans Guild, the Societas Pictorium, Stevie, Esteban, Wil and Nimrod."""

    def setUp(self):
        self.content = load_content(*ALL, "babel")
        boards = ("The Great Wall of China", "The Colossus of Rhodes", "The Pyramids of Giza")
        boards = [next(w for w in self.content.wonders if w.name.startswith(b[:14]) and w.side == "A") for b in boards]
        self.game = Game([Player.starting(str(i), w, 20) for i, w in enumerate(boards)], (*ALL, "babel"))
        self.game.player_choices = True
        self.game.age = 1

    def give(self, seat, *names):
        for name in names:
            self.game.players[seat].add_card(self.content.card(name))

    def recruit(self, *leaders, answers=(), stage=None):
        """Seat i recruits leaders[i]. Returns the special questions, answered in order by name."""
        g, asked, answers = self.game, [], list(answers)
        g.decision = DecisionKind.RECRUIT
        moves = {i: Action.build(self.content.card(n)) for i, n in enumerate(leaders) if n}
        if stage is not None:
            moves[0] = moves[0].staged(stage)
        g._resolve(moves)

        def choose(point):
            asked.append((g.question if point.kind is DecisionKind.CHOICE else point.kind.value,
                          {i: [c.name for c in cards] for i, cards in point.options.items()}))
            picks = {}
            for i, cards in point.options.items():
                name = answers.pop(0) if answers else cards[0].name
                picks[i] = Action.build(next(c for c in cards if c.name == name))
            return picks

        drive(g._end_turn(), choose)
        return asked

    def test_the_guild_is_named_when_the_leader_it_copied_asks(self):
        room = dict(seed=1, log=[], pending={}, phase="playing", expansions=["base", *ALL],
                    players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(3)])
        table = Table(room)
        game = table.env.game
        game.players[0].add_copied_leader(self.content.card("Stevie"))
        table.env = SimpleNamespace(game=game, decision=DecisionKind.CHOICE)
        game.question = "stage"
        table.journal.append(dict(age=game.age, moves=[dict(seat=0, kind="build", name="Courtesans Guild")]))
        self.assertEqual(table.causes(0), [dict(seat=0, card="Courtesans Guild")])

    def test_costs(self):
        costs = {n: self.content.card(n).cost for n in LATER_PROMOS}
        self.assertEqual([costs[n].coins for n in ("Esteban", "Wil", "Nimrod")], [5, 3, 3])
        self.assertEqual({r.value: n for r, n in costs["Courtesans Guild"].resources.items()},
                         dict(wood=1, bricks=1, glass=1, linen=1))
        self.assertEqual({r.value: n for r, n in costs["Societas Pictorium"].resources.items()},
                         dict(stone=2, bricks=2, wood=1))

    def test_societas_counts_the_colors_of_age_cards(self):
        self.give(0, "Altar", "Theater", "Barracks", "Sappho", "Societas Pictorium")
        self.assertEqual(self.game.score(0).guilds, 3)  # blue, red and purple

    def test_courtesans_copy_a_neighbors_leader_but_never_esteban(self):
        self.give(1, "Esteban", "Sappho")
        self.give(2, "Caesar")
        self.game._activate(0, self.content.card("Courtesans Guild").effects)
        self.give(0, "Courtesans Guild")
        asked = self.recruit(answers=["Caesar"])
        self.assertEqual(asked, [("copy_leader", {0: ["Sappho", "Caesar"]})])
        self.assertEqual(self.game.players[0].shields(), 2)
        self.give(1, "Diplomats Guild")
        self.assertEqual(self.game.score(1).guilds, 1)  # Caesar himself, not the copy

    def copy(self, name, seat=1):
        """Seat 0 copies ``name`` from a neighbor. Returns the Leader points it brings."""
        before = self.game.score(0).leaders
        self.give(seat, name)
        self.game.players[0].pending_leader_copies = 1
        self.recruit(answers=[name])
        return self.game.score(0).leaders - before

    def test_a_copied_leader_works_like_a_recruited_one(self):
        me, left = self.game.players[:2]
        me.tokens = [3, 3]
        self.assertEqual(self.copy("Gorgo"), 3)
        self.assertEqual(self.copy("Cynisca"), 6)
        self.assertEqual(self.copy("Agrippina"), 7)
        self.give(0, "Sappho")
        self.assertEqual(self.game.score(0).leaders, 3 + 6 + 2)
        me.coins = 50
        self.assertEqual(self.copy("Makeda"), 5)
        self.assertEqual(left.copied_leaders, [])

    def test_a_copied_leader_acts_at_once(self):
        me, left, right = self.game.players
        self.copy("Nitocris")
        self.assertEqual(me.tokens, [self.game.rules.victory(1)])
        coins = me.coins
        self.copy("Berenice")
        self.game._gain(0, 3)
        self.assertEqual(me.coins, coins + 4)
        left.tokens, right.tokens = [], [-1]
        coins = left.coins, right.coins
        self.copy("Arsinoe")
        self.assertEqual([c - p.coins for c, p in zip(coins, (left, right))], [1, 1])

    def test_stevie_pays_for_the_chosen_stage(self):
        g, player = self.game, self.game.players[0]
        prices = [sum(s.cost.resources.values()) for _, s in player.stage_options()]
        self.assertGreater(max(prices), min(prices))
        stevie = self.content.card("Stevie")
        k = prices.index(max(prices))
        self.assertEqual(g._card_payment(0, stevie, k)[0], max(prices))
        self.assertEqual(g._card_payment(0, stevie)[0], min(prices))
        player.coins = min(prices) - 1
        self.assertIsNone(g._card_payment(0, stevie))
        player.coins = 20
        self.recruit("Stevie", stage=k)
        self.assertEqual((player.built_slots, player.stage_cards), ([k], [stevie]))
        self.assertEqual(player.coins, 20 - max(prices) + sum(
            e.coins_on_build(g.context(0)) for e in player.stages_built[0].effects))
        self.assertTrue(player.has("Stevie"))  # still a Leader for the Diplomats Guild

    def test_stevie_needs_a_stage_to_build(self):
        player = self.game.players[1]
        for stage in player.wonder.stages:
            player.add_stage(stage)
        self.assertIsNone(self.game._card_payment(1, self.content.card("Stevie")))

    def test_stevie_ignores_architects(self):
        self.give(1, "Imhotep")
        self.assertEqual(self.game.cash_price(1), 2)
        self.recruit(None, "Stevie")
        self.assertEqual((self.game.players[1].coins, self.game.players[1].wonder_stages_built), (18, 1))

    def test_a_copied_stevie_builds_a_stage_or_not(self):
        for answer, coins, stages in (("0", 18, 1), ("none", 20, 0)):
            self.setUp()
            g = self.game
            self.give(0, "Stevie")
            g._activate(1, self.content.card("Courtesans Guild").effects)
            self.give(1, "Courtesans Guild")
            asked = self.recruit(answers=["Stevie", answer])
            self.assertEqual([q for q, _ in asked], ["copy_leader", "stage"])
            self.assertEqual((g.players[1].coins, g.players[1].wonder_stages_built), (coins, stages))

    def test_wil(self):
        g = self.game
        hands = (["Plato"], ["Caesar", "Midas"], ["Sappho", "Nero"])
        for player, names in zip(g.players, hands):
            player.leaders_hand = [self.content.card(n) for n in names]
        g.leader_box = [self.content.card(n) for n in ("Varro", "Euclid", "Bilkis")]
        asked = self.recruit("Wil", answers=["Midas", "Nero", "Nero"])
        self.assertEqual(asked, [("give", {1: hands[1], 2: hands[2]}), ("take", {0: ["Midas", "Nero"]})])
        self.assertEqual([c.name for c in g.players[0].cards], ["Wil", "Nero"])
        self.assertEqual(g.players[0].coins, 17)  # Nero was free
        self.assertEqual([[c.name for c in p.leaders_hand] for p in g.players],
                         [["Plato"], ["Caesar", "Bilkis"], ["Sappho", "Euclid"]])
        self.assertEqual([c.name for c in g.leader_box], ["Midas", "Varro"])

    def test_wil_asks_opponents_not_the_partner(self):
        room = dict(seed=1, log=[], pending={}, phase="playing", expansions=["base", "leaders", "promos", "armada"],
                    teams=True, players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(4)])
        g = Table(room).env.game
        for p in g.players:
            p.leaders_hand = [self.content.card("Plato")]
        self.assertEqual(list(next(g._swap_steps(2)).options), [0, 1])

    def test_nimrod(self):
        g = self.game
        g.players[0].tiles = [5, 7]
        lay = {i: Action.discard(self.content.card("Altar")) for i in (1, 2)}
        g.decision = DecisionKind.PLAY
        g._resolve({0: Action.tower(self.content.card("Altar"), 5), **lay})
        self.assertEqual(g.players[0].coins, 20)
        self.give(0, "Nimrod")
        g._resolve({0: Action.tower(self.content.card("Altar"), 7), **lay})
        self.assertEqual((g.players[0].coins, g.score(0).leaders), (23, 2))

    def test_esteban_freezes_one_pass(self):
        room = dict(
            seed=8, log=[], pending={}, phase="playing", expansions=["base", "leaders", "promos"],
            players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(3)],
        )
        table = Table(room)
        g = table.env.game

        def turn(first=0):
            before = [table.view(i, {})["hand"] for i in range(3)]
            for i in table.env.acting:
                room["pending"][str(i)] = first if i == 0 else 0
            table.resolve(room)
            return before, [table.view(i, {})["hand"] for i in range(3)]

        while table.env.decision.value != "play":
            turn()
        g.players[0].add_card(self.content.card("Esteban"))
        table._views.clear()
        table.choices.clear()
        view = table.view(0, {})
        self.assertTrue(view["can_freeze"])
        self.assertFalse(table.view(1, {})["can_freeze"])
        before, after = turn(len(view["actions"]))
        self.assertTrue(all(set(b) < set(a) for a, b in zip(before, after)))
        self.assertEqual(room["log"][-1]["moves"]["0"][-1], "freeze")
        self.assertTrue(table.journal[-1]["moves"][0]["freeze"])
        self.assertFalse(table.view(0, {})["can_freeze"])  # once per game
        before, after = turn()
        self.assertTrue(set(after[1]) < set(before[0]))

    def test_no_freeze_on_the_last_turn(self):
        g = self.game
        self.give(0, "Esteban")
        g._last_turn = 5
        for g.turn, allowed in ((4, True), (5, False)):
            self.assertEqual(g.can_freeze(0), allowed)
        g.turn = 5
        with self.assertRaises(Exception):
            g._resolve({0: Action.discard(self.content.card("Altar")).freezing()})

    def test_older_saves_are_dealt_without_them(self):
        room = dict(seed=3, log=[], pending={}, phase="playing", expansions=["base", *ALL[1:], "babel"],
                    players=[dict(name=str(i), wonder="", side="A", bot=True) for i in range(5)])
        new, old = Table(dict(room)), Table(dict(room, rules_revision=4))
        self.assertTrue(LATER_PROMOS <= set(new.cards))
        self.assertFalse(LATER_PROMOS & set(old.cards))

    def test_bots_play_them(self):
        """Whole games with every new Leader in the first hands, and each save replays to the same scores."""
        seen = set()
        for seed in range(6):
            room = dict(seed=seed, log=[], pending={}, phase="playing", expansions=["base", *ALL[1:], "babel"],
                        players=[dict(name=str(i), wonder="", side="A", bot=True) for i in range(7)])
            table = Table(room)
            table.resolve(room)
            self.assertTrue(table.done)
            seen |= {m["name"] for e in table.journal for m in e["moves"] if m.get("name") in LATER_PROMOS}
            again = Table(json.loads(json.dumps(room)))
            self.assertEqual([again.env.game.score(i) for i in range(7)], [table.env.game.score(i) for i in range(7)])
        self.assertIn("Courtesans Guild", seen)


class WarChoice(unittest.TestCase):
    """Cédrick & Thomas, played through the table as the browser does."""

    def wars(self, answer):
        room = dict(
            seed=3, log=[], pending={}, phase="playing", expansions=["base", "leaders", "promos"],
            players=[dict(name=str(i), wonder="", side="A", bot=i > 0) for i in range(3)],
        )
        table = Table(room)
        game = table.env.game

        def move(choice=0):
            if 0 in table.env.acting:
                room["pending"]["0"] = choice
            table.resolve(room)

        while table.env.decision.value in ("draft", "recruit"):
            move()
        card = table.content.card("Cédrick & Thomas")
        game._activate(0, card.effects)
        game.players[0].add_card(card)
        for _ in range(20):
            if table.env.decision.value == "choice":
                break
            move()
        view = table.view(0, {})
        self.assertEqual((view["question"], view["hand"], len(view["actions"])), ("war", [], 2))
        self.assertTrue(all(a["label"] for a in view["actions"]))
        self.assertEqual(table.view(1, {})["actions"], [])
        move(answer)
        said = [m["said"] for e in table.journal for m in e["moves"] if m["kind"] == "choice"]
        self.assertEqual(len(said), 1)
        return [c for c in game.conflicts if c["age"] == 1]

    def test_no_war(self):
        self.assertEqual(self.wars(0), [])

    def test_two_wars(self):
        first, second = self.wars(1)
        self.assertEqual(first["tokens"], second["tokens"])


if __name__ == "__main__":
    unittest.main()
