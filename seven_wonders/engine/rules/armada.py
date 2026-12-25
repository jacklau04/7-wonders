"""The Armada expansion: four fleets per player, naval conflicts, taxes, boardings and islands.

Building a red, yellow, blue or green card, or a Wonder stage, may include a naval construction: its
cost is added to the price and the matching fleet moves one space on the player's shipyard.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Dict, Iterable, List, Optional, Tuple

from seven_wonders.engine.cards.base import Card, Cost, Resource
from seven_wonders.engine.rules.actions import Action, ActionKind
from seven_wonders.engine.rules.player import LEVEL
from seven_wonders.engine.rules.trade import Payment, undominated

TRACKS = ('red', 'yellow', 'blue', 'green')
END = 6  # spaces after the start
# What each space gives, from the start space on. These are the same on every shipyard.
# The red track and the commercial levels are in player.py.
COINS = (0, 0, 2, 3, 4, 5, 0)  # yellow
TAX = (0, 0, 1, 0, 2, 0, 4)
POINTS = (0, 1, 2, 4, 6, 8, 10)  # blue
ISLANDS = (0, 0, 1, 0, 2, 0, 3)  # green: the level to explore
FIRST, SECOND = (3, 5, 7), (1, 3, 5)  # naval victory tokens by Age. The last place loses 1, 2 or 3.

W, S, C, O = Resource.WOOD, Resource.STONE, Resource.BRICKS, Resource.ORE
G, L, P = Resource.GLASS, Resource.LINEN, Resource.PAPER
# The first shipyard, from the rulebook: the price of each step, as resources or as coins.
PRINTED = dict(
    red=((W,), (P,), (S, C), (S, G), (W, O), (G, L)),
    yellow=((S,), (L,), (W, O), (C, P), (S, C), (G, P)),
    blue=((C,), (G,), (S, O), (O, L), (W, C), (P, L)),
    green=((O,), 2, (W, C), 3, (S, O), 4),
)


@dataclass(frozen=True)
class Shipyard:
    costs: Dict[str, Tuple]
    linked: str  # the fleet that moves with Wonder stages


def _printed(linked: str, **tracks: str) -> Shipyard:
    """A printed board, with one letter for each resource: "W P SC" is wood, then paper, then stone and clay."""
    letters = dict(W=W, S=S, C=C, O=O, G=G, L=L, P=P)
    return Shipyard(
        {
            track: tuple(int(step) if step.isdigit() else tuple(letters[r] for r in step) for step in steps.split())
            for track, steps in tracks.items()
        },
        linked,
    )


# The seven boards of the second edition, read from photos. docs/rules-sources.md lists the sources.
SHIPYARDS = [
    Shipyard(PRINTED, 'red'),
    _printed('red', red='S P SC CL WO GL', yellow='O G WO OP CS PG', blue='W L CO SG WS PL', green='C 2 WS 3 CO 4'),
    _printed('yellow', red='O L CW WP SO GP', yellow='C G SO OG WC LP', blue='W P CO SL WS GL', green='S 2 WS 3 CO 4'),
    _printed('blue', red='C L WO WG CS GP', yellow='O G CS CP WO PL', blue='W P SO OL WC GL', green='S 2 WC 3 SO 4'),
    _printed('blue', red='S G WO CL CS PG', yellow='W P CS OG WO GL', blue='O L WC WP SO PL', green='C 2 SO 3 WC 4'),
    _printed('green', red='C G SO WG WC PL', yellow='O L WC SP SO GL', blue='S P WO CL CS PG', green='W 2 CS 3 WO 4'),
    _printed('green', red='O G WS WL OC PL', yellow='S L OC SP WS GP', blue='C P SC CG WO GL', green='W 2 WO 3 SC 4'),
]


def _early_shipyard(k: int) -> Shipyard:
    """Boards of games saved before the printed ones were known: the first, with its resources and link moved on."""
    raw, made = [W, S, C, O], [G, L, P]
    swap = {r: raw[(n + k) % 4] for n, r in enumerate(raw)} | {r: made[(n + k) % 3] for n, r in enumerate(made)}
    costs = {
        track: tuple(step if isinstance(step, int) else tuple(swap[r] for r in step) for step in steps)
        for track, steps in PRINTED.items()
    }
    return Shipyard(costs, TRACKS[k % 4])


EARLY_SHIPYARDS = [_early_shipyard(k) for k in range(7)]


class ArmadaRules:
    """The part of :class:`~seven_wonders.engine.rules.game.Game` that runs the fleets (inert without shipyards)."""

    def _start_armada(self) -> None:
        self.island_decks: Dict[int, List[Card]] = {}
        self.naval_battles: List[Dict[str, object]] = []
        self.fleet_events: List[Dict[str, object]] = []
        self._explorers: List[Tuple[int, int]] = []  # (level, seat) this turn
        self._taxes: List[Tuple[int, int]] = []  # (coins, seat) this turn
        self._pirates: List[int] = []

    def set_shipyards(self, islands: Iterable[Card], rng, early: bool = False) -> None:
        self._rng = rng
        for player, board in zip(self.players, rng.sample(EARLY_SHIPYARDS if early else SHIPYARDS, self.n)):
            player.shipyard = board
        for level in (1, 2, 3):
            deck = [card for card in islands if card.age == level]
            rng.shuffle(deck)
            self.island_decks[level] = deck

    # -- naval construction --------------------------------------------------
    def fleet_for(self, i: int, action: Action) -> Optional[str]:
        """The fleet a naval construction with this action would move, or ``None`` if there is none."""
        player = self.players[i]
        if player.shipyard is None or self.decision.value not in ('play', 'last_card', 'recruit'):
            return None
        if action.kind is ActionKind.WONDER:
            track = None if player.free_fleets() else player.shipyard.linked
        elif action.kind in (ActionKind.BUILD, ActionKind.FREE):
            track = action.card.color.value
        else:
            track = None
        return track if track in TRACKS and player.fleets[track] < END else None

    def _naval_costs(self, i: int, track: str) -> List[Cost]:
        """What the next step costs. With a discount there is one entry per resource that may be left out."""
        player = self.players[i]
        step = player.shipyard.costs[track][player.fleets[track]]
        if isinstance(step, int):
            return [Cost(coins=step)]
        return [Cost(resources=c) for c in _without(Counter(step), player.naval_discount())]

    def sail_options(self, i: int, action: Action) -> Tuple[int, List[Payment]]:
        """Coins to the bank and the ways to pay for a build and its naval construction together."""
        track, player = self.fleet_for(i, action), self.players[i]
        if track is None or action.join:
            return 0, []
        waivers, base = 0, Cost()
        if action.kind is ActionKind.WONDER:
            options = player.stage_options()
            base, coins = self.stage_price(options[action.stage or 0][1])
            waivers = player.resource_discount('wonder')
        elif action.kind is ActionKind.FREE:
            coins = self.build_tax(action.card)
        elif self._chained(i, action.card) or player.builds_free(action.card):
            coins = self.build_tax(action.card, self._chained(i, action.card))
        else:
            base, coins = self.card_price(i, action.card)
            waivers = player.resource_discount(action.card.color.value)
        found: Dict[Tuple[int, int], Payment] = {}
        for naval in self._naval_costs(i, track):
            for own in _without(base.resources, waivers):
                cost = Cost(resources=own + naval.resources)
                for pay in self._ways(i, cost) if cost.resources else [Payment(0, 0, 0)]:
                    key = (pay.left, pay.right)
                    if coins + naval.coins + pay.total <= player.coins and (
                        key not in found or pay.total < found[key].total
                    ):
                        found[key] = pay
        price = self._naval_costs(i, track)[0].coins
        return coins + price, undominated(found.values())

    # -- moving fleets ---------------------------------------------------------
    def advance(self, i: int, track: str) -> bool:
        """Move a fleet one space and queue what the space gives."""
        player = self.players[i]
        if player.shipyard is None or player.fleets[track] >= END:
            return False
        player.fleets[track] += 1
        player._cache.clear()
        player.version += 1
        space = player.fleets[track]
        self.fleet_events.append(dict(seat=i, fleet=track, space=space))
        self._gain(i, player.fleet_income())
        if track == 'yellow':
            self._gain(i, COINS[space])
            if TAX[space]:
                self._taxes.append((TAX[space], i))
        if track == 'green' and ISLANDS[space]:
            self._explorers.append((ISLANDS[space], i))
        return True

    def _activate_fleet(self, i: int, effect, cause: Dict[str, object]) -> None:
        """The Armada part of a newly built effect."""
        player = self.players[i]
        if player.shipyard is None:
            return
        track, count = effect.advances()
        if track:
            self.advance(i, track)
        elif count:
            player.pending_fleets.append(count)
        if effect.boards():
            self.players[(i + effect.boards()) % self.n].boarded_by.append(i)
        if effect.pirates():
            self._pirates.append(cause)
        if effect.draws_island() and self.island_decks[effect.draws_island()]:
            self._settle_island(i, self.island_decks[effect.draws_island()].pop())

    def _settle_island(self, i: int, card: Card) -> None:
        self.players[i].add_island(card)
        self.fleet_events.append(dict(seat=i, island=card.name))
        self._activate(i, card.effects, -1, card=card.name)

    def _fleet_steps(self):
        """Free moves of a fleet of choice, then exploration, until nothing is owed."""
        while any(p.pending_fleets for p in self.players) or self._explorers:
            chosen: Dict[int, List[str]] = {i: [] for i, p in enumerate(self.players) if p.pending_fleets}
            counts = {i: self.players[i].pending_fleets.pop(0) for i in chosen}
            while True:
                options = {
                    i: [t for t in TRACKS if self.players[i].fleets[t] < END and t not in moved]
                    for i, moved in chosen.items()
                    if len(moved) < counts[i]
                }
                options = {i: names for i, names in options.items() if names}
                if not options:
                    break
                for i, track in (yield from self._choose_one('fleet', options)).items():
                    chosen[i].append(track)
                    self.advance(i, track)
            if not any(p.pending_fleets for p in self.players):
                yield from self._explore_steps()

    def _explore_steps(self):
        explorers, self._explorers = self._explorers, []
        for level in (1, 2, 3):
            seats = [i for at, i in explorers if at == level]
            deck = self.island_decks[level]
            share = min(4, len(deck)) if len(seats) == 1 else len(deck) // len(seats) if seats else 0
            if not share:
                continue
            offers = {i: [deck.pop() for _ in range(share)] for i in seats}
            picks = yield from self._choose_one('island', {i: [c.name for c in cards] for i, cards in offers.items()})
            for i, name in sorted(picks.items()):
                card = next(c for c in offers[i] if c.name == name)
                offers[i].remove(card)
                self._settle_island(i, card)
            deck.extend(card for cards in offers.values() for card in cards)
            self._rng.shuffle(deck)

    def _toll_steps(self):
        """The end of a turn: the highest tax, then the pirates. Commercial levels count as they are now."""
        top = max((tax for tax, _ in self._taxes), default=0)
        owners = {i for tax, i in self._taxes if tax == top}
        paid = []
        for i, player in enumerate(self.players):
            if player.shipyard is None or player.immune_to_tolls():
                continue
            level = LEVEL[player.fleets['yellow']]
            tolls = []
            if top > level and i not in owners:
                first, *others = sorted(owners)
                tolls.append((top - level, dict(seat=first, others=others, fleet='yellow', tax=top, level=level)))
            if level:
                tolls += [(level, dict(cause, level=level)) for cause in self._pirates if cause['seat'] != i]
            if 'cities' in self.expansions:
                for coins, cause in tolls:
                    self._owe(i, coins, cause)
            elif owed := min(sum(coins for coins, _ in tolls), player.coins):
                player.coins -= owed
                paid.append((i, owed))
        self.fleet_events.append(dict(tax=top, seats=sorted(owners), pirates=[cause['seat'] for cause in self._pirates], paid=paid))
        self._taxes, self._pirates = [], []
        yield from self._settlement_steps()

    def _end_turn(self):
        """Everything owed after the simultaneous actions of a turn."""
        while True:
            yield from self._fleet_steps()
            yield from self._power_steps()
            if not self._explorers and not any(p.pending_fleets for p in self.players):
                break
        if self._taxes or self._pirates:
            yield from self._toll_steps()

    # -- conflicts ---------------------------------------------------------------
    def _boardings(self) -> List[Tuple[int, int]]:
        """Each pair that fights because of a boarding, once."""
        pairs = {tuple(sorted((i, j))) for i, p in enumerate(self.players) for j in p.boarded_by if i != j}
        return sorted(pairs)

    def _naval_steps(self, age: int):
        """The naval conflict at the end of an Age: last, first, then second place."""
        for player in self.players:
            player.boarded_by.clear()
        if any(p.shipyard is None for p in self.players):
            return
        away = [i for i, p in enumerate(self.players) if p.may_skip_naval()]
        absent = set()
        if away:
            answers = yield from self._choose_one('naval', {i: ('fight', 'stay') for i in away})
            absent = {i for i, answer in answers.items() if answer == 'stay'}
        strength = [p.naval() for p in self.players]
        fleet = [i for i in range(self.n) if i not in absent]
        ranks = sorted({strength[i] for i in fleet}, reverse=True)
        tokens: List[List[int]] = [[] for _ in self.players]
        if len(ranks) > 1:
            place = [[i for i in fleet if strength[i] == rank] for rank in ranks]
            for i in place[-1]:
                tokens[i].append(-age)
            if len(place[0]) > 1:
                for i in place[0]:
                    tokens[i].append(SECOND[age - 1])
            else:
                tokens[place[0][0]].append(FIRST[age - 1])
                if len(place) > 2 and len(place[1]) == 1:
                    tokens[place[1][0]].append(SECOND[age - 1])
        for player, won in zip(self.players, tokens):
            player.naval_tokens += won
        self.naval_battles.append(dict(age=age, strength=strength, tokens=tokens, active=fleet))
        self.tick += 1

    def _score_armada(self, i: int, b, ctx) -> None:
        player = self.players[i]
        if player.shipyard is None:
            return
        b.fleet = POINTS[player.fleets['blue']]
        b.naval = sum(player.naval_tokens)
        b.islands = sum(e.victory_points(ctx) for card in player.islands for e in card.effects)


def _without(resources: Counter, count: int) -> List[Counter]:
    """The resources with ``count`` units left out, in every distinct way."""
    units = list(resources.elements())
    keep = max(0, len(units) - count)
    return [Counter(c) for c in dict.fromkeys(combinations(sorted(units, key=lambda r: r.value), keep))]
