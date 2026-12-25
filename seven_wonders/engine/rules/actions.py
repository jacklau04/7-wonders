"""The three things a player may do with the card they choose on their turn."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Tuple

from seven_wonders.engine.cards.base import Card, IdentityEnum


class ActionKind(IdentityEnum):
    BUILD = 'build'  # build the structure into your city
    WONDER = 'wonder'  # bury the card to build your next wonder stage
    DISCARD = 'discard'  # discard for 3 coins
    SKIP = 'skip'  # decline an optional power
    TOWER = 'tower'  # Babel: discard the card to lay a tile of the tower
    FREE = 'free'  # build without paying: Olympia's free build, or Halicarnassus from the discard pile


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    card: Card
    # Optional (left, right) coins to pay the neighbours for resources (BUILD / WONDER). ``None``
    # pays the cheapest way. Not part of equality, so an action with a chosen split still
    # matches its legal action (and its action-space index).
    payment: Optional[Tuple[int, int]] = field(default=None, compare=False)
    # Optional index into ``Game.stage_options(seat)`` for a WONDER action: which stage to build when
    # there is a choice (the Great Wall builds its stages in any order; the Manneken Pis picks the
    # Great Wall stage it copies). ``None`` builds the first affordable option. Not part of equality.
    stage: Optional[int] = field(default=None, compare=False)
    # Edifice: also join this Age's project while building a stage (WONDER).
    join: bool = field(default=False, compare=False)

    # Armada: also move the matching fleet, by naval construction or, with DISCARD, instead of the coins.
    sail: bool = field(default=False, compare=False)

    # Esteban: nobody passes their hand after this turn.
    freeze: bool = field(default=False, compare=False)

    def freezing(self) -> 'Action':
        return replace(self, freeze=True)

    def sailing(self) -> 'Action':
        return replace(self, sail=True)

    def joining(self) -> 'Action':
        """This WONDER action that also joins this Age's Edifice project."""
        return replace(self, join=True)

    def paying(self, left: int, right: int) -> 'Action':
        """This action with a chosen split of the trade between the neighbours."""
        return replace(self, payment=(left, right))

    def staged(self, option: int) -> 'Action':
        """This WONDER action building the stage option ``option`` (see ``Game.stage_options``)."""
        return replace(self, stage=option)

    @classmethod
    def build(cls, card: Card) -> 'Action':
        return cls(ActionKind.BUILD, card)

    @classmethod
    def wonder(cls, card: Card) -> 'Action':
        return cls(ActionKind.WONDER, card)

    @classmethod
    def tower(cls, card: Card, tile: int) -> 'Action':
        return cls(ActionKind.TOWER, card, stage=tile)

    @classmethod
    def discard(cls, card: Card) -> 'Action':
        return cls(ActionKind.DISCARD, card)

    @classmethod
    def skip(cls, card: Card) -> 'Action':
        return cls(ActionKind.SKIP, card)

    @classmethod
    def free(cls, card: Card) -> 'Action':
        return cls(ActionKind.FREE, card)


class DecisionKind(IdentityEnum):
    """Why the engine is asking for a decision."""

    LOSS = 'loss'
    VICTORY = 'victory'
    PENALTY = 'penalty'  # Edifice: choose what to lose when a project failed without you
    TILE = 'tile'  # Babel: keep one tile from the passed hand
    CHOICE = 'choice'  # pick one of a few named options; ``Game.question`` says which question it is
    PLAY = 'play'  # the regular simultaneous turn: every seat plays a card from hand
    LAST_CARD = 'last_card'  # Babylon B: play the 7th card instead of discarding it
    DISCARD_BUILD = 'discard_build'  # Halicarnassus: pick a discarded card to build for free
    DRAFT = 'draft'  # Leaders: keep one leader from the passed hand (expressed as BUILD of it)
    RECRUIT = 'recruit'  # Leaders: start of an Age, play one leader (recruit / wonder / discard)
    LEADER_BUILD = 'leader_build'  # Rome B: recruit an extra leader from hand right away (BUILD), or decline (SKIP)
    COPY_LEADER = 'copy_leader'  # Courtesans' Guild: pick a neighbour's leader to copy (BUILD = pick)
    ENTOMB_LEADER = 'entomb_leader'  # Abu Simbel: pick a recruited leader to entomb (BUILD = pick)


@dataclass
class DecisionPoint:
    """A request for actions: each seat in ``options`` chooses one card from its list.

    For ``PLAY`` and ``LAST_CARD`` the options are the seat's hand; for
    ``DISCARD_BUILD`` they are the buildable cards in the discard pile.
    """

    age: int
    turn: int
    kind: DecisionKind
    options: Dict[int, List[Card]]
