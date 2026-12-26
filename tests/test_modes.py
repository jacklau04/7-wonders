"""House rules, games over several days and the review after a game."""

import hashlib
import json
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from seven_wonders import accounts, review, server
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
        told = []
        with patch.object(review, "GAMES", dict(bots=4, network=2)):
            found = review.study(room, 0, lambda r: told.append(json.loads(json.dumps(r))))
        self.assertEqual(json.dumps(room), before)
        self.assertEqual(found["total"], sum("0" in s["moves"] for s in room["log"]))
        self.assertLessEqual(len(found["turns"]), found["of"])
        self.assertEqual([r["checked"] for r in told], list(range(found["of"] + 1)))
        self.assertEqual([r["done"] for r in told], [False] * found["of"] + [True])
        for c in found["turns"]:
            self.assertIn(c["chose"]["name"], c["hand"])
            self.assertIn(c["other"]["name"], c["hand"])
            self.assertGreaterEqual(abs(c["gain"]), review.POINTS)

    def test_a_turn_counts_only_when_both_ways_of_playing_agree(self):
        self.assertEqual(review.verdict([(6, 1), (4, 1)]), 4)
        self.assertEqual(review.verdict([(-6, 1), (-4, 1)]), -4)
        for results in ([(6, 1), (-4, 1)], [(6, 1), (4, 3)], [(6, 1), (1, 0)]):
            self.assertEqual(review.verdict(results), 0)

    def test_a_playout_keeps_the_past_and_deals_later_ages_anew(self):
        room, t = finished(seed=4)
        k = 3
        one, two, again = (review.Playout(room, room["log"][:k], room["log"][k], "bots", seed) for seed in (1, 2, 1))
        self.assertEqual(one.log[:k + 1], room["log"][:k + 1])
        self.assertEqual(one.env.decks[1], t.env.decks[1])
        self.assertNotEqual(one.env.decks[2], two.env.decks[2])
        self.assertEqual((one.log, one.lead(0)), (again.log, again.lead(0)))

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

    def test_games_of_the_former_campaign_and_challenge_can_still_be_played(self):
        for extra in (dict(daily=dict(day="2026-12-25", seed=7)), dict(campaign=dict(chapter=1), purse=3)):
            view = self.send("practice", capacity=3)
            path = server.DATA / f"{view['code']}.json"
            path.write_text(json.dumps(json.loads(path.read_text()) | extra))
            server.games.clear()
            view = self.finish(self.send("sync", code=view["code"], version=None))
            self.assertEqual(view["phase"], "finished")
            again = self.send("rematch", code=view["code"])
            self.assertEqual((again["phase"], again["opening"][0]), ("playing", again["opening"][1]))
            self.assertIn("error", self.send("daily"))

    def test_another_try_starts_at_your_choice_and_changes_nothing_else(self):
        view = self.finish(self.send("practice", capacity=3))
        code = view["code"]
        saved = (server.DATA / f"{code}.json").read_text()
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

    def test_the_review_runs_beside_the_server_and_keeps_its_result(self):
        view = self.finish(self.send("practice", capacity=3, variants=["ambitions"]))
        code = view["code"]
        self.assertTrue(view["reviewable"])
        self.assertFalse(self.send("costly", code=code)["costly"]["done"])
        self.assertEqual(len(server.checking), 1)
        path = next(iter(server.checking))
        end = time.time() + 60
        while not path.is_file() and time.time() < end:
            time.sleep(0.1)
        self.assertEqual(self.send("costly", code=code)["costly"]["total"], 18)
        self.assertIn("error", self.send("costly", "Ben", code=code))
        server.checking[path].kill()
        server.checking.pop(path).wait()
        path.write_text(json.dumps(dict(done=True, turns=[])))
        self.assertEqual(self.send("costly", code=code)["costly"], dict(done=True, turns=[]))
        self.assertFalse(server.checking)
        self.assertTrue(self.send("sync", code=code, version=None)["choices_started"])

    def test_the_review_points_at_turns_at_once_and_only_for_that_player(self):
        view = self.finish(self.send("practice", capacity=3))
        code = view["code"]
        found = self.send("hints", code=code)["hints"]
        self.assertEqual(found["total"], 18)
        self.assertLessEqual(len(found["turns"]), 3)
        for turn in found["turns"]:
            self.assertNotEqual(turn["chose"], turn["other"])
            self.assertIn(turn["chose"]["name"], turn["hand"])
            self.assertLessEqual({"cities", "age", "turn", "war", "outlook"}, set(turn["seen"]))
        self.assertEqual(self.send("hints", code=code)["hints"], found)
        self.assertIn("error", self.send("hints", "Ben", code=code))
        habits = view["habits"]
        self.assertEqual(sum(h["trade"] for h in habits), 0)
        self.assertEqual([h["sold"] for h in habits],
                         [sum(m["kind"] == "discard" and m["seat"] == i for e in view["journal"] for m in e["moves"]) for i in range(3)])
        for seat, coins, city in zip(habits, view["opening"], view["cities"]):
            self.assertEqual(sum(seat["ages"]) + coins // 3, city["score_breakdown"]["total"])
        mine = self.send("played")["played"]
        self.assertEqual({k: mine[0][k] for k in habits[0]}, habits[0])
        self.assertEqual(self.send("played", "Ben")["played"], [])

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

    def test_games_with_house_rules_count_only_under_all_games(self):
        code = self.send("create", capacity=3, bots=2, mode="random", sides="A", variants=["quick"])["code"]
        view = self.finish(self.send("sync", code=code, version=None))
        self.assertEqual(view["phase"], "finished")
        listing = self.send("directory")
        self.assertEqual((listing["ranked_leaders"], len(listing["records"])), (dict(base=[], all=[]), 1))
        before, after = listing["records"][0]["rating"]
        self.assertEqual((before, after), (1500, listing["leaders"][0]["rating"]))
        self.assertEqual([r and r[0] for r in view["ratings"]].count(1500), 1)

    def test_a_siege_and_practice_have_no_rating(self):
        scores = [dict(name=n, uid=n, vp=vp, won=False) for n, vp in (("A", 40), ("B", 30))]
        room = dict(created=1, expansions=["base", *server.EXPANSIONS], results=[dict(scores=scores, ended=5, unranked=True)])
        self.assertEqual(server.counted(room, 0), [])
        scores[0]["won"] = True
        self.assertEqual((len(server.counted(room, 0)), server.counted(room, 0, "all"), server.counted(room, 5)), (1, [], []))
        self.assertEqual(server.counted(dict(room, solo=True), 0), [])

    def test_every_game_counts_and_ranked_games_count_twice(self):
        wanted = dict(capacity=3, bots=2, mode="random", sides="A", expansions=["leaders"], variants=["ambitions"], seating="fixed")
        finals = {}
        for ranked in (None, "base", "all"):
            code = self.send("create", ranked=ranked, title="Mine", pace="days", **wanted)["code"]
            path = server.DATA / f"{code}.json"
            room = json.loads(path.read_text())
            self.assertEqual({k: room[k] for k in server.RANKED} == server.RANKED, ranked is not None)
            self.assertEqual(room["expansions"], server.RANKED_MODES.get(ranked, ["base", "leaders"]))
            self.assertEqual((room["title"], room["capacity"], room["pace"]), ("Mine", 3, "days"))
            view = self.send("sync", code=code, version=None)
            if ranked:
                view = self.send("seat", code=code, wonder=view["offer"][0])
                view = self.send("side", code=code, round=1, wonder=view["players"][view["me"]]["wonder"], side="A")
            view = self.finish(view)
            self.assertEqual((view["phase"], view["ranked"]), ("finished", ranked))
            finals[code] = ranked
            listing = self.send("directory")
            self.assertEqual(sum(r["games"] for r in listing["leaders"]), len(finals))
            self.assertEqual({k: sum(r["games"] for r in rows) for k, rows in listing["ranked_leaders"].items()}, {k: int(k in finals.values()) for k in ("base", "all")})
        self.assertEqual({r["code"]: r["ranked"] for r in self.send("directory")["records"]}, finals)

    def test_finished_games_keep_their_kind_when_the_room_changes(self):
        old = dict(created=1, expansions=["base", *server.EXPANSIONS], results=[dict(scores=[dict(name=n, uid=n, vp=1, won=n == "A") for n in "AB"], ended=5, round=1)])
        for change in (dict(ranked=False), dict(ranked=True, expansions=["base"]), dict(ranked=False, variants=["quick"])):
            room = json.loads(json.dumps(old))
            server.keep_rules(room)
            room.update(change)
            server.keep_rules(room)
            self.assertEqual([len(server.counted(room, 0, mode)) for mode in (None, "base", "all")], [1, 0, 1])
            self.assertEqual((server.counted(room, 0)[0]["expansions"], server.counted(room, 0)[0]["variants"]), (list(server.EXPANSIONS), []))

    def test_scores_above_the_reference_raise_a_rating(self):
        """Two people who only play each other still find their level from their points."""
        def rated(points, **more):
            scores = [dict(name=str(i), uid=i, vp=points, coins=i, won=i == 1) for i in range(3)]
            *_, (_, _, ratings, _) = server.elo([dict(scores=scores, ended=k, expansions=[], **more) for k in range(20)])
            return sum(ratings) / 3
        self.assertGreater(rated(70), rated(50) + 50)
        self.assertGreater(rated(50), rated(30) + 50)
        self.assertAlmostEqual(rated(70, variants=["quick"]), 1500, 6)

    def test_reference_scores_belong_to_the_expert(self):
        saved = json.loads((server.WEB / "benchmark.json").read_text())
        network = hashlib.sha256(server.arena.neural.WEIGHTS.read_bytes()).hexdigest()
        self.assertEqual(saved["network"], network, "The Expert changed. Run python3 -S tools/benchmark.py.")
        for expansions, kind in (([], "base"), (server.EXPANSIONS, "all")):
            for level, (average, *_) in saved[kind]["levels"].items():
                self.assertLess(abs(server.expected_points(expansions, 5, server.BOT_RATINGS["bot " + level]) - average), 9)

    def test_an_account_says_who_plays_with_it(self):
        self.assertFalse(self.send("directory")["agent"])
        name = self.send("directory")["name"]
        self.assertTrue(self.send("profile", name=name, avatar=1, agent=True)["agent"])
        self.assertTrue(self.send("profile", name=name, avatar=2)["agent"])  # older programs leave it out

    def test_a_ranked_room_keeps_its_rules_until_the_host_makes_it_normal(self):
        code = self.send("create", ranked=True, capacity=4)["code"]
        room = lambda: json.loads((server.DATA / f"{code}.json").read_text())
        self.send("settings", code=code, ranked=True, capacity=5, expansions=[], variants=["quick"], mode="pick")
        self.assertEqual({k: room()[k] for k in server.RANKED}, server.RANKED)
        self.assertEqual(room()["capacity"], 5)
        view = self.send("settings", code=code, capacity=5, expansions=[], variants=["quick"], mode="pick")
        self.assertEqual((view["ranked"], room()["variants"]), (None, ["quick"]))

    def test_older_rooms_count_as_they_did(self):
        self.assertTrue(server.is_ranked({}))
        self.assertFalse(server.is_ranked(dict(variants=["quick"])))
        self.assertFalse(server.is_ranked(dict(solo=True)))
        self.assertFalse(server.is_ranked(dict(ranked=True, solo=True)))
        # Then every mix of expansions was ranked. A game counts for the mode it matches.
        for expansions, mode in ((["base"], "base"), (["base", *reversed(server.EXPANSIONS)], "all"), (["base", "leaders"], None)):
            self.assertEqual(server.mode_of(dict(expansions=expansions), {}), mode)
        self.assertIsNone(server.mode_of(dict(expansions=["base"]), dict(unranked=True)))

    def test_house_rules_that_do_not_fit_are_refused(self):
        for wrong in (
            dict(variants=["quick"], expansions=["edifice"]),
            dict(variants=["siege"], expansions=["cities"]),
            dict(variants=["siege"], expansions=["armada"]),
        ):
            self.assertIn("error", self.send("create", capacity=4, mode="random", **wrong))


if __name__ == "__main__":
    unittest.main()
