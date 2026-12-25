"""House rules, the daily challenge, the campaign, games over several days and the review after a game."""

import json
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from seven_wonders import accounts, campaign, review, server
from seven_wonders.engine.rules.variants import AMBITION_POINTS, AMBITIONS, CLASHES
from seven_wonders.table import Table


def table(variants=(), seats=4, seed=1, expansions=("base",), **more):
    room = dict(
        players=[dict(name=str(i), bot=True, strategy="adaptive", wonder="", side="A") for i in range(seats)],
        seed=seed, expansions=list(expansions), log=[], pending={}, rules_revision=6, variants=list(variants), **more,
    )
    return room, Table(room)


def finished(*args, **kw):
    room, t = table(*args, **kw)
    t.resolve(room)
    return room, t


class HouseRules(unittest.TestCase):
    def test_the_page_knows_which_expansions_a_rule_excludes(self):
        source = (Path(__file__).parents[1] / "web/js/modes.js").read_text()
        clash = re.search(r"const clash = (\{.*?\});", source)[1]
        self.assertEqual(json.loads(re.sub(r"(\w+):", r'"\1":', clash)), {k: list(v) for k, v in CLASHES.items()})

    def test_a_plain_game_is_untouched(self):
        _, t = finished()
        self.assertNotIn("ambitions", t.env.game.score(0).as_dict())
        view = t.view(0, {})
        self.assertEqual((view["last_age"], view["ambition"], view["decrees"], view["siege"]), (3, None, [], None))

    def test_quick_ends_after_the_second_age(self):
        _, t = finished(["quick"])
        self.assertEqual((t.done, t.env.game.age, len(t.env.game.conflicts)), (True, 2, 2))

    def test_an_ambition_is_secret_and_scores_at_the_end(self):
        for seed in range(6):
            room, t = table(["ambitions"], seed=seed)
            view = t.view(1, {})
            self.assertIn(view["ambition"]["name"], [a[0] for a in AMBITIONS.values()])
            self.assertIsNone(view["ambitions"])
            self.assertIsNone(t.public_view(1, {})["ambition"])
            self.assertEqual(t.env.game.score(1).ambitions, 0)
            t.resolve(room)
            for i, goal in enumerate(t.view(0, {})["ambitions"]):
                self.assertEqual(t.env.game.score(i).ambitions, AMBITION_POINTS * goal["met"])
            self.assertEqual(t.journal[-1]["points"], [t.env.game.score(i).total for i in range(4)])

    def test_everyone_has_a_different_goal_at_a_full_table(self):
        _, t = table(["ambitions"], seats=7)
        self.assertEqual(len(set(t.env.game.goals)), 7)

    def test_decrees_are_known_one_age_ahead(self):
        _, t = table(["decrees"])
        self.assertEqual([d["age"] for d in t.view(0, {})["decrees"]], [2])
        self.assertEqual(sorted(t.env.game.decrees), [2, 3])

    def test_what_each_decree_does(self):
        def with_decree(key):
            room, t = table(["decrees"], seed=3)
            t.env.game.decrees = {2: key, 3: key}
            return room, t

        room, t = with_decree("harvest")
        t.resolve(room)
        grants = [c.get("income", 0) for e in t.journal for c in e["changes"] if e["age"] == 1 and e["turn"] == 6]
        self.assertGreaterEqual(sum(grants), 16)
        room, t = with_decree("truce")
        t.resolve(room)
        self.assertTrue(all(v > 0 for c in t.env.game.conflicts if c["age"] > 1 for tokens in c["tokens"] for v in tokens))
        room, t = with_decree("glory")
        t.resolve(room)
        won = {v for c in t.env.game.conflicts for tokens in c["tokens"] for v in tokens if v > 0}
        self.assertLessEqual(won, {1, 5, 7})
        game = with_decree("festival")[1].env.game
        game.age = 2
        self.assertEqual([game._decree_bonus(c) for c in ("blue", "red", None)], [2, 0, 0])
        game.decrees[2] = "builders"
        self.assertEqual([game._decree_bonus(c) for c in ("blue", None)], [0, 3])

    def test_the_siege_replaces_conflicts_and_counts_neighbors(self):
        _, t = finished(["siege"], seed=2)
        game = t.env.game
        self.assertEqual((game.conflicts, [s["age"] for s in game.sieges]), ([], [1, 2, 3]))
        self.assertTrue(all(len(p.tokens) == 3 for p in game.players))
        fallen = sum(s["held"].count(False) for s in game.sieges)
        self.assertEqual(game.walls, max(0, 6 - fallen))
        self.assertEqual(game.siege_won(), game.walls > 0)

    def test_saved_games_with_house_rules_open_again(self):
        for variants in (["quick", "ambitions", "decrees"], ["siege", "decrees"], ["ambitions", "decrees", "siege"]):
            room, t = finished(variants, seed=9, expansions=("base", "leaders"), purse=3)
            again = Table(json.loads(json.dumps(room)))
            self.assertTrue(again.done)
            self.assertEqual(again.view(0, {}), t.view(0, {}))

    def test_every_character_plays_whole_games(self):
        for level in ("warlord", "merchant", "scholar"):
            room, _ = table(expansions=("base", "leaders", "cities"))
            for p in room["players"]:
                p["strategy"] = level
            t = Table(room)
            t.resolve(room)
            self.assertTrue(t.done)


class Review(unittest.TestCase):
    def test_it_finds_choices_and_leaves_the_game_alone(self):
        room, t = finished(seed=4)
        room["players"][0]["bot"] = False
        before = json.dumps(room)
        found = review.costly_choices(room, 0)
        self.assertEqual(json.dumps(room), before)
        self.assertEqual(found["total"], sum("0" in s["moves"] for s in room["log"]))
        self.assertLessEqual(len(found["choices"]), 3)
        for c in found["choices"]:
            self.assertIn(c["chose"]["name"], c["hand"])
            self.assertIn(c["better"]["name"], c["hand"])
            self.assertGreater(c["better"]["share"], c["chose"]["share"])

    def test_the_coach_names_a_card_once(self):
        for seed in range(12):
            room, _ = table(seed=seed)
            room["players"][0].update(wonder="The Statue of Zeus in Olympia", bot=False)
            t = Table(room)
            while not t.done:
                moves = t.coach(0)["moves"]
                labels = [(t.options(0)[m["index"]][1]["name"], t.options(0)[m["index"]][1]["cost"], t.options(0)[m["index"]][1]["kind"] == "wonder") for m in moves]
                self.assertEqual(len(labels), len(set(labels)))
                room["pending"] = {str(i): t.options(i)[0][1]["index"] for i in t.env.acting if i == 0}
                t.resolve(room)


class Rooms(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        change = patch.object(server, "DATA", Path(folder.name))
        change.start()
        self.addCleanup(change.stop)
        server.games.clear()
        server.seen.clear()
        self.keys = {n: server.api(dict(op="register", name=n, password="long enough"))["_cookie"] for n in ("Ada", "Ben")}

    def send(self, op, who="Ada", **q):
        try:
            return server.api(dict(op=op, **q), self.keys[who])
        except ValueError as e:  # the web handler answers with the message
            return dict(error=str(e))

    def finish(self, view, who="Ada"):
        while view["phase"] == "playing":
            view = self.send("pick", who, code=view["code"], round=view["round"], step=view["step"], index=0)
            self.assertNotIn("error", view)
        return view

    def test_everyone_gets_the_same_daily_deal_once(self):
        ada, ben = self.send("daily"), self.send("daily", "Ben")
        self.assertEqual((ada["hand"], ada["cities"][0]["wonder"]), (ben["hand"], ben["cities"][0]["wonder"]))
        self.assertNotEqual(ada["code"], ben["code"])
        self.assertNotIn("coach", ada)
        self.assertNotIn("suggestion", ada)
        self.assertNotIn("seed", json.dumps(ada))
        self.assertEqual(self.send("daily")["code"], ada["code"])
        done = self.finish(ada)
        self.assertIn("one attempt", self.send("rematch", code=ada["code"])["error"])
        board = self.send("directory", "Ben")["daily"]
        self.assertEqual([p["name"] for p in board["done"]], ["Ada"])
        self.assertEqual(board["mine"]["status"], "playing")
        self.assertEqual(board["done"][0]["vp"], done["cities"][0]["score_breakdown"]["total"])
        self.assertEqual(self.send("directory")["leaders"], [])

    def test_leaving_the_daily_challenge_uses_the_attempt(self):
        code = self.send("daily")["code"]
        self.send("leave", code=code)
        self.assertIn("error", self.send("daily"))
        self.assertEqual(self.send("directory")["daily"]["mine"]["status"], "closed")

    def test_the_campaign_goes_on_or_tries_again(self):
        view = self.send("campaign")
        self.assertEqual((view["campaign"]["number"], view["variants"], len(view["players"])), (1, ["quick"], 3))
        self.assertEqual(self.send("campaign")["code"], view["code"])
        view = self.finish(view)
        self.assertIn("error", self.send("rematch", code=view["code"]))
        for passed, number, purse in ((False, 1, 0), (True, 2, 3), (True, 3, 3), (True, 4, 3), (True, 5, 3)):
            told = campaign.describe
            with patch.object(campaign, "describe", lambda *a: dict(told(*a), passed=passed, reward=3)):
                view = self.send("chapter", code=view["code"])
            self.assertEqual((view["campaign"]["number"], view["campaign"]["purse"]), (number, purse))
            self.assertEqual(len(view["players"]), 1 + len(campaign.CHAPTERS[number - 1]["bots"]))
            view = self.finish(view)
        with patch.object(campaign, "describe", lambda *a: dict(passed=True, last=True, reward=0)):
            self.assertEqual(self.send("chapter", code=view["code"]), dict(left=True))
        self.assertEqual(self.send("campaign")["campaign"]["number"], 1)

    def test_another_try_starts_at_your_choice_and_changes_nothing_else(self):
        view = self.finish(self.send("practice", capacity=3))
        code = view["code"]
        saved = (server.DATA / f"{code}.json").read_text()
        costly = self.send("costly", code=code)["costly"]
        self.assertEqual(costly["total"], 18)
        step = 7
        again = self.send("branch", code=code, step=step)
        self.assertEqual((again["step"], again["solo"], again["phase"]), (step, True, "playing"))
        self.assertNotEqual(again["code"], code)
        self.assertEqual((server.DATA / f"{code}.json").read_text(), saved)
        self.assertIn("error", self.send("branch", "Ben", code=code, step=step))
        self.assertIn("error", self.send("branch", code=code, step=999))
        self.assertIn("error", self.send("branch", code=again["code"], step=0))
        self.assertEqual(self.finish(again)["phase"], "finished")

    def test_another_try_keeps_an_uploaded_network(self):
        code = self.finish(self.send("practice", capacity=3))["code"]
        path = server.DATA / f"{code}.json"
        room = json.loads(path.read_text())
        room["players"][1].update(strategy="neural", network=7)
        path.write_text(json.dumps(room))
        again = self.send("branch", code=code, step=7)["code"]
        seats = json.loads((server.DATA / f"{again}.json").read_text())["players"]
        self.assertEqual([p.get("network") for p in seats], [None, 7, None])

    def test_the_review_follows_the_expert_setting(self):
        code = self.finish(self.send("practice", capacity=3))["code"]
        with patch.object(server, "EXPERT_BOT", "999"):
            self.assertIn("not open to everyone", self.send("costly", code=code)["error"])

    def test_a_game_over_days_waits_for_its_players(self):
        code = self.send("create", capacity=3, bots=1, mode="random", sides="A", pace="days", seating="fixed")["code"]
        self.send("join", "Ben", code=code)
        self.send("ready", "Ben", code=code, ready=True)
        view = self.send("start", code=code)
        self.assertGreater(view["deadline"], time.time() + 80000)
        turns = lambda who: next(r["turn"] for r in self.send("directory", who)["rooms"] if r["code"] == code)
        self.assertTrue(turns("Ada") and turns("Ben"))
        self.send("pick", code=code, round=1, step=0, index=0)
        self.assertEqual((turns("Ada"), turns("Ben")), (False, True))
        for key in list(server.seen):
            server.seen[key] = time.time() - 4000
        server.seen[code, 1] = time.time()
        self.assertFalse(any(p.get("away") for p in self.send("sync", code=code, version=None)["players"]))
        path = server.DATA / f"{code}.json"
        room = json.loads(path.read_text())
        room["deadline"] = time.time() - 1
        path.write_text(json.dumps(room))
        self.assertEqual(self.send("sync", code=code, version=None)["step"], 1)

    def test_games_with_house_rules_do_not_move_the_ratings(self):
        code = self.send("create", capacity=3, bots=2, mode="random", sides="A", variants=["quick"])["code"]
        view = self.finish(self.send("sync", code=code, version=None))
        self.assertEqual(view["phase"], "finished")
        listing = self.send("directory")
        self.assertEqual((listing["leaders"], len(listing["records"])), ([], 1))

    def test_house_rules_that_do_not_fit_are_refused(self):
        for wrong in (
            dict(variants=["quick"], expansions=["edifice"]),
            dict(variants=["siege"], expansions=["cities"]),
            dict(variants=["siege"], expansions=["armada"]),
        ):
            self.assertIn("error", self.send("create", capacity=4, mode="random", **wrong))


if __name__ == "__main__":
    unittest.main()
