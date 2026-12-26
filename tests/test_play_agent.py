"""Play complete games with the Python file served to invited agents."""

from http.client import IncompleteRead
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from urllib.request import urlopen

from web import play_agent
import test_game


class StandalonePlayer(unittest.TestCase):
    def setUp(self):
        self.host = test_game.FamilyRoom()
        self.host.setUp()
        self.addCleanup(self.host.tearDown)
        self.url = self.host.url
        self.folder = Path(self.host.tmp.name)
        player = self.folder / "play_agent.py"
        with urlopen(self.url + "/play_agent.py", timeout=5) as response:
            player.write_bytes(response.read())
        self.command = [sys.executable, "-IS", str(player), "--json"]

    def run_player(self, *args):
        result = subprocess.run(self.command + list(args), cwd=self.folder, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(re.search(r"[A-Z2-9]{5}-[\w-]{20,}", result.stdout + result.stderr))
        return json.loads(result.stdout)

    def test_downloaded_player_can_start_without_a_host(self):
        result = self.run_player("--create", self.url, "--players", "3", "--level", "easy",
                                 "--expansions", "leaders", "babel")
        self.assertEqual(set(result), {"scores", "winners"})
        save, = self.folder.glob("?????.json")
        room = json.loads(save.read_text())
        self.assertEqual(room["phase"], "finished")
        self.assertEqual(set(room["expansions"]), {"base", "leaders", "babel"})
        self.assertEqual([p["strategy"] for p in room["players"] if p["bot"]], ["random", "random"])
        scores = room["results"][0]["scores"]
        self.assertEqual(result["winners"], [p["name"] for p in scores if p["won"]])
        self.assertEqual({s["player"]: s["total"] for s in result["scores"]},
                         {p["name"]: p["vp"] for p in scores})

    def test_another_agent_can_join_from_the_printed_link(self):
        args = ["--create", self.url, "--players", "3", "--bots", "1"]
        log = self.folder / "progress.log"
        with log.open("w") as progress, subprocess.Popen(
            self.command + args, cwd=self.folder, stdout=subprocess.PIPE, stderr=progress, text=True
        ) as creator:
            try:
                deadline = time.monotonic() + 8
                while not (invite := re.search(re.escape(self.url) + r"/room/[A-Z2-9]{5}\b", log.read_text())):
                    if creator.poll() is not None or time.monotonic() > deadline:
                        self.fail("The creator did not print a join link while waiting for the other agent.")
                    time.sleep(0.02)
                guest = self.run_player(invite.group(), "--name", "Vega")
                output, _ = creator.communicate(timeout=10)
            finally:
                if creator.poll() is None:
                    creator.kill()
        self.assertEqual(creator.returncode, 0)
        self.assertEqual(json.loads(output), guest)
        self.assertTrue({"Lyra", "Vega"} <= {s["player"] for s in guest["scores"]})

    def test_lost_move_response_does_not_repeat_the_move(self):
        real_request = play_agent.request
        turns = []

        def drop_first_reply(base, action, **payload):
            answer = real_request(base, action, **payload)
            if action == "move":
                turns.append(payload["turn"])
                if len(turns) == 1:
                    raise IncompleteRead(b"")
            return answer

        with patch.object(play_agent, "request", drop_first_reply):
            result = play_agent.play(self.url, "Lyra", create={}, report=lambda _: None)
        self.assertEqual(result["phase"], "finished")
        self.assertEqual(len(result["scores"]), 4)
        self.assertEqual(len(turns), len(set(turns)))

    def test_rejects_invalid_combinations_before_opening_a_seat(self):
        for args in (["--create", self.url, "--locked"], ["--create", self.url, "--bots", "4"],
                     ["--create", self.url + "/#ABCDE"], [self.url + "/#ABCDE", "--level", "easy"]):
            result = subprocess.run(self.command + args, stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
        self.assertFalse(list(self.folder.glob("?????.json")))
