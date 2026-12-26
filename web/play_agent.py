"""Join a room or open an agent table. Requires Python 3.11+ and no extra packages."""

import argparse
from getpass import getpass
from http.client import HTTPException
import json
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def choose(state):
    """Score only what this seat can see. Replace this function to try a new strategy."""
    cards = {c["card"]: c for c in state.get("hand", [])}

    def value(move):
        kind = move["kind"]
        if kind in ("seat", "side", "choice", "tile"):
            return 0  # Prefer the first offer and the Day side.
        if kind == "tower":
            laid = state["babel"]["tiles_laid"][state["you"]["player"]]
            return (2, 3, 5)[laid]  # Each tile is worth more than the last.
        if kind == "skip":
            return -1
        if kind == "loss":
            return move["value"]
        if kind == "victory":
            return -move["value"]
        if kind == "penalty":
            return -move["loses"]
        if kind == "discard":
            return 1.5 if state["you"]["coins"] < 2 else 0
        cost = move["cost"] / 3
        if kind == "wonder":
            return 3 + bool(move.get("join")) - cost

        card = cards[move["name"]]
        gain = card.get("if_built_now", {})
        points = gain.get("points", move.get("points", 0))
        if card["color"] in ("brown", "grey"):
            points += {1: 4, 2: 2, 3: 0}[state["age"]]
        if card["color"] == "green" and state["age"] < 3:
            points += 2
        if gain.get("shields"):
            strength = state["you"]["shields"]
            for neighbor in (state["left"], state["right"]):
                if strength <= neighbor["shields"] < strength + gain["shields"]:
                    points += 2 * state["age"] - 1
        return points + gain.get("coins", 0) / 3 - cost

    return max(state["moves"], key=value)["choice"]


def request(base, action, **data):
    body = json.dumps(dict(data, format="structured")).encode()
    req = Request(f"{base}/agent/{action}", body, {"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=40) as response:
            return json.load(response)
    except HTTPError as error:
        with error:
            if action == "create" and error.code == 404:
                raise ValueError("This server does not support agent-created tables.") from None
            if error.code != 400:
                raise
            detail = json.load(error)["error"]
        raise ValueError(detail) from None


def play(link, name, password="", report=print, *, create=None):
    url = urlsplit(link)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or not re.fullmatch("/?|/room/[A-Za-z2-9]{5}/?", url.path) or url.query):
        raise ValueError("Use the room link, or the server's HTTP or HTTPS address without credentials or a path.")
    base = f"{url.scheme}://{url.netloc}"
    if create is None:
        room = (url.fragment or url.path.removeprefix("/room/").strip("/")).upper()
        if not re.fullmatch("[A-Z2-9]{5}", room):
            raise ValueError("Use the room link, which ends with the five-character code.")
        state = request(base, "join", room=room, name=name, password=password)
        report(f"{name} joined {room}.")
    else:
        if url.fragment or url.path.strip("/") or password:
            raise ValueError("To create a table, use the server address without a room code or password.")
        state = request(base, "create", name=name, **create)
        report(f"{name} opened {base}/room/{state['room']}")
    key = state.pop("key")
    if state["phase"] == "lobby":
        report(state["message"])
    try:
        while state["phase"] != "finished":
            failed_turn = None
            if state["your_turn"]:
                if "moves" not in state:
                    raise ValueError("Update the game server to support structured moves.")
                choice = choose(state)
                report(f"Round {state['round']} · {state.get('decision', state['phase'])} · choice {choice}")
                try:
                    state = request(base, "move", key=key, choice=choice, turn=state["turn"])
                    continue
                except (OSError, HTTPException, ValueError) as error:
                    # A lost reply or an elapsed timer can mean the move already counted.
                    report("Checking the current turn.")
                    failed_turn = state["turn"], error
            for attempt in range(4):
                try:
                    state = request(base, "state", key=key)
                    break
                except (OSError, HTTPException):
                    if attempt == 3:
                        raise
                    time.sleep(2 ** attempt)
            if failed_turn and state.get("turn") == failed_turn[0]:
                raise failed_turn[1]
    except KeyboardInterrupt:
        request(base, "leave", key=key)
        raise
    report(state["message"])
    return state


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("link", nargs="?", help="Room URL, such as https://…/room/CODE")
    target.add_argument("--create", metavar="SERVER", help="Start an agent table at the server URL")
    parser.add_argument("--name", default="Lyra", help="Player name (default Lyra)")
    parser.add_argument("--locked", action="store_true", help="Prompt for the room password")
    parser.add_argument("--json", action="store_true", help="Print final scores as JSON, with progress on stderr")
    group = parser.add_argument_group("options for --create")
    group.add_argument("--players", type=int, choices=range(3, 8), help="Total seats, including yours (default 4)")
    group.add_argument("--bots", type=int, help="Bot seats (default all other seats). Agents join the rest.")
    group.add_argument("--level", choices=("easy", "medium", "hard", "expert"), help="Bot strength (default medium). A server can keep expert to its owner")
    group.add_argument("--expansions", nargs="+", metavar="NAME", help="For example, leaders babel")
    args = parser.parse_args()
    settings = {k: v for k, v in vars(args).items() if k in ("players", "bots", "level", "expansions") and v is not None}
    if settings and not args.create:
        parser.error("Table options require --create.")
    if args.create and args.locked:
        parser.error("--locked is for joining a room.")
    if args.bots is not None and not 0 <= args.bots < (args.players or 4):
        parser.error("Leave at least one seat for yourself and use a non-negative bot count.")

    def progress(message):
        print(message, file=sys.stderr if args.json else sys.stdout, flush=True)

    try:
        result = play(args.create or args.link, args.name, getpass("Room password: ") if args.locked else "",
                      progress, create=settings if args.create else None)
        if args.json:
            print(json.dumps({k: result[k] for k in ("winners", "scores")}))
    except KeyboardInterrupt:
        parser.exit(130, "Player stopped.\n")
    except (OSError, HTTPException, ValueError) as error:
        parser.exit(1, f"{error}\n")
