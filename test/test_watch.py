"""People without a seat can follow a game, and never learn what the players hold."""
import json
import re
import unittest
from pathlib import Path

import test_game
from test_game import server

SECRET = ("hand", "actions", "reserve", "causes", "hints", "outlook", "blocked_stages")


class Watching(unittest.TestCase):
    setUp, tearDown = test_game.FamilyRoom.setUp, test_game.FamilyRoom.tearDown
    send, register = test_game.FamilyRoom.send, test_game.FamilyRoom.register

    def open_table(self, **options):
        host, guest, friend = map(self.register, ("Host", "Guest", "Friend"))
        self.code = self.send("create", host, capacity=3, sides="A", seating="fixed", **options)["code"]
        self.send("join", guest, password=options.get("password", ""))
        self.send("bot", host)
        self.send("ready", guest, ready=True)
        return host, guest, friend

    def refused(self, token, **data):
        return self.send("watch", token, **data)["error"]

    def test_a_whole_game(self):
        host, guest, friend = self.open_table(expansions=["leaders", "cities", "babel", "armada", "edifice"])
        self.assertIn("Nobody is playing", self.refused(friend))
        self.send("start", host)
        steps = 0
        while (mine := self.send("sync", host))["phase"] == "playing":
            for seat in range(3):
                view = self.send("watch", friend, seat=seat)
                self.assertEqual((view["me"], view["watching"], view["pick"]), (seat, True, None))
                self.assertFalse(any(view[k] for k in SECRET))
                self.assertFalse((view["tower"] or {}).get("mine"))
                shown = {n for c in view["cities"] for n in c["cards"] + c.get("shipyard", {}).get("islands", [])}
                self.assertLessEqual(set(view["cards"]), shown)
            self.assertEqual(self.send("sync", host)["watchers"], ["Friend"])
            for token in (host, guest):
                view = self.send("sync", token)
                if view["phase"] == "playing" and view["actions"] and view["pick"] is None:
                    self.send("pick", token, step=view["step"], round=view["round"], index=steps % len(view["actions"]))
            steps += 1
        self.assertEqual(self.send("watch", friend)["phase"], "finished")
        self.assertNotIn("uid", json.dumps(self.send("watch", friend)["players"]))

    def test_only_with_the_password_and_without_a_move(self):
        host, guest, friend = self.open_table(password="olive")
        self.send("start", host)
        self.assertIn("password", self.refused(friend))
        view = self.send("watch", friend, password="olive")
        self.assertTrue(self.send("watch", friend, password="olive", version=view["version"])["unchanged"])
        self.assertIn("no longer have a seat", self.send("pick", friend, step=0, round=1, index=0)["error"])
        for seat in (-1, 3, "0", True):
            self.refused(friend, password="olive", seat=seat)
        # A player who watches gets their own seat back.
        self.assertFalse(self.send("watch", guest)["watching"])

    def test_every_leader_who_speaks_has_a_voice(self):
        public = Path(server.__file__).parent / "public"
        source = (public / "voices.js").read_text()
        lines = json.loads(source[source.index("{"):source.rindex("}") + 1])
        catalog = (public / "card-data.js").read_text()
        for name in lines:
            self.assertIn(json.dumps(name), catalog)
        self.assertEqual({re.sub("[^a-z]", "", n.lower()) for n in lines}, {p.stem for p in (public / "voices").glob("*.mp3")})


if __name__ == "__main__":
    unittest.main()
