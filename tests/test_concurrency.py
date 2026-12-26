"""Many requests at once: no move is lost or made twice, and saves always match the tables."""

import json
import random
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import test_game
from test_game import server
from seven_wonders.table import Table


class Crowd(unittest.TestCase):
    setUp, tearDown = test_game.FamilyRoom.setUp, test_game.FamilyRoom.tearDown
    send, register = test_game.FamilyRoom.send, test_game.FamilyRoom.register

    def ask(self, op, token, code="", **data):
        """Like ``send``, for a room of its own."""
        q = dict(op=op, code=code, **data)
        if op == "create":
            q.setdefault("seating", "fixed")
        try:
            return server.api(q, token.partition("=")[2])
        except ValueError as error:
            return dict(error=str(error))

    def together(self, *jobs):
        """Start every job at the same moment. A deadlock fails here instead of hanging the tests."""
        gate = threading.Barrier(len(jobs))

        def run(job):
            gate.wait(10)
            return job()

        pool = ThreadPoolExecutor(len(jobs))
        try:
            return [f.result(timeout=60) for f in [pool.submit(run, job) for job in jobs]]
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    def test_a_save_that_fails_halfway_is_not_lost(self):
        host, guest = self.register("Ada"), self.register("Bo")
        code = self.open_table(host, guest)
        path, swap = server.DATA / f"{code}.json", server.os.replace

        def pick(token):
            view = self.ask("sync", token, code)
            return self.ask("pick", token, code, step=view["step"], round=view["round"], index=0)

        # A network drive that is busy for a moment, and has already removed the old save.
        left = [3]

        def busy(tmp, target):
            if target == path and left[0]:
                left[0] -= 1
                path.unlink(missing_ok=True)
                raise PermissionError("busy")
            swap(tmp, target)

        with mock.patch.object(server.os, "replace", busy), mock.patch.object(server.time, "sleep"):
            self.assertEqual(pick(host)["pick"], 0)
        self.assertEqual((left, path.is_file()), ([0], True))

        # It stays busy. The move is in the new copy, so the game comes back with it.
        left[0] = 99
        with mock.patch.object(server.os, "replace", busy), mock.patch.object(server.time, "sleep"):
            with self.assertRaises(PermissionError):
                pick(guest)
        self.assertFalse(path.exists())
        self.assertIn(code, [r["code"] for r in self.ask("directory", host)["rooms"]])
        path.rename(path.with_suffix(".tmp"))
        view = self.ask("sync", host, code)
        self.assertEqual((view["phase"], view["step"]), ("playing", 1))

        # A copy that was not written in full does not count as a save.
        path.unlink()
        path.with_suffix(".tmp").write_text('{"phase": "pla')
        self.assertFalse(server.has_save(path))

    def test_two_requests_can_put_a_save_back_at_once(self):
        path = server.DATA / "ABCDE.json"
        for _ in range(50):
            path.unlink(missing_ok=True)
            path.with_suffix(".tmp").write_text('{"phase": "lobby"}')
            self.assertEqual(self.together(*[lambda: server.has_save(path)] * 4), [True] * 4)

    def open_table(self, host, guest, **options):
        code = self.ask("create", host, capacity=3, mode="random", sides="A", **options)["code"]
        self.ask("join", guest, code)
        self.ask("bot", host, code)
        self.ask("ready", guest, code, ready=True)
        self.assertEqual(self.ask("start", host, code)["phase"], "playing")
        return code

    def play_out(self, token, code):
        """Play one seat until the game ends, sending every move twice as a double click does."""
        while (view := self.ask("sync", token, code))["phase"] == "playing":
            if view["actions"] and view["pick"] is None:
                move = dict(step=view["step"], round=view["round"], index=random.randrange(len(view["actions"])))
                answers = [self.ask("pick", token, code, **move) for _ in range(2)]
                self.assertNotIn("error", answers[0])
                if answers[0]["step"] == view["step"]:
                    self.assertEqual(answers[0]["pick"], move["index"])
            else:
                time.sleep(0.001)
        return view

    def saved(self, code):
        return json.loads((server.DATA / f"{code}.json").read_text())

    def test_games_played_at_once_match_their_saves(self):
        people = [self.register(name) for name in ("Ann", "Ben", "Cleo", "Dan")]
        mixes = [[], ["leaders", "cities"], list(server.EXPANSIONS), ["armada"]]
        # Everyone also sits at a second table, and only two tables stay in memory.
        codes = [
            self.open_table(people[i], people[(i + 1) % 4], expansions=mix) for i, mix in enumerate(mixes)
        ]
        for code in codes:  # rooms from before ranked games count with any expansions
            path = server.DATA / f"{code}.json"
            path.write_text(json.dumps({k: v for k, v in self.saved(code).items() if k != "ranked"}))
        done = threading.Event()

        def visitor():
            while not done.is_set():
                self.assertIn("rooms", self.ask("directory", people[0]))
                for code in codes:
                    self.saved(code)

        def play():
            jobs = [
                lambda token=people[(i + k) % 4], code=code: self.play_out(token, code)
                for i, code in enumerate(codes)
                for k in (0, 1)
            ]
            try:
                return self.together(*jobs)
            finally:
                done.set()

        with mock.patch.object(server, "MAX_TABLES", 2), ThreadPoolExecutor(1) as pool:
            watching = pool.submit(visitor)
            views = play()
            watching.result(30)
        for i, code in enumerate(codes):
            room = self.saved(code)
            self.assertEqual(views[2 * i]["journal"], views[2 * i + 1]["journal"])
            self.assertEqual(Table(room).view(0, {})["journal"], views[2 * i]["journal"])
            self.assertEqual((len(room["results"]), room["pending"]), (1, {}))
        # Four games that ended at about the same time all count, once each.
        lobby = self.ask("directory", people[0])
        self.assertEqual(sum(p["games"] for p in lobby["leaders"]), 8)
        ranked = list(server.elo([self.saved(c)["results"][0] for c in sorted(codes)]))
        self.assertEqual(len(ranked), 4)
        self.assertEqual(
            {p["name"]: p["rating"] for p in lobby["leaders"]},
            {s["name"]: round(r) for result, _, ratings, _ in ranked
             for s, r in zip(result["scores"], ratings) if s["uid"] is not None},
        )

    def test_the_last_seats_go_to_one_person_each(self):
        people = [self.register(f"Player {i}") for i in range(10)]
        code = self.ask("create", people[0], capacity=5, mode="random")["code"]
        answers = self.together(*[lambda t=t: self.ask("join", t, code) for t in people[1:]])
        self.assertEqual(sum("error" not in a for a in answers), 4)
        self.assertEqual(len({a["me"] for a in answers if "error" not in a}), 4)
        self.assertEqual(self.saved(code)["version"], 5)
        self.together(*[lambda t=t: self.ask("leave", t, code) for t in people[1:]])
        self.assertEqual([p["name"] for p in self.saved(code)["players"]], ["Player 0"])

    def test_one_name_is_registered_once(self):
        answers = self.together(*[lambda: self.ask("register", "", name="Ann", password="test-only")] * 4)
        self.assertEqual(sorted("error" in a for a in answers), [False, True, True, True])

    def test_agents_cannot_open_more_tables_than_allowed(self):
        def opening():
            try:
                return server.agents.create(server, dict(name="Bot", players=3), "")
            except ValueError:
                return None

        with mock.patch.object(server, "AGENT_TABLES", 2):
            answers = self.together(*[opening] * 6)
        self.assertEqual(sum(a is not None for a in answers), 2)

    def test_a_slow_table_holds_up_nobody_else(self):
        host, guest = self.register("Host"), self.register("Guest")
        slow, quick = self.open_table(host, guest), self.open_table(host, guest)
        entered, release = threading.Event(), threading.Event()
        resolve = Table.resolve

        def stuck(table, room):
            if room["created"] == created:
                entered.set()
                release.wait(20)
            return resolve(table, room)

        created = self.saved(slow)["created"]
        move = dict(step=0, round=1, index=0)
        self.ask("pick", guest, slow, **move)
        with mock.patch.object(Table, "resolve", stuck), ThreadPoolExecutor(3) as pool:
            try:
                held = pool.submit(self.ask, "pick", host, slow, **move)
                self.assertTrue(entered.wait(10))
                others = lambda: (
                    self.ask("pick", guest, quick, **move),
                    self.ask("pick", host, quick, **move),
                    self.ask("directory", guest),
                    self.ask("login", "", name="Guest", password="test-only"),
                )
                answers = pool.submit(others).result(10)
                self.assertFalse(held.done())
                # The same table waits its turn, so nobody sees or saves half of a move.
                late = pool.submit(self.ask, "sync", guest, slow)
                time.sleep(0.1)
                self.assertFalse(late.done())
            finally:
                release.set()
            self.assertEqual((answers[1]["step"], held.result(10)["step"], late.result(10)["step"]), (1, 1, 1))

    def test_a_failed_save_leaves_the_table_as_it_was(self):
        host, guest = self.register("Host"), self.register("Guest")
        code = self.open_table(host, guest)
        other = self.open_table(host, guest)
        move = dict(step=0, round=1, index=0)
        self.ask("pick", guest, code, **move)
        with mock.patch.object(server.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            self.ask("pick", host, code, **move)
        self.assertNotIn(code, server.games)
        self.assertIn(other, server.games)
        view = self.ask("sync", host, code)
        self.assertEqual((view["step"], view["pick"], view["locked"]), (0, None, [1]))
        self.assertEqual(self.ask("pick", host, code, **move)["step"], 1)

    def test_deleting_renaming_and_waiting_during_play(self):
        host, guest = self.register("Host"), self.register("Guest")
        admin = self.register("Admin", admin=True)
        codes = [self.open_table(host, guest) for _ in range(6)]
        gone, kept = codes[:2], codes[2:]
        stop = threading.Event()
        rng = random.Random(4)

        def player(token):
            while not stop.is_set():
                code = rng.choice(codes)
                view = self.ask("sync", token, code)
                if view.get("actions") and view["pick"] is None:
                    self.ask("pick", token, code, step=view["step"], round=1, index=0)
                self.ask("chat", token, code, message="Hello")

        def waiting(token, code):
            # Through the web server, whose answer comes when the room changes or disappears.
            while not stop.is_set():
                version = self.ask("sync", token, code).get("version")
                if version is None:
                    return
                server.wait_for_change(code, version, 1)

        def names():
            for i in range(12):
                user = self.ask("profile", guest, name=f"Guest {i}", avatar=i)
                self.assertNotIn("error", user)

        def deletions():
            for code in gone:
                for op in ("delete", "restore", "delete", "purge"):
                    while True:
                        room = self.saved(code)
                        q = dict(created=room["created"], version=room["version"], confirm="DELETE")
                        if "error" not in self.ask(op, admin, code, **q):
                            break

        def housekeeping():
            while not stop.is_set():
                server.close_empty_rooms()
                server.erase_old_agent_tables()
                self.assertIn("rooms", self.ask("directory", admin))

        def changes():
            try:
                self.together(names, deletions)
            finally:
                stop.set()

        self.together(
            changes, housekeeping, *[lambda t=t: player(t) for t in (host, guest, host, guest)],
            *[lambda c=c: waiting(host, c) for c in codes],
        )
        self.assertEqual({p.stem for p in server.DATA.glob("*.json")}, set(kept))
        self.assertFalse(set(gone) & set(server.games))
        self.assertFalse(server.waiters)
        self.assertEqual(server.ROOMS.inside, 0)
        for code in kept:
            room = self.saved(code)
            self.assertEqual(room["players"][1]["name"], "Guest 11")
            view = self.ask("sync", host, code)
            self.assertEqual(view["step"], len(room["log"]))
            server.games.pop(code)
            self.assertEqual(self.ask("sync", host, code)["journal"], view["journal"])
        with server.accounts.database(server.DATA) as db:
            left = {row[0] for row in db.execute("SELECT DISTINCT channel FROM messages")}
        self.assertLessEqual(left, set(kept))


if __name__ == "__main__":
    unittest.main()
