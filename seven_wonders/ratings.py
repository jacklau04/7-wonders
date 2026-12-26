"""Who won, which games are ranked and how every game moves the Elo ratings.

It only reads finished results. ``rooms.py`` keeps them and shows the leaderboard.
"""

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from seven_wonders import arena
from seven_wonders.table import EXPANSIONS

BOT_NAMES = "Athena Atlas Helios Iris Hermes Gaia Apollo".split()


def sides(scores):
    """The scores that count together, for each player: their team's, or only their own."""
    return [[q for q in scores if q is p or q.get("team", -1) == p.get("team")] for p in scores]


def places(scores):
    """Each player's place in one game, shared by partners. Coins break ties."""
    teams = sides(scores)
    ranks = [(sum(p["vp"] for p in side), sum(p.get("coins", 0) for p in side)) for side in teams]
    return [1 + sum(r > mine for r in ranks) // len(side) for mine, side in zip(ranks, teams)]


def rated_as(score):
    """Who a result counts for. Bots of one level play alike, so they share a fixed rating."""
    if score.get("uid") is not None:
        return score["uid"]
    if score["name"] in BOT_NAMES:
        return "bot " + score.get("strategy", "adaptive")
    return "agent " + score["name"]


BOT_RATINGS = {"bot " + level: rating for level, rating in arena.BOT_RATINGS.items()}


@lru_cache
def reference():
    """What bots of known strength score, see tools/benchmark.py."""
    return json.loads((Path(__file__).resolve().parent.parent / "web/benchmark.json").read_text())["points"]


def expected_points(expansions, players, rating):
    """The points that someone with this rating scores on average in a game with these expansions and players."""
    strength = (rating - 1700) / 400
    parts = [1, *(int(m in expansions) for m in arena.neural.MODULES), players - 5, strength, strength * len(expansions) / len(arena.neural.MODULES)]
    return sum(a * b for a, b in zip(reference(), parts))


def elo(results):
    """Yield each game, oldest first, with every player's Elo rating after it and the change.

    A third of each rating is who finished ahead, a third is by how many points, which is full at 40% of the
    table average, and a third is how the points compare with ``expected_points``. The first two are a match against
    each opponent. The last one tells how strong a group is that only plays each other. It is left out when
    house rules or teams change what points mean. Beating a stronger
    opponent moves both ratings more. A new rating moves fast to find its level, and
    each game moves it less, down to a fifth of that. Bots keep their measured rating, so
    a loss to the Expert costs little and a win brings a lot. tools/check_rating.py shows
    how well this finds the true order. Partners share one result: their team's place, average points and
    average rating count, and they do not play against each other.
    """
    ratings, games = {}, Counter()
    for result in sorted(results, key=lambda r: r["ended"]):
        scores = result["scores"]
        keys = [rated_as(p) for p in scores]
        order = places(scores)
        reach = 0.8 * max(1, sum(p["vp"] for p in scores) / len(scores))
        ratings.update({key: BOT_RATINGS.get(key, 1500) for key in keys if key not in ratings})
        teams = sides(scores)
        rated = dict(zip(map(id, scores), keys))
        before = [sum(ratings[rated[id(p)]] for p in side) / len(side) for side in teams]
        points = [sum(p["vp"] for p in side) / len(side) for side in teams]
        changes = []
        for i, key in enumerate(keys):
            if key in BOT_RATINGS:
                changes.append(0)
                continue
            surplus = 0
            for j in range(len(keys)):
                if any(p is scores[j] for p in teams[i]):
                    continue
                won = (1 + (order[i] < order[j]) - (order[i] > order[j])) / 2
                margin = 0.5 + (points[i] - points[j]) / reach
                expected = 1 / (1 + 10 ** ((before[j] - before[i]) / 400))
                surplus += (won + min(1, max(0, margin))) / 2 - expected
            speed = max(16, 800 / (10 + games[key]))
            surplus /= max(1, len(keys) - len(teams[i]))
            if "expansions" in result and not result.get("variants") and len(teams) == len(scores):
                above = (points[i] - expected_points(result["expansions"], len(scores), before[i])) / reach
                surplus = (2 * surplus + min(0.5, max(-0.5, above))) / 3
            changes.append(speed * surplus)
        for key, change in zip(keys, changes):
            ratings[key] += change
            games[key] += 1
        yield result, order, [ratings[key] for key in keys], changes


# Every ranked game has these rules, so that ratings compare like with like. The host still chooses
# the name, the password, the number of players and the timer.
RANKED = dict(mode="draft", sides="free", seating="random", expert=True, bonus=True, teams=False, variants=[])
RANKED_MODES = dict(base=["base"], all=["base", *EXPANSIONS])


def ranked_mode(room):
    """The leaderboard that the games of this room count for: "base", "all" or None. Older rooms had any mix of expansions."""
    if is_ranked(room):
        return next((mode for mode, expansions in RANKED_MODES.items() if set(expansions) == set(room["expansions"])), None)


def is_ranked(room):
    """Whether the games of this room move the ratings. Rooms from before this option were ranked without house rules."""
    if room.get("solo") or room.get("agents_only"):
        return False
    return room.get("ranked", not room.get("variants"))


def counted(room, since, mode=None):
    """The results of a room that move the ratings: of all games, or only of the ranked ones of one mode.

    In a siege everyone wins or loses together, so it says nothing about who plays better.
    """
    if room.get("solo") or room.get("agents_only") or "created" not in room or "deleted_at" in room:
        return []
    # Before version 1.41 a game did not save its rules, so the room tells them.
    rules = dict(expansions=room["expansions"][1:], variants=room.get("variants", []))
    return [
        dict(rules, **r) for r in room.get("results", [])
        if r["ended"] > since and not together(r["scores"]) and (mode is None or mode == mode_of(room, r))
    ]


def keep_rules(room):
    """Write the rules of the finished games into their results, before the room gets other rules."""
    for result in room.get("results", []):
        if "expansions" not in result:
            result.update(expansions=room["expansions"][1:], variants=room.get("variants", []), mode=mode_of(room, result))


def mode_of(room, result):
    """The ranked mode of one finished game, or None. Before version 1.41 a game did not save it."""
    return None if result.get("unranked") else result.get("mode", ranked_mode(room))


def together(scores):
    return len(scores) > 1 and len({p.get("won") for p in scores}) == 1


def game_key(result):
    return result["ended"], result["round"], *(p["name"] for p in result["scores"])
