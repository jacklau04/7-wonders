import unittest

from collections import Counter
from replay_games import play
from seven_wonders.table import Table, load_content, past_points
from seven_wonders.engine.cards.base import Cost, Resource
from seven_wonders.engine.effects.library import Grant, Plunder
from seven_wonders.engine.rules.actions import Action
from seven_wonders.engine.rules.game import Game
from seven_wonders.engine.rules.player import Player


class Consistency(unittest.TestCase):
    def setUp(self):
        expansions = ("base", "cities", "leaders")
        content = load_content(*expansions)
        self.card = content.card
        self.players = [
            Player(
                str(i),
                next(w for w in content.wonders if city in w.name and w.side == "A"),
                coins=10,
            )
            for i, city in enumerate(["Giza", "Babylon", "Rhodes"])
        ]
        self.game = Game(self.players, expansions=expansions)
        self.game.age = 1

    def test_old_logs_get_their_points_back(self):
        rebuilt = 0
        for seed in range(1, 60):
            game = play(seed)
            if any(event["decision"] == "tile" for event in game["journal"]):
                continue  # logs have kept their points since before Babel
            points = [event.pop("points") for event in game["journal"]]
            result = past_points(game)
            if result is None:
                # Only a card buried under Stonehenge stays unknown.
                self.assertIn(("Stonehenge", "B"), [(c["wonder"], c["wonder_side"]) for c in game["cities"]])
            else:
                self.assertEqual(result, points)
                rebuilt += 1
        self.assertGreater(rebuilt, 20)

    def test_reference_ephesus_score(self):
        content = load_content("base")
        p = Player(
            "Ephesus", content.wonder("The Temple of Artemis in Ephesus", "B"), coins=10
        )
        for key in [
            "Stone Pit",
            "Clay Pit",
            "Scriptorium",
            "Workshop",
            "Lumber Yard",
            "Barracks",
            "Library",
            "Laboratory",
            "Vineyard",
            "Dispensary",
            "School",
            "Lodge",
            "University",
            "Academy",
            "Observatory",
            "Craftsmen Guild",
        ]:
            p.add_card(content.card(key))
        for stage in p.wonder.stages[:2]:
            p.add_stage(stage)
        p.tokens = [1, -1, -1, -1, -1]
        for key in ("Press", "Glassworks", "Loom"):
            self.players[1].add_card(content.card(key))
        game = Game([p, *self.players[1:]])
        self.assertEqual(game.science_detail(0)["sets"], 3)
        score = game.score(0)
        self.assertEqual(
            (
                score.science,
                score.guilds,
                score.wonders,
                score.treasury,
                score.military,
                score.total,
            ),
            (55, 6, 5, 3, -3, 66),
        )

    def test_science_shows_what_flexible_symbols_count_as(self):
        content = load_content("base", "cities", "leaders", "wonderpack")
        p, *others = self.players
        for key in "Pigeonhole Scriptorium Library Laboratory School Aristotle University Observatory Academy Study".split():
            p.add_card(content.card(key))
        game = Game([p, *others])
        self.assertEqual(game.science_detail(0)["points"], 36)
        p.add_card(content.card("Aganice"))
        # Four tablets, two gears and two compasses are the best eight symbols.
        detail = Game([p, *others]).science_detail(0)
        self.assertEqual((detail["points"], detail["swap"]), (44, ["gear", "compass", 8]))
        self.assertEqual(detail["copied"], [])
        others[0].add_card(content.card("Dispensary"))
        detail = Game([p, *others]).science_detail(0)
        self.assertEqual(detail["copied"], ["compass"])
        empty = Player("New", content.wonder("The Pyramids of Giza", "A"))
        empty.add_card(content.card("Enheduanna"))
        self.assertEqual(Game([empty, *others]).science_detail(0)["points"], 0)

    def test_reference_babylon_science(self):
        content = load_content("base", "cities", "leaders")
        p = Player("Babylon", content.wonder("The Hanging Gardens of Babylon", "B"))
        for key in (
            "Workshop",
            "Library",
            "Laboratory",
            "Dispensary",
            "Study",
            "Academy",
            "University",
        ):
            p.add_card(content.card(key))
        for stage in p.wonder.stages:
            p.add_stage(stage)
        self.assertTrue(p.plays_last_card())
        self.assertEqual(Game([p, *self.players[1:]]).score(0).science, 38)

    def test_free_purchase_counts_for_hatshepsut(self):
        p = self.players[0]
        for n in ("West Trading Post", "West Clandestine Wharf", "Hatshepsut"):
            p.add_card(self.card(n))
        self.game.apply(0, Action.build(self.card("Stockade")))
        self.assertEqual(self.game.transfers, [(0, 1, 0)])
        self.assertEqual(p.coins, 11)
        self.assertEqual(self.players[1].coins, 10)

    def test_berenice_once_on_multiple_grants(self):
        self.players[1].add_card(self.card("Berenice"))
        self.game._pending = [
            (self.game.context(0), Grant(1), {}),
            (self.game.context(2), Grant(1), {}),
        ]
        self.game._flush_pending()
        self.assertEqual(self.players[1].coins, 13)

    def test_gains_before_telesilla(self):
        for first in (0, 1):
            self.setUp()
            self.game._resolve(
                {
                    first: Action.build(self.card("Telesilla")),
                    1 - first: Action.build(self.card("Nitocris")),
                }
            )
            self.assertEqual(self.players[1 - first].tokens, [])

    def test_discard_priority(self):
        self.game.discard_pile = [self.card("Loom")]
        self.game._resolve(
            {
                1: Action.build(self.card("Solomon")),
                0: Action.build(self.card("Forging Agency")),
            }
        )
        self.assertEqual(list(next(self.game._power_steps()).options), [1])

    def test_corrected_chains(self):
        for source, wrong, dest in [
            ("Library", "Courthouse", "Senate"),
            ("Dispensary", "Stables", "Arena"),
        ]:
            self.players[0].add_card(self.card(source))
            self.players[1].add_card(self.card(wrong))
            self.assertTrue(self.game._chained(0, self.card(dest)))
            self.assertFalse(self.game._chained(1, self.card(dest)))
            self.assertEqual(self.game._card_payment(0, self.card(dest))[1].total, 0)
            self.game.current_chains = False
            self.assertFalse(self.game._chained(0, self.card(dest)))
            self.assertTrue(self.game._chained(1, self.card(dest)))
            self.game.current_chains = True

    def test_leader_deck_direction_and_secrecy(self):
        for revision, neighbor in [(3, 1), (4, 2)]:
            room = dict(
                seed=11,
                log=[],
                pending={},
                phase="playing",
                expert=False,
                bonus=False,
                rules_revision=revision,
                expansions=["base", "leaders", "cities"],
                players=[
                    dict(name=str(i), bot=False, side="A", wonder="") for i in range(3)
                ],
            )
            table = Table(room)
            self.assertEqual(len(table.content.leaders()), 34)
            hands = [table.view(i, {})["hand"] for i in range(3)]
            room["pending"] = {str(i): 0 for i in range(3)}
            table.resolve(room)
            self.assertEqual(table.view(neighbor, {})["hand"], hands[0][1:])
            e = table.view(neighbor, {})["journal"][0]
            self.assertTrue(all(set(m) == {"kind", "seat"} for m in e["moves"]))
            self.assertEqual(table.view(0, {}), Table(room).view(0, {}))

    def test_saved_games_keep_the_values_they_started_with(self):
        room = dict(seed=3, log=[], pending={}, phase="playing", expansions=["base", "cities", "edifice"],
                    players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(4)])
        for revision, scope, points, shields in ((6, "others", 2, 3), (7, "neighbours", 4, 2)):
            table = Table(dict(room, rules_revision=revision))
            content = table.content
            self.assertEqual(content.card("Dive").effects[1].scope, scope)
            self.assertIs(table.cards["Dive"], content.card("Dive"))
            byzantium = content.wonder("The Hagia Sophia of Byzantium", "A")
            self.assertEqual(byzantium.stages[1].effects[1].points, points)
            castle = next(e for e in content.edifices if e.name == "Concentric Castle")
            self.assertEqual(castle.effects[0].shields(), shields)

    def test_diplomacy_one_duel_or_none(self):
        self.players[0].diplomacy = 2
        self.players[1].add_card(self.card("Barracks"))
        self.game.resolve_conflict(2)
        self.assertEqual([p.tokens for p in self.players], [[], [3], [-1]])
        self.players[1].diplomacy = 1
        self.game.resolve_conflict(3)
        self.assertEqual([p.tokens for p in self.players], [[], [3], [-1]])
        self.assertEqual([p.diplomacy for p in self.players], [0, 0, 0])

    def test_wharf_once_per_trade_with_post(self):
        buyer, seller, _ = self.players
        buyer.add_card(self.card("West Clandestine Wharf"))
        seller.add_card(self.card("Lumber Yard"))
        cost = Cost(resources=Counter({Resource.WOOD: 2}))
        self.assertEqual(self.game.payment_for(0, cost).left, 3)
        buyer.add_card(self.card("West Trading Post"))
        self.assertEqual(self.game.payment_for(0, cost).left, 1)

    def test_cache_discounts_only_starting_production(self):
        buyer, seller, _ = self.players
        buyer.add_card(self.card("Smugglers Cache"))
        seller.add_card(self.card("Lumber Yard"))
        cost = Cost(resources=Counter({Resource.WOOD: 2}))
        self.assertEqual(self.game.payment_for(0, cost).left, 3)

    def test_grant_paid_before_loss(self):
        game = self.game
        player = self.players[2]
        player.coins = 0
        game._pending = [(game.context(0), Plunder(1), {}), (game.context(1), Grant(1), {})]
        game._flush_pending()
        self.assertEqual((player.coins, player.debt), (0, 0))

    def test_victory_token_activates_nero(self):
        player = self.players[0]
        player.add_card(self.card("Nero"))
        self.game.apply(0, Action.build(self.card("Nitocris")))
        self.assertEqual((player.tokens, player.coins), ([1], 11))

    def test_discard_one_copy_pass_the_other(self):
        room = dict(
            seed=0,
            log=[],
            pending={},
            phase="playing",
            expansions=["base"],
            players=[
                dict(name=str(i), bot=False, side="A", wonder="") for i in range(4)
            ],
        )
        table = Table(room)
        self.assertEqual(table.view(0, {})["hand"].count("Scriptorium"), 2)
        for i in range(4):
            room["pending"][str(i)] = next(
                a["index"]
                for _, a in table.options(i)
                if a["kind"] == "discard" and (i or a["name"] == "Scriptorium")
            )
        table.resolve(room)
        self.assertEqual(table.view(1, {})["hand"].count("Scriptorium"), 1)

    def test_voluntary_debt_and_automatic_shortfall(self):
        game = self.game
        game.player_choices = True
        self.players[2].coins = 0
        game._pending = [(game.context(0), Plunder(2), {})]
        game._flush_pending()
        steps = game._settlement_steps()
        choice = next(steps)
        self.assertEqual(choice.kind.value, "loss")
        self.assertEqual([c.name for c in choice.options[1]], ["2", "1", "0"])
        self.assertNotIn(2, choice.options)
        with self.assertRaises(StopIteration):
            steps.send({1: Action.free(choice.options[1][1])})
        self.assertEqual((self.players[1].coins, self.players[1].debt), (9, 1))
        self.assertEqual((self.players[2].coins, self.players[2].debt), (0, 2))

    def test_return_a_chosen_victory(self):
        game = self.game
        game.player_choices = True
        self.players[0].tokens = [-1, 3, -1]
        self.players[1].tokens = [-1, 1, 3, 1]
        self.players[2].tokens = [1, 1]
        game.apply(0, Action.build(self.card("Telesilla")))
        steps = game._settlement_steps()
        choice = next(steps)
        self.assertEqual(choice.kind.value, "victory")
        self.assertEqual([c.name for c in choice.options[1]], ["1", "3"])
        with self.assertRaises(StopIteration):
            steps.send({1: Action.free(choice.options[1][1])})
        self.assertEqual([p.tokens for p in self.players], [[3], [-1, 1, 1], [1]])

    def test_wonder_shortfall_and_legal_actions(self):
        wonders = ["The Lighthouse of Alexandria", "The Pyramids of Giza",
                   "The Colossus of Rhodes"]

        def fresh():
            return Table(dict(
                seed=1, log=[], pending={}, phase="playing", expansions=["base"],
                players=[dict(name=str(i), bot=False, side="A", wonder=w)
                         for i, w in enumerate(wonders)],
            ))

        # Alexandria needs two stones. Giza can sell only one.
        view = fresh().view(0, {})
        self.assertEqual(view["blocked_stages"][0]["missing"], ["stone"])
        self.assertFalse(any(a["kind"] == "wonder" for a in view["actions"]))
        for coins in (1, 2):
            table = fresh()
            player = table.env.game.players[0]
            player.coins = coins
            # Play a turn to refresh the legal actions with our new production.
            pending = {"0": next(a["index"] for _, a in table.options(0)
                                 if a["name"] == "Stone Pit" and a["kind"] == "build")}
            for i in (1, 2):
                pending[str(i)] = next(a["index"] for _, a in table.options(i)
                                       if a["kind"] == "discard")
            table.resolve(dict(pending=pending, players=[dict(bot=False) for _ in wonders]))
            view = table.view(0, {})
            stages = [a for a in view["actions"] if a["kind"] == "wonder"]
            if coins == 1:
                self.assertFalse(stages)
                self.assertEqual(view["blocked_stages"], [
                    dict(stage=1, reason="coins", short=1, cost=2, missing=[])
                ])
            else:
                self.assertEqual(view["blocked_stages"], [])
                self.assertTrue(stages)
                self.assertEqual({a["cost"] for a in stages}, {2})
        table = fresh()
        player = table.env.game.players[0]
        for stage in player.wonder.stages:
            player.add_stage(stage)
        self.assertEqual(table.blocked_stages(0), [dict(reason="complete")])

    def test_missing_owned_and_trade_hints(self):
        room = dict(
            seed=0,
            log=[],
            pending={},
            phase="playing",
            expansions=["base"],
            players=[
                dict(name=str(i), bot=False, side="A", wonder="") for i in range(4)
            ],
        )
        table = Table(room)
        game = table.env.game
        scriptorium = self.card("Scriptorium")
        self.assertEqual(
            table.view(0, {})["hints"]["Scriptorium"]["missing"], ["paper"]
        )
        game.players[1].add_card(self.card("Press"))
        game.players[0].coins = 1
        hint = table.build_hint(0, scriptorium, [])
        self.assertEqual((hint["reason"], hint["short"]), ("coins", 1))
        game.players[0].coins = 3
        game.apply(0, Action.build(scriptorium))
        self.assertEqual(game.transfers, [(0, 1, 2)])
        self.assertEqual(table.build_hint(0, scriptorium, [])["reason"], "owned")

    def test_old_rules_and_replay(self):
        room = dict(
            seed=9,
            log=[],
            pending={},
            phase="playing",
            rules_revision=2,
            expansions=["base", "cities", "leaders"],
            players=[
                dict(name=str(i), bot=i > 0, side="A", wonder="") for i in range(4)
            ],
        )
        table = Table(room)
        while not table.done:
            self.assertNotIn(table.env.decision.value, ["loss", "victory"])
            room["pending"]["0"] = 0
            table.resolve(room)
        self.assertEqual(table.view(0, {}), Table(room).view(0, {}))
