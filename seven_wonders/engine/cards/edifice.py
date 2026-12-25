"""Edifice cards: a project everyone may join, its reward and its penalty."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import TYPE_CHECKING, List, Optional, Tuple

from seven_wonders.engine.cards.base import Card, Color
from seven_wonders.engine.effects.base import Effect

if TYPE_CHECKING:  # pragma: no cover - typing only
    from seven_wonders.engine.rules.player import Player


@dataclass(frozen=True)
class Penalty:
    """What a player without a pawn loses: a card of ``color``, ``coins``, or victory ``tokens``."""

    color: Optional[Color] = None
    coins: int = 0
    tokens: int = 0

    def options(self, player: 'Player') -> List[Card]:
        """The ways ``player`` can pay in full (none: they take a debt token)."""
        if self.color is not None:
            return [c for c in player.cards if c.color is self.color]
        if self.coins:
            return [Card(str(self.coins), Color.BLACK)] if player.coins >= self.coins else []
        won = sorted(t for t in player.tokens if t > 0)
        return [Card('+'.join(map(str, pick)), Color.RED) for pick in dict.fromkeys(combinations(won, self.tokens))]


@dataclass(frozen=True)
class Edifice:
    name: str
    age: int
    cost: int
    effects: Tuple[Effect, ...]
    penalty: Penalty
