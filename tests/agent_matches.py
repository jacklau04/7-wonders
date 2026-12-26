"""Exercise one or two standalone players over HTTP against a host and bots."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from seven_wonders import rooms
from web import play_agent
from test_game import FamilyRoom
from seven_wonders.table import EXPANSIONS, lobby_boards


def play_match(client, host, seats, expansions, mode, sides, players=("Lyra",)):
    send = client.send
    room = send("create", host, capacity=seats, expansions=expansions, mode=mode, sides=sides)
    client.code = room["code"]
    for _ in range(seats - 1 - len(players)):
        send("bot", host)
    link = f"{client.url}/#{client.code}"
    deadline = time.monotonic() + 90
    with ThreadPoolExecutor(len(players)) as pool:
        clients = [pool.submit(play_agent.play, link, name, report=lambda _: None) for name in players]
        view = room
        try:
            view = send("sync", host)
            while view["phase"] != "finished":
                if time.monotonic() > deadline:
                    raise TimeoutError(f"Waiting in {view['phase']} at step {view.get('step')}")
                for player in clients:
                    if player.done():
                        player.result()  # Propagate a player failure immediately.
                if view["phase"] == "lobby" and mode == "choice" and not view["players"][0]["wonder"]:
                    view = send("seat", host, wonder=next(iter(view["wonders"])))
                elif view["phase"] == "lobby" and view["drafting"] and 0 in view["drafting"]:
                    view = send("seat", host, wonder=view["offer"][0])
                elif (view["phase"] == "lobby" and view["drafting"] is None
                      and len(view["players"]) == seats and not view["waiting"]):
                    view = send("start", host)
                elif view["phase"] == "setup" and not view["players"][0]["side"]:
                    view = send("side", host, round=1, wonder=view["players"][0]["wonder"], side="B")
                elif view["phase"] == "playing" and view["actions"] and view["pick"] is None:
                    view = send("pick", host, index=0, step=view["step"], round=1)
                else:
                    time.sleep(0.02)
                    view = send("sync", host)
            results = [player.result(timeout=10) for player in clients]
        finally:
            if view.get("phase") != "finished" and any(not player.done() for player in clients):
                # Wake a blocked player if the host assertion failed.
                with rooms.ROOMS.shared():
                    rooms.close_room(dict(code=client.code), dict(admin=True))
    scores = {c["name"]: c["score_breakdown"]["total"] for c in view["cities"]}
    totals = {c["name"]: (scores[c["name"]], c["coins"]) for c in view["cities"]}
    best = max(totals.values())
    winners = [name for name, total in totals.items() if total == best]
    for result in results:
        assert result["phase"] == "finished" and result["age"] == 3
        assert result["winners"] == winners
        assert scores == {s["player"]: s["total"] for s in result["scores"]}
    assert not rooms.waiters and len(rooms.games) <= rooms.MAX_TABLES
    assert not any(e["covered"] or e["timeout"] for e in view["journal"])
    return view


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=5)
    parser.add_argument("--interval", type=float, default=0, help="Seconds between game starts")
    args = parser.parse_args()
    if args.games < 1 or args.interval < 0:
        parser.error("Use a positive game count and a non-negative interval.")
    client = FamilyRoom()
    client.setUp()
    try:
        host = client.register("Host")
        decisions, settings = set(), set()
        for i in range(args.games):
            start = time.monotonic()
            # Five seat counts and 2**n expansion sets cycle independently.
            seats = 3 + i % 5
            expansions = [e for j, e in enumerate(EXPANSIONS) if not (i & (1 << j))]
            mode = ("draft", "random", "pick")[i % 3]
            if i % 4 == 0 and 2 * seats <= len(lobby_boards(("base", *expansions))):
                mode = "choice"
            players = ("Lyra", "Vega") if seats >= 4 and i % 2 else ("Lyra",)
            side = ("free", "A", "B")[(i // 3) % 3]
            try:
                view = play_match(client, host, seats, expansions, mode, side, players)
            except Exception as error:
                error.add_note(f"Game {i + 1} with {seats} seats, {mode}, side {side}, {expansions}")
                raise
            if i == 0:
                first, journal = client.code, view["journal"]
            decisions.update(e["decision"] for e in view["journal"])
            settings.add((seats, tuple(view["expansions"])))
            print(f"Game {i + 1}/{args.games} passed · {seats} seats · {mode} · {len(view['journal'])} steps", flush=True)
            if i + 1 < args.games:
                time.sleep(max(0, args.interval - (time.monotonic() - start)))
        if args.games > rooms.MAX_TABLES:
            assert first not in rooms.games
        client.code = first
        assert client.send("sync", host)["journal"] == journal
        print(f"Checked {len(settings)} seat and expansion combinations. First game replay matched.")
        print("Decisions checked:", ", ".join(sorted(decisions)))
    finally:
        client.tearDown()


if __name__ == "__main__":
    main()
