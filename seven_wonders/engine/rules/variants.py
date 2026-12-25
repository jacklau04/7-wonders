"""House rules of this site, which are not in any printed rulebook. A room turns each one on.

* **Quick**: the game ends after Age II.
* **Ambitions**: everyone has one secret goal that scores at the end.
* **Decrees**: Ages II and III each have one extra rule, which everyone knows an Age ahead.
* **Siege**: nobody fights a neighbor. An empire attacks every city, and the table wins or loses together.

Without variants the game plays exactly as before. The C rules and the trained network do not know them.
"""

from __future__ import annotations

import random
from collections import Counter
from typing import Dict, List, Sequence

VARIANTS = ('quick', 'ambitions', 'decrees', 'siege')
# Expansions that a variant cannot use. `clash` in web/js/modes.js has the same list for the page.
CLASHES = {'quick': ('edifice', 'babel', 'armada'), 'siege': ('cities', 'babel', 'armada')}

AMBITION_POINTS = 6


def _colors(player) -> Counter:
    return Counter(card.color.value for card in player.cards)


# Each goal: its name, what to do, and how far a city is. It is met when the first number reaches the second.
# The third function gives the numbers for a full game and for a quick one.
AMBITIONS = {
    'mosaic': ('Mosaic', 'Own cards of {} different colors', lambda g, p: len(_colors(p)), (7, 6)),
    'vault': ('Full vault', 'End with {} coins', lambda g, p: p.coins, (14, 12)),
    'skyline': ('Skyline', 'Build {} blue cards', lambda g, p: _colors(p)['blue'], (4, 3)),
    'academy': ('Academy', 'Build {} green cards', lambda g, p: _colors(p)['green'], (4, 2)),
    'bazaar': ('Bazaar', 'Build {} yellow cards', lambda g, p: _colors(p)['yellow'], (3, 2)),
    'rampart': ('Rampart', 'Have {} shields', lambda g, p: p.shields(), (6, 3)),
    'quarry': ('Quarry', 'Own {} brown and gray cards', lambda g, p: _colors(p)['brown'] + _colors(p)['grey'], (6, 5)),
}

# Each decree: its name and the rule.
DECREES = {
    'harvest': ('Great harvest', 'Everyone takes 4 coins when this Age begins'),
    'festival': ('Festival', 'Blue cards give 2 coins when you build them'),
    'fair': ('Scholars’ fair', 'Green cards give 2 coins when you build them'),
    'levy': ('War levy', 'Red cards give 2 coins when you build them'),
    'builders': ('Builders’ year', 'Wonder stages give 3 coins when you build them'),
    'glory': ('Glory', 'Military victories score 2 more points'),
    'truce': ('Truce', 'Military defeats cost nothing'),
}
BONUS_COLOR = dict(festival='blue', fair='green', levy='red')

# How strong the empire is at the end of each Age. A city also counts half of each neighbor's shields.
SIEGE_STRENGTH = {1: 1, 2: 4, 3: 8}


class VariantRules:
    """The part of the game that belongs to the variants."""

    def _start_variants(self) -> None:
        self.variants: Sequence[str] = ()
        self.last_age = 3
        self.goals: List[str] = []
        self.decrees: Dict[int, str] = {}
        self.walls = 0
        self.sieges: List[dict] = []

    def set_variants(self, variants: Sequence[str], seed: int) -> None:
        """Turn variants on before the first move. The same seed gives the same goals and decrees."""
        self.variants = tuple(v for v in VARIANTS if v in variants)
        if 'quick' in self.variants:
            self.last_age = 2
        if 'ambitions' in self.variants:
            goals = sorted(AMBITIONS)
            random.Random(f'{seed}:ambitions').shuffle(goals)
            self.goals = goals[: self.n]
        if 'decrees' in self.variants:
            war = ('glory', 'truce') if 'siege' in self.variants else ()
            pool = [d for d in sorted(DECREES) if d not in war]
            self.decrees = dict(zip((2, 3)[: self.last_age - 1], random.Random(f'{seed}:decrees').sample(pool, 2)))
        if 'siege' in self.variants:
            self.walls = self.n + 2

    def ambition(self, i: int) -> dict:
        """The goal of a seat and how far it is."""
        name, text, count, targets = AMBITIONS[self.goals[i]]
        target = targets['quick' in self.variants]
        now = count(self, self.players[i])
        return dict(name=name, text=text.format(target), now=now, target=target, met=now >= target, points=AMBITION_POINTS)

    def _decree(self) -> str:
        return self.decrees.get(self.age, '')

    def _begin_decree(self) -> None:
        if self._decree() == 'harvest':
            for i in range(self.n):
                self._gain(i, 4)
            self.tick += 1

    def _decree_bonus(self, color) -> int:
        """Coins for building a card of this color, or a Wonder stage if there is none."""
        decree = self._decree()
        if color is None:
            return 3 * (decree == 'builders')
        return 2 * (BONUS_COLOR.get(decree) == color)

    def siege_strength(self, age: int) -> int:
        """Red cards are spread thinner at a large table, so the empire is weaker there."""
        return SIEGE_STRENGTH[age] - (self.n > 5 and age > 1)

    def siege_defense(self, i: int) -> int:
        return self.players[i].shields() + self.left_of(i).shields() // 2 + self.right_of(i).shields() // 2

    def resolve_siege(self, age: int) -> None:
        """The empire attacks every city. One that falls costs the table a wall."""
        strength = self.siege_strength(age)
        defense = [self.siege_defense(i) for i in range(self.n)]
        held = [d >= strength for d in defense]
        for i, player in enumerate(self.players):
            player.tokens.append(self.rules.victory(age) if held[i] else self.rules.defeat_points)
        self.walls = max(0, self.walls - held.count(False))
        self.sieges.append(dict(age=age, strength=strength, defense=defense, held=held, walls=self.walls))
        self.tick += 1

    def siege_won(self) -> bool:
        return self.walls > 0
