"""The effect system.

Every card / wonder-stage benefit is an :class:`Effect`. Effects expose a *uniform*
set of hooks with neutral defaults; the engine queries all effects the same way and
never needs to know concrete subclasses. This keeps content (effects) and rules
(engine) decoupled and makes the whole game state cheap to introspect — useful for
the project's Deep-Learning goal.

Hooks:
    * ``production()``      -> resource options this effect makes available each turn
    * ``shields()``         -> military strength contributed
    * ``science()``         -> a science symbol, or ``None``
    * ``science_wild()``    -> number of "choose any symbol" wilds contributed
    * ``trade_rules()``     -> trade-price modifiers
    * ``coins_on_build()``  -> coins gained from the bank when the card is built
    * ``victory_points()``  -> end-game victory points

Turn-structure powers (the special wonder stages) are hooks too, so the engine asks
every effect the same questions instead of switching on concrete classes:

    * ``plays_last_card()``     -> may play the 7th card of each Age (Babylon B)
    * ``free_builds_per_age()`` -> free builds from hand allowed each Age (Olympia A)
    * ``discard_builds()``      -> free builds from the discard pile, granted once on build
    * ``guild_copies()``        -> neighbour guilds copied at scoring (Olympia B)

Leaders / Cities powers:

    * ``science_set_bonus()``   -> extra VP per complete science set (Aristotle)
    * ``science_copies()``      -> neighbour science symbols copied at scoring
    * ``build_income(event)``   -> coins whenever the owner builds (Xenophon, Vitruvius, ...)
    * ``coins_per_victory()``   -> coins per military victory token won (Nero)
    * ``redirects_defeats()``   -> own defeat tokens go to the winning neighbour (Tomyris)
    * ``resource_discount(t)``  -> resource units waived when paying for target ``t``
    * ``builds_free(card)``     -> build ``card`` without paying anything (Ramses, Maecenas)
    * ``bank_purchases()``      -> resources buyable from the bank per build (Bilkis)
    * ``private_production(p)`` -> own-use production slots, given produced resources ``p``
    * ``trade_reduction(...)``  -> coins off a neighbour purchase (Smugglers Cache)
    * ``coin_discount(card)``   -> coins off the owner's own card cost (Rome B: leaders)
    * ``neighbour_coin_discount(card)`` -> coins off the *neighbours'* card cost (Rome B)
    * ``leader_draws()``        -> leaders drawn from the box when built (Rome B stage 1)
    * ``extra_recruits()``      -> extra leaders the owner may recruit when built (Rome B)
    * ``leader_copies()``       -> neighbour leaders copied when built (Courtesans' Guild)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, Optional, Tuple

from seven_wonders.engine.cards.base import Resource, ScienceSymbol

if TYPE_CHECKING:  # pragma: no cover - typing only
    from seven_wonders.engine.cards.base import Card
    from seven_wonders.engine.rules.player import Player


@dataclass
class Context:
    """A player together with their two immediate neighbours.

    Passed to effects that depend on surrounding cities (guilds, some yellow cards)
    and to immediate build-time coin effects.
    """

    player: 'Player'
    left: 'Player'
    right: 'Player'
    table: Tuple['Player', ...] = ()  # every player, seat order (for "all other players" effects)
    debt_tokens: bool = True  # debt tokens are in play (Cities): unpaid plunder becomes debt
    final: bool = False  # the game is over (hidden things are revealed: Stonehenge B's buried card)

    @property
    def neighbours(self) -> Tuple['Player', 'Player']:
        return (self.left, self.right)

    @property
    def others(self) -> Tuple['Player', ...]:
        """Every other player at the table (falls back to the neighbours without a table)."""
        if not self.table:
            return tuple(dict.fromkeys(p for p in self.neighbours if p is not self.player))
        return tuple(p for p in self.table if p is not self.player)


@dataclass(frozen=True)
class BuildEvent:
    """What the owner just built, for :meth:`Effect.build_income`."""

    color: Optional[str]  # card colour value, or None for a wonder stage
    via_chain: bool = False  # built for free through a chain
    traded: int = 0  # coins paid to neighbours for resources
    neighbours_traded: int = 0  # how many neighbours (0-2) resources were bought from


@dataclass(frozen=True)
class TradeRule:
    """Reduces the price paid to a neighbour for a category of resources.

    ``side`` is ``'left'``, ``'right'`` or ``'both'``; ``category`` is ``'raw'``,
    ``'manufactured'`` or ``'both'``. Default trade price is 2 coins/unit.
    """

    side: str = 'both'
    category: str = 'both'
    price: int = 1

    def applies(self, side: str, resource: Resource) -> bool:
        if self.side != 'both' and self.side != side:
            return False
        if self.category == 'raw' and not resource.is_raw:
            return False
        if self.category == 'manufactured' and not resource.is_manufactured:
            return False
        return True


class Effect:
    """Base effect. Subclasses override the hooks they care about."""

    def production(self) -> Tuple[frozenset, ...]:
        return ()

    def shields(self) -> int:
        return 0

    def science(self) -> Optional[ScienceSymbol]:
        return None

    def science_wild(self) -> int:
        return 0

    def trade_rules(self) -> Tuple[TradeRule, ...]:
        return ()

    def coins_on_build(self, ctx: Context) -> int:
        return 0

    def on_build(self, ctx: Context) -> None:
        """Arbitrary state change at build time (e.g. impose debt, grant diplomacy).

        Runs in addition to ``coins_on_build``; may mutate ``ctx.player`` and its
        neighbours. Default no-op.
        """

    def victory_points(self, ctx: Context) -> int:
        return 0

    def uncapped_points(self, ctx: Context) -> int:
        """The points before a limit printed on the card."""
        return self.victory_points(ctx)

    def plays_last_card(self) -> bool:
        return False

    def free_builds_per_age(self) -> int:
        return 0

    def discard_builds(self) -> int:
        return 0

    def guild_copies(self) -> int:
        return 0

    def discard_build_priority(self) -> int:
        """Order among discard builds owed in one turn, lowest first (Wonder Pack FAQ)."""
        return 0

    def leader_entombs(self) -> int:
        """Abu Simbel: recruited leaders to entomb (decision at the end of the turn)."""
        return 0

    def buried(self, card: 'Card') -> 'Effect':
        """This effect of a wonder stage built with ``card`` (Stonehenge B remembers its colour)."""
        return self

    def science_set_bonus(self) -> int:
        return 0

    def science_copies(self) -> int:
        return 0

    def build_income(self, event: BuildEvent) -> int:
        return 0

    def coins_per_victory(self) -> int:
        return 0

    def redirects_defeats(self) -> bool:
        return False

    def resource_discount(self, target: str) -> int:
        """Resource units waived when paying for ``target`` (a card colour value or ``'wonder'``)."""
        return 0

    def builds_free(self, card: 'Card') -> bool:
        return False

    def bank_purchases(self) -> int:
        return 0

    def private_production(self, produced: frozenset) -> Tuple[frozenset, ...]:
        """Production slots only the owner may use (neighbours cannot buy them)."""
        return ()

    def trade_reduction(self, player: 'Player', side: str, resource: Resource) -> int:
        return 0

    def coin_discount(self, card: 'Card') -> int:
        return 0

    def neighbour_coin_discount(self, card: 'Card') -> int:
        return 0

    def leader_draws(self) -> int:
        return 0

    def extra_recruits(self) -> int:
        return 0

    def leader_copies(self) -> int:
        return 0

    def participation(self) -> int:
        """The Age of the Edifice pawn this takes from the box when built (Ur), or 0."""
        return 0

    def war_choice(self) -> bool:
        """Choose no war or two wars at the end of the Age it is built (Cédrick & Thomas)."""
        return False

    def leader_swaps(self) -> int:
        """Times each opponent gives up a Leader when built, one of which the owner plays (Wil)."""
        return 0

    def cash_stage(self) -> bool:
        """Pays for a Wonder stage in coins and builds it (Stevie)."""
        return False

    def freezes(self) -> bool:
        """Once per game the hands stay where they are after a turn (Esteban)."""
        return False

    def tile_income(self) -> int:
        """Coins for each tile the owner lays on the Tower of Babel (Nimrod)."""
        return 0

    # Armada
    def naval(self) -> int:
        return 0

    def advances(self) -> Tuple[str, int]:
        """A named fleet to move, or how many different fleets of choice."""
        return '', 0

    def boards(self) -> int:
        """The seat offset of the player this boards, or 0."""
        return 0

    def pirates(self) -> bool:
        return False

    def draws_island(self) -> int:
        return 0

    def far_trades(self) -> Tuple[str, int]:
        """The side of a player two seats away and the purchases per turn from them."""
        return '', 0

    def science_majority(self) -> int:
        return 0

    def fleet_power(self, name: str) -> int:
        """The lasting powers of islands, by name."""
        return 0

    def harbor(self) -> bool:
        """Two equal resources may be paid as any one (Catan)."""
        return False

    def guild_repeats(self) -> int:
        """Own purple cards applied a second time at scoring (Agora)."""
        return 0

    def counts(self) -> Optional[Dict[str, object]]:
        """What this effect pays per unit, for agents valuing combos (``None`` if nothing).

        A JSON-able dict: ``what`` (e.g. ``'colors'``, ``'wonder_stages'``, ``'color_sets'``,
        ``'build_income'``), ``scope`` (``'self'`` / ``'neighbours'`` / ``'both'``), ``colors``
        (card colour values) and ``vp_each`` / ``coins_each``. Descriptive only: the engine never
        reads it.
        """
        return None
