"""Which expansions a game uses, and the numbers that they change."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence, Tuple

EXPANSIONS = ('base', 'leaders', 'cities', 'wonderpack', 'edifice', 'promos', 'babel', 'armada')


@dataclass(frozen=True)
class Rules:
    """The numbers of a game. The defaults are those of the base game."""

    starting_coins: int = 3
    discard_coins: int = 3
    coins_per_point: int = 3
    science_set_points: int = 7
    victories: Tuple[int, int, int] = (1, 3, 5)
    defeat_points: int = -1
    extra_guilds: int = 2

    def victory(self, age: int) -> int:
        """Victory points of a military victory token in ``age``."""
        return self.victories[age - 1]


def rules_of(expansions: Sequence[str]) -> Rules:
    return Rules(starting_coins=6) if 'leaders' in expansions else Rules()


def with_base(expansions: Sequence[str]) -> Tuple[str, ...]:
    """The expansions in play: each once, and the base game first."""
    combined = tuple(dict.fromkeys(('base', *expansions)))
    unknown = [i for i in combined if i not in EXPANSIONS]
    if unknown:
        raise ValueError(f'unknown expansion(s): {unknown}')
    return combined
