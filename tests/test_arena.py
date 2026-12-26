"""Networks that people send: what is accepted, how they play, and how they are rated."""
import http.client
import json
import math
import random
import struct
import subprocess
import sys
import unittest
from array import array
from itertools import combinations
from unittest import mock

import test_game
from test_game import server
from seven_wonders import accounts, agents, arena, expert


def network(seed=0, hidden=4):
    """A small network with random numbers."""
    mark, inputs, _, outputs = arena.shape()
    rng = random.Random(seed)
    numbers = array("f", (rng.gauss(0, 0.1) for _ in range((arena.size(inputs, hidden, outputs) - 16) // 4)))
    return struct.pack("<4i", mark, inputs, hidden, outputs) + numbers.tobytes()


class Arena(unittest.TestCase):
    setUp, tearDown = test_game.FamilyRoom.setUp, test_game.FamilyRoom.tearDown
    send, register = test_game.FamilyRoom.send, test_game.FamilyRoom.register

    def ask(self, op, token, **data):
        try:
            return server.api(dict(op=op, **data), token.partition("=")[2])
        except ValueError as error:
            return dict(error=str(error))

    def submit(self, token, name, data):
        try:
            return server.receive_network(token.partition("=")[2], name, data)
        except ValueError as error:
            return dict(error=str(error))

    def row(self, token, name):
        return next(n for n in self.ask("arena", token)["arena"]["networks"] if n["name"] == name)

    def test_only_complete_networks_of_this_version(self):
        ann = self.register("Ann")
        good = network()
        head = struct.unpack_from("<4i", good)
        wide = struct.pack("<4i", *head[:2], arena.WIDEST + 1, head[3]) + good[16:]
        old = struct.pack("<4i", head[0], head[1] - 1, *head[2:]) + good[16:]
        broken = good[:-4] + struct.pack("<f", float("nan"))
        for data, reason in ((b"PK", "not a network"), (b"x" * 5000, "not a network"), (old, "another version"), (wide, "wide"),
                             (good[:-4], "incomplete"), (good + b"\0" * 4, "incomplete"), (broken, "not finite"), (expert.WEIGHTS.read_bytes(), "Expert bot itself")):
            self.assertIn(reason, self.submit(ann, "Mine", data)["error"])
        for name in ("", "x", "a" * 25, "<b>hi</b>", "expert BOT"):
            self.assertIn("error", self.submit(ann, name, good), name)
        self.assertTrue(self.submit("cookie=wrong", "Mine", good)["signedOut"])
        self.assertFalse((server.DATA / "networks").exists())
        self.assertEqual(expert.Network().first_bias, arena.load(expert.WEIGHTS).first_bias)
        self.assertEqual(arena.inspect(expert.WEIGHTS.read_bytes()), 256)

    def test_a_network_that_started_from_the_expert(self):
        ann, data = self.register("Ann"), expert.WEIGHTS.read_bytes()
        numbers, rng = array("f", data[16:]), random.Random(1)
        self.submit(ann, "Further", data[:16] + array("f", (x * rng.gauss(1, 0.05) for x in numbers)).tobytes())
        self.submit(ann, "Own", data[:16] + array("f", (rng.gauss(0, 0.05) for _ in numbers)).tobytes())
        self.submit(ann, "Zeros", data[:16] + bytes(len(data) - 16))
        self.assertEqual([self.row(ann, n)["expert"] for n in ("Further", "Own", "Zeros")], [True, False, False])

    def test_an_older_database_gets_the_new_column(self):
        with accounts.database(server.DATA) as db:
            db.execute("ALTER TABLE networks DROP COLUMN expert")
            db.execute("PRAGMA user_version = 4")
        for _ in range(2):
            with accounts.database(server.DATA) as db:
                self.assertEqual(db.execute("SELECT count(*), max(expert) FROM networks").fetchone()[:], (3, 0))

    def test_sending_and_withdrawing(self):
        ann, ben = self.register("Ann"), self.register("Ben")
        numbers = [self.submit(ann, f"Net {k}", network(k))["sent"] for k in range(arena.EACH)]
        self.assertIn("Withdraw one", self.submit(ann, "More", network(9))["error"])
        self.assertIn("already here", self.submit(ben, "Copy", network(0))["error"])
        self.assertIn("has that name", self.submit(ben, "net 0", network(9))["error"])
        self.assertIn("not yours", self.ask("withdraw", ben, id=numbers[0])["error"])
        for wrong in (-1, "1", None, True, 999):
            self.assertIn("error", self.ask("withdraw", ben, id=wrong))
        file = arena.weights(server.DATA, numbers[0])
        self.assertTrue(file.is_file())
        names = [n["name"] for n in self.ask("withdraw", ann, id=numbers[0])["arena"]["networks"]]
        self.assertNotIn("Net 0", names)
        self.assertFalse(file.exists())
        self.assertIn("Someone else", self.submit(ben, "Copy", network(0))["error"])
        # The same file comes back with its results.
        self.assertEqual(self.submit(ann, "Again", network(0))["sent"], numbers[0])
        self.assertTrue(self.row(ann, "Again")["mine"])
        self.assertFalse(self.row(ben, "Again")["mine"])
        with accounts.database(server.DATA) as db:
            db.execute("UPDATE networks SET active=0 WHERE uid IS NOT NULL")
            db.execute("UPDATE networks SET uid=(SELECT uid FROM networks WHERE id=?) WHERE id>0", (numbers[0],))
        for k in range(20, 20 + arena.SENT_A_DAY - arena.EACH):
            number = self.submit(ann, "Daily", network(k))["sent"]
            self.ask("withdraw", ann, id=number)
        self.assertIn("a day", self.submit(ann, "Daily", network(99))["error"])

    def test_they_play_and_are_rated(self):
        ann = self.register("Ann")
        self.submit(ann, "Chance", network(1))
        self.submit(ann, "Luck", network(2))
        self.assertTrue(arena.waiting(server.DATA))
        self.assertIsNone(self.row(ann, "Chance")["rating"])
        self.assertEqual(arena.play_batch(server.DATA, 4, seed=5), 4)
        rows = {n["name"]: n for n in self.ask("arena", ann)["arena"]["networks"]}
        self.assertEqual(rows["Expert bot"]["rating"], arena.ANCHOR)
        for name in ("Chance", "Luck"):
            self.assertGreaterEqual(rows[name]["games"], 2)
            self.assertLess(rows[name]["rating"], arena.ANCHOR)
            self.assertLess(rows[name]["ahead"], 50)
            self.assertGreater(rows[name]["margin"], 100)
        # Anyone can look at a network and watch its games.
        about = self.ask("network", ann, id=rows["Chance"]["id"])["network"]
        self.assertEqual(sum(n["games"] for n in about["against"] if n["name"] == "Expert bot"), rows["Chance"]["games"])
        self.assertEqual(len(about["matches"]), rows["Chance"]["games"])
        for group in (("base", "some", "all"), ("few", "many")):
            self.assertEqual(sum(about["kinds"][k]["games"] for k in group if k in about["kinds"]), rows["Chance"]["games"])
        # An older server's games are counted in the same way.
        with accounts.database(server.DATA) as db:
            counted = [tuple(r) for r in db.execute("SELECT * FROM network_kinds ORDER BY id, kind")]
            db.execute("DROP TABLE network_kinds")
            db.execute("PRAGMA user_version = 5")
        for _ in range(2):
            with accounts.database(server.DATA) as db:
                self.assertEqual([tuple(r) for r in db.execute("SELECT * FROM network_kinds ORDER BY id, kind")], counted)
        for match in self.ask("arena", ann)["arena"]["matches"]:
            review = self.ask("match", ann, id=match["id"])["review"]
            points = {p["name"]: c["score_breakdown"]["total"] for p, c in zip(review["players"], review["cities"])}
            self.assertEqual(points, {s["name"]: s["points"] for s in match["seats"]})
            self.assertEqual((match["seats"][0]["place"], review["me"]), (1, -1))
            self.assertTrue(review["journal"])
        for op in ("network", "match"):
            for wrong in (999, "1", None, True):
                self.assertIn("no longer here", self.ask(op, ann, id=wrong)["error"])
        self.assertTrue(server.api(dict(op="match", id=1), "")["signedOut"])
        with accounts.database(server.DATA) as db:
            db.execute("UPDATE networks SET games=? WHERE id>0", (arena.GAMES,))
        self.assertFalse(arena.waiting(server.DATA))
        self.assertEqual(arena.play_batch(server.DATA), 0)

    def enter(self, token, name="Astra", **data):
        return self.ask("agent", token, **(data or dict(name=name)))

    def ranked(self, word, moves=400):
        """An agent plays its ranked game with the first legal move."""
        game = agents.ranked(server, {"pass": word}, "")
        for _ in range(moves):
            if game["phase"] == "finished":
                break
            game = agents.move(server, dict(key=game["key"], turn=game["turn"], choice=1, wait=0)) | dict(key=game["key"], room=game["room"])
        return game

    def test_an_agent_plays_ranked_games(self):
        ann, ben = self.register("Ann"), self.register("Ben")
        word = self.enter(ann)["pass"]
        with accounts.database(server.DATA) as db:
            self.assertNotIn(word, str([tuple(r) for r in db.execute("SELECT * FROM networks")]))
        self.assertFalse(arena.waiting(server.DATA))  # the server cannot play for an agent
        self.assertEqual(arena.play_batch(server.DATA), 0)
        with self.assertRaisesRegex(ValueError, "pass does not work"):
            agents.ranked(server, {"pass": "wrong"}, "")
        first = self.ranked(word, moves=1)
        # The same game goes on until it is over, and it cannot be left.
        again = agents.ranked(server, {"pass": word}, "")
        self.assertEqual((again["room"], again["key"]), (first["room"], first["key"]))
        with self.assertRaisesRegex(ValueError, "cannot be left"):
            agents.leave(server, dict(key=first["key"]))
        self.assertIsNone(self.row(ben, "Astra")["rating"])
        self.assertEqual(self.ranked(word)["phase"], "finished")
        row = self.row(ann, "Astra")
        self.assertEqual((row["games"], row["agent"], row["mine"], row["placed"]), (1, True, True, False))
        about = self.ask("network", ben, id=row["id"])["network"]
        self.assertIn("Expert bot", [n["name"] for n in about["against"]])
        self.assertEqual(self.ask("match", ben, id=about["matches"][0]["id"])["review"]["me"], -1)
        self.assertNotEqual(self.ranked(word, moves=0)["room"], first["room"])
        self.assertEqual(server.directory(dict(name="Ann", admin=False, id=1), {})["leaders"], [])

    def test_an_abandoned_ranked_game_is_a_loss(self):
        ann = self.register("Ann")
        self.submit(ann, "Chance", network(1))
        game = self.ranked(self.enter(ann)["pass"], moves=3)
        path = server.DATA / f"{game['room']}.json"
        with mock.patch.object(server, "AGENT_TABLES_KEPT", -1):
            server.erase_old_agent_tables()
        self.assertFalse(path.exists())
        row = self.row(ann, "Astra")
        self.assertEqual((row["games"], row["ahead"]), (1, 0))
        self.assertLess(row["rating"], arena.ANCHOR)
        self.assertEqual(self.row(ann, "Expert bot")["games"], 0)  # the others did not finish a game

    def test_agents_and_their_passes(self):
        ann, ben = self.register("Ann"), self.register("Ben")
        first = self.enter(ann)
        number = self.row(ann, "Astra")["id"]
        self.assertIn("has that name", self.enter(ben, "astra")["error"])
        self.assertIn("has that name", self.submit(ben, "Astra", network())["error"])
        for name in ("", "x", "a" * 21, "<b>", "expert BOT"):
            self.assertIn("error", self.enter(ann, name))
        self.assertIn("not yours", self.enter(ben, id=number)["error"])
        for wrong in (None, "1", True, -1, 99):
            self.assertIn("error", self.enter(ann, id=wrong))
        self.assertIn("no longer here", self.ask("practice", ann, network=number, capacity=3, expansions=[])["error"])
        second = self.enter(ann, id=number)["pass"]
        with self.assertRaisesRegex(ValueError, "pass does not work"):
            self.ranked(first["pass"])
        self.ranked(second)
        # Entering again after withdrawing does not wipe the results.
        self.ask("withdraw", ann, id=number)
        with self.assertRaisesRegex(ValueError, "pass does not work"):
            self.ranked(second)
        self.enter(ann, "astra")
        self.assertEqual((self.row(ann, "astra")["id"], self.row(ann, "astra")["games"]), (number, 1))
        for k in range(arena.EACH - 1):
            self.enter(ann, f"More {k}")
        self.assertIn("Withdraw one", self.enter(ann, "Too many")["error"])
        self.assertIn("sent", self.submit(ann, "Net", network()))  # networks have their own limit

    def test_new_entries_stand_below(self):
        ann = self.register("Ann")
        self.assertEqual([n["name"] for n in self.ask("arena", ann)["arena"]["networks"]], ["Expert bot", "Hard bot", "Medium bot"])
        self.enter(ann, "Lucky")
        self.enter(ann, "Steady")
        with accounts.database(server.DATA) as db:
            db.execute("UPDATE networks SET games=1, rating=2900 WHERE name='Lucky'")
            db.execute("UPDATE networks SET games=?, rating=1200 WHERE name='Steady'", (arena.PLACED,))
            db.executemany("INSERT INTO network_pairs VALUES (-1,?,1,0.5)", [(1,), (2,)])
        rows = self.ask("arena", ann)["arena"]["networks"]
        self.assertEqual([n["name"] for n in rows][-2:], ["Steady", "Lucky"])
        self.assertEqual([n["placed"] for n in rows], [True] * 4 + [False])

    def test_goals_and_versions(self):
        ann, ben = self.register("Ann"), self.register("Ben")
        first, second = (self.submit(ann, name, network(k))["sent"] for k, name in enumerate(("First", "Second")))
        self.submit(ben, "Rival", network(5))
        with accounts.database(server.DATA) as db:
            db.execute("INSERT INTO network_pairs VALUES (?,?,?,?), (?,?,?,?), (?,?,?,?)",
                       (arena.EXPERT, first, 400, 250, arena.EXPERT, second, 400, 100, arena.EXPERT, second + 1, 399, 20))
            db.execute("UPDATE networks SET games=400, rating=1900 WHERE id=?", (first,))
            db.execute("UPDATE networks SET games=400, rating=2190 WHERE id=?", (second,))
            db.execute("UPDATE networks SET games=399, rating=2500 WHERE name='Rival'")
        goals = {n: (self.row(ann, n)["champion"], self.row(ann, n)["passed"]) for n in ("First", "Second", "Rival")}
        self.assertEqual(goals, {"First": (False, "Hard bot"), "Second": (True, "Expert bot"), "Rival": (False, None)})
        with accounts.database(server.DATA) as db:
            db.execute("UPDATE networks SET rating=1990 WHERE id=?", (second,))
        self.assertFalse(self.row(ann, "Second")["champion"])  # the Expert is still ahead
        self.ask("withdraw", ann, id=first)
        # Only Ann sees the version that she withdrew.
        for who, names in ((ann, ["First", "Second"]), (ben, ["Second"])):
            self.assertEqual([v["name"] for v in self.ask("network", who, id=second)["network"]["versions"]], names)
        self.assertEqual(self.ask("network", ann, id=arena.EXPERT)["network"]["versions"], [])

    def test_the_program_that_the_server_starts(self):
        self.submit(self.register("Ann"), "Chance", network(1))
        with accounts.database(server.DATA) as db:
            db.execute("UPDATE networks SET games=? WHERE id>0", (arena.GAMES - 1,))
        done = subprocess.run([sys.executable, "-S", "-m", "seven_wonders.arena", str(server.DATA)], cwd=server.ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, json.loads(done.stdout)), (0, dict(played=1)), done.stderr)
        self.assertFalse(arena.waiting(server.DATA))

    def test_only_the_newest_games_are_kept(self):
        self.submit(self.register("Ann"), "Chance", network(1))
        with mock.patch.object(arena, "KEPT", 2):
            arena.play_batch(server.DATA, 3, seed=5)
        with accounts.database(server.DATA) as db:
            self.assertEqual([r["id"] for r in db.execute("SELECT id FROM network_games")], [2, 3])

    def test_a_bot_of_your_own(self):
        training, games = server.ROOT / "training", server.DATA / "games.jsonl"
        done = subprocess.run([sys.executable, "-S", str(training / "match.py"), str(server.ROOT / "web/play_agent.py"), "easy", "--games", "4", "--output", str(games)], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("of 4 games", done.stdout)
        self.assertIn("By kind of game", done.stdout)
        records = [json.loads(line) for line in games.read_text().splitlines()]
        self.assertEqual(len(records), 4)
        self.assertTrue(all("play_agent.py" in [p["name"] for p in r["players"]] for r in records))

    def test_a_bot_sees_no_hidden_cards(self):
        seen = []

        def choose(state):
            seen.append(state)
            return state["moves"][-1]["choice"]

        table = arena.play([choose, "random", "greedy", "adaptive"], arena.neural.MODULES, 3)
        self.assertTrue(table.done)
        self.assertEqual([type(a).__name__ for a in table.agents], [type(a).__name__ for a in arena.play(["adaptive", "random", "greedy", "adaptive"], [], 3).agents])
        for state in seen:
            self.assertTrue(state["your_turn"])
            for city in (state["left"], state["right"], *state["others"]):
                self.assertNotIn("hand", city)
        with self.assertRaisesRegex(ValueError, "Choose a number"):
            arena.play([lambda state: 0, "random", "random"], [], 3)

    def test_tables(self):
        rng = random.Random(3)
        counts = {n: 0 for n in arena.BOTS} | {k: k for k in range(1, 9)}
        sizes = set()
        for _ in range(300):
            seats = arena.draw_table(counts, rng)
            sizes.add(len(seats))
            self.assertEqual(len(set(seats)), len(seats))
            self.assertLessEqual({1, arena.EXPERT}, set(seats))
        self.assertEqual(sizes, {3, 4, 5, 6, 7})
        self.assertIn(len(arena.draw_table({-1: 9, -2: 9, -3: 9, 4: 0}, rng)), (3, 4))

    def test_ratings_find_the_true_strengths(self):
        truth = {-1: 2000, 1: 2200, 2: 1800, 3: 1500}
        pairs = {(a, b): (4000, 4000 / (1 + 10 ** ((truth[b] - truth[a]) / 400))) for a in truth for b in truth if a < b}
        for n, rating in arena.rate(pairs, {}).items():
            self.assertAlmostEqual(rating, truth[n], delta=5)
        # Losing or winning everything still gives a number.
        self.assertTrue(500 < arena.rate({(-1, 1): (200, 200)}, {})[1] < 1300)
        self.assertTrue(2700 < arena.rate({(-1, 1): (200, 0)}, {})[1] < 3500)

    def test_the_margin_holds_the_true_strength(self):
        inside = []
        for season in range(60):
            rng = random.Random(season)
            truth = {-1: 2000, -2: 1500, -3: 1200} | {k: rng.uniform(1500, 2200) for k in range(1, 6)}
            counts, pairs = dict.fromkeys(truth, 0), {}
            while min(counts[k] for k in range(1, 6)) < arena.GAMES:
                seats = arena.draw_table(counts, rng)
                # With this kind of luck, every pair at the table follows the rating formula exactly.
                luck = {s: truth[s] * math.log(10) / 400 - math.log(-math.log(rng.random())) for s in seats}
                for pair in combinations(sorted(seats), 2):
                    games, ahead = pairs.get(pair, (0, 0))
                    pairs[pair] = games + 1, ahead + (luck[pair[0]] > luck[pair[1]])
                for s in seats:
                    counts[s] += 1
            ratings = arena.rate(pairs, {})
            margins = arena.margins(pairs, ratings)
            inside += [abs(ratings[k] - truth[k]) < margins[k] for k in range(1, 6)]
            self.assertTrue(all(20 < margins[k] < 50 for k in range(1, 6)), margins)
        self.assertTrue(0.94 < sum(inside) / len(inside) < 0.99, sum(inside) / len(inside))

    def test_a_practice_game_against_one(self):
        ann, ben = self.register("Ann"), self.register("Ben")
        number = self.submit(ann, "Chance", network(1))["sent"]
        view = self.ask("practice", ben, capacity=4, network=number)
        self.assertEqual(view["title"], "Practice against Chance")
        table = server.games[view["code"]]
        self.assertEqual({len(n.first_bias) for n in table.networks.values()}, {4})
        self.assertEqual(len(table.networks), 3)
        self.assertIn("no longer here", self.ask("practice", ben, network=-1)["error"])
        # Without its file the Expert takes over, also after a restart.
        self.ask("withdraw", ann, id=number)
        server.games.clear()
        view = self.ask("sync", ben, code=view["code"])
        moved = self.ask("pick", ben, code=view["code"], step=view["step"], round=view["round"], index=0)
        self.assertGreater(moved["step"], view["step"])

    def test_over_http(self):
        cookie = self.register("Ann")
        port = self.http.server_port
        headers = {"Content-Type": "application/octet-stream", "Cookie": cookie}

        def post(path="/api/network?name=Net+one", body=network(), **more):
            line = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            self.addCleanup(line.close)
            line.request("POST", path, body, headers | more)
            answer = line.getresponse()
            return answer.status, answer.read()

        self.assertEqual(post(Origin="https://elsewhere.example")[0], 403)
        self.assertEqual(post(**{"Content-Type": "text/plain"})[0], 403)
        self.assertTrue(json.loads(post(Cookie="")[1])["signedOut"])
        self.assertIn("sent", json.loads(post(Expect="100-continue")[1]))
        self.assertIn("already here", json.loads(post()[1])["error"])


if __name__ == "__main__":
    unittest.main()
