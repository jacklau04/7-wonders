import base64
import gzip
import json
import re
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from deploy import azure as deploy
from seven_wonders import lobby, ratings, rooms, server
from seven_wonders.table import load_content, lobby_boards, Table
from seven_wonders.engine.cards.content import build_age_deck
from seven_wonders.engine.rules.game import science_score
from seven_wonders.engine.cards.base import ScienceSymbol
from collections import Counter


class Rules(unittest.TestCase):
    def test_second_edition(self):
        content = load_content("base")
        for seats in range(3, 8):
            for age in range(1, 4):
                self.assertEqual(len(build_age_deck(content, age, seats)), 7 * seats)
        cards = {c.name: c for c in content.cards}
        self.assertEqual(sum(c.guild for c in content.cards), 10)
        self.assertIn("Castrum", cards)
        self.assertIn("Ludus", cards)
        self.assertIn("Decorators Guild", cards)
        self.assertNotIn("Pawnshop", cards)
        self.assertEqual(
            cards["Laboratory"].chain_enables, ("Siege Workshop", "Observatory")
        )
        for name in ["Well", "Theater", "Altar", "Baths"]:
            self.assertEqual(cards[name].effects[0].points, 3)
        self.assertEqual(
            len(load_content("base", "cities", "leaders", "wonderpack").wonders), 28
        )
        self.assertEqual(
            science_score(Counter(dict(zip(ScienceSymbol, [4, 3, 3])))), 55
        )

    def test_extra_leader_is_optional(self):
        """Rome's Night stages let you recruit another Leader. You may also keep them all."""
        room = dict(
            players=[
                dict(name=str(i), wonder="The Colosseum of Rome" if i == 0 else "", side="B", bot=i > 0)
                for i in range(4)
            ],
            seed=0, log=[], pending={}, phase="playing", expansions=["base", "leaders"],
        )
        table = Table(room)
        while not (table.env.decision.value == "leader_build" and 0 in table.env.acting):
            if 0 in table.env.acting:
                moves = [a for _, a in table.options(0)]
                stages = [a["index"] for a in moves if a["kind"] == "wonder"]
                builds = [a["index"] for a in moves if a["kind"] == "build" and table.env.decision.value != "recruit"]
                room["pending"]["0"] = (stages or builds or [len(moves) - 1])[0]
            table.resolve(room)
        player = table.env.game.players[0]
        before = player.coins, list(player.cards), list(player.leaders_hand)
        view = table.view(0, {})
        kinds = [a["kind"] for a in view["actions"]]
        self.assertEqual(kinds, ["build"] * (len(kinds) - 1) + ["skip"])
        self.assertEqual(set(view["hand"]), {a["name"] for a in view["actions"][:-1]})
        room["pending"]["0"] = len(kinds) - 1
        step = len(table.journal)
        table.resolve(room)
        self.assertIn(dict(seat=0, kind="skip"), table.journal[step]["moves"])
        self.assertEqual((player.coins, player.cards, player.leaders_hand), before)
        self.assertEqual(Table(room).view(0, {}), table.view(0, {}))

    def reach(self, wonder, decision, expansions=(), seed=0):
        """Play until seat 0 faces ``decision``, building Wonder stages whenever possible."""
        room = dict(
            players=[dict(name=str(i), wonder=wonder if i == 0 else "", side="B", bot=i > 0) for i in range(4)],
            seed=seed, log=[], pending={}, phase="playing", expansions=["base", *expansions],
        )
        table = Table(room)
        while not (0 in table.env.acting and table.env.decision.value == decision):
            self.assertFalse(table.done, "the decision never came up")
            if 0 in table.env.acting:
                moves = [a for _, a in table.options(0)]
                stages = [a["index"] for a in moves if a["kind"] == "wonder"]
                builds = [a["index"] for a in moves if a["kind"] == "build"]
                room["pending"]["0"] = (stages or builds or [len(moves) - 1])[0]
            table.resolve(room)
        return room, table

    def test_discard_build_is_optional(self):
        room, table = self.reach("The Mausoleum of Halicarnassus", "discard_build")
        view = table.view(0, {})
        self.assertEqual(view["actions"][-1]["kind"], "skip")
        self.assertNotIn(view["actions"][-1]["name"], view["hand"])
        self.assertIn("stage", view["causes"][0])
        cards, pile = list(table.env.game.players[0].cards), list(table.env.game.discard_pile)
        room["pending"]["0"] = len(view["actions"]) - 1
        step = len(table.journal)
        table.resolve(room)
        self.assertEqual(table.journal[step]["moves"], [dict(seat=0, kind="skip")])
        self.assertEqual(table.env.game.players[0].cards[: len(cards)], cards)
        self.assertEqual(table.env.game.discard_pile[: len(pile)], pile)
        self.assertEqual(Table(room).view(0, {}), table.view(0, {}))

    def test_timeout_never_buys_an_extra_leader(self):
        _, table = self.reach("The Colosseum of Rome", "leader_build", ["leaders"])
        self.assertEqual(table.options(0)[table.on_timeout(0)][1]["kind"], "skip")

    def test_bots_and_replay(self):
        for seed in range(10):
            n = 3 + seed % 5
            room = dict(
                players=[
                    dict(name=str(i), wonder="", side="AB"[(i + seed) % 2], bot=i > 0)
                    for i in range(n)
                ],
                seed=seed,
                log=[],
                pending={},
                phase="playing",
                expansions=["base", "cities", "leaders", "wonderpack"]
                if seed >= 5
                else ["base"],
            )
            t = Table(room)
            while not t.done:
                self.assertLess(len(t.log), 80)
                room["pending"]["0"] = 0
                t.resolve(room)
            view = t.view(0, {})
            self.assertEqual(view, Table(room).view(0, {}))
            for city in view["cities"]:
                stages = city["board"]["stages"]
                for stage in stages:
                    self.assertEqual(stage["built"], "back" in stage)
                    if stage["built"]:
                        self.assertIn(stage["back"], [1, 2, 3, "leader"])


class FamilyRoom(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.prev = rooms.DATA
        rooms.DATA = Path(self.tmp.name)
        self.http = server.Server(("127.0.0.1", 0), server.Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.http.shutdown()
        self.thread.join()
        self.http.server_close()
        rooms.DATA = self.prev
        rooms.games.clear()
        rooms.attempts.clear()
        rooms.seen.clear()
        self.tmp.cleanup()

    def send(self, op, token="", **data):
        if op in ("create", "settings"):
            # These tests name seats by number.
            data.setdefault("seating", "fixed")
        body = json.dumps(dict(op=op, code=getattr(self, "code", ""), **data)).encode()
        req = Request(
            self.url + "/api",
            data=body,
            headers={"Content-Type": "application/json", "Cookie": token},
        )
        with urlopen(req, timeout=5) as response:
            result = json.load(response)
            if response.headers.get("Set-Cookie"):
                result["cookie"] = response.headers["Set-Cookie"].split(";")[0]
            return result

    def register(self, name, admin=False):
        key = self.send("register", name=name, password="test-only")["cookie"]
        if admin:
            with rooms.accounts.database(rooms.DATA) as db:
                db.execute("INSERT INTO admins SELECT id FROM users WHERE name=?", (name,))
        return key

    def test_a_browser_can_ask_for_part_of_a_video(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "WEB", Path(folder)):
            (Path(folder) / "videos").mkdir()
            (Path(folder) / "videos/a.mp4").write_bytes(bytes(range(100)))

            def part(asked):
                with urlopen(Request(self.url + "/videos/a.mp4", headers={"Range": asked}), timeout=5) as response:
                    return response.status, response.headers["Content-Range"], response.read()

            self.assertEqual(part("bytes=0-1"), (206, "bytes 0-1/100", bytes([0, 1])))
            self.assertEqual(part("bytes=98-"), (206, "bytes 98-99/100", bytes([98, 99])))
            with self.assertRaises(HTTPError) as refused:
                part("bytes=100-")
            self.assertEqual(refused.exception.code, 416)
            refused.exception.close()

    def test_leaving_a_practice_game_ends_it(self):
        host = self.register("Athena")
        self.code = self.send("practice", host, capacity=3)["code"]
        self.assertTrue(self.send("leave", host)["left"])
        self.assertFalse([r for r in self.send("directory", host)["rooms"] if r["code"] == self.code])
        self.assertIn("error", self.send("back", host))

    def test_portraits_of_named_accounts(self):
        host = self.register("Athena")
        shown = self.send("directory", host)["avatar"]
        self.assertEqual(self.send("portraits", host, names=["athena", "Nobody"])["portraits"], {"athena": shown})
        self.assertIn("error", self.send("portraits", host, names="athena"))

    def test_coach_helps_only_in_practice(self):
        host = self.register("Athena")
        view = self.send("practice", host, capacity=5, strategy="random", expansions=["leaders", "cities"])
        self.code = view["code"]
        self.assertEqual(len(view["players"]), 5)
        self.assertEqual(view["expansions"], ["base", "cities", "leaders"])
        view = self.send("side", host, round=1, wonder=view["players"][view["me"]]["wonder"], side="B")
        coach = view["coach"]
        self.assertTrue(0 < coach["chance"] < 1)
        self.assertEqual(coach["moves"][0]["index"], view["suggestion"])
        self.assertTrue(all(0 <= m["index"] < len(view["actions"]) for m in coach["moves"]))
        with mock.patch.object(rooms, "EXPERT_BOT", "none"):
            self.assertNotIn("coach", self.send("back", host))
        self.assertIn("error", self.send("practice", host, capacity=9))
        table = self.send("create", host, title="Friends", capacity=3, bots=2, mode="random", sides="A")
        self.assertEqual(table["phase"], "playing")
        self.assertNotIn("coach", table)
        self.assertNotIn("suggestion", table)

    def test_page_names_its_own_address_for_link_previews(self):
        with urlopen(self.url + "/") as response:
            html = response.read().decode()
        self.assertIn(f'<meta property="og:image" content="{self.url}/preview.jpg?v=2" />', html)
        self.assertNotIn("{site}", html)
        for name in ("/preview.jpg?v=2", "/robots.txt"):
            with urlopen(self.url + name) as response:
                self.assertEqual(response.status, 200)
        odd = Request(self.url + "/", headers={"Host": 'x"><script>'})
        with urlopen(odd) as response:
            self.assertNotIn('x"><script>', response.read().decode())

    def test_solo_practice_is_private_and_unranked(self):
        host = self.register("Athena")
        other = self.register("Guest")
        view = self.send("practice", host)
        self.code = view["code"]
        self.assertTrue(view["solo"])
        self.assertEqual(view["phase"], "playing")
        self.assertEqual(view["expansions"], ["base"])
        self.assertEqual([p["strategy"] for p in view["players"][1:]], ["greedy", "greedy"])
        self.assertEqual(len({p["name"] for p in view["players"]}), 3)
        self.assertEqual(self.send("directory", other)["rooms"], [])
        self.assertIn("error", self.send("inspect", other))
        self.assertIn("error", self.send("join", other))
        same = self.send("sync", host)
        self.assertEqual(same["hand"], view["hand"])
        self.assertEqual(same["suggestion"], view["suggestion"])
        for _ in range(30):
            if view["phase"] == "finished":
                break
            move = view["actions"][view["suggestion"]]
            self.assertIn(move["name"], view["hand"])
            self.assertIsNone(view["pick"])
            view = self.send("pick", host, round=1, step=view["step"], index=move["index"])
        self.assertEqual(view["phase"], "finished")
        self.assertNotIn("suggestion", view)
        history = self.send("directory", host)
        self.assertFalse(history["leaders"])
        self.assertEqual(len(history["records"]), 1)
        self.assertEqual(self.send("review", host, round=1)["review"]["journal"], view["journal"])
        again = self.send("rematch", host)
        self.assertEqual((again["phase"], again["round"], again["solo"]), ("playing", 2, True))

    def test_directory_poll_is_private_and_invalidates_on_writes(self):
        host, guest = self.register("Host"), self.register("Guest")
        self.code = self.send("create", host)["code"]
        with mock.patch.object(rooms.time, "time", return_value=rooms.time.time()):
            version = self.send("directory", host)["directoryVersion"]
            with mock.patch.object(rooms, "directory", side_effect=AssertionError):
                poll = self.send("directory", host, directoryVersion=version, wait=1)
        self.assertEqual(poll, {"unchanged": True, "online": 2, "playing": 0})
        other = self.send("directory", guest, directoryVersion=version)
        self.assertFalse(other["rooms"][0]["mine"])
        self.send("join", guest)
        fresh = self.send("directory", host, directoryVersion=version)
        self.assertEqual(fresh["rooms"][0]["count"], 2)
        self.send("chat", host, message="Hello")
        self.send("chat", guest, message="Hi")
        self.assertEqual(self.send("chat", host, latest=True)["messages"],
                         self.send("chat", host)["messages"][-1:])

    def test_the_lobby_chat_shows_what_was_said_while_you_were_online(self):
        owner, early, late = self.register("Owner", admin=True), self.register("Early"), None
        self.code = ""
        said = lambda who, **more: [m["body"] for m in self.send("chat", who, **more)["messages"]]
        self.send("chat", early, message="Before")
        late = self.register("Late")
        self.assertEqual((said(owner), said(early), said(late), said(late, latest=True)), (["Before"], ["Before"], [], []))
        self.send("chat", late, message="Hello")
        self.assertEqual((said(owner), said(early), said(late)), (["Before", "Hello"], ["Before", "Hello"], ["Hello"]))
        with rooms.accounts.database(rooms.DATA) as db:  # Early closes the page
            db.execute("UPDATE sessions SET seen=0 WHERE uid=(SELECT id FROM users WHERE name='Early')")
        self.send("chat", late, message="Gone?")
        self.assertEqual((said(owner), said(early)), (["Before", "Hello", "Gone?"], ["Before", "Hello"]))
        # A server can name its owner. Then other admins see no more than anyone else.
        with mock.patch.object(rooms, "OWNER", "999"):
            self.assertFalse(self.send("chat", owner)["everything"])
        with rooms.accounts.database(rooms.DATA) as db:  # messages from before this rule
            db.execute("UPDATE messages SET readers=NULL")
        self.assertEqual((said(owner), said(early)), (["Before", "Hello", "Gone?"], ["Before"]))
        # The lobby keeps everything. A room keeps its newest 60 messages.
        for k in range(70):
            self.send("chat", late, message=str(k))
        self.assertEqual((len(said(owner)), len(said(late))), (73, 60))

    def test_cache_headers_health_and_compression(self):
        with mock.patch.object(deploy, "SITE", self.url + "/"):
            self.assertTrue(deploy.is_live())
            with mock.patch.object(rooms.os, "access", return_value=False):
                self.assertFalse(deploy.is_live())
            with mock.patch.object(deploy, "BUILD", "stale"):
                self.assertFalse(deploy.is_live())
        with urlopen(self.url + "/healthz") as response:
            self.assertEqual(json.load(response), {"status": "ok", "build": rooms.BUILD})
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        url = self.url + "/js/app.js?v=" + server.asset("js/app.js")[2]
        headers = {"Accept-Encoding": "br, gzip"}
        with urlopen(Request(url, headers=headers)) as response:
            self.assertIn("immutable", response.headers["Cache-Control"])
            self.assertEqual(response.headers["Content-Encoding"], "gzip")
            self.assertEqual(response.headers["Vary"], "Accept-Encoding")
            compressed = response.read()
        with urlopen(Request(url, method="HEAD", headers=headers)) as response:
            self.assertEqual(int(response.headers["Content-Length"]), len(compressed))
            self.assertEqual(response.read(), b"")
        with urlopen(Request(url, headers={"Accept-Encoding": "gzip;q=0"})) as response:
            self.assertIsNone(response.headers["Content-Encoding"])
            self.assertEqual(gzip.decompress(compressed), response.read())
        with urlopen(self.url + "/js/app.js?v=stale") as response:
            self.assertEqual(response.headers["Cache-Control"], "no-cache")
        headers.update({"Content-Type": "application/json", "Cookie": self.register("Host")})
        with urlopen(Request(self.url + "/api", data=b'{"op":"directory"}', headers=headers)) as response:
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertIn("rooms", json.loads(gzip.decompress(response.read())))
        with mock.patch.object(rooms.os, "access", return_value=False):
            with self.assertRaises(HTTPError) as failed:
                urlopen(self.url + "/healthz")
            self.assertEqual(failed.exception.code, 503)
            failed.exception.close()

    def test_cached_views_follow_pending_picks_and_replay_after_eviction(self):
        (host, guest, third), initial = self.table_of_three(sides="A")
        first = self.code
        other = self.send("sync", guest)
        self.send("pick", guest, index=0, round=1, step=0)
        with mock.patch.object(Table, "_seat_view", side_effect=AssertionError):
            waiting = self.send("sync", host)
            picked = self.send("sync", guest)
        self.assertIsNone(waiting["pick"])
        self.assertNotIn("suggestion", waiting)
        self.assertEqual(waiting["locked"], [1])
        self.assertEqual(waiting["hand"], initial["hand"])
        self.assertEqual(picked["pick"], 0)
        self.assertEqual(picked["hand"], other["hand"])
        with mock.patch.object(rooms, "MAX_TABLES", 1):
            self.code = self.send("create", host, sides="A")["code"]
            self.send("bot", host)
            self.send("bot", host)
            self.send("start", host)
            self.assertNotIn(first, rooms.games)
            self.code = first
            restored = self.send("sync", guest)
            self.assertEqual(restored["actions"], picked["actions"])
            self.assertEqual(restored["pick"], 0)
            self.send("pick", third, index=0, round=1, step=0)
            self.assertEqual(self.send("pick", host, index=0, round=1, step=0)["step"], 1)
            self.assertIsNone(self.send("sync", guest)["pick"])

    def test_upgrade_before_draft_creation(self):
        host = self.register("Tester")
        legacy = {"as": "Tester", "mode": "draft", "sides": "free"}
        self.assertTrue(self.send("create", host, **legacy)["refresh"])
        current = dict(legacy, build=rooms.BUILD, expert=True, bonus=True, expansions=["cities", "leaders", "wonderpack"])
        self.assertTrue(self.send("create", host, clientProtocol=1, **current)["refresh"])
        self.assertEqual(self.send("directory", host)["rooms"], [])
        with urlopen(self.url + "/js/app.js", timeout=5) as response:
            self.assertEqual(response.headers.get("Cache-Control"), "no-cache")
            self.assertIn(f"const clientProtocol = {rooms.CLIENT_PROTOCOL};", response.read().decode())
        view = self.send("create", host, clientProtocol=rooms.CLIENT_PROTOCOL, **current)
        self.assertIsNone(view["players"][0]["side"])
        self.assertIsNone(view["drafting"])
        self.assertEqual(len(view["wonders"]), 14)
        self.assertEqual(len(self.send("directory", host)["rooms"]), 1)

    def test_everyone_drafts_at_the_same_time(self):
        host, guest = self.register("Owner"), self.register("Guest")
        self.code = self.send("create", host, mode="draft", capacity=3, sides="A")["code"]
        self.send("join", guest)
        self.send("bot", host)
        self.send("ready", guest, ready=True)
        first = self.send("start", host)
        second = self.send("sync", guest)
        self.assertEqual((first["drafting"], second["drafting"]), ([0, 1], [0, 1]))
        self.assertEqual((len(first["offer"]), len(second["offer"])), (3, 3))
        self.assertFalse(set(first["offer"]) & set(second["offer"]))
        self.assertIn("error", self.send("seat", host, wonder=second["offer"][0]))
        # A pick stays private and open to change until the last person has chosen.
        for wonder in first["offer"][:2]:
            view = self.send("seat", host, wonder=wonder)
            self.assertEqual((view["drafting"], view["waiting"]), ([1], [1]))
            self.assertEqual(view["players"][0]["wonder"], wonder)
            self.assertEqual(self.send("sync", guest)["players"][0]["wonder"], "")
        done = self.send("seat", guest, wonder=second["offer"][2])
        self.assertEqual(done["phase"], "playing")
        self.assertEqual(
            [p["wonder"] for p in done["players"][:2]], [first["offer"][1], second["offer"][2]]
        )
        self.assertNotIn("hands", json.dumps(done))

    def test_a_choice_can_change_until_everyone_has_chosen(self):
        keys, view = self.table_of_three(sides="A")
        turn = dict(step=view["step"], round=view["round"])
        for index in (1, 0, 2):
            self.assertEqual(self.send("pick", keys[0], index=index, **turn)["pick"], index)
        self.assertIn("error", self.send("pick", keys[0], index=999, **turn))
        self.assertIsNone(self.send("undo", keys[0], **turn)["pick"])
        for key in keys:
            view = self.send("pick", key, index=0, **turn)
        self.assertEqual(view["step"], turn["step"] + 1)
        self.assertIn("error", self.send("pick", keys[0], index=1, **turn))

    def test_pinging_the_player_everyone_waits_for(self):
        keys, view = self.table_of_three(sides="A")
        turn = dict(step=view["step"], round=view["round"])
        self.send("pick", keys[0], index=0, **turn)
        view = self.send("pick", keys[1], index=0, **turn)
        self.assertEqual(view["waiting"], [2])
        self.assertIn("error", self.send("ping", keys[0], seat=1))
        self.assertIsNone(self.send("ping", keys[0], seat=2)["ping"])
        self.assertIn("error", self.send("ping", keys[1], seat=2))
        self.assertEqual(self.send("sync", keys[2])["ping"]["by"], "Host")
        view = self.send("pick", keys[2], index=0, **turn)
        self.assertEqual((view["waiting"], view["ping"]), ([0, 1, 2], None))

    def test_an_admin_can_reset_the_leaderboard(self):
        admin, guest = self.register("Admin"), self.register("Guest")
        with rooms.accounts.database(rooms.DATA) as db:
            db.execute("INSERT INTO admins SELECT id FROM users WHERE name='Admin'")
        self.code = self.send("create", guest, sides="A")["code"]
        path = rooms.DATA / (self.code + ".json")
        room = json.loads(path.read_text())
        uid = room["players"][0]["uid"]
        score = dict(name="Guest", uid=uid, vp=50, won=True)
        room["results"] = [dict(scores=[score], ended=1000, round=1)]
        path.write_text(json.dumps(room))
        self.assertEqual(len(self.send("directory", guest)["leaders"]), 1)
        self.assertIn("error", self.send("ranks", guest))
        cleared = self.send("ranks", admin)
        self.assertEqual(cleared["leaders"], [])
        self.assertGreater(cleared["ranks_since"], 1000)
        later = self.send("directory", guest)
        self.assertEqual((later["leaders"], len(later["records"])), ([], 1))
        room["results"].append(dict(scores=[score], ended=cleared["ranks_since"] + 1, round=2))
        path.write_text(json.dumps(room))
        self.assertEqual(self.send("directory", guest)["leaders"][0]["games"], 1)
        self.assertEqual(self.send("ranks", admin, undo=True)["leaders"][0]["games"], 2)

    def test_elo_weighs_opponents_places_and_points(self):
        def result(ended, *table):
            scores = [dict(name=str(n), uid=n, vp=vp, coins=coins) for n, vp, coins in table]
            return dict(scores=scores, ended=ended)

        def last(*results):
            *_, (_, order, after, changes) = ratings.elo(results)
            return order, after, changes

        self.assertEqual(last(result(1, (1, 50, 3), (2, 50, 3), (3, 50, 3)))[1:], ([1500] * 3, [0] * 3))
        # Coins break a tie, and a clear win moves more than a close one.
        self.assertEqual(last(result(1, (1, 40, 1), (2, 40, 5), (3, -3, 0)))[0], [2, 1, 3])
        close, clear = (last(result(1, (1, vp, 0), (2, 40, 0)))[2] for vp in (41, 60))
        self.assertGreater(clear[0], close[0])
        self.assertAlmostEqual(sum(clear), 0)
        # The same win is worth more against the stronger player. Games count in the order played.
        history = [result(k, (1, 60, 0), (2, 40, 0)) for k in range(1, 6)]
        strong = last(result(9, (3, 50, 0), (1, 45, 0)), *history)[2][0]
        weak = last(result(9, (3, 50, 0), (2, 45, 0)), *history)[2][0]
        self.assertGreater(strong, weak)
        # Bots of one level share a rating that no account has.
        bots = [dict(name=n, uid=None) for n in ratings.BOT_NAMES]
        self.assertEqual({ratings.rated_as(b) for b in bots}, {"bot adaptive"})
        self.assertEqual(ratings.rated_as(dict(bots[0], strategy="random")), "bot random")
        # A bot keeps its rating. Losing to the Expert costs less than losing to the Hard bot, and beating it earns more.
        def against(level, mine):
            scores = [dict(name="1", uid=1, vp=mine, coins=0), dict(name="Athena", uid=None, strategy=level, vp=50, coins=0)]
            return last(dict(scores=scores, ended=1))
        _, after, changes = against("neural", 40)
        self.assertEqual((after[1], changes[1]), (2000, 0))
        self.assertLess(against("adaptive", 40)[2][0], changes[0])
        self.assertGreater(against("neural", 60)[2][0], against("adaptive", 60)[2][0])

        guest = self.register("Guest")
        self.code = self.send("create", guest, sides="A")["code"]
        path = rooms.DATA / (self.code + ".json")
        room = json.loads(path.read_text())

        def result(ended, **points):
            order = sorted(points.items(), key=lambda p: -p[1])
            scores = [dict(name=n, uid=n, vp=vp, won=n == order[0][0]) for n, vp in order]
            return dict(scores=scores, ended=ended, round=ended)

        steady = [result(k, Steady=60, Second=55, Third=40) for k in range(1, 7)]
        room["results"] = [*steady, result(9, Lucky=60, Third=50, Second=40)]
        path.write_text(json.dumps(room))
        rows = {r["name"]: r for r in self.send("directory", guest)["leaders"]}
        self.assertEqual(list(rows)[0], "Steady")
        self.assertGreater(rows["Lucky"]["rating"], 1500)
        self.assertLess(rows["Second"]["change"], 0)
        self.assertEqual(rows["Second"]["recent"][:2], [[3, 3, 40], [2, 3, 55]])
        self.assertEqual((rows["Second"]["games"], rows["Second"]["best"]), (7, 55))

    def test_every_game_draws_new_seats(self):
        def order(view):
            return tuple(p["name"] for p in view["players"])

        host = self.register("Host")
        self.code = self.send("create", host, sides="A", capacity=5, seating="random")["code"]
        for _ in range(4):
            joined = order(self.send("bot", host))
        path = rooms.DATA / (self.code + ".json")
        waiting = path.read_text()
        drawn = set()
        for _ in range(30):
            path.write_text(waiting)
            rooms.games.clear()
            view = self.send("start", host)
            self.assertEqual((view["me"], sorted(order(view))), (0, sorted(joined)))
            self.assertEqual(order(view), tuple(c["name"] for c in view["cities"]))
            drawn.add(order(view))
        self.assertGreater(len(drawn), 8)
        path.write_text(waiting)
        self.send("settings", host, sides="A", capacity=5, seating="fixed")
        self.assertEqual(order(self.send("start", host)), joined)

    def test_hands_go_to_the_neighbor_the_table_names(self):
        room = dict(
            seed=11, log=[], pending={}, phase="playing", expansions=["base", "leaders", "cities"],
            players=[dict(name=str(i), wonder="", side="A", bot=False) for i in range(5)],
        )
        table, last, passed = Table(room), None, set()
        while not table.done:
            view, decision = table.view(0, {}), table.env.decision.value
            if decision in ("play", "draft"):
                hands = [sorted(table.view(i, {})["hand"]) for i in range(5)]
                if last and last[0] == (decision, view["age"]) and view["turn"] > last[1]:
                    right = view["draft_direction"] == "right" if decision == "draft" else view["age"] == 2
                    for i, before in enumerate(last[2]):
                        # The seat after yours is on your left.
                        now = hands[(i + (-1 if right else 1)) % 5]
                        self.assertEqual(len(before) - 1, len(now))
                        self.assertTrue(set(now) <= set(before))
                    passed.add((decision, view["age"], right))
                last = ((decision, view["age"]), view["turn"], hands)
            room["pending"] = {str(i): 0 for i in table.env.acting}
            table.resolve(room)
        self.assertEqual(passed, {("draft", 0, True), ("play", 1, False), ("play", 2, True), ("play", 3, False)})

    def test_only_an_admin_deletes_games(self):
        admin, host = self.register("Admin", admin=True), self.register("Host")
        self.code = self.send("create", host, sides="A")["code"]
        self.send("bot", host)
        self.send("bot", host)
        view = self.send("start", host)
        while view["phase"] == "playing":
            view = self.send("pick", host, step=view["step"], round=1, index=0)
        mine = self.send("directory", host)["rooms"][0]
        self.assertIsNone(mine["manage"])
        room = self.send("directory", admin)["rooms"][0]
        self.assertEqual((room["mine"], room["manage"]["results"]), (False, 1))
        consent = dict(created=room["created"], version=room["manage"]["version"])
        for op in ("delete", "restore", "purge"):
            self.assertIn("Only an admin", self.send(op, host, confirm="DELETE", **consent)["error"])
        self.assertEqual(self.send("delete", admin, confirm="DELETE", **consent)["leaders"], [])
        after = self.send("directory", host)
        self.assertEqual((after["rooms"], after["records"], after["deleted"]), ([], [], []))

    def test_delete_and_restore(self):
        host, guest = self.register("Owner", admin=True), self.register("Guest")
        self.code = self.send("create", host, sides="A", pace="normal")["code"]
        room = self.send("directory", host)["rooms"][0]
        consent = dict(created=room["created"], version=room["manage"]["version"])
        self.send("join", guest)
        self.assertIsNone(self.send("directory", guest)["rooms"][0]["manage"])
        self.assertIn("error", self.send("delete", host, **consent))
        self.send("bot", host)
        self.send("ready", guest, ready=True)
        start = self.send("start", host)
        self.send("chat", host, message="Room only")
        consent["version"] = start["version"]
        self.assertIn("error", self.send("delete", guest, **consent))
        self.assertIn("error", self.send("purge", host, confirm="DELETE", **consent))
        self.assertIn("Type DELETE", self.send("delete", host, **consent)["error"])
        result = self.send("delete", host, confirm="DELETE", **consent)
        self.assertFalse(result["rooms"])
        self.assertNotIn(self.code, rooms.games)
        self.assertEqual(result["deleted"][0]["code"], self.code)
        consent["version"] = result["deleted"][0]["manage"]["version"]
        self.assertFalse(self.send("directory", guest)["deleted"])
        for op in ["restore", "purge", "sync", "inspect", "chat", "join", "pick"]:
            self.assertIn("error", self.send(op, guest, confirm=self.code, **consent))
        self.assertIn("error", self.send("sync", host))
        back = self.send("restore", host, **consent)
        self.assertFalse(back["deleted"])
        self.assertEqual(back["rooms"][0]["code"], self.code)
        resumed = self.send("sync", host)
        self.assertEqual(resumed["hand"], start["hand"])
        self.assertGreater(resumed["deadline"], start["deadline"])
        self.assertEqual(self.send("chat", guest)["messages"][0]["body"], "Room only")

    def test_delete_restore_and_erase_history(self):
        host = self.register("Owner", admin=True)
        keep = self.send("create", host)["code"]
        self.code = keep
        self.send("chat", host, message="Keep this")
        self.code = self.send("create", host, sides="A")["code"]
        self.send("chat", host, message="Remove this")
        self.send("bot", host)
        self.send("bot", host)
        for n in [1, 2]:
            view = self.send("start", host)
            while view["phase"] == "playing":
                view = self.send("pick", host, step=view["step"], round=n, index=0)
            if n == 1:
                self.send("rematch", host)
        before = self.send("directory", host)
        room = next(r for r in before["rooms"] if r["code"] == self.code)
        self.assertEqual(room["manage"]["results"], 2)
        consent = dict(created=room["created"], version=room["manage"]["version"])
        trash = self.send("delete", host, confirm="DELETE", **consent)
        self.assertFalse(trash["records"])
        self.assertFalse(trash["leaders"])
        self.assertIn("error", self.send("review", host, round=1))
        consent["version"] = trash["deleted"][0]["manage"]["version"]
        back = self.send("restore", host, **consent)
        self.assertEqual(back["records"], before["records"])
        self.assertEqual(back["leaders"], before["leaders"])
        self.assertTrue(self.send("review", host, round=2)["review"]["journal"])
        consent["version"] = self.send("sync", host)["version"]
        trash = self.send("delete", host, confirm="DELETE", **consent)
        consent["version"] = trash["deleted"][0]["manage"]["version"]
        self.assertIn("error", self.send("purge", host, confirm="BAD", **consent))
        erased = self.send("purge", host, confirm="DELETE", **consent)
        self.assertEqual([r["code"] for r in erased["rooms"]], [keep])
        self.assertFalse(erased["deleted"])
        self.assertFalse((rooms.DATA / (self.code + ".json")).exists())
        self.assertFalse(list((rooms.DATA / "reviews").glob(self.code + "-*.json")))
        with rooms.accounts.database(rooms.DATA) as db:
            messages = db.execute("SELECT channel, body FROM messages").fetchall()
            self.assertEqual([tuple(row) for row in messages], [(keep, "Keep this")])

    def test_accounts(self):
        self.assertTrue(self.send("create")["signedOut"])
        host = self.register("Tester")
        self.assertIn(
            "error", self.send("register", name="tester", password="test-only")
        )
        self.assertIn("error", self.send("login", name="tester", password="wrong"))
        room = self.send(
            "create",
            host,
            title="Private",
            capacity=3,
            mode="draft",
            sides="B",
            pace="normal",
        )
        self.code = room["code"]
        guest = self.register("Partner")
        info = self.send("directory", guest)["rooms"][0]
        self.assertFalse(info["mine"])
        self.assertEqual(info["status"], "open")
        self.send("join", guest)
        self.assertEqual(self.send("sync", guest)["me"], 1)
        # Nobody can pick before the table is full enough, ready and started.
        self.assertEqual((room["drafting"], room["offer"]), (None, []))
        wonder = next(iter(room["wonders"]))
        self.assertIn("error", self.send("seat", host, wonder=wonder, side="B"))
        self.assertIn("error", self.send("start", host))
        self.send("bot", host)
        self.assertIn("error", self.send("start", host))
        self.send("ready", guest, ready=True)
        self.assertEqual(self.send("directory", host)["rooms"][0]["status"], "full")
        drafting = self.send("start", host)
        self.assertEqual((drafting["phase"], drafting["drafting"]), ("lobby", [0, 1]))
        self.assertEqual(self.send("directory", host)["rooms"][0]["status"], "playing")
        offer = drafting["offer"]
        self.assertEqual(len(offer), 3)
        self.assertIn("error", self.send("seat", guest, wonder=offer[1], side="B"))
        other = next(w for w in room["wonders"] if w not in offer)
        self.assertIn("error", self.send("seat", host, wonder=other, side="B"))
        self.send("seat", host, wonder=offer[0], side="B")
        offer2 = self.send("sync", guest)["offer"]
        self.assertNotIn(offer[0], offer2)
        self.send("chat", host, message="Good game")
        self.assertEqual(self.send("chat", guest)["messages"][0]["body"], "Good game")
        self.send("logout", guest)
        self.assertTrue(self.send("sync", guest)["signedOut"])
        guest = self.send("login", name="PARTNER", password="test-only")["cookie"]
        self.assertEqual(self.send("sync", guest)["me"], 1)
        started = self.send("seat", guest, wonder=offer2[0], side="B")
        self.assertEqual(started["phase"], "playing")
        self.assertGreater(started["deadline"], started["now"])
        self.assertEqual(self.send("directory", host)["rooms"][0]["status"], "playing")
        path = rooms.DATA / (self.code + ".json")
        r = json.loads(path.read_text())
        r["deadline"] = 1
        path.write_text(json.dumps(r))
        self.assertEqual(self.send("sync", guest)["step"], 1)

    def test_https_proxy(self):
        def call(origin, op="login"):
            headers = {
                "Content-Type": "application/json",
                "Host": "table.example",
                "Origin": origin,
                "X-Forwarded-Proto": "https",
                "X-Forwarded-For": "1.1.1.1, 203.0.113.9:4000",
            }
            body = json.dumps(dict(op=op, name="Host", password="test-only")).encode()
            with urlopen(
                Request(self.url + "/api", data=body, headers=headers), timeout=5
            ) as response:
                return json.load(response), response.headers["Set-Cookie"]

        for origin in ("http://table.example", "https://other.example"):
            with self.assertRaises(HTTPError) as caught:
                call(origin)
            caught.exception.close()
        self.assertIn("; Secure", call("https://table.example", "register")[1])
        with mock.patch.object(rooms.accounts, "sign_in", return_value="t"):
            for _ in range(19):
                self.assertNotIn("error", call("https://table.example")[0])
        reply, _ = call("https://table.example")
        self.assertIn("Too many", reply["error"])
        self.assertEqual(list(rooms.attempts), ["203.0.113.9"])

    def test_full_table_draft(self):
        players = [dict(bot=False, wonder="") for _ in range(7)]
        room = dict(
            mode="draft", expansions=["base"], deal="seed", players=players
        )
        sizes = []
        lobby.start_draft(room)
        # Seven Wonders are too few for seven private hands, so they pick in turn.
        self.assertIsNone(room["hands"])
        for seat, player in enumerate(players):
            self.assertEqual(lobby.draft_seats(room), [seat])
            offer = lobby.draft_offer(room, seat)
            sizes.append(len(offer))
            player["wonder"] = offer[0]
        self.assertEqual(sizes, [3, 3, 3, 3, 3, 2, 1])
        self.assertEqual(len({p["wonder"] for p in players}), 7)

    def test_leaving_restarts_the_draft(self):
        host, guest, third = [self.register(n) for n in ("Host", "Guest", "Third")]
        self.code = self.send("create", host, mode="draft", capacity=5)["code"]
        for key in (guest, third):
            self.send("join", key)
            self.send("ready", key, ready=True)
        offer = self.send("start", host)["offer"]
        for op in ("bot", "start"):
            self.assertIn("error", self.send(op, host))
        self.assertIn("error", self.send("join", self.register("Late")))
        self.send("seat", host, wonder=offer[0], side="A")
        self.send("leave", third)
        view = self.send("sync", host)
        self.assertEqual((view["phase"], view["drafting"]), ("lobby", None))
        self.assertFalse(any(p["wonder"] for p in view["players"]))
        self.assertIn("error", self.send("start", host))
        self.send("bot", host)
        self.assertEqual(self.send("start", host)["drafting"], [0, 1])

    def table_of_three(self, **settings):
        keys = [self.register(n) for n in ("Host", "Guest", "Third")]
        self.code = self.send("create", keys[0], mode="random", **settings)["code"]
        for key in keys[1:]:
            self.send("join", key)
            self.send("ready", key, ready=True)
        return keys, self.send("start", keys[0])

    def pick(self, key):
        view = self.send("sync", key)
        return self.send("pick", key, round=view["round"], step=view["step"], index=0)

    def test_bot_covers_for_a_player_who_leaves(self):
        (host, guest, third), view = self.table_of_three(sides="A")
        self.pick(guest)
        self.pick(third)
        # The host was the last to decide, so leaving moves the game on.
        self.assertTrue(self.send("leave", host)["left"])
        view = self.send("sync", guest)
        self.assertEqual((view["step"], view["journal"][0]["covered"]), (1, [0]))
        self.assertEqual(view["players"][0]["away"], "left")
        self.pick(guest)
        self.assertEqual(self.pick(third)["step"], 2)
        # A page left open keeps polling, but only opening the game takes the seat back.
        self.send("sync", host, version=0)
        self.assertEqual(self.send("sync", guest)["players"][0]["away"], "left")
        self.assertTrue(self.send("sync", host)["back"])
        self.pick(guest)
        self.assertEqual(self.pick(third)["step"], 2)
        self.assertEqual(self.pick(host)["step"], 3)
        # Restoring the save keeps the record of what the bot played.
        rooms.games.clear()
        covered = [e["covered"] for e in self.send("sync", guest)["journal"]]
        self.assertEqual(covered, [[0], [0], []])

    def test_game_waits_when_everyone_leaves(self):
        keys, view = self.table_of_three(sides="A", pace="blitz")
        for key in keys:
            self.send("leave", key)
        path = rooms.DATA / (self.code + ".json")
        room = json.loads(path.read_text())
        self.assertEqual((room["phase"], room["log"]), ("playing", []))
        room["deadline"] = 1
        path.write_text(json.dumps(room))
        view = self.send("sync", keys[1])
        self.assertEqual(view["step"], 0)
        self.assertGreater(view["deadline"], view["now"])
        while view["phase"] == "playing":
            view = self.pick(keys[1])
        self.send("sync", keys[0])
        names = [p["name"] for p in self.send("rematch", keys[0])["players"]]
        self.assertEqual(names, ["Host", "Guest"])

    def test_rematch_deals_a_new_game(self):
        (host, guest, third), view = self.table_of_three(sides="A")
        self.send("leave", guest)
        self.send("leave", third)
        while view["phase"] == "playing":
            view = self.pick(host)
        self.send("sync", guest)
        self.send("sync", third)
        self.send("rematch", host)
        for key in (guest, third):
            self.send("ready", key, ready=True)
        view = self.send("start", host)
        self.assertEqual((view["phase"], view["step"], view["round"]), ("playing", 0, 2))

    def everyone_leaves_and_first_returns(self, keys):
        for key in keys:
            self.send("leave", key)
        view = self.send("sync", keys[0])
        return view["phase"], view["step"]

    def test_returning_after_picking_moves_the_game_on(self):
        keys, view = self.table_of_three(sides="A")
        self.pick(keys[0])
        self.assertEqual(self.everyone_leaves_and_first_returns(keys), ("playing", 1))

    def test_returning_after_choosing_a_side_starts_play(self):
        keys, view = self.table_of_three()
        wonder = next(iter(view["wonders"]))
        self.send("side", keys[0], round=1, wonder=wonder, side="A")
        self.assertEqual(self.everyone_leaves_and_first_returns(keys), ("playing", 0))

    def visited_long_ago(self):
        for k in rooms.seen:
            rooms.seen[k] -= rooms.EMPTY + 1

    def test_a_waiting_room_closes_when_everyone_is_gone(self):
        host, guest = self.register("Host"), self.register("Guest")
        self.code = self.send("create", host, mode="random")["code"]
        self.send("join", guest)
        with mock.patch.object(rooms, "STARTED", 0):
            self.visited_long_ago()
            self.send("sync", guest)
            rooms.close_empty_rooms()
            self.assertEqual(self.send("sync", host)["phase"], "lobby")
            self.visited_long_ago()
            rooms.close_empty_rooms()
        self.assertIn("nobody was in it", self.send("sync", host)["error"])
        self.assertEqual(self.send("directory", host)["rooms"], [])

    def test_an_empty_game_is_kept_for_its_players(self):
        keys, view = self.table_of_three(sides="A")
        other = self.register("Other")
        self.assertEqual(len(self.send("directory", other)["rooms"]), 1)
        with mock.patch.object(rooms, "STARTED", 0):
            self.visited_long_ago()
            rooms.close_empty_rooms()
            self.assertEqual(self.send("directory", other)["rooms"], [])
            self.assertEqual(len(self.send("directory", keys[0])["rooms"]), 1)
        self.assertEqual(self.send("sync", keys[0])["phase"], "playing")

    def test_host_changes_the_options_of_a_waiting_room(self):
        host, guest = self.register("Host"), self.register("Guest")
        self.code = self.send("create", host, mode="pick", capacity=4)["code"]
        change = lambda key=host, **q: self.send(
            "settings", key, **{"title": "Night game", "mode": "pick", **q}
        )
        self.send("join", guest, password="")
        giza = next(w for w in self.send("sync", host)["wonders"] if "Giza" in w)
        self.send("seat", guest, wonder=giza)
        self.send("ready", guest, ready=True)
        self.assertIn("Only the host", change(guest)["error"])
        # A new name or more seats leave everyone ready. New rules do not.
        view = change(capacity=5)
        self.assertEqual((view["title"], view["capacity"]), ("Night game", 5))
        self.assertTrue(view["players"][1]["ready"])
        view = change(capacity=5, sides="B", expansions=["cities"], pace="casual")
        self.assertFalse(view["players"][1]["ready"])
        self.assertEqual(
            (view["players"][1]["wonder"], view["players"][1]["side"]), (giza, "B")
        )
        self.assertTrue(any("Petra" in w for w in view["wonders"]))
        self.send("bot", host)
        self.send("bot", host)
        self.assertIn("4 players are here", change(capacity=3)["error"])
        # A private offer deals new Wonders and drops the old picks.
        view = change(capacity=4, mode="choice", choice_count=2, expansions=["cities"])
        self.assertEqual((len(view["wonders"]), view["players"][0]["wonder"]), (2, ""))
        self.assertIn("Not enough", change(mode="choice", choice_count=3, capacity=4)["error"])
        self.assertEqual(self.send("sync", host)["choice_count"], 2)
        view = change(mode="random", capacity=4, password="sesame")
        self.assertNotIn("choice_count", view)
        self.assertTrue(view["locked"])
        third = self.register("Third")
        self.send("remove", host, seat=3, name=view["players"][3]["name"])
        self.assertIn("Incorrect", self.send("join", third)["error"])
        self.assertTrue(change(mode="random", capacity=4)["locked"])
        self.assertFalse(change(mode="random", capacity=4, unlock=True)["locked"])
        self.assertIn("players", self.send("join", third))
        for key in (guest, third):
            self.send("ready", key, ready=True)
        self.assertEqual(self.send("start", host)["phase"], "setup")
        self.assertIn("error", change(mode="random"))

    def test_outlook_matches_building_the_card(self):
        room = dict(
            players=[
                dict(name=n, bot=bool(i), wonder=w, side="A")
                for i, (n, w) in enumerate(
                    zip("ABC", list(lobby_boards(("base",))))
                )
            ],
            expansions=["base", "leaders", "cities"],
            seed=5,
            log=[],
            pending={},
        )
        t = Table(room)
        g = t.env.game
        me, left, right = g.players[0], g.left_of(0), g.right_of(0)
        for city, names in (
            (me, ["Lumber Yard", "Apothecary"]),
            (left, ["Stone Pit", "Clay Pool"]),
            (right, ["Ore Vein"]),
        ):
            for name in names:
                city.add_card(t.cards[name])
        look = lambda name: t.outlook(0, t.cards[name])
        self.assertEqual(look("Workers Guild")["points"], 3)
        self.assertEqual(look("Workers Guild")["counts"], {1: 2, 2: 1})
        self.assertEqual(look("Vineyard")["coins"], 4)
        self.assertEqual(look("Dispensary")["science"], [1, 4])
        self.assertEqual(look("Walls")["shields"], 2)
        self.assertIsNone(look("Lumber Yard"))
        self.assertEqual([c.name for c in me.cards], ["Lumber Yard", "Apothecary"])
        self.assertEqual(g.score(0).science, 1)
        before = t.view(0, {})["prices"]["left"]
        self.assertEqual(before["stone"], 2)
        me.add_card(t.cards["West Trading Post"])
        self.assertEqual(t.view(0, {})["prices"]["left"]["stone"], 1)

    def test_a_card_promises_everything_it_gives(self):
        room = dict(
            players=[dict(name=n, bot=False, wonder=w, side="A") for n, w in zip("ABC", list(lobby_boards(("base",))))],
            expansions=["base", "leaders", "cities", "babel"],
            seed=5,
            log=[],
            pending={},
        )
        t = Table(room)
        while t.env.decision.value != "play":
            room["pending"] = {str(i): len(t.options(i)) - 1 for i in t.env.acting}
            t.resolve(room)
        g, me = t.env.game, t.env.game.players[0]
        for p in g.players:
            p.set_tower([])
        me.cards.clear(), me._names.clear(), me._cache.clear()
        look = lambda name: t.outlook(0, t.cards[name])
        self.assertEqual(look("Raider Camp")["points"], 1)
        me.tokens = [-1, -1]
        self.assertEqual((look("Memorial")["points"], look("Memorial")["coins"]), (2, 4))
        self.assertEqual(look("Telesilla")["points"], 2)
        self.assertEqual(me.tokens, [-1, -1])
        self.assertEqual(look("Nitocris")["points"], 1)
        me.add_card(t.cards["Xenophon"])
        self.assertEqual(look("Tavern")["coins"], 7)
        discard = lambda: next(a for _, a in t.options(0) if a["kind"] == "discard")
        self.assertEqual(discard()["gain"], 3)
        me.add_card(t.cards["Berenice"])
        t.choices.clear()
        self.assertEqual((look("Tavern")["coins"], discard()["gain"]), (8, 4))
        # Babel changes what a conflict is worth, and what a free card costs.
        self.assertEqual(g.war_worth(3), (5, 1))
        for p in g.players:
            p.set_tower([6, 19, 22])
        self.assertEqual((g.war_worth(3), g.war_worth(1)), ((3, 2), (0, 2)))
        t.choices.clear()
        blue = [a for i in range(3) for _, a in t.options(i) if a["kind"] == "build" and t.cards[a["name"]].color.value == "blue"]
        self.assertTrue(blue)
        self.assertEqual({a["tax"] for a in blue}, {1})

    def test_an_admin_can_close_any_room(self):
        keys, _ = self.table_of_three(sides="A")
        boss = self.register("Boss")
        close = lambda key: self.send("close", key)
        self.assertFalse(self.send("directory", boss)["admin"])
        self.assertIn("Only an admin", close(boss)["error"])
        before = self.send("sync", keys[0])
        self.assertEqual(before["phase"], "playing")
        with rooms.accounts.database(rooms.DATA) as db:
            db.execute("INSERT INTO admins SELECT id FROM users WHERE name='Boss'")
        with mock.patch.object(rooms, "STARTED", 0):
            self.visited_long_ago()
            self.assertEqual(len(self.send("directory", boss)["rooms"]), 1)
        hub = close(boss)
        self.assertTrue(hub["admin"])
        self.assertEqual([(r["status"], r["manage"]["reopen"]) for r in hub["rooms"]], [("closed", True)])
        self.assertEqual(self.send("directory", keys[0])["rooms"], [])
        self.assertIn("An admin closed", self.send("sync", keys[0])["error"])
        self.assertIn("already over", close(boss)["error"])
        self.assertIn("Only an admin", self.send("reopen", keys[0])["error"])
        self.assertEqual(len(self.send("reopen", boss)["rooms"]), 1)
        again = self.send("sync", keys[0])
        self.assertEqual((again["phase"], again["step"], again["cities"]), ("playing", before["step"], before["cities"]))
        self.assertIn("cannot be reopened", self.send("reopen", boss)["error"])
        self.code = "../ab"
        self.assertIn("not found", close(boss)["error"])

    def test_a_reopened_game_keeps_the_time_that_was_left(self):
        self.table_of_three(sides="A", pace="normal")
        path = rooms.DATA / f"{self.code}.json"
        left = json.loads(path.read_text())["deadline"] - rooms.time.time()
        admin = dict(admin=True)
        rooms.close_room(dict(code=self.code), admin)
        an_hour_later = rooms.time.time() + 3600
        with mock.patch.object(rooms.time, "time", return_value=an_hour_later):
            rooms.reopen_room(dict(code=self.code), admin)
        self.assertAlmostEqual(json.loads(path.read_text())["deadline"] - an_hour_later, left, delta=1)

    def test_change_password(self):
        here = self.register("Tester")
        there = self.send("login", name="Tester", password="test-only")["cookie"]
        change = lambda **q: self.send("password", here, **q)
        self.assertIn("incorrect", change(current="nope", password="longer-one")["error"])
        self.assertIn("8–128", change(current="test-only", password="short")["error"])
        self.assertIn("rooms", self.send("directory", there))
        self.assertIn("rooms", change(current="test-only", password="longer-one"))
        self.assertIn("rooms", self.send("directory", here))
        self.assertTrue(self.send("directory", there)["signedOut"])
        self.assertIn("error", self.send("login", name="Tester", password="test-only"))
        self.assertIn("rooms", self.send("login", name="Tester", password="longer-one"))

    def test_a_restart_does_not_close_rooms(self):
        host = self.register("Host")
        self.code = self.send("create", host, mode="random")["code"]
        rooms.seen.clear()
        with mock.patch.object(rooms, "STARTED", rooms.time.time()):
            rooms.close_empty_rooms()
        self.assertEqual(self.send("sync", host)["phase"], "lobby")

    def test_everyone_gets_time_to_return_to_a_quiet_game(self):
        keys, view = self.table_of_three(sides="A")
        for k in rooms.seen:
            rooms.seen[k] -= 9999
        view = self.send("sync", keys[1])
        self.assertFalse(any("away" in p for p in view["players"]))
        # Someone who stays away while another player is here is covered.
        for k in list(rooms.seen)[:1]:
            rooms.seen[k] -= rooms.AWAY + 1
        view = self.send("sync", keys[1])
        self.assertEqual(sum("away" in p for p in view["players"]), 1)

    def test_bot_covers_for_an_offline_player(self):
        keys, view = self.table_of_three(sides="A")
        host, guest, third = keys
        self.pick(guest)
        self.pick(third)
        with mock.patch.object(rooms, "AWAY", -1):
            view = self.send("sync", guest)
        self.assertEqual((view["step"], view["players"][0]["away"]), (1, "offline"))
        self.assertNotIn("away", view["players"][2])
        # An open page that reconnects gets the seat back by itself.
        back = self.send("sync", host, version=view["version"])
        self.assertTrue(back["back"])
        self.assertNotIn("away", back["players"][0])

    def test_leaving_while_choosing_sides(self):
        (host, guest, third), view = self.table_of_three()
        self.assertEqual(view["phase"], "setup")
        for key in (host, third):
            wonder = next(iter(self.send("sync", key)["wonders"]))
            self.send("side", key, round=1, wonder=wonder, side="B")
        self.send("leave", guest)
        view = self.send("sync", host)
        self.assertEqual(view["phase"], "playing")
        self.assertEqual([c["wonder_side"] for c in view["cities"]][::2], ["B", "B"])

    def test_old_pages_reload(self):
        host = self.register("Host")
        with urlopen(self.url + "/", timeout=5) as page:
            html = page.read().decode()
            self.assertEqual(page.headers["Cache-Control"], "no-cache")
        self.assertIn(f'data-build="{rooms.BUILD}"', html)
        self.assertIn(f'src="/js/app.js?v={server.asset("js/app.js")[2]}"', html)
        ask = {"as": "Host"}
        self.assertTrue(self.send("directory", host, **ask)["accountChanged"])
        self.assertIn("rooms", self.send("directory", host, build=rooms.BUILD, **ask))

    def test_every_page_has_an_address(self):
        script = (server.WEB / "js/app.js").read_text()
        for path in [*re.findall(r'\w+: "(/[\w-]*)"', re.search(r"const pagePaths = {.*?}", script)[0]), "/leaderboard/agents/ranked-all", "/leaderboard/scores", "/how-to-play/edifice", "/room/ABCDE"]:
            status, headers, body = self.fetch(path)
            self.assertEqual((status, headers["Content-Type"].split(";")[0]), (200, "text/html"), path)
            self.assertIn(b'src="/js/app.js?v=', body)
        for path in ("/nothing", "/room/ABC", "/leaderboard/a/b/c", "/games/x"):
            self.assertEqual(self.fetch(path)[0], 404, path)

    def fetch(self, path, **headers):
        try:
            with urlopen(Request(self.url + path, headers=headers), timeout=5) as response:
                return response.status, response.headers, response.read()
        except HTTPError as error:
            with error:
                return error.code, error.headers, error.read()

    def test_files_are_packed_and_kept(self):
        version = server.asset("js/app.js")[2]
        raw = (server.WEB / "js/app.js").read_bytes()
        status, headers, body = self.fetch(f"/js/app.js?v={version}", **{"Accept-Encoding": "gzip, br"})
        self.assertEqual((status, headers["Content-Encoding"]), (200, "gzip"))
        self.assertEqual(gzip.decompress(body), raw)
        self.assertIn("immutable", headers["Cache-Control"])
        # An address with another version may be an old page, so its answer is never kept.
        for address in ("/js/app.js", "/js/app.js?v=old"):
            status, headers, body = self.fetch(address)
            self.assertEqual((status, body, headers["Cache-Control"]), (200, raw, "no-cache"))
        self.assertEqual(self.fetch("/js/app.js", **{"If-None-Match": headers["ETag"]})[0], 304)
        self.assertIn("max-age=86400", self.fetch("/art/faces.webp")[1]["Cache-Control"])
        self.assertIn("default-src 'self'", self.fetch("/")[1]["Content-Security-Policy"])
        missing = self.fetch("/art/none.webp")
        self.assertEqual((missing[0], missing[1]["Cache-Control"]), (404, None))
        for address in ("/../seven_wonders/server.py", "/%2e%2e/seven_wonders/server.py", "/nothing.js", "/art/"):
            self.assertEqual(self.fetch(address)[0], 404)

    def test_solo_game(self):
        host = self.register("Host")
        for wrong in (dict(bots=4), dict(bots=-1), dict(bots="2"), dict(bots=2, strategy="best")):
            self.assertIn("error", self.send("create", host, capacity=4, mode="random", **wrong))
        self.assertEqual(self.send("directory", host)["rooms"], [])
        game = self.send("create", host, capacity=4, bots=3, mode="random", sides="A")
        self.assertEqual((game["phase"], len(game["hand"]), game["step"]), ("playing", 7, 0))
        self.code = game["code"]
        self.assertEqual(self.send("pick", host, index=0, round=1, step=0)["step"], 1)

    def test_a_refresh_waits_for_the_next_change(self):
        host, guest = self.register("Host"), self.register("Guest")
        self.code = self.send("create", host, capacity=3, mode="random", sides="A")["code"]
        version = self.send("join", guest)["version"]
        with ThreadPoolExecutor(2) as pool:
            start = time.monotonic()
            news = pool.submit(self.send, "sync", guest, version=version, wait=4)
            time.sleep(0.3)
            self.assertFalse(news.done())
            # Others are not held up by the waiting request.
            self.assertEqual(self.send("bot", host)["version"], version + 1)
            self.assertEqual(len(news.result()["players"]), 3)
            self.assertLess(time.monotonic() - start, 2)
        start = time.monotonic()
        self.assertEqual(self.send("sync", guest, version=version + 1, wait=0.3), {"unchanged": True, "deadline": None})
        self.assertGreater(time.monotonic() - start, 0.25)
        self.assertNotIn(self.code, rooms.waiters)

    def test_leave(self):
        host = self.register("Host")
        self.code = self.send("create", host)["code"]
        guest = self.register("Guest")
        self.send("join", guest)
        self.assertTrue(self.send("leave", guest)["left"])
        self.assertEqual(len(self.send("sync", host)["players"]), 1)
        self.assertTrue(self.send("leave", host)["left"])
        self.assertEqual(self.send("directory", guest)["rooms"], [])

    def test_portraits_and_reactions(self):
        host, guest = self.register("Host"), self.register("Guest")
        self.assertEqual(self.send("profile", host, name="Host", avatar=8)["avatar"], 8)
        for wrong in (55, -1, True, "p" + "0" * 24, "../server.py"):
            self.assertIn("error", self.send("profile", guest, name="Guest", avatar=wrong))
        self.code = self.send("create", host, sides="A")["code"]
        self.assertEqual(self.send("join", guest)["players"][0]["avatar"], 8)
        self.send("bot", host)
        self.send("ready", guest, ready=True)
        start = self.send("start", host)
        self.assertIn("error", self.send("react", guest, symbol="<script>"))
        self.send("react", guest, symbol="👏")
        reply = self.send("sync", host, version=start["version"])
        self.assertEqual(reply["reactions"][0]["symbol"], "👏")
        self.assertEqual(reply["reactions"][0]["seat"], 1)
        self.assertEqual(start["hand"], reply["hand"])
        self.assertEqual(start["step"], reply["step"])
        self.assertIn("error", self.send("react", guest, symbol="👏"))

    def test_social_profiles(self):
        host, guest = self.register("Host"), self.register("Guest")
        self.code = self.send("create", host)["code"]
        self.send("join", guest)
        typed = dict(linkedin="https://www.linkedin.com/in/some-one/?trk=x", x="@some_one", github="")
        hub = self.send("profile", host, name="Jack", avatar=3, links=typed)
        self.assertEqual(hub["links"], dict(linkedin="some-one", x="some_one"))
        # A change of name alone keeps them, and an empty field removes one.
        self.assertEqual(self.send("profile", host, name="Jack", avatar=3)["links"], hub["links"])
        room = self.send("sync", guest)
        self.assertEqual([p["links"] for p in room["players"][:2]], [hub["links"], {}])
        self.assertEqual(self.send("profile", host, name="Jack", avatar=3, links=dict(x="some_one"))["links"], dict(x="some_one"))
        # Only the handle of a known site is ever kept.
        for wrong in ("javascript:alert(1)", "https://evil.example/in/me", "a b", '"><script>', "https://x.com.evil.example/me"):
            for site in ("linkedin", "x", "instagram", "github"):
                self.assertIn("error", self.send("profile", host, name="Jack", avatar=3, links={site: wrong}))
        self.assertIn("error", self.send("profile", host, name="Jack", avatar=3, links="x"))

    def test_profile_photo(self):
        host = self.register("Host")
        photo = b"\xff\xd8\xff" + bytes(range(256)) * 90
        save = lambda image, **more: self.send(
            "profile", host, name="Host", photo=base64.b64encode(image).decode(), **more
        )
        for wrong in (b"<svg onload=alert(1)>", b"\xff\xd8\xff" + bytes(46000)):
            self.assertIn("error", save(wrong))
        key = save(photo)["avatar"]
        with urlopen(f"{self.url}/photo/{key}", timeout=5) as page:
            self.assertEqual(page.headers["Content-Type"], "image/jpeg")
            self.assertEqual(page.read(), photo)
        # A new name alone keeps the photo.
        hub = self.send("profile", host, name="Jack", avatar=key)
        self.assertEqual((hub["name"], hub["avatar"]), ("Jack", key))
        view = self.send("create", host)
        self.assertEqual(view["players"][0]["avatar"], key)
        # A painted portrait replaces the photo, which is then gone.
        self.send("profile", host, name="Jack", avatar=3)
        with self.assertRaises(HTTPError) as missing:
            urlopen(f"{self.url}/photo/{key}", timeout=5)
        self.assertEqual(missing.exception.code, 404)
        missing.exception.close()
        self.code = view["code"]
        self.assertEqual(self.send("sync", host)["players"][0]["avatar"], 3)

    def test_rename(self):
        host, guest = self.register("Host"), self.register("Guest")
        self.assertIn("error", self.send("profile", guest, name="hOST", avatar=1))
        self.assertIn("error", self.send("profile", guest, name="<b>", avatar=1))
        self.code = self.send("create", host, sides="A", mode="random")["code"]
        self.send("join", guest)
        self.send("bot", host)
        bot = self.send("sync", host)["players"][2]["name"]
        self.assertIn("error", self.send("profile", guest, name=bot, avatar=1))
        self.assertEqual(self.send("directory", guest)["name"], "Guest")
        self.send("ready", guest, ready=True)
        self.send("start", host)
        self.finish([host, guest])
        self.assertEqual(self.send("profile", guest, name="Elaine", avatar=5)["name"], "Elaine")
        view = self.send("sync", host)
        self.assertEqual([p["name"] for p in view["players"]], ["Host", "Elaine", bot])
        self.assertEqual(view["cities"][1]["name"], "Elaine")
        hub = self.send("directory", guest)
        self.assertEqual(hub["records"][0]["round"], 1)
        self.assertIn("Elaine", [p["name"] for p in hub["records"][0]["scores"]])
        review = self.send("review", guest, round=1)["review"]
        self.assertEqual(review["players"][1], dict(name="Elaine", avatar=5))
        self.assertEqual(review["cities"][1]["name"], "Elaine")
        self.assertIn("error", self.send("login", name="Guest", password="test-only"))
        self.assertIn("cookie", self.send("login", name="elaine", password="test-only"))

    def finish(self, keys):
        """Everyone takes their first choice until the game ends."""
        while True:
            for key in keys:
                view = self.send("sync", key)
                if view["phase"] == "finished":
                    return
                if view["me"] in view["waiting"]:
                    self.send("pick", key, step=view["step"], round=1, index=0)

    def choose_sides(self, keys):
        setup = self.send("start", keys[0])
        self.assertEqual(setup["phase"], "setup")
        self.assertNotIn("hand", setup)
        self.assertIsNone(setup["deadline"])
        self.assertFalse(setup["chosen"])
        self.assertTrue(all(not p["side"] for p in setup["players"]))
        for i in reversed(range(len(keys))):
            current = self.send("sync", keys[i])
            seat = current["me"]
            w = current["players"][seat]["wonder"]
            self.assertEqual(list(current["wonders"]), [w])
            self.assertTrue(all(p["side"] is None for p in current["players"]))
            for rnd, board, side in [(0, w, "B"), (1, "wrong", "A"), (1, w, "X")]:
                self.assertIn(
                    "error",
                    self.send("side", keys[i], round=rnd, wonder=board, side=side),
                )
            game = self.send("side", keys[i], round=1, wonder=w, side="A" if i else "B")
            if i:
                self.assertEqual(game["phase"], "setup")
                self.assertNotIn("cards", game)
                rooms.games.clear()
                self.assertIn(seat, self.send("sync", keys[i])["chosen"])
        return game

    def test_random_setup(self):
        host = self.register("Solo")
        self.code = self.send("create", host, mode="random", pace="blitz")["code"]
        for _ in range(2):
            self.send("bot", host)
        setup = self.send("start", host)
        self.assertEqual(setup["chosen"], [1, 2])
        self.assertIsNone(setup["deadline"])
        self.assertEqual(len({p["wonder"] for p in setup["players"]}), 3)
        w = setup["players"][0]["wonder"]
        view = self.send("side", host, wonder=w, side="B", round=1)
        self.assertEqual(view["cities"][0]["wonder_side"], "B")
        self.assertIsNotNone(view["deadline"])
        while view["phase"] == "playing":
            view = self.send("pick", host, step=view["step"], round=1, index=0)
        self.send("rematch", host)
        replay = self.send("review", host, round=1)["review"]
        self.assertEqual(replay["journal"], view["journal"])
        self.assertFalse({"seed", "log", "pending", "hand", "reserve"} & replay.keys())
        outsider = self.register("Outsider")
        self.assertIn("error", self.send("review", outsider, round=1))
        self.assertFalse(self.send("directory", outsider)["records"])
        setup = self.send("start", host)
        self.assertIsNone(setup["players"][0]["side"])
        self.assertIn(
            "error",
            self.send(
                "side", host, round=1, wonder=setup["players"][0]["wonder"], side="A"
            ),
        )

    def test_exclusive_wonders(self):
        keys = [self.register("Player" + str(i)) for i in range(7)]
        pool = self.send("directory", keys[0])["board_pools"]
        self.assertEqual(len(pool[""]), 7)
        self.assertEqual(len(pool["cities,leaders,wonderpack"]), 14)
        self.assertIn("Abu Simbel", pool["leaders,wonderpack"])
        self.assertNotIn("Abu Simbel", pool["wonderpack"])
        for count, capacity in [(1, 3), (2, 4), (3, 3), (4, 3)]:
            self.assertIn(
                "error",
                self.send(
                    "create",
                    keys[0],
                    mode="choice",
                    choice_count=count,
                    capacity=capacity,
                ),
            )
        room = self.send(
            "create",
            keys[0],
            mode="choice",
            capacity=7,
            choice_count=2,
            expansions=["leaders", "cities", "wonderpack"],
        )
        self.code = room["code"]
        with ThreadPoolExecutor(max_workers=6) as pool:
            joins = list(pool.map(lambda key: self.send("join", key), keys[1:]))
        self.assertTrue(all("wonders" in v for v in joins))
        views = [self.send("sync", key) for key in keys]
        choices = [list(v["wonders"]) for v in views]
        self.assertEqual(len({w for hand in choices for w in hand}), 14)
        self.assertTrue(all(len(hand) == 2 for hand in choices))
        self.assertNotIn("packets", views[0])
        self.assertTrue(all("packet" not in p for p in views[0]["players"]))
        self.assertIn("error", self.send("ready", keys[1], ready=True))
        self.assertIn("error", self.send("start", keys[0]))
        self.assertIn(
            "error", self.send("seat", keys[1], wonder=choices[0][1], side="B")
        )
        for i, key in enumerate(keys):
            self.send("seat", key, wonder=choices[i][0], side="A")
            if i:
                self.send("ready", key, ready=True)
        self.send("seat", keys[0], wonder=choices[0][1], side="B")
        for i, key in enumerate(keys):
            v = self.send("sync", key)
            self.assertEqual(list(v["wonders"]), choices[i])
            self.assertTrue(
                all(
                    not p["wonder"] and p["side"] is None
                    for j, p in enumerate(v["players"])
                    if j != v["me"]
                )
            )
        game = self.choose_sides(keys)
        self.assertEqual(game["cities"][0]["wonder"], choices[0][1])
        self.assertEqual(game["cities"][0]["wonder_side"], "B")
        self.assertEqual(len({c["wonder"] for c in game["cities"]}), 7)

    def test_exclusive_replacement_and_rematch(self):
        host, guest = self.register("Host"), self.register("Guest")
        v = self.send(
            "create",
            host,
            mode="choice",
            choice_count=3,
            capacity=3,
            expansions=["cities"],
            sides="B",
        )
        self.code = v["code"]
        initial = list(v["wonders"])
        self.assertEqual(len(initial), 3)
        self.assertIn("error", self.send("seat", host, wonder=initial[0], side="A"))
        self.send("seat", host, wonder=initial[0], side="B")
        hand = self.send("join", guest)["wonders"]
        self.send("bot", host)
        self.send("leave", guest)
        self.assertEqual(self.send("join", guest)["wonders"], hand)
        self.assertEqual(list(self.send("sync", host)["wonders"]), initial)
        self.send("remove", host, seat=2, name="Guest")
        self.send("bot", host)
        game = self.send("start", host)
        self.assertFalse(set(initial[1:]) & {c["wonder"] for c in game["cities"]})
        self.assertEqual(len({c["wonder"] for c in game["cities"]}), 3)
        while game["phase"] == "playing":
            self.assertLess(game["step"], 70)
            game = self.send("pick", host, round=1, step=game["step"], index=0)
        lobby = self.send("rematch", host)
        self.assertEqual(lobby["round"], 2)
        self.assertEqual(len(lobby["wonders"]), 3)
        self.assertFalse(lobby["players"][0]["wonder"])
        self.assertIn("error", self.send("start", host))
        self.send("seat", host, wonder=next(iter(lobby["wonders"])), side="B")
        self.assertEqual(self.send("start", host)["phase"], "playing")

    def test_four_people(self):
        keys = [self.register("User " + n) for n in "ABCD"]
        host = self.send(
            "create", keys[0], password="test-only", expansions=["leaders", "cities"]
        )
        self.code = host["code"]
        path = rooms.DATA / (self.code + ".json")  # a room from before ranked games
        path.write_text(json.dumps({k: v for k, v in json.loads(path.read_text()).items() if k != "ranked"}))
        self.assertIn("error", self.send("join", keys[1], password="bad"))
        self.assertTrue(self.send("sync", "bad")["signedOut"])
        for key in keys[1:]:
            self.assertIn("me", self.send("join", key, password="test-only"))
        self.assertIn("error", self.send("start", keys[1]))
        self.assertIn("error", self.send("start", keys[0]))
        name = next(iter(host["wonders"]))
        self.send("seat", keys[0], wonder=name, side="B")
        self.assertIn("error", self.send("seat", keys[1], wonder=name, side="A"))
        for key in keys[1:]:
            self.send("ready", key, ready=True)
        view = self.choose_sides(keys)
        self.assertEqual(view["decision"], "draft")
        self.assertEqual(view["cities"][0]["wonder_side"], "B")
        guest = self.send("sync", keys[1])
        self.assertFalse(set(guest["hand"]) & set(view["cards"]))
        self.assertFalse({"seed", "password", "log", "token", "pending"} & guest.keys())
        self.assertTrue(all("key" not in p for p in guest["players"]))
        hidden = view["hand"][0]
        move = dict(index=0, step=0, round=1)
        self.send("pick", keys[0], **move)
        self.assertNotIn(hidden, json.dumps(self.send("sync", keys[1])))
        rooms.games.clear()
        self.assertEqual(self.send("sync", keys[0])["pick"], 0)
        self.assertIsNone(self.send("undo", keys[0], **move)["pick"])
        with ThreadPoolExecutor(max_workers=4) as pool:
            while view["phase"] == "playing":
                step = view["step"]

                def choose(i):
                    return self.send("pick", keys[i], index=0, step=step, round=1)

                for reply in pool.map(choose, view["acting"]):
                    self.assertNotIn("error", reply)
                view = self.send("sync", keys[0])
                self.assertGreater(view["step"], step)
                self.assertLess(view["step"], 80)
                if view["step"] == 1:
                    self.assertIn("error", self.send("pick", keys[0], **move))
        self.assertEqual(view["age"], 3)
        self.assertEqual(view["phase"], "finished")
        self.assertEqual(len(view["cities"]), 4)
        self.assertEqual(len(self.send("directory", keys[2])["records"]), 1)
        self.assertEqual(len(self.send("directory", keys[2])["leaders"]), 4)
        directory = self.send("directory", keys[0])
        for row in directory["leaders"]:
            self.assertEqual(row["wins"], int(row["recent"][0][0] == 1))
        record = directory["records"][0]
        for score in record["scores"]:
            self.assertEqual(score["breakdown"]["total"], score["vp"])
            self.assertEqual(score["science"]["points"], score["breakdown"]["science"])
        self.assertEqual(self.send("rematch", keys[0])["round"], 2)
        self.assertEqual(self.send("directory", keys[0])["records"][0], record)
        self.assertEqual(self.send("sync", keys[1])["phase"], "lobby")
