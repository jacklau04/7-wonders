"""Does the leaderboard find the true order of players? Run after changing ``elo`` in seven_wonders/ratings.py.

    python3 -S tools/check_rating.py

Twelve made-up players with a known skill play random tables of four. A game's points are skill
plus luck. It prints how well the order of the ratings matches the order of skill (1 is perfect),
for players who are close together, spread out and far apart.
"""
import random
import sys
from pathlib import Path
from statistics import mean

sys.path[:0] = [str(Path(__file__).parent.parent)]
from seven_wonders import ratings  # noqa: E402

PLAYERS, SEATS, AFTER, SEASONS = 12, 4, (5, 10, 20, 50), 100


def agreement(skill, rating):
    """Spearman's rank correlation."""
    def ranks(values):
        return {p: k for k, p in enumerate(sorted(values, key=values.get))}
    a, b, n = ranks(skill), ranks(rating), len(skill)
    return 1 - 6 * sum((a[p] - b[p]) ** 2 for p in a) / (n * (n * n - 1))


def season(seed, spread, luck):
    random.seed(seed)
    skill = {p: random.gauss(55, spread) for p in range(PLAYERS)}
    games = []
    for ended in range(max(AFTER) * PLAYERS // SEATS):
        table = random.sample(range(PLAYERS), SEATS)
        games.append(dict(ended=ended, scores=[dict(name=str(p), uid=p, vp=round(random.gauss(skill[p], luck)), coins=0) for p in table]))
    rating, found = dict.fromkeys(skill, 1500), []
    for k, (result, _, after, _) in enumerate(ratings.elo(games), 1):
        rating.update({p["uid"]: r for p, r in zip(result["scores"], after)})
        if k * SEATS // PLAYERS in AFTER and k * SEATS % PLAYERS == 0:
            found.append(agreement(skill, rating))
    return found


print("games each".ljust(12), *(f"{n:>5}" for n in AFTER))
for name, spread, luck in (("close", 4, 12), ("spread out", 7, 11), ("far apart", 10, 10)):
    print(name.ljust(12), *(f"{mean(column):5.2f}" for column in zip(*(season(k, spread, luck) for k in range(SEASONS)))))
