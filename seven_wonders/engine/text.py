"""What cards, stages and costs do, in words."""

from __future__ import annotations

import re
from typing import List

from seven_wonders.engine.cards.base import MANUFACTURED_GOODS, RAW_MATERIALS, Resource
from seven_wonders.engine.effects.library import (
    AdvanceFleet,
    BestColor,
    Boarding,
    BuildFromDiscard,
    Coins,
    CommercialPoints,
    CopyGuild,
    Debt,
    Diplomacy,
    DrawIsland,
    FarTrade,
    FleetPower,
    FreeBuildPerAge,
    GainToken,
    Grant,
    IslandPoints,
    Military,
    MultiProduction,
    Naval,
    Pirates,
    PlayLastCard,
    Plunder,
    Production,
    Science,
    ScienceCopy,
    ScienceMajority,
    ScienceSetBonus,
    ScienceWild,
    Special,
    Tally,
    Trade,
    VictoryPoints,
)

RES_NAME = {
    Resource.WOOD: 'Wood',
    Resource.STONE: 'Stone',
    Resource.ORE: 'Ore',
    Resource.BRICKS: 'Clay',
    Resource.GLASS: 'Glass',
    Resource.LINEN: 'Loom',
    Resource.PAPER: 'Papyrus',
    Resource.GOLD: 'Coins',
}
SCOPE = {'self': 'you', 'neighbours': 'neighbours', 'both': 'you + neighbours', 'others': 'all others'}


def _resources(effect) -> List[str]:
    lines = []
    for options in effect.slots if isinstance(effect, MultiProduction) else [effect.options]:
        if set(options) == RAW_MATERIALS:
            lines.append('Any raw material')
        elif set(options) == MANUFACTURED_GOODS:
            lines.append('Any manufactured good')
        else:
            lines.append(' / '.join(RES_NAME[r] for r in sorted(options, key=lambda r: r.value)))
    return lines


# Wonder powers that change the turn structure, rendered as a single labelled row.
_POWER_LABELS = {
    PlayLastCard: 'Play the last card of each Age',
    FreeBuildPerAge: 'Once per Age: build a card for free',
    BuildFromDiscard: 'Build a discarded card for free',
    CopyGuild: "Copy a neighbour's guild",
}


def _tally(effect: Tally) -> str:
    target = '/'.join(sorted(c.value for c in effect.colors)) or effect.what.replace('_', ' ')
    amounts = [f'{effect.vp_each} VP'] * bool(effect.vp_each) + [f'{effect.coins_each}c'] * bool(effect.coins_each)
    most = f', up to {effect.limit}' if effect.limit else ''
    return f"{' +'.join(amounts)} / {target} ({SCOPE.get(effect.scope, effect.scope)}){most}"


FLEET_POWERS = dict(
    immune='Taxes and pirates cost you nothing',
    sit_out='You can stay out of naval battles',
    discount='Every fleet move you pay for costs 1 resource less',
    income='Gain 1 coin whenever one of your fleets moves',
    free_fleet='Each Wonder stage moves a fleet of your choice for free',
)
ARMADA = {
    Naval: lambda e: f'{e.strength} naval strength',
    AdvanceFleet: lambda e: (
        f'Move your {e.fleet} fleet 1 space for free' if e.fleet
        else 'Move a fleet of your choice 1 space for free' if e.count == 1
        else f'Move {e.count} different fleets 1 space each for free'
    ),
    Boarding: lambda e: f'Also fight the player two seats to your {e.side} at the end of this Age',
    Pirates: lambda e: 'Everyone else loses coins equal to their commercial level',
    DrawIsland: lambda e: f'Take a random level {e.level} island',
    FarTrade: lambda e: (
        f"{'Once' if e.count == 1 else 'Twice'} per turn, buy 1 resource for 1 coin from the player two seats to your {e.side}"
    ),
    ScienceMajority: lambda e: 'One more of the science symbol you have most of',
    FleetPower: lambda e: FLEET_POWERS[e.power],
    CommercialPoints: lambda e: f'{e.vp_each} points for each commercial level you have',
    IslandPoints: lambda e: f'{e.vp_each} points for each island you have',
    BestColor: lambda e: '1 point for each card of the color you have most of',
}


def _describe(effect) -> str:  # noqa: C901 - one branch per effect type
    if isinstance(effect, Military):
        return f"{effect.shields_count} Shield{'' if effect.shields_count == 1 else 's'}"
    if isinstance(effect, Science):
        return effect.symbol.value.capitalize()
    if isinstance(effect, ScienceWild):
        return 'Any science'
    if isinstance(effect, VictoryPoints):
        return f'{effect.points} Victory pts'
    if isinstance(effect, Coins):
        return f'+{effect.amount} Coins'
    if isinstance(effect, Trade):
        return f'Buy {effect.category} ({effect.side}) {effect.price}c'
    if isinstance(effect, Debt):
        return f'{effect.amount} debt ({effect.scope})'
    if isinstance(effect, Diplomacy):
        return 'Diplomacy' + (f' x{effect.count}' if effect.count > 1 else '')
    if isinstance(effect, Plunder):
        return f'others -{effect.amount}c ({effect.scope})'
    if isinstance(effect, Grant):
        return f'others +{effect.amount}c ({effect.scope})'
    if isinstance(effect, GainToken):
        return f'+war token ({effect.value})'
    if type(effect) in ARMADA:
        return ARMADA[type(effect)](effect)
    if type(effect) in _POWER_LABELS:
        return _POWER_LABELS[type(effect)]
    if isinstance(effect, Special):
        return effect.description or effect.power.replace('_', ' ')
    label = getattr(effect, 'label', None)  # the card data's own words (Leaders and Cities powers)
    if isinstance(effect, Tally):
        if effect.what == 'resource_symbols' and effect.resource is not None:  # Stonehenge: per stone symbol
            return label or f'per {RES_NAME[effect.resource]} symbol'
        return _tally(effect)
    if label:
        return label
    if isinstance(effect, ScienceSetBonus):
        return f'+{effect.points} VP per science set'
    if isinstance(effect, ScienceCopy):
        return ('Copy a science symbol of a neighbour' if effect.count == 1
                else f'Copy {effect.count} science symbols of neighbours')
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', type(effect).__name__).capitalize()  # BankPurchase: Bank purchase


def effect_lines(effects) -> List[str]:
    """What ``effects`` do, a line for each effect or resource."""
    lines: List[str] = []
    for effect in effects:
        lines += _resources(effect) if isinstance(effect, (Production, MultiProduction)) else [_describe(effect)]
    return lines


def cost_text(cost) -> str:
    """A cost such as ``'2 coins, 2 Stone, 1 Glass'`` (``'free'`` when nothing)."""
    parts = [f"{cost.coins} coin{'' if cost.coins == 1 else 's'}"] if cost.coins else []
    parts += [f'{n} {RES_NAME[r]}' for r, n in sorted(cost.resources.items(), key=lambda kv: kv[0].value)]
    return ', '.join(parts) or 'free'
