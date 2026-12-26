"""A player's city: their wonder, tableau of built cards, coins and war tokens.

The player aggregates the game-relevant totals (production, shields, science, trade
prices) from the effects of every built card and wonder stage, so the engine can
query one object rather than walking cards itself.
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, Iterator, List, Optional, Tuple

from seven_wonders.engine.cards.base import MANUFACTURED_GOODS, Card, Color, Resource
from seven_wonders.engine.cards.wonder import Wonder, WonderStage
from seven_wonders.engine.effects.base import BuildEvent, Effect

STARTING_COINS = 3
# Armada: what the red and the yellow track give on each space.
NAVAL = (0, 1, 2, 3, 4, 5, 8)
LEVEL = (0, 1, 1, 2, 2, 3, 4)
DEFAULT_TRADE_PRICE = 2
SCIENCE_SET_VALUE = 7  # points per complete set of the three science symbols
# Tower of Babel
SILENCED = frozenset({'East Trading Post', 'West Trading Post', 'Marketplace', 'Caravansery', 'Forum'})  # tile 4
SHARED = {  # tiles that give everyone one resource per turn
    17: (Resource.WOOD, Resource.STONE),
    18: (Resource.BRICKS, Resource.ORE),
    21: (Resource.GLASS, Resource.LINEN, Resource.PAPER),
}
PLENTY = 12  # tile 20: more of one resource than any cost asks for
class Player:
    def __init__(self, name: str, wonder: Wonder, coins: int = STARTING_COINS):
        self.name = name
        self.wonder = wonder
        self.coins = coins
        self.cards: List[Card] = []
        self._names: set = set()  # built structure names, for chaining & duplicate checks
        self.stages_built: List[WonderStage] = []
        # Each board stage as the stages it may be (one, or several when the Manneken Pis copies a Great
        # Wall stage); ``Game`` resolves copied stages once it knows the neighbours (``resolve_slots``).
        self.slots: List[Tuple[WonderStage, ...]] = [s.forms for s in wonder.stages]
        self.built_slots: List[int] = []  # board stage index of each built stage, in build order
        self.built_variants: List[int] = []  # which of the slot's stages each one is (Manneken Pis copies)
        self.stage_cards: List[Card] = []  # the card buried under each built stage, in build order
        self.entombed: List[Card] = []  # Abu Simbel: leaders placed face down (power lost, 2x cost in VP)
        # Aggregates derived from built cards/stages (production, trade prices, ...).
        # Only add_card/add_stage change those, and both clear this cache.
        self._cache: Dict[object, object] = {}
        self.version = 0  # bumped whenever a card or stage is added (cache key for the game)
        self.tokens: List[int] = []  # military tokens (+1/+3/+5 / -1)
        self.debt = 0  # Cities: debt tokens, each -1 VP at game end
        self.diplomacy = 0  # Cities: diplomacy tokens, each skips one Age's conflict
        self.leaders_hand: List[Card] = []  # Leaders: drafted leaders not yet recruited
        self.free_builds_used = 0  # free builds from hand spent this Age (reset each Age)
        self.pending_discard_builds = 0  # free builds from the discard pile still owed
        self.pending_extra_recruits = 0  # Rome B: extra leader recruits still owed
        self.pending_leader_copies = 0  # Courtesans' Guild: neighbour leaders still to copy
        self.pending_leader_swaps = 0  # Wil: opponents still to give up a leader
        self.froze = False  # Esteban: the one freeze is used
        self.tiles: List[int] = []  # Babel: tiles in hand
        self.tiles_laid = 0
        self.tower: frozenset = frozenset()  # Babel: the tiles that apply to everyone now
        # Armada
        self.shipyard = None
        self.fleets: Dict[str, int] = dict(red=0, yellow=0, blue=0, green=0)
        self.islands: List[Card] = []
        self.naval_tokens: List[int] = []
        self.boarded_by: List[int] = []  # seats that fight this city once more this Age
        self.pending_fleets: List[int] = []  # free moves owed: how many different fleets each time
        self.chooses_war = False  # Cédrick & Thomas, recruited this Age
        self.pending_entombs = 0  # Abu Simbel: recruited leaders still to entomb
        self.discard_build_priorities: List[int] = []  # one per owed discard build (FAQ order)
        self._powers: set = set()  # the copied leaders that work by name
        self.copied_leaders: List[Card] = []  # Courtesans' Guild: copied (not owned) leaders
        self.pawns: Counter = Counter()  # Edifice: participation pawns by Age
        self.joined: set = set()  # Edifice: Ages whose project was joined with a Wonder stage
        self.edifices: List = []  # Edifice: rewards gained, one entry per pawn
        self.edifice_debt: List[int] = []  # Edifice: debt tokens (points lost)

    @classmethod
    def starting(cls, name: str, wonder: Wonder, coins: int = STARTING_COINS) -> 'Player':
        """A player at the start of a game: the treasury plus the board's extra coins (the Manneken Pis)."""
        return cls(name, wonder, coins + wonder.extra_coins)

    # -- construction ------------------------------------------------------
    def has(self, name: str) -> bool:
        return name in self._names

    def leads(self, name: str) -> bool:
        """Whether a leader's power works here: recruited, or copied with the Courtesans' Guild."""
        return name in self._names or name in self._powers

    def add_card(self, card: Card) -> None:
        self.cards.append(card)
        self._names.add(card.name)
        self._cache.clear()
        self.version += 1

    def add_stage(
        self, stage: WonderStage, slot: Optional[int] = None, card: Optional[Card] = None, variant: int = 0
    ) -> None:
        """Build ``stage`` on board stage ``slot`` (default: the next one) with ``card`` buried under it."""
        self.built_slots.append(len(self.stages_built) if slot is None else slot)
        self.built_variants.append(variant)
        self.stages_built.append(stage)
        if card is not None:
            self.stage_cards.append(card)
        self._cache.clear()
        self.version += 1

    def remove_card(self, card: Card) -> None:
        self.cards.remove(card)
        self._names.discard(card.name)
        self._cache.clear()
        self.version += 1

    def entomb(self, card: Card) -> None:
        """Abu Simbel: place a recruited leader face down — it stops working (and is no leader in the city)."""
        self.remove_card(card)
        self.entombed.append(card)

    def add_edifice(self, edifice) -> None:
        self.edifices.append(edifice)
        self._cache.clear()
        self.version += 1

    def resolve_slots(self, left: 'Player', right: 'Player') -> None:
        """Turn copied stages (Manneken Pis) into the neighbours' stages they copy."""
        slots: List[Tuple[WonderStage, ...]] = []
        for stage in self.wonder.stages:
            if stage.copy is None:
                slots.append(stage.forms)
            else:
                side, which = stage.copy
                slots.append((left if side == 'left' else right).wonder.stage_variants(which))
        self.slots = slots

    @property
    def wonder_stages_built(self) -> int:
        return len(self.stages_built)

    def open_slots(self) -> List[int]:
        """Board stages that may be built now: the next one, or every unbuilt one (the Great Wall)."""
        if self.wonder.any_order:
            return [k for k in range(len(self.slots)) if k not in self.built_slots and self.slots[k]]
        k = len(self.built_slots)
        return [k] if k < len(self.slots) and self.slots[k] else []

    def stage_options(self) -> List[Tuple[int, WonderStage]]:
        """Every (board stage, stage) a WONDER action may build now, in board order."""
        return [(k, stage) for k in self.open_slots() for stage in self.slots[k]]

    @property
    def next_stage(self):
        options = self.stage_options()
        return options[0][1] if options else None

    # -- effect aggregation ------------------------------------------------
    def add_copied_leader(self, card: Card, by_name: bool = True) -> None:
        """Courtesans' Guild: gain a neighbour leader's powers without owning the card."""
        self.copied_leaders.append(card)
        if by_name:
            self._powers.add(card.name)
        self._cache.clear()
        self.version += 1

    def iter_effects(self) -> Iterator[Effect]:
        yield from self.wonder.effects
        for card in self.cards:
            yield from card.effects
        for stage in self.stages_built:
            yield from stage.effects
        for card in self.copied_leaders:
            yield from card.effects
        for edifice in self.edifices:
            yield from edifice.effects
        for island in self.islands:
            yield from island.effects

    # -- Armada --------------------------------------------------------------
    def add_island(self, card: Card) -> None:
        self.islands.append(card)
        self._cache.clear()
        self.version += 1

    def commercial_level(self) -> int:
        return LEVEL[self.fleets['yellow']]

    def naval(self) -> int:
        fleets = NAVAL[self.fleets['red']] + 2 * (self.fleets['yellow'] == 6) + (self.fleets['blue'] == 6)
        return fleets + sum(effect.naval() for effect in self.iter_effects())

    def _fleet_power(self, name: str) -> int:
        return sum(effect.fleet_power(name) for effect in self.iter_effects())

    def naval_discount(self) -> int:
        return self._fleet_power('discount')

    def fleet_income(self) -> int:
        return self._fleet_power('income')

    def free_fleets(self) -> bool:
        return bool(self._fleet_power('free_fleet'))

    def immune_to_tolls(self) -> bool:
        return bool(self._fleet_power('immune'))

    def may_skip_naval(self) -> bool:
        return bool(self._fleet_power('sit_out'))

    def far_trades(self) -> Dict[str, int]:
        if 'far' not in self._cache:
            self._cache['far'] = Counter()
            for effect in self.iter_effects():
                side, count = effect.far_trades()
                if count:
                    self._cache['far'][side] += count
        return self._cache['far']  # type: ignore[return-value]

    def science_majorities(self) -> int:
        return sum(effect.science_majority() for effect in self.iter_effects())

    def set_tower(self, tiles) -> None:
        self.tower = frozenset(tiles)
        self._cache.clear()
        self.version += 1

    def _works(self, card: Card) -> bool:
        """Whether the tower leaves this card's production and trade price alone."""
        return not (4 in self.tower and card.name in SILENCED)

    def _card_slots(self, card: Card) -> List[frozenset]:
        """What a card produces, as the tower changes it."""
        slots = [slot for effect in card.effects for slot in effect.production()]
        if card.color is not Color.BROWN or not slots:
            return slots if self._works(card) else []
        single = len(slots) == 1 and len(slots[0]) == 1
        if 3 in self.tower and not single:
            return []
        return slots * PLENTY if 20 in self.tower and single else slots

    def _price_change(self, resource: Resource) -> int:
        less, more = (9, 10) if resource in MANUFACTURED_GOODS else (11, 12)
        return (more in self.tower) - (less in self.tower)

    def _trade_rules(self) -> Iterator:
        silent = [card for card in self.cards if not self._works(card)]
        skip = {id(effect) for card in silent for effect in card.effects}
        return (rule for effect in self.iter_effects() if id(effect) not in skip for rule in effect.trade_rules())

    def production_slots(self) -> List[frozenset]:
        """Every resource this city can produce, one choice-set per slot (do not mutate)."""
        slots = self._cache.get('slots')
        if slots is None:
            slots = [self.wonder.starting_production] if self.wonder.starting_resource is not None else []
            for effect in self.wonder.effects:
                slots.extend(effect.production())
            for card in self.cards:
                slots.extend(self._card_slots(card))
            for source in (self.stages_built, self.copied_leaders, self.edifices, self.islands):
                slots.extend(slot for item in source for effect in item.effects for slot in effect.production())
            self._cache['slots'] = slots
        return slots  # type: ignore[return-value]

    def tradeable_slots(self) -> List[frozenset]:
        """The production neighbours may buy: the board's resource and brown / grey cards (do not mutate).

        Resources from commercial (yellow) cards such as Forum or Caravansery, wonder stages and
        leaders are for the owner only.
        """
        slots = self._cache.get('trade_slots')
        if slots is None:
            slots = [self.wonder.starting_production] if self.wonder.starting_resource is not None else []
            slots += [s for c in self.cards if c.color.tradeable for s in self._card_slots(c)]
            self._cache['trade_slots'] = slots
        return slots  # type: ignore[return-value]

    def shields(self) -> int:
        return sum(effect.shields() for effect in self.iter_effects())

    def science(self) -> "Counter":
        counts: Counter = Counter()
        for effect in self.iter_effects():
            symbol = effect.science()
            if symbol is not None:
                counts[symbol] += 1
        return counts

    def science_wilds(self) -> int:
        return sum(effect.science_wild() for effect in self.iter_effects())

    def plays_last_card(self) -> bool:
        return any(effect.plays_last_card() for effect in self.iter_effects())

    @property
    def free_builds_left(self) -> int:
        allowance = self._cache.get('free_builds')
        if allowance is None:
            allowance = sum(effect.free_builds_per_age() for effect in self.iter_effects())
            self._cache['free_builds'] = allowance
        return allowance - self.free_builds_used  # type: ignore[operator]

    def guild_copies(self) -> int:
        return sum(effect.guild_copies() for effect in self.iter_effects())

    def guild_repeats(self) -> int:
        return sum(effect.guild_repeats() for effect in self.iter_effects())

    # -- Leaders / Cities powers ---------------------------------------------
    def private_production_slots(self) -> List[frozenset]:
        """Production only this city may use (Black Market, Secret Warehouse; do not mutate)."""
        slots = self._cache.get('private_slots')
        if slots is None:
            # Black Market / Secret Warehouse look only at brown/grey cards and the board.
            basic = [self.wonder.starting_production]
            basic += [s for c in self.cards if c.color.tradeable for e in c.effects for s in e.production()]
            produced = frozenset().union(*basic)
            slots = [slot for effect in self.iter_effects() for slot in effect.private_production(produced)]
            slots += [frozenset(shared) for tile, shared in SHARED.items() if tile in self.tower]
            self._cache['private_slots'] = slots
        return slots  # type: ignore[return-value]

    def resource_discount(self, target: str) -> int:
        """Resource units waived when paying for ``target`` (a card colour value or 'wonder')."""
        key = ('resource_discount', target)
        if key not in self._cache:
            self._cache[key] = sum(effect.resource_discount(target) for effect in self.iter_effects())
        return self._cache[key]  # type: ignore[return-value]

    def builds_free(self, card: Card) -> bool:
        key = ('builds_free', card.name)  # a card's identity is its name
        if key not in self._cache:
            self._cache[key] = any(effect.builds_free(card) for effect in self.iter_effects())
        return self._cache[key]  # type: ignore[return-value]

    def bank_purchases(self) -> int:
        if 'bank' not in self._cache:
            self._cache['bank'] = sum(effect.bank_purchases() for effect in self.iter_effects())
        return self._cache['bank']  # type: ignore[return-value]

    def science_set_bonus(self) -> int:
        """Extra points per complete science set (Aristotle)."""
        return sum(effect.science_set_bonus() for effect in self.iter_effects())

    def science_copies(self) -> int:
        return sum(effect.science_copies() for effect in self.iter_effects())

    def coins_per_victory(self) -> int:
        return sum(effect.coins_per_victory() for effect in self.iter_effects())

    def redirects_defeats(self) -> bool:
        return any(effect.redirects_defeats() for effect in self.iter_effects())

    def coin_discount(self, card: Card) -> int:
        key = ('coin_discount', card.color)  # discounts depend on the card's colour only
        if key not in self._cache:
            self._cache[key] = sum(effect.coin_discount(card) for effect in self.iter_effects())
        return self._cache[key]  # type: ignore[return-value]

    def neighbour_coin_discount(self, card: Card) -> int:
        """Coins this city knocks off its *neighbours'* cost for ``card`` (Rome B)."""
        key = ('neighbour_coin_discount', card.color)
        if key not in self._cache:
            self._cache[key] = sum(effect.neighbour_coin_discount(card) for effect in self.iter_effects())
        return self._cache[key]  # type: ignore[return-value]

    def build_income(self, event: BuildEvent) -> int:
        return sum(effect.build_income(event) for effect in self.iter_effects())

    def ordinary_price(self, side: str, resource: Resource) -> int:
        """Permanent discounts only. Cities discounts use the source slot or the whole purchase."""
        key = ("ordinary", side, resource)
        if key not in self._cache:
            price = min(
                (rule.price for rule in self._trade_rules()
                 if rule.category != "both" and rule.applies(side, resource)),
                default=DEFAULT_TRADE_PRICE,
            )
            self._cache[key] = max(0, price + self._price_change(resource))
        return self._cache[key]

    def buy_price(self, side: str, resource: Resource) -> int:
        """Coins to buy one ``resource`` from the neighbour on ``side``."""
        key = (side, resource)
        cached = self._cache.get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]
        price = DEFAULT_TRADE_PRICE
        for rule in self._trade_rules():
            if rule.applies(side, resource):
                price = min(price, rule.price)
        price = max(0, price + self._price_change(resource) - sum(effect.trade_reduction(self, side, resource) for effect in self.iter_effects()))
        self._cache[key] = price
        return price
