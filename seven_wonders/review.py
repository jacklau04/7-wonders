"""What a player can learn from a finished game: the turns where another card was better, and those where theirs was.

The trained network only says where to look. Each of those turns is then played to the end many times with both cards,
once by bots with different tastes and once by the network. A turn counts only when both find the same card better.

The server runs this file as its own process, because it takes minutes on a small machine.
"""

import json
import os
import random
import sys
import time
from math import exp
from pathlib import Path
from statistics import mean, stdev

from seven_wonders import expert as neural
from seven_wonders.engine.bots.characters import CHARACTERS
from seven_wonders.engine.session import _move
from seven_wonders.table import Table

DECISIONS = ("play", "last_card", "recruit")
CHECKED = 8
HINTS = 3
# How much more often the network must play its own favorite before a choice is worth a look.
GAP = 0.25
# A turn counts from this many points, and when chance alone would rarely give as much.
POINTS = 2
SURE = 2
GAMES = dict(bots=24, network=12)
FIRST = 8  # after this many a turn that makes no difference is left alone
SECONDS = 600


def habits(record):
    """What each seat did in a finished game: cards sold, cards free through a chain, coins won in trade, points in each Age.

    ``record`` is the public log from ``Table.review``. The first three separate strong bots from weak ones whatever
    their strategy is, and so do the points of Ages II and III. ``tools/benchmark.py`` measures what bots reach."""
    totals = [c["score_breakdown"]["total"] for c in record["cities"]]
    seats = [dict(sold=0, chains=0, trade=0, ages=[]) for _ in totals]
    before = [coins // 3 for coins in record["opening"]]
    points = {}
    for event in record["journal"]:
        points[event["age"]] = event.get("points")
        for move in event["moves"]:
            seat = seats[move["seat"]]
            seat["sold"] += move["kind"] == "discard" and not move.get("sail")
            seat["chains"] += move["kind"] == "build" and bool(move.get("chain"))
        for buyer, seller, coins in event.get("trades") or []:
            seats[buyer]["trade"] -= coins
            seats[seller]["trade"] += coins
    points = {age: after for age, after in sorted(points.items()) if age and after}
    for age in points:
        # What only counts when the game is over, such as an ambition, belongs to the last Age.
        after = totals if age == max(points) else points[age]
        for seat, now, then in zip(seats, after, before):
            seat["ages"].append(now - then)
        before = after
    return seats


def same_move(kind, name):
    """Building for free or for a price is one choice here, and so is every way to pay."""
    return ("build" if kind == "free" else kind), name


class Playout(Table):
    """The rest of a game, played by bots. ``seed`` deals the later Ages anew and decides what the bots are like."""

    def __init__(self, room, log, step, style, seed):
        chance = random.Random(seed)
        tastes = [chance.choice(["adaptive", "adaptive", "greedy", *CHARACTERS]) for _ in room["players"]]
        players = [
            {k: v for k, v in p.items() if k != "away"} | dict(bot=True, strategy=taste)
            for p, taste in zip(room["players"], tastes)
        ]
        copy = dict(room, players=players, log=log, pending={}, timeouts={}, covered={})
        super().__init__(copy)
        self.by_network, self.chance = style == "network", chance
        self._replay(step)
        self.env.rng.seed(seed)
        self.resolve(copy)

    def _choose(self, seat):
        if not self.by_network:
            return super()._choose(seat)
        actions, scores, _ = neural.think(self.env.game, seat, self.env.options(seat))
        top = max(scores)
        return self.chance.choices(actions, [exp(s - top) for s in scores])[0]

    def lead(self, seat):
        """The seat's points, with its partner's, minus those of the best other side."""
        game = self.env.game
        points = [game.score(i).total for i in range(game.n)]
        if game.teams:
            points = [a + b for a, b in zip(points[::2], points[1::2])]
            seat //= 2
        return points.pop(seat) - max(points)


def compare(room, seat, k, other, style):
    """How many points of lead the other move brings over the one that was played, and how sure that is."""
    log, step = room["log"][:k], room["log"][k]
    changed = dict(step, moves=dict(step["moves"], **{str(seat): other}))
    gains = []
    for seed in range(GAMES[style]):
        # Both games get the same later cards and the same bots, so only the move differs.
        gains.append(Playout(room, log, changed, style, seed).lead(seat) - Playout(room, log, step, style, seed).lead(seat))
        if len(gains) == FIRST and abs(mean(gains)) < POINTS / 2:
            break
    return mean(gains), stdev(gains) / len(gains) ** 0.5


def verdict(results):
    """The smaller of both gains when they agree on which move was better, or 0."""
    for sign in (1, -1):
        if all(sign * gain >= max(POINTS, SURE * error) for gain, error in results):
            return sign * min(abs(gain) for gain, _ in results)
    return 0


def doubtful_turns(room, seat, show=False):
    """Play the game again and compare each of the seat's choices with the network's, largest difference first.

    With ``show``, each turn also has what the seat saw, so that the page can say what speaks for each card."""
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
            game, hand = table.env.game, table.env.options(seat)
            shares, actions = {}, {}
            for share, action in neural.advice(game, seat, hand)[0]:
                key = same_move(action.kind.value, action.card.name)
                shares[key] = shares.get(key, 0) + share
                actions.setdefault(key, action)
            mine, best = same_move(move[0], move[1]), max(shares, key=shares.get)
            total += 1
            agreed += mine == best
            gap = shares[best] - shares.get(mine, 0)
            if mine != best and gap >= GAP:
                turn = dict(
                    step=k,
                    age=game.age,
                    turn=game.turn + 1,
                    decision=step["decision"],
                    hand=[c.name for c in hand],
                    chose=dict(kind=mine[0], name=mine[1]),
                    other=dict(kind=best[0], name=best[1]),
                )
                if show:
                    seen = table.view(seat, {})
                    turn["seen"] = {k: seen[k] for k in ("cities", "age", "turn", "war")}
                    turn["seen"]["outlook"] = {n: seen["outlook"].get(n) for n in (mine[1], best[1])}
                found.append((gap, turn, _move(actions[best])))
        table._replay(step)
    found.sort(key=lambda f: -f[0])
    return found[:CHECKED], agreed, total


def hints(room, seat):
    """The turns where the network disagreed most, at once and without proof. ``study`` finds out what they cost."""
    found, agreed, total = doubtful_turns(room, seat, show=True)
    return dict(agreed=agreed, total=total, turns=[turn for _, turn, _ in found[:HINTS]])


def study(room, seat, report):
    """Check the doubtful turns one by one. ``report`` gets everything known so far after each."""
    found, agreed, total = doubtful_turns(room, seat)
    result = dict(agreed=agreed, total=total, checked=0, of=len(found), turns=[], done=not found)
    report(result)
    end = time.monotonic() + SECONDS
    for _, turn, other in found:
        results = [compare(room, seat, turn["step"], other, "bots")]
        # The network is slower, and only needed when it could confirm something.
        if verdict(results):
            results.append(compare(room, seat, turn["step"], other, "network"))
            if gain := verdict(results):
                result["turns"].append(dict(turn, gain=round(gain, 1), found=[round(g, 1) for g, _ in results]))
        result["checked"] += 1
        late = time.monotonic() > end
        result["done"] = late or result["checked"] == result["of"]
        report(result)
        if late:
            break
    return result


def main(path):
    room, seat = json.load(sys.stdin)
    if hasattr(os, "nice"):
        os.nice(15)  # the games at the table come first

    def report(result):
        draft = Path(path + ".part")
        draft.write_text(json.dumps(result))
        os.replace(draft, path)

    study(room, seat, report)


if __name__ == "__main__":
    main(sys.argv[1])
