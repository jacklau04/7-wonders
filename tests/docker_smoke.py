"""Exercise only a disposable Compose project, including recovery after replacement."""

import json
import os
import secrets
import subprocess
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener


def main():
    project = "wonders-test-" + secrets.token_hex(6)
    work = Path(__file__).resolve().parents[1] / "deploy"
    env = dict(os.environ, GAME_BIND="127.0.0.1", GAME_PORT="0")
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def compose(*args):
        return subprocess.check_output(
            ["docker", "compose", "-p", project, *args],
            cwd=work,
            env=env,
            text=True,
        ).strip()

    def launch():
        compose(
            "up",
            "--wait",
            "--wait-timeout",
            "90",
            "--force-recreate",
        )
        endpoint = compose("port", "game", "4174")
        assert endpoint.startswith("127.0.0.1:")
        return "http://" + endpoint

    def send(op, **data):
        req = Request(
            url + "/api",
            json.dumps(dict(op=op, **data)).encode(),
            {"Origin": url, "Content-Type": "application/json"},
        )
        with client.open(req, timeout=12) as response:
            result = json.load(response)
        assert not result.get("error") and not result.get("signedOut"), op
        return result

    try:
        url = launch()
        with client.open(url + "/healthz", timeout=5) as response:
            assert json.load(response)["status"] == "ok"
        with client.open(url + "/", timeout=5) as index:
            assert b"7 Wonders" in index.read()
        assert compose("exec", "-T", "game", "id", "-u") == "10001"
        send("register", name="SmokeTest", password=secrets.token_hex(16))
        room = send(
            "create", title="Container test", capacity=3, mode="choice", sides="free"
        )
        code = room["code"]
        assert len(room["wonders"]) == 2
        pick = next(iter(room["wonders"]))
        send("seat", code=code, wonder=pick)
        send("bot", code=code)
        send("bot", code=code)
        view = send("start", code=code)
        assert view["phase"] == "setup" and "hand" not in view
        view = send("side", code=code, round=1, wonder=pick, side="B")
        assert view["cities"][0]["wonder_side"] == "B"
        assert view["cities"][0]["wonder"] == pick
        assert len({c["wonder"] for c in view["cities"]}) == 3
        for turn in range(50):
            if view["phase"] == "finished":
                break
            if turn == 4:
                url = launch()
                restored = send("sync", code=code)
                for field in ("hand", "cities", "step", "events", "actions", "journal"):
                    assert view[field] == restored[field], field
            view = send("pick", code=code, step=view["step"], round=1, index=0)
        assert view["phase"] == "finished" and view["age"] == 3
        assert len(send("directory")["records"]) == 1
        assert (
            send("review", code=code, round=1)["review"]["journal"] == view["journal"]
        )
        print("Passed registration, game recovery, all three Ages and saved results.")
    finally:
        compose("down", "--volumes", "--timeout", "5")


if __name__ == "__main__":
    main()
