"""Tower of Babel: the tile draft, laying tiles and what each tile changes."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders.table import Action, Game, Player, Table, load_content
from seven_wonders.engine.rules.phase import Phase

CONTENT = load_content("base", "leaders", "cities", "babel")


def game(n=3, age=1, wonder="Rhodes", side="A"):
    boards = [w for w in CONTENT.wonders if w.name.endswith(wonder)] or CONTENT.wonders
    board = next(w for w in boards if w.side == side)
    g = Game([Player.starting(str(i), board, 20) for i in range(n)], ("base", "leaders", "cities", "babel"))
    g.age, g.phase = age, Phase.for_age(age)
    return g


def raise_tiles(g, *tiles):
    g._laid = [(0, t) for t in tiles]
    g._raise_tower()


def give(g, i, *names):
    for name in names:
        g.players[i].add_card(CONTENT.card(name))


class Tiles(unittest.TestCase):
    def price(self, g, name, i=0):
        found = g._card_payment(i, CONTENT.card(name))
        return found and found[0] + found[1].total

    def test_taxes(self):
        for tile, card in ((1, "Stockade"), (6, "Altar")):
            g = game(age=2)
            give(g, 0, "Lumber Yard")
            before = self.price(g, card)
            raise_tiles(g, tile)
            self.assertEqual(self.price(g, card), before + 2)
            self.assertEqual(self.price(g, "Tavern"), 0)

    def test_chain_tax_and_bonus(self):
        g = game(age=2)
        give(g, 0, "Theater")
        self.assertEqual(self.price(g, "Gardens"), 0)
        raise_tiles(g, 13)
        self.assertEqual(self.price(g, "Gardens"), 2)
        raise_tiles(g, 14)
        coins = g.players[0].coins
        g.apply(0, Action.build(CONTENT.card("Gardens")))
        self.assertEqual(g.players[0].coins, coins)  # pays 2 and takes 2

    def test_a_tax_can_make_a_free_card_too_expensive(self):
        g = game(age=3)
        raise_tiles(g, 6)
        g.players[0].coins = 2
        g.players[0].version += 1
        give(g, 0, "Altar")
        self.assertIsNone(self.price(g, "Pantheon"))

    def test_free_resources(self):
        g = game()
        raise_tiles(g, 2, 15)
        self.assertEqual(self.price(g, "Arsenal"), 0)
        self.assertEqual(g._stage_payment(0)[3].total, 0)

    def test_stage_tax(self):
        g = game(age=3)
        raise_tiles(g, 15, 16)
        self.assertEqual(g._stage_payment(0)[2], 3)

    def test_coins_instead_of_resources(self):
        g = game(age=3)
        raise_tiles(g, 8, 23)
        self.assertEqual(self.price(g, "Pantheon"), 6)
        self.assertEqual(self.price(g, "Traders Guild"), 3)
        give(g, 0, "Altar")
        self.assertEqual(self.price(g, "Pantheon"), 0)

    def test_neighbor_chains(self):
        g = game(4, age=2)
        give(g, 1, "Theater")
        self.assertFalse(g._chained(0, CONTENT.card("Gardens")))
        raise_tiles(g, 7)
        self.assertTrue(g._chained(0, CONTENT.card("Gardens")))
        self.assertFalse(g._chained(3, CONTENT.card("Gardens")))

    def test_production(self):
        g = game()
        p = g.players[0]
        give(g, 0, "Lumber Yard", "Sawmill", "Tree Farm", "Caravansery")
        slots = len(p.production_slots())
        raise_tiles(g, 3)
        self.assertEqual(len(p.production_slots()), slots - 3)
        raise_tiles(g, 4)
        self.assertEqual(len(p.production_slots()), slots - 4)
        raise_tiles(g, 20)
        self.assertGreater(sum(s == p.production_slots()[1] for s in p.production_slots()), 6)
        raise_tiles(g, 5, 14, 24)  # covers all three
        self.assertEqual(len(p.production_slots()), slots)

    def test_shared_resources_are_private(self):
        g = game()
        p = g.players[0]
        trade = p.tradeable_slots()
        raise_tiles(g, 17, 18, 21)
        self.assertEqual(sorted(len(s) for s in p.private_production_slots()), [2, 2, 3])
        self.assertEqual(p.tradeable_slots(), trade)

    def test_trade_prices(self):
        from seven_wonders.engine.cards.base import Resource

        g = game()
        p = g.players[0]
        for tiles, grey, brown in (((9, 11), 1, 1), ((10, 12, 1), 3, 3)):
            raise_tiles(g, *tiles)
            self.assertEqual(p.ordinary_price("left", Resource.GLASS), grey)
            self.assertEqual(p.ordinary_price("left", Resource.WOOD), brown)
        give(g, 0, "Marketplace")
        raise_tiles(g, 9)
        self.assertEqual(p.ordinary_price("left", Resource.GLASS), 0 + 1)  # 1 - 1 + 1 from tile 10
        raise_tiles(g, 1, 2, 9)
        self.assertEqual(p.ordinary_price("left", Resource.GLASS), 0)
        raise_tiles(g, 4)
        self.assertEqual(p.ordinary_price("left", Resource.GLASS), 1)

    def test_bonuses(self):
        g = game(age=3)
        raise_tiles(g, 5, 8, 24)
        coins = g.players[0].coins
        g.apply(0, Action.build(CONTENT.card("Pantheon")))
        self.assertEqual(g.players[0].coins, coins - 6 + 3)

    def test_war(self):
        for tiles, tokens in (((19,), (3, 3)), ((22,), (5, 5))):
            g = game(age=3)
            give(g, 0, "Arsenal")
            raise_tiles(g, *tiles)
            g.resolve_conflict(3)
            self.assertEqual(tuple(g.players[0].tokens), tokens)
            self.assertEqual(g.players[1].tokens, [-1] * (2 if tiles == (22,) else 1))


class Playing(unittest.TestCase):
    def room(self, seats=5, **extra):
        return dict(
            seed=4, log=[], pending={}, phase="playing", expansions=["base", "babel"],
            players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(seats)], **extra,
        )

    def draft(self, room):
        table = Table(room)
        while table.env.decision.value == "tile":
            self.assertEqual(table.view(0, {})["hand"], [])
            room["pending"] = {str(i): 0 for i in table.env.acting}
            table.resolve(room)
        return table

    def lay(self, table, seat):
        return next(a["index"] for _, a in table.options(seat) if a["kind"] == "tower")

    def test_draft_gives_everyone_three_different_tiles(self):
        table = self.draft(self.room(7))
        tiles = [t for p in table.env.game.players for t in p.tiles]
        self.assertEqual((len(tiles), len(set(tiles))), (21, 21))
        self.assertEqual([len(p.tiles) for p in table.env.game.players], [3] * 7)

    def test_laying_covers_the_oldest_in_number_order(self):
        for seats, spaces in ((4, 3), (5, 4)):
            room = self.room(seats)
            table = self.draft(room)
            before = table.env.game.players[0].coins
            room["pending"] = {str(i): self.lay(table, i) for i in range(seats)}
            table.resolve(room)
            view = table.view(0, {})
            laid = [t for _, t in view["tower"]["laid"]]
            self.assertEqual(laid, sorted(laid))
            self.assertEqual(view["tower"]["active"], laid[-spaces:])
            self.assertEqual(view["discard_size"], seats)
            self.assertEqual(view["cities"][0]["coins"], before)
            self.assertEqual(view["cities"][0]["score_breakdown"]["babel"], 2)
            self.assertEqual(view["journal"][-1]["tower"], table.env.game.tower)
            self.assertEqual(Table(room).view(0, {}), table.view(0, {}))

    def test_hands_stay_private(self):
        table = self.draft(self.room())
        mine, theirs = table.view(0, {})["tower"]["mine"], table.view(1, {})["tower"]["mine"]
        self.assertFalse(set(mine) & set(theirs))
        self.assertTrue(all(m == dict(seat=m["seat"], kind="tile") for e in table.journal for m in e["moves"]))

    def test_bots_use_the_tower(self):
        room = self.room()
        for p in room["players"]:
            p.update(bot=True, strategy="adaptive")
        room["players"][0]["bot"] = False
        table = Table(room)
        while not table.done:
            room["pending"] = {str(i): 0 for i in table.env.acting if i == 0}
            table.resolve(room)
        self.assertGreater(sum(p.tiles_laid for p in table.env.game.players[1:]), 0)


if __name__ == "__main__":
    unittest.main()
