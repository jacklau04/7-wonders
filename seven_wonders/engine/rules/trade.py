"""Resource-payment solver.

Given a resource cost, the player's own production and both neighbours' production,
find the cheapest way to cover the cost. Own production is free; a neighbour's
production is bought at a per-resource price (default 2 coins, less with trade
discounts). Production is reusable turn to turn, but within a single build each
production slot yields at most one unit — matching the physical game, where a
neighbour's single "1 wood" card can sell you only one wood.

This is a small min-cost assignment problem (resource units -> production slots).
Costs are tiny (a handful of units, a dozen-ish slots), so an exhaustive
best-first backtracking search with pruning is both correct and fast.

Two Leaders/Cities extensions: ``waivers`` units of the cost may be skipped outright
(cost discounts; the search waives whichever units are dearest), and ``bank`` extra
slots sell any tradeable resource from the bank at ``bank_price`` (Bilkis). Coins paid
to the bank are part of ``Payment.total`` but go to neither neighbour.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from seven_wonders.engine.cards.base import MANUFACTURED_GOODS, RAW_MATERIALS, Resource

BANK_OPTIONS = frozenset(RAW_MATERIALS | MANUFACTURED_GOODS)


@dataclass(frozen=True)
class Payment:
    """A feasible way to pay a resource cost by trading."""

    total: int  # coins paid for resources (neighbours + bank)
    left: int  # of which, to the left neighbour
    right: int  # of which, to the right neighbour

    # A fully discounted purchase still counts for Hatshepsut.
    free_sides: Tuple[str, ...] = ()
    # What is bought, as (side or 'bank', resource). Only :func:`payment_options` fills this in.
    goods: Tuple[Tuple[str, Resource], ...] = field(default=(), compare=False)
    # Armada: coins to the players two seats to the left and right.
    far: Tuple[int, int] = (0, 0)

    @property
    def traded(self) -> int:
        """Coins paid to neighbours (excludes bank purchases)."""
        return self.left + self.right


# A production slot is (side, options): side in {'self', 'left', 'right'}.
Slot = Tuple[str, frozenset]

PriceFn = Callable[[str, Resource], int]


def _slots(side: str, production: Sequence[frozenset]) -> List[Slot]:
    return [(side, options) for options in production]


def cheapest_payment(
    required: Counter,
    own: Sequence[frozenset],
    left: Sequence[frozenset],
    right: Sequence[frozenset],
    price: PriceFn,
    waivers: int = 0,
    bank: int = 0,
    bank_price: int = 1,
) -> Optional[Payment]:
    """Return the minimum-coin :class:`Payment`, or ``None`` if unaffordable.

    ``price(side, resource)`` gives the coins to buy one ``resource`` from the
    neighbour on ``side`` (``'left'`` / ``'right'``). ``waivers`` units need not be
    paid at all; ``bank`` slots each buy one resource from the bank at ``bank_price``.
    """
    units: List[Resource] = list(required.elements())
    if len(units) <= waivers:
        return Payment(0, 0, 0)

    slots: List[Slot] = (
        _slots('self', own) + _slots('left', left) + _slots('right', right) + _slots('bank', [BANK_OPTIONS] * bank)
    )

    # Most-constrained unit first (fewest slots that can supply it) → strong pruning.
    def supply(resource: Resource) -> int:
        return sum(1 for _side, opts in slots if resource in opts)

    units.sort(key=supply)
    # Early exit if more units cannot be supplied at all than may be waived.
    if sum(1 for u in units if supply(u) == 0) > waivers:
        return None

    prices: Dict[Tuple[str, Resource], int] = {}

    def price_of(side: str, resource: Resource) -> int:
        key = (side, resource)
        if key not in prices:
            prices[key] = price(side, resource)
        return prices[key]

    n_slots = len(slots)
    used = [False] * n_slots
    best: List[Optional[Tuple[int, int, int]]] = [None]  # (total, left, right)

    def rec(i: int, total: int, l_paid: int, r_paid: int, waived: int) -> None:
        if best[0] is not None and total >= best[0][0]:
            return
        if i == len(units):
            best[0] = (total, l_paid, r_paid)
            return
        resource = units[i]
        if waived < waivers:  # skip paying for this unit (cost discount)
            rec(i + 1, total, l_paid, r_paid, waived + 1)
        tried = set()  # dedupe symmetric slots at this level
        for j in range(n_slots):
            if used[j]:
                continue
            side, opts = slots[j]
            if resource not in opts:
                continue
            sig = (side, opts)
            if sig in tried:
                continue
            tried.add(sig)
            if side == 'self':
                add = 0
                nl, nr = 0, 0
            elif side == 'bank':
                add = bank_price
                nl, nr = 0, 0
            else:
                add = price_of(side, resource)
                nl = add if side == 'left' else 0
                nr = add if side == 'right' else 0
            used[j] = True
            rec(i + 1, total + add, l_paid + nl, r_paid + nr, waived)
            used[j] = False

    rec(0, 0, 0, 0, 0)
    if best[0] is None:
        return None
    total, l_paid, r_paid = best[0]
    return Payment(total, l_paid, r_paid)


def payment_options(
    required: Counter,
    own: Sequence[frozenset],
    left: Sequence[frozenset],
    right: Sequence[frozenset],
    price: PriceFn,
    waivers: int = 0,
    bank: int = 0,
    bank_price: int = 1,
    wharfs: Tuple[str, ...] = (),
    starting_slots: Tuple[str, ...] = (),
    far: Sequence[Tuple[str, Sequence[frozenset], int]] = (),
) -> List[Payment]:
    """Every distinct way to split a purchase between the neighbours (cheapest first).

    The rules let a player buy from either neighbour; :func:`cheapest_payment` only finds the
    cheapest. This lists one :class:`Payment` per distinct ``(left, right)`` split — the
    cheapest total for that split — so a human can choose whom to pay. Same arguments as
    :func:`cheapest_payment`; empty if the cost cannot be covered.

    ``far`` lists sellers two seats away (Armada) as ``(side, production, purchases per turn)``, at 1 coin each.
    """
    units: List[Resource] = list(required.elements())
    slots: List[Slot] = (
        _slots('self', own) + _slots('left', left) + _slots('right', right) + _slots('bank', [BANK_OPTIONS] * bank)
    )
    limits = {}
    for side, production, limit in far:
        slots += _slots(side, production)
        limits[side] = limit
    # The board is the first tradable slot on each side that has a
    # starting resource. A matching brown/grey card is not discounted.
    starts = set()
    if "left" in starting_slots:
        starts.add(len(own))
    if "right" in starting_slots:
        starts.add(len(own) + len(left))
    best: Dict[Tuple[int, int], Payment] = {}
    used = [False] * len(slots)
    bought: List[Tuple[str, Resource]] = []
    # Equal slots are interchangeable, so a position is what has been used of each kind and what was
    # paid. Reaching one again, in another order, cannot improve on the first time.
    kinds: Dict[Tuple[str, frozenset, bool], int] = {}
    signs = [(side, options, j in starts) for j, (side, options) in enumerate(slots)]
    weights = [1 << 6 * kinds.setdefault(sign, len(kinds)) for sign in signs]
    seen = set()

    def rec(i: int, total: int, l_paid: int, r_paid: int, waived: int, taken: int) -> None:
        position = (i, total, l_paid, r_paid, waived, taken)
        if position in seen:
            return
        seen.add(position)
        if i == len(units):
            # Each Wharf reduces the side's bill once, stacking with a post.
            dl = int("left" in wharfs and l_paid > 0)
            dr = int("right" in wharfs and r_paid > 0)
            key = (l_paid - dl, r_paid - dr)
            total -= dl + dr
            free = tuple(side for side, amount in zip(("left","right"),key) if amount == 0
                         and any(busy and slot[0]==side for busy,slot in zip(used,slots)))
            if key not in best or total < best[key].total:
                sides = [side for side, _ in bought]
                away = (sides.count('far_left'), sides.count('far_right'))
                best[key] = Payment(total, *key, free, tuple(bought), away)
            return
        resource = units[i]
        if waived < waivers:
            rec(i + 1, total, l_paid, r_paid, waived + 1, taken)
        tried = set()
        for j, (side, opts) in enumerate(slots):
            if used[j] or resource not in opts or weights[j] in tried:
                continue
            tried.add(weights[j])
            if side in limits:
                if sum(at == side for at, _ in bought) >= limits[side]:
                    continue
                add = 1
            else:
                add = 0 if side == 'self' else bank_price if side == 'bank' else price(side, resource)
            if j in starts:
                add = max(0, add - 1)
            used[j] = True
            if side != 'self':
                bought.append((side, resource))
            rec(
                i + 1,
                total + add,
                l_paid + (add if side == 'left' else 0),
                r_paid + (add if side == 'right' else 0),
                waived,
                taken + weights[j],
            )
            if side != 'self':
                bought.pop()
            used[j] = False

    rec(0, 0, 0, 0, 0, 0)
    return undominated(best.values())


def undominated(payments: Iterable[Payment]) -> List[Payment]:
    """The payments worth offering, cheapest first."""
    options = list(payments)

    def dominated(p: Payment) -> bool:  # another split pays nobody more, and less in total or to someone
        return any(q != p and q.left <= p.left and q.right <= p.right and q.total <= p.total for q in options)

    return sorted((p for p in options if not dominated(p)), key=lambda p: (p.total, p.left, p.right))
