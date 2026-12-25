"""What a player can learn from a finished game: the choices where the trained network most wanted another card."""

from seven_wonders import expert as neural
from seven_wonders.table import Table

DECISIONS = ("play", "last_card", "recruit")
SHOWN = 3
# How much more often the network must play its own favorite before a choice is worth a look.
GAP = 0.25


def same_move(kind, name):
    """Building for free or for a price is one choice here, and so is every way to pay."""
    return ("build" if kind == "free" else kind), name


def costly_choices(room, seat):
    """Play the game again and compare each of the seat's choices with the network's."""
    table = Table(dict(room, log=[], pending={}, timeouts={}, covered={}))
    skipped = {
        int(step)
        for kind in ("timeouts", "covered")
        for step, seats in room.get(kind, {}).items()
        if seat in seats
    }
    found, agreed, total = [], 0, 0
    for k, step in enumerate(room["log"]):
        move = step["moves"].get(str(seat))
        if move and step["decision"] in DECISIONS and k not in skipped:
            hand = table.env.options(seat)
            ranked, _ = neural.advice(table.env.game, seat, hand)
            shares = {}
            for share, action in ranked:
                key = same_move(action.kind.value, action.card.name)
                shares[key] = shares.get(key, 0) + share
            mine = same_move(move[0], move[1])
            best = max(shares, key=shares.get)
            total += 1
            agreed += mine == best
            gap = shares[best] - shares.get(mine, 0)
            if mine != best and gap >= GAP:
                game = table.env.game
                found.append(
                    dict(
                        step=k,
                        age=game.age,
                        turn=game.turn + 1,
                        decision=step["decision"],
                        hand=[c.name for c in hand],
                        chose=dict(kind=mine[0], name=mine[1], share=round(shares.get(mine, 0), 2)),
                        better=dict(kind=best[0], name=best[1], share=round(shares[best], 2)),
                        gap=gap,
                    )
                )
        table._replay(step)
    found.sort(key=lambda c: -c.pop("gap"))
    return dict(choices=sorted(found[:SHOWN], key=lambda c: c["step"]), agreed=agreed, total=total)
