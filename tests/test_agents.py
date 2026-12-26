import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from unittest import mock
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from seven_wonders import agents
from seven_wonders import server
from agent_matches import play_match
from web import play_agent
from test_game import FamilyRoom as Room


class Agents(Room):
    """AI agents sit down with a room code and play through web requests or MCP."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        pause = mock.patch.object(agents, "WAIT", 0)
        pause.start()
        cls.addClassCleanup(pause.stop)

    def ask(self, path, body=None, **query):
        address = f"{self.url}/agent/{path}" + (f"?{urlencode(query)}" if query else "")
        data = None if body is None else json.dumps(body).encode()
        try:
            with urlopen(Request(address, data=data), timeout=5) as response:
                return json.load(response)
        except HTTPError as error:
            self.assertEqual(error.code, 400)
            with error:
                return json.load(error)

    def tool(self, method, **params):
        body = json.dumps(dict(jsonrpc="2.0", id=7, method=method, params=params)).encode()
        with urlopen(Request(self.url + "/mcp", data=body), timeout=5) as response:
            answer = json.load(response)
        self.assertEqual(answer["id"], 7)
        return answer.get("result", answer.get("error"))

    def table(self, **options):
        host = self.register("Host")
        self.code = self.send("create", host, capacity=3, sides="A", **options)["code"]
        return host

    def test_expert_bots(self):
        host = self.table(mode="random", expansions=[])
        self.send("bot", host)
        name = self.send("sync", host)["players"][1]["name"]
        room = self.send("strategy", host, seat=1, name=name, strategy="neural")
        self.assertEqual(room["players"][1]["strategy"], "neural")
        room = self.send("settings", host, capacity=3, sides="A", mode="random", expansions=["cities"])
        self.assertEqual(room["players"][1]["strategy"], "neural")
        game = self.ask("create", dict(name="Claude", level="expert", players=3, expansions=["cities", "leaders"]))
        key = game["key"]
        for _ in range(40):
            if game["phase"] == "finished":
                break
            game = self.ask("move", dict(key=key, turn=game["turn"], choice=1))
        self.assertEqual(game["phase"], "finished")

    def test_expert_for_the_owner(self):
        host = self.table(mode="random")
        name = self.send("bot", host)["players"][1]["name"]
        owner = self.send("create", self.register("Owner"))  # any other account
        self.assertTrue(owner["expert_bot"])
        with mock.patch.object(server, "EXPERT_BOT", "1"):
            first = self.send("strategy", host, seat=1, name=name, strategy="neural")
            self.assertEqual((first["expert_bot"], first["players"][1]["strategy"]), (True, "neural"))
        with mock.patch.object(server, "EXPERT_BOT", "2, 11"):
            self.assertFalse(self.send("sync", host)["expert_bot"])
            self.assertIn("not open to everyone", self.send("strategy", host, seat=1, name=name, strategy="neural")["error"])
            self.assertIn("not open to everyone", json.dumps(self.ask("create", dict(name="Claude", level="expert"))))

    def test_join_and_play(self):
        host = self.table(mode="random")
        # The whole room link works too.
        agent = self.ask("join", dict(room=f"{self.url}/#{self.code.lower()}", name="Claude"))
        self.assertFalse(agent["your_turn"])
        self.send("bot", host)
        lobby = self.send("sync", host)["players"]
        self.assertTrue(lobby[1]["agent"] and lobby[1]["ready"] and not lobby[1]["bot"])
        self.assertNotIn("uid", lobby[1])
        self.assertNotIn(agent["key"], (server.DATA / f"{self.code}.json").read_text())
        started = self.send("start", host)
        # The table waits for the agent like for anyone else.
        self.assertEqual(started["step"], 0)
        self.send("pick", host, index=0, round=1, step=0)
        self.assertEqual(self.send("sync", host)["step"], 0)
        state = self.ask("state", key=agent["key"])
        self.assertTrue(state["your_turn"])
        self.assertEqual(len(state["hand"]), 7)
        self.assertEqual((state["left"]["seat"], state["right"]["seat"]), ("your left neighbor", "your right neighbor"))
        self.assertTrue(all(re.match(rf"{k}\. ", c) for k, c in enumerate(state["choices"], 1)))
        stale = self.ask("move", dict(key=agent["key"], turn="old", choice=1))
        self.assertIn("moved on", stale["error"])
        wrong = self.ask("move", dict(key=agent["key"], turn=state["turn"], choice=99))
        self.assertIn("choice from 1", wrong["error"])
        after = self.ask("move", key=agent["key"], turn=state["turn"], choice=1)
        self.assertEqual(after["turn_number"], 2)
        self.assertIn("Claude", after["recent"][-1])
        self.assertEqual(self.send("sync", host)["step"], 1)

    def test_sees_only_its_own_hand(self):
        host = self.table(mode="random")
        agent = self.ask("join", dict(room=self.code, name="Claude"))
        self.send("bot", host)
        view = self.send("start", host)
        state = self.ask("state", key=agent["key"])
        mine = {c["card"] for c in state["hand"]}
        text = json.dumps(state)
        for card in set(view["hand"]) - mine:
            # A card may still be named as something one of the agent's cards unlocks.
            self.assertNotIn(f'"card": "{card}"', text)
            self.assertNotIn(f"Discard {card} ", text)

    def test_drafts_wonders_and_sides(self):
        host = self.register("Host")
        self.code = self.send("create", host, capacity=3, mode="draft", sides="free")["code"]
        agent = self.ask("join", dict(room=self.code, name="Claude"))
        self.send("bot", host)
        offer = self.send("start", host)["offer"]
        state = self.ask("state", key=agent["key"])
        self.assertEqual((state["your_turn"], len(state["choices"])), (True, 3))
        waiting = self.ask("move", dict(key=agent["key"], turn=state["turn"], choice=2))
        self.assertEqual((waiting["your_turn"], "choices" in waiting), (False, False))
        self.assertIn("waiting for Host", waiting["message"])
        self.send("seat", host, wonder=offer[0])
        state = self.ask("state", key=agent["key"])
        self.assertEqual((state["phase"], len(state["choices"])), ("setup", 2))
        self.assertNotIn("choices", self.ask("move", dict(key=agent["key"], turn=state["turn"], choice=2)))
        me = json.loads((server.DATA / f"{self.code}.json").read_text())["players"][1]
        self.assertEqual(me["side"], "B")

    def test_mcp(self):
        self.table(mode="random")
        self.assertEqual(self.tool("initialize", protocolVersion="2025-03-26")["protocolVersion"], "2025-03-26")
        tools = {t["name"] for t in self.tool("tools/list")["tools"]}
        self.assertEqual(tools, {"create_game", "join_game", "play_ranked", "game_state", "make_move", "look_up_cards", "say", "leave_game"})
        joined = self.tool("tools/call", name="join_game", arguments=dict(room=self.code, name="Codex"))
        key = json.loads(joined["content"][0]["text"])["key"]
        self.tool("tools/call", name="say", arguments=dict(key=key, message="Hello"))
        state = json.loads(self.tool("tools/call", name="game_state", arguments=dict(key=key))["content"][0]["text"])
        self.assertEqual(state["chat"], ["Codex: Hello"])
        failed = self.tool("tools/call", name="make_move", arguments=dict(key=key, turn="x", choice=1))
        self.assertTrue(failed["isError"])
        self.assertEqual(self.tool("nope")["code"], -32601)
        note = Request(self.url + "/mcp", data=b'{"jsonrpc":"2.0","method":"notifications/initialized"}')
        with urlopen(note, timeout=5) as response:
            self.assertEqual(response.status, 202)

    def test_a_table_of_its_own(self):
        """An agent can play a whole game against bots without a person."""
        state = self.ask("create", dict(name="Claude", players=3, level="easy", expansions=["leaders"]))
        self.code, key, picks = state["room"], state["key"], 0
        while state["phase"] != "finished":
            self.assertTrue(state["your_turn"], state["message"])
            state = self.ask("move", dict(key=key, turn=state["turn"], choice=1))
            picks += 1
        self.assertGreater(picks, 18)
        self.assertEqual(len(state["scores"]), 3)
        self.assertNotIn("rematch", state["message"])
        # People neither see the table nor get in, and it does not count for the leaderboard.
        person = self.register("Person")
        lobby = self.send("directory", person)
        self.assertEqual((lobby["rooms"], lobby["leaders"]), ([], []))
        self.assertIn("error", self.send("join", person))
        path = server.DATA / f"{self.code}.json"
        server.erase_old_agent_tables()
        self.assertTrue(path.exists())
        os.utime(path, (0, 0))
        server.erase_old_agent_tables()
        self.assertFalse(path.exists())
        self.assertEqual(list((server.DATA / "reviews").iterdir()), [])

    def test_agent_tables_wake_players_without_invalidating_the_human_lobby(self):
        person = self.register("Observer")
        with mock.patch.object(server.time, "time", return_value=time.time()):
            version = self.send("directory", person)["directoryVersion"]
            first = self.ask("create", dict(name="Lyra", players=3, bots=1))
            code = first["room"]
            with ThreadPoolExecutor(1) as pool:
                news = pool.submit(self.ask, "state", dict(key=first["key"], wait=4))
                limit = time.monotonic() + 2
                while code not in server.waiters and time.monotonic() < limit:
                    time.sleep(0.01)
                self.assertIn(code, server.waiters)
                self.ask("state", dict(key=first["key"], wait=0.05))
                self.assertIn(code, server.waiters)
                self.ask("join", dict(room=code, name="Vega"))
                self.assertTrue(news.result(timeout=2)["your_turn"])
            self.assertNotIn(code, server.waiters)
            self.assertTrue(self.send("directory", person, directoryVersion=version).get("unchanged"))
            os.utime(server.DATA / f"{code}.json", (0, 0))
            server.erase_old_agent_tables()
            self.assertTrue(self.send("directory", person, directoryVersion=version).get("unchanged"))

    def test_a_declined_build_is_told(self):
        """The log also has moves without a card, and an agent reads the last three events."""
        host = self.table(mode="random")
        agent = self.ask("join", dict(room=self.code, name="Claude"))
        self.send("bot", host)
        self.send("start", host)
        self.ask("state", key=agent["key"])
        event = dict(age=1, turn=1, moves=[dict(seat=0, kind="skip")], trades=[], conflicts=[])
        table = server.games[self.code]
        table.journal.append(event)
        table._views.clear()
        self.assertIn("Host declined", self.ask("state", key=agent["key"])["recent"][-1])

    def test_agents_play_each_other(self):
        first = self.ask("create", dict(name="One", players=3, bots=1))
        self.assertIn("1 seat free", first["message"])
        self.code = first["room"]
        self.assertIn("error", self.send("join", self.register("Person")))
        second = self.ask("join", dict(room=self.code, name="Two"))
        keys = {"One": first["key"], "Two": second["key"]}
        for step in range(3):
            for name, key in keys.items():
                state = self.ask("state", key=key)
                self.assertTrue(state["your_turn"])
                if state["phase"] == "playing":
                    self.assertEqual(state["you"]["player"], name)
                self.ask("move", dict(key=key, turn=state["turn"], choice=1))
        # When one agent goes silent, a bot covers for it and the other plays on.
        server.seen[self.code, agents.person(keys["Two"], "")["id"]] = 0
        state = self.ask("state", key=keys["One"])
        turn = state["turn_number"]
        self.assertEqual(self.ask("move", dict(key=keys["One"], turn=state["turn"], choice=1))["turn_number"], turn + 1)

    def test_table_options(self):
        for wrong in (dict(players=8), dict(players="x"), dict(bots=4), dict(level="max"), dict(expansions=["chess"])):
            self.assertIn("error", self.ask("create", {"name": "Claude", **wrong}))
        self.assertEqual(list(server.DATA.glob("*.json")), [])
        # The same fields work in an address.
        self.assertIn("key", self.ask("create", name="Claude", players=5, bots=4, expansions="cities,leaders"))
        with mock.patch.object(server, "AGENT_TABLES", 1):
            self.assertIn("Too many", self.ask("create", dict(name="Claude"))["error"])

    def test_look_up_cards(self):
        key = self.ask("create", dict(name="Claude", players=3, bots=1))["key"]
        found = self.ask("cards", key=key, age=1, color="green")["cards"]
        self.assertEqual(len(found), 3)
        self.assertTrue(all("green, Age I)" in line for line in found))
        self.assertEqual(len(self.ask("cards", key=key, search="Philosophers Guild")["cards"]), 1)
        everything = self.ask("cards", key=key)["cards"]
        self.assertFalse([line for line in everything if "(white" in line or "(black" in line])

    def test_a_waiting_agent_hears_at_once(self):
        host = self.table(mode="random")
        agent = self.ask("join", dict(room=self.code, name="Claude"))
        self.send("bot", host)
        with ThreadPoolExecutor(1) as pool:
            waiting = pool.submit(self.ask, "state", key=agent["key"], wait=4)
            time.sleep(0.2)
            start = time.monotonic()
            self.send("start", host)
            self.assertTrue(waiting.result()["your_turn"])
            self.assertLess(time.monotonic() - start, 0.8)

    def test_guards(self):
        host = self.table(mode="random", password="secret")
        self.assertIn("password", self.ask("join", dict(room=self.code, name="Claude"))["error"])
        self.assertIn("error", self.ask("join", dict(room="ABCDE", name="Claude")))
        self.assertIn("error", self.ask("join", dict(room=self.code, name="<b>", password="secret")))
        agent = self.ask("join", dict(room=self.code, name="Claude", password="secret"))
        self.assertIn("error", self.ask("join", dict(room=self.code, name="claude", password="secret")))
        self.assertIn("error", self.ask("state", key=self.code + "-guess"))
        self.assertIn("error", self.ask("state", key="../accounts"))
        # The host can send an agent away, and then its key is worth nothing.
        self.send("remove", host, seat=1, name="Claude")
        self.assertIn("no longer", self.ask("state", key=agent["key"])["error"])

    def test_agents_are_not_ranked_and_do_not_keep_a_game_going_alone(self):
        host = self.table(mode="random")
        agent = self.ask("join", dict(room=self.code, name="Claude"))
        self.send("bot", host)
        self.send("start", host)
        path = server.DATA / f"{self.code}.json"
        self.send("leave", host)
        state = self.ask("state", key=agent["key"])
        self.ask("move", dict(key=agent["key"], turn=state["turn"], choice=1))
        # The person left, so the table waits for them.
        self.assertEqual(json.loads(path.read_text())["log"], [])
        self.send("sync", host)
        self.assertEqual(self.send("pick", host, index=0, round=1, step=0)["step"], 1)
        room = json.loads(path.read_text())
        table = server.Table(room)
        server.record_result(room, table)
        ids = {s["name"]: s["uid"] for s in room["results"][0]["scores"]}
        self.assertIsNone(ids["Claude"])
        self.assertIsNotNone(ids["Host"])

    def test_guide(self):
        with urlopen(self.url + "/agent.md", timeout=5) as response:
            text = response.read().decode()
        self.assertIn(self.url + "/agent/join", text)
        self.assertNotIn("{BASE}", text)

    def test_structured_moves_match_numbered_choices(self):
        host = self.table(mode="choice")
        seat = self.ask("join", dict(room=self.code, name="Lyra", format="structured"))
        self.assertEqual([m["choice"] for m in seat["moves"]], [1, 2])
        self.assertEqual(set(seat["wonders"]), {m["wonder"] for m in seat["moves"]})
        self.send("bot", host)
        offer = self.send("sync", host)["wonders"]
        self.assertFalse(set(offer).intersection(seat["wonders"]))
        self.send("seat", host, wonder=next(iter(offer)))
        self.ask("move", dict(key=seat["key"], turn=seat["turn"], choice=1))
        self.send("start", host)
        normal = self.ask("state", dict(key=seat["key"]))
        response = self.tool("tools/call", name="game_state",
                             arguments=dict(key=seat["key"], format="structured"))
        data = json.loads(response["content"][0]["text"])
        self.assertEqual(data["turn"], normal["turn"])
        self.assertEqual([m["choice"] for m in data["moves"]], list(range(1, len(normal["choices"]) + 1)))
        self.assertTrue(all("index" not in m for m in data["moves"]))
        choice = play_agent.choose(data)
        moved = self.ask("move", dict(key=seat["key"], turn=data["turn"], choice=choice))
        self.assertFalse(moved["your_turn"])
        self.assertNotIn("choices", moved)

    def test_an_agent_sees_its_partner_and_the_team_result(self):
        seat = self.ask("create", dict(name="Lyra", players=4, expansions=["armada"], teams=True))
        key = seat["key"]
        seat = self.ask("move", dict(key=key, turn=seat["turn"], choice=1))  # the side of the board
        self.assertEqual(seat["left"]["seat"], "your left neighbor and partner")
        self.assertEqual(seat["right"]["seat"], "your right neighbor")
        self.assertEqual((seat["partner"]["name"], len(seat["partner"]["hand"])), (seat["left"]["player"], 8))
        while seat["phase"] != "finished":
            seat = self.ask("move", dict(key=key, turn=seat["turn"], choice=1))
        self.assertEqual((len(seat["teams"]), len(seat["winners"]) % 2), (2, 0))

    def test_babel_moves_use_only_the_agents_tiles(self):
        host = self.table(mode="random", expansions=["babel"])
        agent = self.ask("join", dict(room=self.code, name="Lyra"))
        self.send("bot", host)
        view = self.send("start", host)
        query = dict(key=agent["key"], format="structured")
        while view["decision"] == "tile":
            draft = self.ask("state", query)
            tiles = {m["tile"] for m in draft["moves"]}
            self.assertTrue(tiles.isdisjoint(a["tile"] for a in view["actions"]))
            self.assertTrue(all(m["rule"] == agents.TILES[m["tile"]] for m in draft["moves"]))
            self.ask("move", dict(query, choice=play_agent.choose(draft), turn=draft["turn"]))
            view = self.send("pick", host, round=1, step=view["step"], index=0)
        state = self.ask("state", query)
        tower = [m for m in state["moves"] if m["kind"] == "tower"]
        self.assertEqual({str(m["tile"]) for m in tower}, set(state["babel"]["your_tiles"]))
        self.assertEqual(len(set(m["tile"] for m in tower)), 3)
        self.assertTrue(all(m["tile"] not in view["tower"]["mine"] for m in tower))
        self.ask("move", dict(query, choice=tower[0]["choice"], turn=state["turn"]))
        view = self.send("pick", host, round=1, step=view["step"], index=0)
        self.assertIn([1, tower[0]["tile"]], view["tower"]["laid"])

    def test_room_wakes_waiting_agents(self):
        host = self.table(mode="random")
        agent = self.ask("join", dict(room=self.code, name="Lyra"))
        self.send("bot", host)
        with ThreadPoolExecutor(1) as pool:
            answer = pool.submit(self.ask, "state", dict(key=agent["key"], wait=4))
            limit = time.monotonic() + 2
            while self.code not in server.waiters and time.monotonic() < limit:
                time.sleep(0.01)
            self.assertIn(self.code, server.waiters)
            self.send("start", host)
            self.assertTrue(answer.result(timeout=2)["your_turn"])
            self.assertNotIn(self.code, server.waiters)

    def test_sample_agent_finishes_with_people_and_bots(self):
        host = self.register("Host")
        with mock.patch.object(agents, "WAIT", 2):
            view = play_match(self, host, 3, list(server.EXPANSIONS), "draft", "free")
        self.assertIn("draft", {e["decision"] for e in view["journal"]})
        self.assertEqual({p["name"] for p in view["players"]}, {"Lyra", "Host", "Athena"})


# Inheriting the helpers would also run every room test a second time.
for name in [n for n in dir(Room) if n.startswith("test_")]:
    setattr(Agents, name, None)
del Room
