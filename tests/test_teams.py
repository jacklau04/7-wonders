"""The Armada team variant: partners in seats 1-2, 3-4 and 5-6."""

import json
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders import ratings, rooms
from seven_wonders.table import Table
from test_armada import CONTENT, build, game
from test_game import FamilyRoom as Room
from seven_wonders.engine.rules.actions import ActionKind


def team_game(n=4, age=2, shields=(), diplomacy=(), **options):
    g = game(n, age, **options)
    g.teams = True
    walls = [CONTENT.card(name) for name in ("Barracks", "Stockade", "Guard Tower")]
    for player, count in zip(g.players, shields):
        for card in walls[:count]:
            player.add_card(card)
    for i in diplomacy:
        g.players[i].diplomacy = 1
    return g


def tokens(g):
    g.resolve_conflict(g.age)
    return [p.tokens for p in g.players]


def finished(seed, seats=4, expansions=("armada",), **options):
    """A whole game between bots, with random moves from the first seat."""
    room = dict(
        seed=seed, log=[], pending={}, phase="playing", expansions=["base", *expansions], teams=True,
        players=[dict(name=str(i), wonder="", side="AB"[i % 2], bot=i > 0) for i in range(seats)], **options,
    )
    table, dice = Table(room), random.Random(seed)
    while not table.done:
        if 0 in table.env.acting:
            room["pending"]["0"] = dice.randrange(len(table.options(0)))
        table.resolve(room)
    return room, table


class Rules(unittest.TestCase):
    def test_two_tokens_against_the_opposing_neighbor_only(self):
        # Pairs that fight: 1-2 and 3-0. Partners 0-1 and 2-3 never do.
        self.assertEqual(tokens(team_game(shields=(3, 0, 1, 1))), [[3, 3], [-1, -1], [3, 3], [-1, -1]])
        self.assertEqual(tokens(team_game(shields=(3, 1, 1, 0))), [[3, 3], [], [], [-1, -1]])

    def test_six_players(self):
        g = team_game(6, shields=(1, 0, 1, 0, 0, 0))
        self.assertEqual(tokens(g), [[3, 3], [-1, -1], [3, 3], [], [], [-1, -1]])
        self.assertEqual(g.conflicts[-1]["fronts"], [(1, 2, 2), (3, 4, 2), (5, 0, 2)])

    def test_diplomacy_takes_one_token_away_and_works_for_its_owner_only(self):
        g = team_game(shields=(1, 1, 0, 0), diplomacy=[1])
        self.assertEqual(tokens(g), [[3, 3], [3], [-1], [-1, -1]])
        self.assertEqual(g.players[1].diplomacy, 0)
        self.assertEqual(tokens(team_game(shields=(1, 1, 0, 0), diplomacy=[1, 2])), [[3, 3], [], [], [-1, -1]])

    def test_a_boarding_gives_one_token(self):
        g = team_game(shields=(1, 0, 0, 1))
        g.players[2].boarded_by.append(0)
        self.assertEqual(tokens(g), [[3], [], [-1], []])

    def test_nero_is_paid_for_both_tokens(self):
        g = team_game(shields=(1,), expansions=("base", "leaders", "armada"))
        g.players[0].add_card(CONTENT.card("Nero"))
        tokens(g)
        self.assertEqual(g.players[0].coins, 24)

    def test_chains_must_be_used(self):
        g = team_game(age=3)
        card = CONTENT.card("Pantheon")
        g.players[0].add_card(CONTENT.card("Altar"))
        olympia = next(w for w in CONTENT.wonders if w.name.endswith("Olympia") and w.side == "A")
        for stage in olympia.stages:
            g.players[0].add_stage(stage)
        kinds = {a.kind for a in g.legal_actions(0, [card])}
        self.assertIn(ActionKind.BUILD, kinds)
        self.assertNotIn(ActionKind.FREE, kinds)
        self.assertIn(ActionKind.FREE, {a.kind for a in g.legal_actions(0, [CONTENT.card("Arsenal")])})

    def test_own_resources_come_first(self):
        g = team_game(age=1)
        for name in ("Clay Pool", "Lumber Yard", "Glassworks"):
            g.players[1].add_card(CONTENT.card(name))
        g.players[0].add_card(CONTENT.card("Clay Pool"))
        self.assertEqual([p.total for p in g.payment_options(0, build("Temple"))], [4])  # no clay from the partner

    def test_taxes_reach_the_partner(self):
        g = team_game(age=1)
        g.advance(0, "yellow")
        g.advance(0, "yellow")
        list(g._toll_steps())
        self.assertEqual([p.coins for p in g.players][1:], [19] * 3)

    def test_the_team_total_wins(self):
        g = team_game(shields=())
        for i, coins in enumerate((0, 30, 9, 24)):
            g.players[i].coins = coins
        self.assertIn(g.winner(), (2, 3))  # 11 points against 10, though seat 1 has the most

    def test_normal_games_keep_their_wars(self):
        g = team_game(shields=(3, 0, 1, 1))
        g.teams = False
        self.assertEqual(tokens(g), [[3, 3], [-1, -1], [3], [-1]])
        self.assertNotIn("fronts", g.conflicts[-1])


class Games(unittest.TestCase):
    def test_bots_finish_and_saves_replay(self):
        every = ("cities", "leaders", "wonderpack", "edifice", "promos", "babel", "armada")
        for seed, seats, expansions in ((1, 4, ("armada",)), (2, 6, ("armada",)), (3, 6, every), (4, 4, every)):
            room, table = finished(seed, seats, expansions)
            again = Table(json.loads(json.dumps(room)))
            self.assertEqual([again.env.game.score(i) for i in range(seats)],
                             [table.env.game.score(i) for i in range(seats)])
            for war in table.env.game.conflicts:
                self.assertTrue(all(i // 2 != j // 2 for i, j, _ in war["fronts"]))

    def test_partners_see_each_others_hands_and_nobody_elses(self):
        room = dict(seed=5, log=[], pending={}, phase="playing", teams=True,
                    expansions=["base", "leaders", "babel", "armada"],
                    players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(4)])
        table = Table(room)
        while not table.done and table.env.game.age < 2:
            views = [table.view(i, {}) for i in range(4)]
            for i, view in enumerate(views):
                mate = views[i ^ 1]
                self.assertEqual(view["partner"], i ^ 1)
                self.assertEqual(set(view["shown"]), {"hand", "reserve"})
                self.assertEqual(view["shown"]["reserve"], mate["reserve"])
                if table.env.decision.value in ("play", "draft"):
                    self.assertEqual(view["shown"]["hand"], mate["hand"])
                if mate["tower"]["mine"]:
                    self.assertNotIn(str(mate["tower"]["mine"]), str(view))
            for i in table.env.acting:
                room["pending"][str(i)] = 0
            table.resolve(room)

    def test_other_games_show_no_partner(self):
        room = dict(seed=5, log=[], pending={}, phase="playing", expansions=["base", "armada"],
                    players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(4)])
        view = Table(room).view(0, {})
        self.assertEqual((view["partner"], view["shown"]), (None, None))


class Results(unittest.TestCase):
    def scores(self, *table):
        return [dict(name=str(i), uid=i, vp=vp, coins=coins, team=i // 2) for i, (vp, coins) in enumerate(table)]

    def test_places(self):
        self.assertEqual(ratings.places(self.scores((70, 0), (30, 0), (52, 0), (50, 0))), [2, 2, 1, 1])
        self.assertEqual(ratings.places(self.scores((50, 3), (50, 0), (60, 0), (40, 2))), [1, 1, 2, 2])
        self.assertEqual(ratings.places(self.scores((50, 3), (50, 0), (60, 1), (40, 2), (9, 9), (9, 9))), [1, 1, 1, 1, 3, 3])

    def test_partners_gain_the_same_rating(self):
        scores = self.scores((70, 0), (30, 0), (50, 0), (40, 0))
        *_, (_, order, _, changes) = ratings.elo([dict(scores=scores, ended=1)])
        self.assertEqual((order, changes[0], changes[2]), ([1, 1, 2, 2], changes[1], changes[3]))
        self.assertGreater(changes[0], 0)
        self.assertAlmostEqual(sum(changes), 0)

    def test_record(self):
        room, table = finished(7, 6)
        room["round"] = 1
        rooms.record_result(room, table)
        scores = room["results"][0]["scores"]
        totals = [sum(p["vp"] for p in scores[k:k + 2]) for k in (0, 2, 4)]
        self.assertEqual(totals, sorted(totals, reverse=True))
        self.assertTrue(all(a["team"] == b["team"] for a, b in zip(scores[::2], scores[1::2])))
        self.assertEqual([p["won"] for p in scores[:2]], [True, True])
        self.assertTrue(room["_review"]["teams"])


class Rooms(Room):
    """Teams through the browser's requests."""

    def lobby(self, seats=4, **options):
        host = self.register("Host")
        room = self.send("create", host, capacity=seats, mode="random", sides="A", expansions=["armada"],
                         teams=True, **options)
        self.code = room["code"]
        for _ in range(seats - 1):
            room = self.send("bot", host)
        return host, room

    def test_only_with_armada_at_four_or_six(self):
        host = self.register("Host")
        for options in (dict(capacity=4), dict(capacity=5, expansions=["armada"]), dict(expansions=["armada"])):
            self.assertIn("Teams need", self.send("create", host, teams=True, **options)["error"])
        room = self.send("create", host, capacity=4, expansions=["armada"])
        self.assertFalse(room["teams"])
        self.code = room["code"]
        self.assertTrue(self.send("settings", host, capacity=4, expansions=["armada"], teams=True)["teams"])
        for _ in range(2):
            self.send("bot", host)
        self.assertEqual(self.send("start", host)["error"], "Teams need 4 or 6 players.")

    def test_partners_chat_in_private(self):
        host = self.register("Host")
        self.code = self.send("create", host, capacity=4, mode="random", sides="A", expansions=["armada"], teams=True)["code"]
        seats = {"Host": host, **{name: self.register(name) for name in ("Ann", "Ben", "Cleo")}}
        for name in ("Ann", "Ben", "Cleo"):
            self.send("join", seats[name])
            self.send("ready", seats[name], ready=True)
        self.assertIn("error", self.send("chat", host, team=True, message="too early"))
        started = self.send("start", host)
        self.assertNotIn("error", started)
        seats = [seats[p["name"]] for p in started["players"]]
        self.send("chat", seats[2], team=True, message="war?")
        said = [[m["body"] for m in self.send("chat", who, team=True)["messages"]] for who in seats]
        self.assertEqual(said, [[], [], ["war?"], ["war?"]])
        self.assertEqual(self.send("chat", seats[0])["messages"], [])
        stranger = self.register("Stranger")
        self.assertIn("error", self.send("chat", stranger, team=True))
        with rooms.accounts.database(rooms.DATA) as db:
            rooms.erase_room(rooms.DATA / (self.code + ".json"), db)
            self.assertEqual(db.execute("SELECT count(*) FROM messages").fetchone()[0], 0)

    def test_seats_move_as_teams(self):
        host, room = self.lobby(6)
        names = [p["name"] for p in room["players"]]
        moved = self.send("up", host, seat=2, name=names[2])
        names[1:3] = names[2], names[1]
        self.assertEqual([p["name"] for p in moved["players"]], names)
        self.assertIn("error", self.send("up", host, seat=1, name=names[1]))
        started = [p["name"] for p in self.send("start", host)["players"]]
        pairs = lambda n: {frozenset(n[k:k + 2]) for k in (0, 2, 4)}
        self.assertEqual((started[:2], pairs(started)), (names[:2], pairs(names)))


# Inheriting the helpers would also run every room test a second time.
for name in [n for n in dir(Room) if n.startswith("test_")]:
    setattr(Rooms, name, None)
del Room


if __name__ == "__main__":
    unittest.main()
