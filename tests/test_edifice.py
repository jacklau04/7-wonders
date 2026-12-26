import random
import unittest
from unittest.mock import patch

from seven_wonders import server  # noqa: F401  (sets the import path of the engine)
from seven_wonders.table import Table, lobby_boards
from seven_wonders.engine.cards.base import Color, Cost
from seven_wonders.engine.cards.content import load_content
from seven_wonders.engine.cards.wonder import WonderStage
from seven_wonders.engine.effects.library import VictoryPoints

CONTENT = load_content("base", "edifice")
EDIFICES = {e.name: e for e in CONTENT.edifices}
CARDS = {c.name: c for c in CONTENT.cards}


class Edifice(unittest.TestCase):
    def table(self, *projects, seats=3, wonders=()):
        room = dict(
            seed=5,
            log=[],
            pending={},
            phase="playing",
            expansions=["base", "edifice"],
            players=[
                dict(name=str(i), wonder=dict(enumerate(wonders)).get(i, ""), side="A", bot=False)
                for i in range(seats)
            ],
        )
        table = Table(room)
        game = table.env.game
        if projects:
            game.set_projects([EDIFICES[name] for name in projects])
        for player in game.players:
            player.coins = 20
        return table, room, game

    def refresh(self, table):
        """Forget what was worked out before a test changed the cities."""
        for player in table.env.game.players:
            player._cache.clear()
            player.version += 1
        table.env.game.tick += 1
        table.env._obs_cache.clear()
        table.choices.clear()

    def free_stages(self, table):
        """Every stage costs nothing, so a test controls who can build and join."""
        for player in table.env.game.players:
            player.slots = [(WonderStage(Cost(), (VictoryPoints(1),)),) for _ in player.slots]
        self.refresh(table)

    def play(self, table, room, joiners):
        """One turn. ``joiners`` build a stage and join, everyone else sells a card."""
        for i in table.env.acting:
            wanted = "wonder" if i in joiners else "discard"
            room["pending"][str(i)] = next(
                a["index"]
                for _, a in table.options(i)
                if a["kind"] == wanted and bool(a.get("join")) == (i in joiners)
            )
        table.resolve(room)

    def finish_age(self, table, room):
        while table.env.game.age == 1 and table.env.decision.value == "play":
            self.play(table, room, ())

    def test_content(self):
        self.assertEqual(sorted(e.age for e in CONTENT.edifices), [1] * 5 + [2] * 5 + [3] * 5)
        boards = lobby_boards(("base", "edifice"))
        carthage = boards["The Harbor of Carthage"]["A"]["stages"][1]["choices"]
        self.assertEqual([c["effects"][0] for c in carthage], ["+7 Coins", "1 Shield"])
        night = boards["The Harbor of Carthage"]["B"]["stages"]
        self.assertEqual([[c["effects"] for c in s["choices"]] for s in night][0], [["+7 Coins", "4 Victory pts"], ["2 Shields"]])
        self.assertEqual([len(s["effects"]) for s in boards["The Ziggurat of Ur"]["B"]["stages"]], [1, 1, 1])
        self.assertEqual({n: EDIFICES[n].penalty.color for n in ("Factory", "Amphitheater", "Agora")},
                         {"Factory": Color.BROWN, "Amphitheater": Color.GREY, "Agora": Color.GREEN})
        self.assertEqual(len(boards["The Ziggurat of Ur"]["A"]["stages"][1]["choices"]), 3)
        self.assertNotIn("The Ziggurat of Ur", lobby_boards(("base", "leaders")))

    def test_pawns_per_player_count(self):
        for seats, pawns in {3: 2, 4: 3, 5: 3, 6: 4, 7: 5}.items():
            _, _, game = self.table(seats=seats)
            self.assertEqual([p.pawns for p in game.projects], [pawns] * 3)
            self.assertEqual([p.edifice.age for p in game.projects], [1, 2, 3])

    def test_other_games_are_dealt_as_before(self):
        room = dict(seed=5, log=[], pending={}, phase="playing", expansions=["base"],
                    players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(3)])
        table = Table(room)
        self.assertEqual(table.view(0, {})["projects"], [])
        self.assertFalse(any(a.get("join") for _, a in table.options(0)))

    def test_the_last_pawn_builds_the_edifice(self):
        table, room, game = self.table("Money Changer", "Factory", "Agora")
        self.free_stages(table)
        self.play(table, room, [0])
        self.assertEqual((game.projects[0].pawns, game.projects[0].state), (1, "open"))
        self.assertEqual(game.players[0].coins, 19)
        # Once per Age.
        self.assertFalse(any(a.get("join") for _, a in table.options(0)))
        self.play(table, room, [1])
        self.assertEqual(game.projects[0].state, "built")
        # Seat 0 sold a card for 3. Both holders gain 4 coins at once.
        self.assertEqual([p.coins for p in game.players], [26, 26, 26])
        event = table.journal[-1]
        self.assertEqual(event["edifices"][0]["kind"], "built")
        self.assertEqual(event["moves"][1]["join"], dict(name="Money Changer", cost=1))
        # Nobody can join a finished project.
        self.assertFalse(any(a.get("join") for _, a in table.options(2)))
        self.finish_age(table, room)
        self.assertEqual(game.players[2].edifice_debt, [])

    def test_joining_on_the_same_turn_takes_pawns_from_the_box(self):
        table, room, game = self.table("Money Changer", "Factory", "Agora")
        self.free_stages(table)
        self.play(table, room, [0, 1, 2])
        self.assertEqual((game.projects[0].pawns, game.projects[0].state), (0, "built"))
        self.assertEqual([p.coins for p in game.players], [23, 23, 23])

    def test_cost_must_be_paid_on_top_of_the_stage(self):
        table, _, game = self.table("Artisan District", "Factory", "Agora")
        self.free_stages(table)
        game.players[0].coins = 1
        self.refresh(table)
        moves = [a for _, a in table.options(0) if a["kind"] == "wonder"]
        self.assertTrue(moves)
        self.assertFalse(any(a.get("join") for a in moves))

    def test_failure_costs_a_card_or_a_debt_token(self):
        table, room, game = self.table("Belvedere", "Factory", "Agora")
        self.free_stages(table)
        brown = [c for c in CONTENT.cards if c.color is Color.BROWN and c.age == 1][:3]
        game.players[1].add_card(brown[0])
        self.play(table, room, [0])
        self.finish_age(table, room)
        self.assertEqual(game.projects[0].state, "failed")
        joined, paid, owes = game.players
        self.assertEqual(joined.edifice_debt, [])
        self.assertEqual((paid.cards, paid.edifice_debt), ([], []))
        self.assertIn(brown[0], game.discard_pile)
        self.assertEqual(owes.edifice_debt, [2])
        self.assertEqual(game.score(2).edifices, -2)
        self.assertEqual(game.score(0).edifices, 0)
        failed = next(e for e in table.journal[-1]["edifices"] if e["kind"] == "failed")
        self.assertEqual(
            failed["penalties"], [dict(seat=1, card=brown[0].name), dict(seat=2, debt=2)]
        )

    def test_losing_a_card_never_shows_the_price_of_building_it(self):
        table, room, game = self.table("Belvedere", "Factory", "Agora")
        self.free_stages(table)
        for card in [c for c in CONTENT.cards if c.color is Color.BROWN and c.age == 1][:2]:
            game.players[1].add_card(card)
        self.play(table, room, [0])
        self.finish_age(table, room)
        coins = game.players[1].coins
        with patch.object(game, "build_tax", lambda *a: 2):  # as with tile 6 of Babel and blue cards
            self.assertEqual([a["cost"] for a in table.view(1, {})["actions"]], [0, 0])
        room["pending"]["1"] = 1
        table.resolve(room)
        self.assertEqual(game.players[1].coins, coins)

    def test_the_player_chooses_which_card_to_lose(self):
        table, room, game = self.table("Belvedere", "Factory", "Agora")
        self.free_stages(table)
        brown = [c for c in CONTENT.cards if c.color is Color.BROWN and c.age == 1][:2]
        for card in brown:
            game.players[1].add_card(card)
        self.play(table, room, [0])
        self.finish_age(table, room)
        self.assertEqual((table.env.decision.value, list(table.env.acting)), ("penalty", [1]))
        view = table.view(1, {})
        self.assertEqual(view["hand"], [c.name for c in brown])
        self.assertEqual({a["kind"] for a in view["actions"]}, {"penalty"})
        self.assertEqual(table.view(0, {})["hand"], [])
        # The conflicts wait until the penalty is paid.
        self.assertEqual(game.conflicts, [])
        room["pending"]["1"] = 1
        table.resolve(room)
        self.assertEqual(game.players[1].cards, brown[:1])
        self.assertEqual(len(game.conflicts), 1)
        self.assertEqual((game.age, table.env.decision.value), (2, "play"))

    def test_coins_and_tokens_are_never_paid_in_part(self):
        _, _, game = self.table("Money Changer", "Auction House", "Concentric Castle")
        poor = game.players[0]
        poor.coins = 1
        self.assertEqual(EDIFICES["Money Changer"].penalty.options(poor), [])
        tokens = EDIFICES["Concentric Castle"].penalty
        poor.tokens = [1, -1]
        self.assertEqual(tokens.options(poor), [])
        poor.tokens = [1, 3, 3, -1]
        self.assertEqual([c.name for c in tokens.options(poor)], ["1+3", "3+3"])
        game._suffer(0, tokens, tokens.options(poor)[0])
        self.assertEqual(sorted(poor.tokens), [-1, 3])

    def test_rewards(self):
        _, _, game = self.table("Belvedere", "River Port", "Archives")
        player = game.players[0]
        player.tokens = [1, -1, -1]

        def gain(name):
            before = game.score(0)
            player.add_edifice(EDIFICES[name])
            game._activate(0, EDIFICES[name].effects)
            game._flush_pending()
            return game.score(0).as_dict()["edifices"] - before.as_dict()["edifices"]

        for color in (Color.BROWN, Color.GREY, Color.BLUE):
            player.add_card(next(c for c in CONTENT.cards if c.color is color))
        self.assertEqual(gain("Archives"), 3)
        self.assertEqual(gain("Artisan District"), 2)
        self.assertEqual(gain("Amphitheater"), 1)
        self.assertEqual(gain("Belvedere"), 0)
        shields = player.shields()
        gain("Curtain Wall")
        self.assertEqual(player.shields(), shields + 1)
        gain("Military School")
        self.assertEqual(sorted(player.tokens), [1, 5])
        player.add_card(CARDS["Workers Guild"])
        player_left = game.left_of(0)
        player_left.add_card(next(c for c in CONTENT.cards if c.color is Color.BROWN))
        guilds = game.score(0).guilds
        self.assertGreater(guilds, 0)
        self.assertEqual(gain("Agora"), guilds)
        self.assertEqual(game.score(0).guilds, guilds)

    def test_ur_takes_pawns_from_the_box(self):
        table, room, game = self.table(
            "Money Changer", "Factory", "Agora", wonders=["The Ziggurat of Ur"]
        )
        ur = game.players[0]
        stage = ur.slots[1][0]
        self.free_stages(table)
        ur.slots[0] = (WonderStage(Cost(), stage.effects),)
        self.refresh(table)
        self.play(table, room, [0])
        # One pawn from the stage and one for joining. Only the second leaves the card.
        self.assertEqual((ur.pawns[1], game.projects[0].pawns), (2, 1))
        self.play(table, room, [1])
        self.assertEqual(ur.coins, 20 - 1 + 3 + 2 * 4)
        # A pawn taken after the Edifice is built is rewarded at once.
        coins = game.players[2].coins
        game._take_pawn(2, 1)
        self.assertEqual(game.players[2].coins, coins + 4)

    def test_carthage_keeps_one_of_two_effects(self):
        table, room, game = self.table(wonders=["The Harbor of Carthage"])
        carthage = game.players[0]
        carthage.slots[0] = (WonderStage(Cost(), ()),)
        carthage.slots[1] = tuple(WonderStage(Cost(), s.effects) for s in carthage.slots[1])
        self.refresh(table)
        self.play_stage(table, room, 1, 0)
        moves = [a for _, a in table.options(0) if a["kind"] == "wonder" and not a.get("join")]
        self.assertEqual(
            {a["detail"] for a in moves}, {"+7 Coins, 2 Victory pts", "1 Shield, 2 Victory pts"}
        )
        self.play_stage(table, room, 2, 1)
        self.assertEqual(carthage.shields(), 1)
        stage = table.view(0, {})["cities"][0]["board"]["stages"][1]
        self.assertEqual((stage["effects"], "choices" in stage), (["1 Shield", "2 Victory pts"], False))

    def play_stage(self, table, room, stage, option):
        for i in table.env.acting:
            if i:
                room["pending"][str(i)] = next(
                    a["index"] for _, a in table.options(i) if a["kind"] == "discard"
                )
        details = [a for _, a in table.options(0) if a["kind"] == "wonder" and a["stage"] == stage and not a.get("join")]
        first = [a for a in details if a["name"] == details[0]["name"]]
        room["pending"]["0"] = first[option]["index"]
        table.resolve(room)

    def test_random_games_replay(self):
        joined = 0
        for seed in range(12):
            rng = random.Random(seed)
            extra = [["leaders"], ["cities"], ["wonderpack"], ["leaders", "cities", "wonderpack"]][seed % 4]
            room = dict(
                seed=seed, log=[], pending={}, phase="playing", expansions=["base", *extra, "edifice"],
                players=[
                    dict(name=str(i), wonder="", side=rng.choice("AB"), bot=i > 1) for i in range(3 + seed % 5)
                ],
            )
            table = Table(room)
            while not table.done:
                for i in table.env.acting:
                    if room["players"][i]["bot"]:
                        continue
                    options = table.options(i)
                    joins = [a["index"] for _, a in options if a.get("join")]
                    room["pending"][str(i)] = rng.choice(joins or range(len(options)))
                table.resolve(room)
                self.assertTrue(all(p.coins >= 0 for p in table.env.game.players))
            view = table.view(0, {})
            joined += sum(sum(p["holders"]) for p in view["projects"])
            for city in view["cities"]:
                score = city["score_breakdown"]
                self.assertEqual(score["total"], sum(v for k, v in score.items() if k != "total"))
            self.assertEqual(view, Table(room).view(0, {}))
        self.assertGreater(joined, 30)


if __name__ == "__main__":
    unittest.main()
