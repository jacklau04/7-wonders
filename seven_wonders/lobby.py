"""A waiting room before the game: its options, seats, bots, and who gets which Wonder.

Every function changes the room it is given. ``rooms.py`` saves it.
"""

import random
import secrets
from functools import lru_cache
from itertools import combinations

from seven_wonders.engine.rules.variants import CLASHES, VARIANTS
from seven_wonders.ratings import BOT_NAMES, RANKED, RANKED_MODES
from seven_wonders.table import EXPANSIONS, lobby_boards

# Reading the cards for the first time is not safe in two requests at once.
lobby_boards(("base", *EXPANSIONS))


def check(ok, message="That did not work, because something changed. Look again and choose."):
    if not ok:
        raise ValueError(message)


TEAM_SEATS = (4, 6)  # partners sit in seats 1-2, 3-4 and 5-6


def room_options(q):
    """Read the options of the create form, which the host can also change later."""
    ranked = "all" if q.get("ranked") is True else q.get("ranked") or None  # programs from before the base game was ranked send true
    if ranked:
        check(ranked in RANKED_MODES, "Choose the base game or all expansions.")
        q = dict(q, **RANKED, expansions=RANKED_MODES[ranked])
    check(q.get("mode", "pick") in ("random", "pick", "draft", "choice"))
    check(q.get("sides", "free") in ("free", "A", "B"))
    check(q.get("pace", "off") in ("off", "blitz", "normal", "casual", "days"))
    check(q.get("seating", "random") in ("random", "fixed"))
    check(q.get("capacity", 7) in range(3, 8))
    options = dict(
        title=str(q.get("title", "")).strip()[:36] or "Family game",
        ranked=ranked is not None,
        capacity=q.get("capacity", 7),
        mode=q.get("mode", "pick"),
        expert=q.get("expert", True) is True,
        bonus=q.get("bonus", True) is True,
        sides=q.get("sides", "free"),
        pace=q.get("pace", "off"),
        seating=q.get("seating", "random"),
        expansions=["base"] + [x for x in EXPANSIONS if x in q.get("expansions", [])],
    )
    if options["mode"] == "choice":
        count = q.get("choice_count", 2)
        check(type(count) is int and count in (2, 3), "Choose two or three Wonders.")
        options["choice_count"] = count
        if "capacity" not in q:
            boards = lobby_boards(tuple(options["expansions"]))
            options["capacity"] = min(7, len(boards) // count)
    options["teams"] = q.get("teams", False) is True
    check(
        not options["teams"] or "armada" in options["expansions"] and options["capacity"] in TEAM_SEATS,
        "Teams need Armada and 4 or 6 seats.",
    )
    options["variants"] = [v for v in VARIANTS if v in q.get("variants", [])]
    for variant in options["variants"]:
        check(not set(CLASHES.get(variant, ())) & set(options["expansions"]), "One of the house rules does not work with these expansions.")
    return options


@lru_cache
def board_pools():
    """Report the available boards, including boards that need multiple expansions."""
    return {
        ",".join(sorted(modules)): list(lobby_boards(("base", *modules)))
        for size in range(len(EXPANSIONS) + 1)
        for modules in combinations(EXPANSIONS, size)
    }


def deal_wonders(room):
    """Reserve an exclusive packet for every seat, including open seats."""
    boards = list(lobby_boards(tuple(room["expansions"])))
    width = room["choice_count"]
    check(
        len(boards) >= width * room["capacity"],
        "Not enough Wonders. Reduce seats or choices, or enable more expansions.",
    )
    secrets.SystemRandom().shuffle(boards)
    room["packets"] = [
        boards[i * width : (i + 1) * width] for i in range(room["capacity"])
    ]
    for slot, player in enumerate(room["players"]):
        assign_packet(room, player, slot)


def assign_packet(room, player, slot=None):
    # Reuse a vacated slot without shifting anyone else's choices.
    if room["mode"] == "choice":
        if slot is None:
            used = {p["packet"] for p in room["players"] if p is not player}
            slot = next(i for i in range(room["capacity"]) if i not in used)
        player["packet"] = slot
        if player["bot"]:
            player["wonder"] = room["packets"][slot][0]


def offered_boards(room, player, boards):
    if room["mode"] != "choice":
        return boards
    return {name: boards[name] for name in room["packets"][player["packet"]]}


def shuffle_seats(room):
    """Give everyone new neighbors. The host stays first, which changes nothing in a circle."""
    others = room["players"][1:]
    secrets.SystemRandom().shuffle(others)
    room["players"][1:] = others
    # Both name seats by number.
    room.update(reactions=[], pings={})


def seat_teams(room):
    """Move whole teams around the table, so that partners still sit side by side."""
    people = room["players"]
    teams = [people[k : k + 2] for k in range(2, len(people), 2)]
    dice = secrets.SystemRandom()
    for team in teams:
        dice.shuffle(team)
    dice.shuffle(teams)
    people[2:] = [p for team in teams for p in team]
    room.update(reactions=[], pings={})


def free_portrait(people):
    """A portrait that nobody at this table has."""
    used = {p.get("avatar") for p in people}
    return next(n for n in ((len(people) * 9 + 2 + k) % 55 for k in range(55)) if n not in used)


def add_bot(room, **strategy):
    people = room["players"]
    check(len(people) < room["capacity"])
    taken = [p["name"].casefold() for p in people]
    people.append(
        dict(
            name=next(n for n in BOT_NAMES if n.casefold() not in taken),
            bot=True,
            avatar=free_portrait(people),
            wonder="",
            side=secrets.choice("AB") if room["sides"] == "free" else room["sides"],
            ready=True,
            **strategy,
        )
    )
    assign_packet(room, people[-1])


def always_ready(player):
    """Bots and AI agents never have to press Ready."""
    return bool(player["bot"] or player.get("agent"))


def change_options(room, options):
    """Apply new options to a waiting room, keeping the choices that still hold."""
    people = room["players"]
    room.setdefault("teams", False)  # rooms from before these options
    room.setdefault("variants", [])
    check(
        options["capacity"] >= len(people),
        f"{len(people)} players are here. Remove someone before lowering the seats.",
    )
    changed = {
        k
        for k in options.keys() | {"choice_count"}
        if options.get(k) != room.get(k)
    }
    room.pop("choice_count", None)
    room.update(options)
    boards = lobby_boards(tuple(room["expansions"]))
    for p in people:
        if "mode" in changed or p["wonder"] not in boards:
            p["wonder"] = ""
        if "sides" in changed:
            free = secrets.choice("AB") if p["bot"] else None
            p["side"] = free if room["sides"] == "free" else room["sides"]
        # Guests agreed to the old rules, so ask them again.
        if changed - {"title", "capacity"}:
            p["ready"] = always_ready(p)
    if room["mode"] != "choice":
        room.pop("packets", None)
        for p in people:
            p.pop("packet", None)
    elif changed & {"mode", "expansions", "choice_count", "capacity"}:
        for p in people:
            p.update(wonder="", ready=always_ready(p))
        deal_wonders(room)


def start_draft(room):
    """Deal every person their own Wonders, so that all can choose at the same time.

    With fewer than two Wonders per person, players choose one after another instead.
    """
    reset_draft(room, deal=secrets.token_hex(8))
    seats = [i for i, p in enumerate(room["players"]) if not p["bot"]]
    boards = list(lobby_boards(tuple(room["expansions"])))
    width = min(3, len(boards) // len(seats))
    if width > 1:
        secrets.SystemRandom().shuffle(boards)
        room["hands"] = {
            str(i): boards[k * width : (k + 1) * width] for k, i in enumerate(seats)
        }


def draft_seats(room):
    """The seats choosing a Wonder now, or None. room["deal"] is set only during a draft."""
    if room.get("deal"):
        left = [
            i for i, p in enumerate(room["players"]) if not p["bot"] and not p["wonder"]
        ]
        return left if room.get("hands") else left[:1]


def draft_offer(room, seat):
    """The Wonders this seat can keep now, the same on every request."""
    if room.get("hands"):
        return room["hands"].get(str(seat), [])
    if seat not in (draft_seats(room) or ()):
        return []
    deal = sorted(lobby_boards(tuple(room["expansions"])))
    random.Random(f"{room['deal']}:{seat}").shuffle(deal)
    taken = {p["wonder"] for p in room["players"]}
    return [w for w in deal if w not in taken][:3]


def reset_draft(room, deal=None):
    room.update(deal=deal, hands=None, pings={})
    for p in room["players"]:
        p["wonder"] = ""
