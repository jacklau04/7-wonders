"""The game engine: turn resolution, military, scoring and the draft loop.

Seating is a list of players in clockwise order. For player ``i`` we define the
*left* (clockwise) neighbour as ``i+1`` and the *right* neighbour as ``i-1``.
Military and trading treat both neighbours symmetrically, so the labelling only
matters for the direction hands are passed and for side-specific trade discounts.
"""

from __future__ import annotations

import itertools
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from typing import Callable, Dict, Generator, List, Optional, Sequence, Tuple

from seven_wonders.engine.cards.base import Card, Color, Cost, ScienceSymbol
from seven_wonders.engine.cards.wonder import WonderStage
from seven_wonders.engine.effects.library import Plunder
from seven_wonders.engine.effects.base import BuildEvent, Context
from seven_wonders.engine.rules.actions import Action, ActionKind, DecisionKind, DecisionPoint
from seven_wonders.engine.rules.armada import ArmadaRules
from seven_wonders.engine.rules.babel import POINTS, BabelRules
from seven_wonders.engine.rules.edifice import EdificeRules
from seven_wonders.engine.rules.phase import Phase
from seven_wonders.engine.rules.player import SCIENCE_SET_VALUE, Player
from seven_wonders.engine.rules.variants import AMBITION_POINTS, VariantRules
from seven_wonders.engine.rules.trade import BANK_OPTIONS, Payment, cheapest_payment, payment_options, undominated
from seven_wonders.engine.ruleset import Rules, rules_of

WAR_ANSWERS = ('none', 'twice')  # Cédrick & Thomas

# Where owed discard builds come from, in the order they resolve (Wonder Pack FAQ); a board's own
# stages use their effect's priority (Halicarnassus 0, the Great Wall 1).
OWN_STAGE, COPIED_STAGE, CARD, COPIED_LEADER = -1, 2, 3, 4

CONFLICT_VALUE = {1: 1, 2: 3, 3: 5}
DEFEAT_VALUE = -1

# A policy decides one player's action given the game, the player's seat and hand.
Policy = Callable[["Game", int, List[Card]], Action]

# One Age as a coroutine: yields decision points, receives {seat: action} for each.
AgeSteps = Generator[DecisionPoint, Dict[int, Action], None]

_NO_TRADE = Payment(0, 0, 0)


_SYMBOL_ORDER = (ScienceSymbol.TABLET, ScienceSymbol.GEAR, ScienceSymbol.COMPASS)


def science_score(
    counts: Counter,
    wilds: int = 0,
    set_value: int = SCIENCE_SET_VALUE,
    copies: Sequence[Sequence[ScienceSymbol]] = (),
    explain=False,
) -> int:
    """Σ (per-symbol count)² + ``set_value`` × (complete sets), maximised over wilds.

    ``wilds`` may each become any symbol. ``copies`` lists alternative extra symbol
    multisets (e.g. which neighbour green cards the Cities masks copy); the best one is
    used. Each wild/copy choice is maximised independently of the others' order.
    """
    best = (-1, ())
    copied: Sequence[ScienceSymbol] = ()
    for extra in copies or ((),):
        counted = [counts.get(symbol, 0) for symbol in _SYMBOL_ORDER]
        for symbol in extra:
            counted[_SYMBOL_ORDER.index(symbol)] += 1
        for t in range(wilds + 1):
            for g in range(wilds - t + 1):
                c = wilds - t - g
                vals = (counted[0] + t, counted[1] + g, counted[2] + c)
                option = (sum(v * v for v in vals) + set_value * min(vals), vals)
                if option > best:
                    best, copied = option, extra
    return (*best, copied) if explain else best[0]


@dataclass
class ScoreBreakdown:
    military: int = 0
    treasury: int = 0
    wonders: int = 0
    civilian: int = 0
    commercial: int = 0
    guilds: int = 0
    science: int = 0
    leaders: int = 0  # white cards (and leaders copied with the Courtesans' Guild)
    cities: int = 0  # black cards (the official scorecard adds these to the leaders row)
    fleet: int = 0  # Armada: the blue fleet
    naval: int = 0  # naval conflict tokens
    islands: int = 0
    babel: int = 0  # tiles laid on the Tower of Babel
    edifices: int = 0  # participation pawns minus Edifice debt tokens, so it can be negative
    ambitions: Optional[int] = None  # the secret goal, in games that have one

    @property
    def total(self) -> int:
        return sum(v for v in self.__dict__.values() if v is not None)

    def as_dict(self) -> Dict[str, int]:
        d = {k: v for k, v in self.__dict__.items() if v is not None}
        d['total'] = self.total
        return d


class IllegalAction(Exception):
    pass


class Game(EdificeRules, BabelRules, ArmadaRules, VariantRules):
    def __init__(self, players: List[Player], expansions: Sequence[str] = ('base',)):
        if len(players) < 2:
            raise ValueError('need at least 2 players')
        self.players = players
        self.expansions: Tuple[str, ...] = tuple(expansions)
        self.rules: Rules = rules_of(self.expansions)  # meta rules: discard coins, military tokens, ...
        self.n = len(players)
        self.phase = Phase.SETUP
        self.legacy_rules = False
        self.player_choices = False
        self.revised_effects = True
        self.copies_by_name = True
        self.boards_diplomats = True
        self.return_unused_leaders = True
        self.current_chains = True
        self.pass_leaders_right = True
        self.teams = False  # seats 0-1, 2-3 and 4-5 play as partners
        self.frozen_passing = False  # Esteban: the hands stay where they are after this turn
        self.losses = Counter()
        self.loss_causes = defaultdict(list)  # what each seat's loss is made of, for the player who pays it
        self.token_choices = {}
        self.question = ''  # what a CHOICE decision asks
        self.transfers = []
        self.conflicts = []
        self._start_tower()
        self._start_armada()
        self._start_variants()
        self.projects = []
        self.edifice_events = []
        self.unused_powers = []  # (seat, decision) of each power that had nothing to choose from
        self.age = 0
        self.turn = 0
        self.decision = DecisionKind.PLAY  # what the current decision point asks for
        self.discard_pile: List[Card] = []
        self._pending: List = []  # cross-player build effects queued until end of turn
        # Memoized payments. A result depends only on the seat's and its neighbours'
        # built structures (Player.version) and the seat's coins, which form the key,
        # so entries never go stale — even if callers mutate players directly.
        self._payments: Dict[tuple, tuple] = {}
        self.leader_box: List[Card] = []  # Leaders: undealt leaders, drawn from the end (Rome B)
        self.tick = 0  # bumped on every engine-driven state change (see ObservationBuilder)
        self._totals: Optional[Tuple[int, List[Dict[str, int]]]] = None  # (tick, breakdowns) cache
        for i, player in enumerate(players):  # copied stages (Manneken Pis) become the neighbours' stages
            if any(stage.copy is not None for stage in player.wonder.stages):
                player.resolve_slots(self.left_of(i), self.right_of(i))

    # -- neighbours --------------------------------------------------------
    def left_of(self, i: int) -> Player:
        return self.players[(i + 1) % self.n]

    def right_of(self, i: int) -> Player:
        return self.players[(i - 1) % self.n]

    def fronts(self, i: int) -> List[Player]:
        """The neighbors that seat ``i`` fights. In teams the one opposing neighbor counts twice."""
        if not self.teams:
            return [self.left_of(i), self.right_of(i)]
        return 2 * [self.left_of(i) if i % 2 else self.right_of(i)]

    def context(self, i: int) -> Context:
        return Context(
            self.players[i],
            self.left_of(i),
            self.right_of(i),
            tuple(self.players),
            debt_tokens='cities' in self.expansions,
            final=self.phase is Phase.FINISHED,
        )

    # -- payment -----------------------------------------------------------
    def _own_slots(self, i: int) -> List[List[frozenset]]:
        """The seat's production, once for each way to use Catan's harbor."""
        player = self.players[i]
        slots = player.production_slots() + player.private_production_slots()
        ways = [slots]
        if any(effect.harbor() for effect in player.wonder.effects):
            cards = player.tradeable_slots()
            for a, b in dict.fromkeys(itertools.combinations(cards, 2)):
                if a & b:
                    rest = list(slots)
                    rest.remove(a)
                    rest.remove(b)
                    ways.append([*rest, BANK_OPTIONS])
        return ways

    def _far_sellers(self, i: int):
        """Armada: the players two seats away this seat may buy from."""
        seats = {'left': (i + 2) % self.n, 'right': (i - 2) % self.n}
        return [
            ('far_' + side, self.players[seats[side]].tradeable_slots(), count)
            for side, count in self.players[i].far_trades().items()
        ]

    def _all_payments(self, i: int, cost: Cost, waivers: int) -> List[Payment]:
        """Every distinct split of a purchase, over every way to use the seat's own production."""
        player = self.players[i]
        found: Dict[Tuple[int, int], Payment] = {}
        for own in self._own_slots(i):
            for pay in payment_options(
                cost.resources, own, self.left_of(i).tradeable_slots(), self.right_of(i).tradeable_slots(),
                player.buy_price, waivers=waivers, bank=player.bank_purchases(), far=self._far_sellers(i),
            ):
                key = (pay.left, pay.right)
                if key not in found or pay.total < found[key].total:
                    found[key] = pay
        return undominated(found.values())

    def _city_payments(self, i, cost, waivers):
        """Use one solver for both legal moves and the displayed payment menu."""
        player = self.players[i]
        if self.legacy_rules or not (player.has("Smugglers Cache") or
                player.has("West Clandestine Wharf") or player.has("East Clandestine Wharf")):
            return None
        wharfs = tuple(side for side, name in (("left", "West"), ("right", "East"))
                       if player.has(name + " Clandestine Wharf"))
        starts = tuple(side for side, city in (("left", self.left_of(i)), ("right", self.right_of(i)))
                       if player.has("Smugglers Cache") and city.wonder.starting_resource is not None)
        found: Dict[Tuple[int, int], Payment] = {}
        for own in self._own_slots(i):
            for pay in payment_options(
                cost.resources, own, self.left_of(i).tradeable_slots(), self.right_of(i).tradeable_slots(),
                player.ordinary_price, waivers=waivers, bank=player.bank_purchases(),
                wharfs=wharfs, starting_slots=starts, far=self._far_sellers(i),
            ):
                key = (pay.left, pay.right)
                if key not in found or pay.total < found[key].total:
                    found[key] = pay
        return undominated(found.values())

    def _payment_key(self, kind: str, i: int, cost: Cost, waivers: int) -> tuple:
        """What a payment depends on: the structures of the seat and its sellers, the cost and the discount."""
        versions = tuple(self.players[(i + k) % self.n].version for k in (-2, -1, 0, 1, 2))
        return (kind, i, versions, frozenset(cost.resources.items()), waivers)

    def _ways(self, i: int, cost: Cost) -> List[Payment]:
        """Every way to pay for resources, remembered until a city changes."""
        key = self._payment_key('ways', i, cost, 0)
        if key not in self._payments:
            ways = self._city_payments(i, cost, 0)
            self._payments[key] = self._all_payments(i, cost, 0) if ways is None else ways
        return self._payments[key]

    def payment_for(self, i: int, cost: Cost, waivers: int = 0) -> Optional[Payment]:
        """Cheapest trade payment for ``cost``'s resources, or ``None`` if impossible.

        Only the resource part is considered here; ``cost.coins`` is added by callers.
        ``waivers`` resource units are discounted away (Leaders cost discounts); the
        seat's private production and bank purchases (Cities / Bilkis) are included.
        """
        player = self.players[i]
        if not cost.resources:
            return _NO_TRADE
        # Many cards share a resource cost, so remember the payment. It does not depend on coins.
        key = self._payment_key('pay', i, cost, waivers)
        if key in self._payments:
            return self._payments[key]  # type: ignore[return-value]
        choices = self._city_payments(i, cost, waivers)
        if choices is None and player.far_trades():
            choices = self._all_payments(i, cost, waivers)
        if choices is not None:
            pay = choices[0] if choices else None
            self._payments[key] = pay
            return pay
        pay = min(
            (
                p
                for own in self._own_slots(i)
                if (
                    p := cheapest_payment(
                        cost.resources,
                        own,
                        self.left_of(i).tradeable_slots(),
                        self.right_of(i).tradeable_slots(),
                        player.buy_price,
                        waivers=waivers,
                        bank=player.bank_purchases(),
                    )
                )
                is not None
            ),
            key=lambda p: p.total,
            default=None,
        )
        self._payments[key] = pay  # type: ignore[assignment]
        return pay

    def can_build_card(self, i: int, card: Card) -> bool:
        return self._card_payment(i, card) is not None

    def _state_key(self, i: int) -> tuple:
        player = self.players[i]
        near = tuple(self.players[(i + k) % self.n].version for k in (-2, -1, 1, 2))
        return (i, self.age, player.version, near, player.coins)

    def _card_payment(self, i: int, card: Card, stage: Optional[int] = None):
        """Return (coins_to_bank, Payment) if buildable, else ``None``.

        Handles duplicates (illegal) and free chain builds. ``stage`` is the stage option Stevie pays for.
        """
        key = (id(card), stage) + self._state_key(i)
        hit = self._payments.get(key)
        if hit is not None and hit[0] is card:  # holding the card keeps its id from being reused
            return hit[1]
        result = self._compute_card_payment(i, card, stage)
        self._payments[key] = (card, result)
        return result

    def _compute_card_payment(self, i: int, card: Card, stage: Optional[int] = None):
        player = self.players[i]
        if player.has(card.name):
            return None  # cannot own two copies of the same structure
        if card.pays_stage and not player.stage_options():
            return None
        # Free via chaining: any owned structure that unlocks this one. Using the
        # owners' chain_enables (rather than this card's chain_requires) naturally
        # handles cards unlocked by more than one prerequisite (e.g. Forum).
        chained = self._chained(i, card)
        if chained or player.builds_free(card):  # Ramses / Maecenas build free
            tax = self.build_tax(card, chained)
            return (tax, Payment(0, 0, 0)) if tax <= player.coins else None
        cost, coins = self.card_price(i, card, stage)
        pay = self.payment_for(i, cost, waivers=player.resource_discount(card.color.value))
        if pay is None:
            return None
        if coins + pay.total > player.coins:
            return None
        return (coins, pay)

    def cash_price(self, i: int, option: Optional[int] = None) -> int:
        """Stevie: a stage's resources as coins. Without an ``option``, the cheapest stage on offer."""
        prices = [
            sum(cost.resources.values()) + coins
            for cost, coins in (self.stage_price(stage) for _slot, stage in self.players[i].stage_options())
        ]
        return min(prices, default=0) if option is None else prices[option]

    def _coin_cost(self, i: int, card: Card, stage: Optional[int] = None) -> int:
        """The card's coin cost after discounts from the seat and its neighbours (Rome B)."""
        discount = self.players[i].coin_discount(card)
        discount += self.left_of(i).neighbour_coin_discount(card) + self.right_of(i).neighbour_coin_discount(card)
        price = self.age if card.color is Color.WHITE and not card.cost.coins else card.cost.coins
        if card.pays_stage:
            price = self.cash_price(i, stage)
        return max(0, price - discount)

    def _chained(self, i: int, card: Card) -> bool:
        """Whether an owned structure unlocks ``card`` for free (chaining)."""
        return self.chain_source(i,card) is not None

    def chain_source(self, i, card):
        if not self.current_chains and card.name in ('Senate', 'Arena'):
            source = 'Courthouse' if card.name == 'Senate' else 'Stables'
            return source if self.players[i].has(source) else None
        cities = [self.players[i]] + [self.left_of(i), self.right_of(i)] * self._tile(7)
        return next((c.name for p in cities for c in p.cards if card.name in c.chain_enables), None)

    def stage_options(self, i: int) -> List[Tuple[int, WonderStage]]:
        """The (board stage, stage) choices a WONDER action of seat ``i`` has (``Action.staged`` picks one).

        Usually the next stage only; every unbuilt stage on the Great Wall; every Great Wall stage
        for a Manneken Pis stage that copies it. Affordability is not checked here.
        """
        return self.players[i].stage_options()

    def _stage_payment(self, i: int, option: Optional[int] = None):
        """``(slot, stage, coins to the bank, cheapest payment)`` for stage option ``option`` of seat ``i``.

        ``None`` takes the first affordable option; ``None`` is returned when it cannot be paid.
        """
        key = ('stage', option) + self._state_key(i)
        hit = self._payments.get(key)
        if hit is None:
            hit = (None, self._compute_stage_payment(i, option))
            self._payments[key] = hit
        return hit[1]

    def _compute_stage_payment(self, i: int, option: Optional[int]):
        player = self.players[i]
        options = player.stage_options()
        if option is not None:
            if not 0 <= option < len(options):
                return None
            options = [options[option]]
        for slot, stage in options:
            cost, coins = self.stage_price(stage)
            pay = self.payment_for(i, cost, waivers=player.resource_discount('wonder'))
            if pay is not None and coins + pay.total <= player.coins:
                return (slot, stage, coins, pay)
        return None

    def payment_options(self, i: int, action: Action) -> List[Payment]:
        """Every affordable way to split ``action``'s trade between the neighbours (cheapest first).

        Only BUILD and WONDER actions trade; chained / free builds and actions without a
        resource purchase have the single option of paying nobody. The player may pick any of
        them via :meth:`Action.paying` (the cheapest is played when none is chosen).
        """
        player = self.players[i]
        if action.sail:
            return self.sail_options(i, action)[1]
        if action.join:
            if action.kind is not ActionKind.WONDER or not self.can_join(i):
                return []
            left = player.coins - self.project(self.age).edifice.cost
            coins = (self._stage_payment(i, action.stage) or (0, 0, 0))[2]
            return [p for p in self.payment_options(i, replace(action, join=False)) if coins + p.total <= left]
        if action.kind is ActionKind.BUILD:
            result = self._card_payment(i, action.card, action.stage)
            if result is None:
                return []
            coins, cheapest = result
            if cheapest.total == 0 or self._chained(i, action.card) or player.builds_free(action.card):
                return [cheapest]
            cost, waivers = self.card_price(i, action.card)[0], player.resource_discount(action.card.color.value)
        elif action.kind is ActionKind.WONDER:
            stage_result = self._stage_payment(i, action.stage)
            if stage_result is None:
                return []
            _slot, stage, coins, cheapest = stage_result
            if cheapest.total == 0:
                return [cheapest]
            cost, waivers = self.stage_price(stage)[0], player.resource_discount('wonder')
        else:
            return [_NO_TRADE]
        choices = self._city_payments(i, cost, waivers)
        if choices is not None:
            return [p for p in choices if coins + p.total <= player.coins]
        options = self._all_payments(i, cost, waivers)
        return [p for p in options if coins + p.total <= player.coins]

    def _chosen_payment(self, i: int, action: Action, split: Tuple[int, int]) -> Payment:
        for option in self.payment_options(i, action):
            if (option.left, option.right) == tuple(split):
                return option
        raise IllegalAction(f'{self.players[i].name} cannot pay {split} (left, right) for {action.card.name}')

    # -- actions -----------------------------------------------------------
    def apply(self, i: int, action: Action) -> None:
        """Apply one action and immediately resolve its cross-player effects.

        For a whole simultaneous turn use ``_dispatch`` per seat then
        ``_flush_pending`` once, so end-of-turn effects (Cities plunder/grant/debt on
        neighbours) do not change a later seat's affordability mid-turn.
        """
        self._dispatch(i, action)
        self._finish_projects()
        self._flush_pending()

    def _dispatch(self, i: int, action: Action) -> None:
        if action.kind is ActionKind.BUILD:
            self._do_build(i, action.card, action.payment, action.stage)
        elif action.kind is ActionKind.WONDER:
            self._do_wonder(i, action.card, action.payment, action.stage)
            if action.join:
                self._join(i)
        elif action.kind is ActionKind.TOWER:
            self._do_tower(i, action)
        elif action.kind is ActionKind.DISCARD:
            self._do_discard(i, action.card, action.sail)
        elif action.kind is ActionKind.FREE:
            self._do_free(i, action.card, action.sail)
        else:  # pragma: no cover - exhaustive
            raise IllegalAction(f'unknown action {action.kind}')

    def _return_tokens(self, i):
        for j, city in enumerate(self.players):
            if j == i:
                city.tokens[:] = [v for v in city.tokens if v > 0]
            elif any(v > 0 for v in city.tokens):
                choices = sorted({v for v in city.tokens if v > 0})
                if self.player_choices and len(choices) > 1:
                    self.token_choices[j] = choices
                else:
                    city.tokens.remove(choices[0])

    def _owe(self, i: int, coins: int, cause: Dict[str, object]) -> None:
        self.losses[i] += coins
        self.loss_causes[i].append(dict(cause, coins=coins))

    def _flush_pending(self) -> None:
        """Resolve queued cross-player build effects (end of turn: gains, then losses)."""
        pending, self._pending = self._pending, []
        if not self.legacy_rules:
            from seven_wonders.engine.effects.library import PlunderPer
            pending.sort(key=lambda pair: isinstance(pair[1], (Plunder, PlunderPer)))
        for ctx, effect, cause in pending:
            if self.player_choices and ctx.debt_tokens and isinstance(effect, (Plunder, PlunderPer)):
                # Only voluntary payments can become debt. Fixed debt stays mandatory.
                before = [(p.coins, p.debt) for p in self.players]
                effect.on_build(ctx)
                for i, (p, (coins, debt)) in enumerate(zip(self.players, before)):
                    owed = coins - p.coins + p.debt - debt
                    if owed:
                        self._owe(i, owed, cause)
                        p.coins, p.debt = coins, debt
            else:
                # Reserve grants (including cashing in defeats) are income.
                # Trade transfers never pass through this queue.
                from seven_wonders.engine.effects.library import Grant, CashDefeats, GainToken
                if self.revised_effects and isinstance(effect, (Grant, CashDefeats, GainToken)):
                    balances = [p.coins for p in self.players]
                    effect.on_build(ctx)
                    for i, p in enumerate(self.players):
                        if p.coins > balances[i] and p.leads('Berenice'):
                            gain = p.coins - balances[i]
                            p.coins = balances[i]
                            self._gain(i, gain)
                else:
                    effect.on_build(ctx)
        # Gains precede losses even if Nitocris sits after Telesilla.
        if getattr(self, '_telesilla', None) is not None:
            self._return_tokens(self._telesilla)
            self._telesilla = None
        self.tick += 1

    def _settle(self, i: int, coins_to_bank: int, pay: Payment) -> None:
        player = self.players[i]
        for target, amount in (((i+1) % self.n, pay.left), ((i-1) % self.n, pay.right)):
            if amount:
                self.transfers.append((i, target, amount))
        for step, amount in zip((2, -2), pay.far):
            if amount:
                self.transfers.append((i, (i + step) % self.n, amount))
                self.players[(i + step) % self.n].coins += amount
        if self.revised_effects:
            for side in pay.free_sides:
                self.transfers.append((i,(i+(1 if side=="left" else -1)) % self.n,0))
        player.coins -= coins_to_bank + pay.total
        self.left_of(i).coins += pay.left
        self.right_of(i).coins += pay.right

    def _do_build(
        self, i: int, card: Card, split: Optional[Tuple[int, int]] = None, option: Optional[int] = None
    ) -> None:
        result = self._frozen[i] if getattr(self, '_frozen', None) else self._card_payment(i, card, option)
        if result is None:
            raise IllegalAction(f'{self.players[i].name} cannot build {card.name}')
        coins_to_bank, pay = result
        if split is not None:
            pay = self._chosen_payment(i, Action.build(card), split)
        via_chain = self._chained(i, card)
        self._settle(i, coins_to_bank, pay)
        self.players[i].add_card(card)
        self._lead(i, card)
        source = -2 if self.revised_effects and card.name == "Solomon" else CARD
        self._activate(i, card.effects, source, card=card.name)
        self._income(i, self.build_event(card, via_chain, pay))
        if card.pays_stage:
            self._build_stage(i, *self.cash_stage(i, option), card, pay)

    def _lead(self, i: int, card: Card) -> None:
        """What some leaders do at once, recruited or copied."""
        if card.name == 'Nitocris':
            self.players[i].tokens.append(self.rules.victory(self.age))
            if not self.legacy_rules:
                self._gain(i, self.players[i].coins_per_victory())
        if card.name == 'Telesilla':
            if self.revised_effects:
                self._telesilla = i
            else:
                self._return_tokens(i)
        if card.name == 'Arsinoe':
            self._pending.append((self.context(i), Plunder(self.age), dict(seat=i, card=card.name)))

    def cash_stage(self, i: int, option: Optional[int]) -> Tuple[int, WonderStage]:
        """The ``(slot, stage)`` that Stevie builds: the chosen option, else the cheapest."""
        options = self.players[i].stage_options()
        if option is None:
            option = min(range(len(options)), key=lambda k: self.cash_price(i, k))
        return options[option]

    def build_event(self, card: Card, via_chain: bool, pay: Payment) -> BuildEvent:
        return BuildEvent(card.color.value, via_chain, pay.traded, (_sides(pay) + (len(pay.free_sides) if self.revised_effects else 0)))

    def _income(self, i: int, event: BuildEvent) -> None:
        """Coins the owner's effects pay out for a build (Xenophon, Vitruvius, Hatshepsut)."""
        self._gain(i, self.build_coins(i, event))

    def build_coins(self, i: int, event: BuildEvent) -> int:
        return self.players[i].build_income(event) + self._tower_bonus(event.color, event.via_chain) + self._decree_bonus(event.color)

    def _gain(self, i, amount):
        p = self.players[i]
        if amount and self.extra_coin(i):
            amount += 1
            p.bonus_stamp = self.age, self.turn, self.decision
        p.coins += amount

    def extra_coin(self, i: int) -> bool:
        """Whether Berenice still adds a coin to the next gain of this turn."""
        p = self.players[i]
        return p.leads('Berenice') and getattr(p, 'bonus_stamp', None) != (self.age, self.turn, self.decision)

    def _activate(self, i: int, effects, source: int = OWN_STAGE, **cause) -> None:
        """Trigger the build-time effects of a newly built card or wonder stage.

        ``source`` places owed discard builds in the Wonder Pack FAQ's order: a board's own stages
        (Halicarnassus, then the Great Wall by their ``priority``), stages the Manneken Pis copies,
        cards (Solomon), then copied leaders (the Courtesans' Guild).
        ``cause`` names the card or the stage, so players can see why they lose coins.
        """
        player = self.players[i]
        cause = dict(seat=i, **cause)
        ctx = self.context(i)
        for effect in effects:
            self._activate_fleet(i, effect, cause)
            if getattr(self, '_payouts', None) is not None:
                self._payouts.append((i, effect, ctx))
            else:
                self._gain(i, effect.coins_on_build(ctx))
            owed = effect.discard_builds()  # resolved at end of turn
            if owed:
                priority = effect.discard_build_priority() if source == OWN_STAGE else source
                player.pending_discard_builds += owed
                player.discard_build_priorities += [priority] * owed
            player.chooses_war = player.chooses_war or effect.war_choice()
            player.pending_entombs += effect.leader_entombs()  # resolved at end of turn
            player.pending_extra_recruits += effect.extra_recruits()  # resolved at end of turn
            player.pending_leader_copies += effect.leader_copies()  # resolved at end of turn
            player.pending_leader_swaps += effect.leader_swaps()  # resolved at end of turn
            if effect.participation():  # Ur: a pawn from the box
                self._take_pawn(i, effect.participation())
            for _ in range(effect.leader_draws()):  # Rome B: draw leaders from the box now
                if self.leader_box:
                    player.leaders_hand.append(self.leader_box.pop())
            self._pending.append((ctx, effect, cause))  # cross-player: deferred to end of turn

    def _do_wonder(
        self, i: int, card: Card, split: Optional[Tuple[int, int]] = None, option: Optional[int] = None
    ) -> None:
        result = self._frozen[i] if getattr(self, '_frozen', None) else self._stage_payment(i, option)
        if result is None:
            raise IllegalAction(f'{self.players[i].name} has no buildable wonder stage')
        slot, stage, coins_to_bank, pay = result
        if split is not None:
            pay = self._chosen_payment(
                i, Action.wonder(card) if option is None else Action.wonder(card).staged(option), split
            )
        self._settle(i, coins_to_bank, pay)
        self._build_stage(i, slot, stage, card, pay)

    def _build_stage(self, i: int, slot: int, stage: WonderStage, card: Card, pay: Payment) -> None:
        """Put a stage that is paid for on the board, with ``card`` under it."""
        player = self.players[i]
        variant = next(k for k, s in enumerate(player.slots[slot]) if s is stage)
        effects = tuple(effect.buried(card) for effect in stage.effects)  # Stonehenge B notes the card
        if effects != stage.effects:
            stage = WonderStage(stage.cost, effects)
        player.add_stage(stage, slot, card, variant)
        # The card is tucked under the board face down (effect ignored): it does not go to the discard
        # pile, so Halicarnassus / Solomon cannot build it later.
        if player.leads('Octavia'):
            self._gain(i, 2)
            self._pending.append((self.context(i), Plunder(1), dict(seat=i, card='Octavia')))
        if player.free_fleets():  # Lost Island
            player.pending_fleets.append(1)
        copied = player.wonder.stages[slot].copy is not None
        self._activate(i, stage.effects, COPIED_STAGE if copied else OWN_STAGE, stage=slot + 1)
        self._income(i, BuildEvent(None, traded=pay.traded, neighbours_traded=(_sides(pay) + (len(pay.free_sides) if self.revised_effects else 0))))

    def _do_discard(self, i: int, card: Card, sail: bool = False) -> None:
        if sail:
            self.advance(i, 'yellow')
        else:
            self._gain(i, self.rules.discard_coins)
        if card.color is not Color.WHITE:  # discarded leaders return to the box (Leaders rulebook), not the pile
            self.discard_pile.append(card)

    def _do_free(self, i: int, card: Card, sail: bool = False) -> None:
        """Build without paying: from the discard pile (Halicarnassus) or from hand (Olympia)."""
        player = self.players[i]
        if player.has(card.name):
            raise IllegalAction(f'{player.name} already owns {card.name}')
        if self.decision is DecisionKind.DISCARD_BUILD:
            if player.pending_discard_builds <= 0 or card not in self.discard_pile:
                raise IllegalAction(f'{player.name} cannot build {card.name} from the discard pile')
            self.discard_pile.remove(card)
            player.pending_discard_builds -= 1
        else:
            if not self._can_build_free(i, card):
                raise IllegalAction(f'{player.name} has no free build for {card.name}')
            if not self._olympia(player, card):
                player.free_builds_used += 1
        if sail:
            self._settle(i, *self._frozen[i])
        else:
            player.coins -= self.build_tax(card)
        player.add_card(card)
        self._activate(i, card.effects, CARD, card=card.name)
        self._income(i, BuildEvent(card.color.value))

    def _olympia(self, player, card):
        powers = {getattr(e, 'power', '') for e in player.iter_effects()}
        return (('first-color' in powers and not any(c.color is card.color for c in player.cards))
                or ('first' in powers and self.turn == 0)
                or ('last' in powers and self.turn == getattr(self, '_last_turn', 5)))

    def _can_build_free(self, i: int, card: Card) -> bool:
        """Olympia's once-per-Age free build: offered only where it saves something."""
        player = self.players[i]
        if player.has(card.name) or card.color is Color.WHITE or self.build_tax(card) > player.coins:
            return False
        if self.teams and self._chained(i, card):
            return False  # a team must build through its chain
        if self._olympia(player, card):
            return True
        if player.leads('Caligula') and card.color is Color.BLACK and not player.free_builds_used:
            return True
        if player.free_builds_left <= 0:
            return False  # leaders are recruited, not built
        payment = self._card_payment(i, card)
        return payment is None or payment[0] + payment[1].total > self.build_tax(card)

    # -- legal actions & observation (DL-facing) ---------------------------
    def legal_actions(self, i: int, hand: List[Card]) -> List[Action]:
        """Legal actions for seat ``i`` choosing from ``hand`` at the current decision."""
        actions: List[Action] = []
        if self.decision in (DecisionKind.LOSS, DecisionKind.VICTORY, DecisionKind.PENALTY, DecisionKind.CHOICE, DecisionKind.TILE):
            return [Action.free(card) for card in hand]
        if self.decision in (DecisionKind.DRAFT, DecisionKind.COPY_LEADER, DecisionKind.ENTOMB_LEADER):  # pick
            return [Action.build(card) for card in hand]
        if self.decision is DecisionKind.LEADER_BUILD:  # Rome B: the player "can" recruit, but not sell or bury
            # SKIP comes last, so choices already saved by index keep their meaning.
            return [Action.build(card) for card in hand if self.can_build_card(i, card)] + [Action.skip(NO_LEADER)]
        if self.decision is DecisionKind.DISCARD_BUILD:
            seen = set()
            for card in hand:
                if card.name not in seen and not self.players[i].has(card.name) and self.build_tax(card) <= self.players[i].coins:
                    seen.add(card.name)
                    actions.append(Action.free(card))
            return actions + [Action.skip(NO_DISCARD)]  # the player "can" build one
        stage_ok = self._stage_payment(i) is not None
        for card in hand:
            if self.can_build_card(i, card):
                actions.append(Action.build(card))
            if self._can_build_free(i, card):
                actions.append(Action.free(card))
            if stage_ok:
                actions.append(Action.wonder(card))
            actions.append(Action.discard(card))
        return actions

    # -- military ----------------------------------------------------------
    def war_worth(self, age: int) -> Tuple[int, int]:
        """The points of a victory token, and how many defeat tokens a loss costs."""
        value = self._victory_value(age)
        if value and self._decree() == 'glory':
            value += 2
        return value, 0 if self._decree() == 'truce' else 1 + self._tile(22)

    def resolve_conflict(self, age: int) -> None:
        self.phase = Phase.CONFLICT
        if 'siege' in self.variants:
            return self.resolve_siege(age)
        self.tick += 1
        prior = [len(p.tokens) for p in self.players]
        value, lost = self.war_worth(age)
        defeats = [self.rules.defeat_points] * lost
        shields = [p.shields() for p in self.players]
        # Cities diplomacy: a player holding a diplomacy token sits this Age out and
        # spends the token. Remaining ("active") players are adjacent around a ring
        # with the diplomats removed, so their neighbours shift accordingly.
        active = [i for i in range(self.n) if self.players[i].diplomacy <= 0]
        for i in range(self.n):
            if self.players[i].diplomacy > 0:
                self.players[i].diplomacy -= 1
        m = len(active)
        fronts = {}  # teams: how many tokens each pair of opposing neighbors fights for
        if self.teams:  # diplomacy works for its owner only, so it takes one of the two tokens away
            for i in range(1, self.n, 2):
                j = (i + 1) % self.n
                if tokens := (i in active) + (j in active):
                    fronts[i, j] = fronts[j, i] = tokens
            rivals = {i: {j} for i, j in fronts}
        else:
            rivals = {i: {active[(k + 1) % m], active[(k - 1) % m]} - {i} for k, i in enumerate(active)}
        boardings = [(i, j) for i, j in self._boardings() if self.boards_diplomats or j not in rivals.get(i, ())]
        for i, j in boardings:
            if j in rivals.get(i, ()):  # adjacent because a diplomat between them is away: they fight twice
                fronts[i, j] = fronts[j, i] = fronts.get((i, j), 1) + 1
            rivals.setdefault(i, set()).add(j)
            rivals.setdefault(j, set()).add(i)
        for i in sorted(rivals):
            for j in sorted(rivals[i]):
                tokens = fronts.get((i, j), 1)
                if shields[i] > shields[j]:
                    if not value:
                        continue
                    self.players[i].tokens += [value] * tokens
                    if self.revised_effects:
                        self._gain(i, tokens * self.players[i].coins_per_victory())
                    else:
                        self.players[i].coins += self.players[i].coins_per_victory()  # Nero
                elif shields[i] < shields[j]:
                    # Tomyris: the loser's defeat token goes to the neighbour who won.
                    loser = self.players[j] if self.players[i].redirects_defeats() else self.players[i]
                    loser.tokens += defeats * tokens

        self.conflicts.append(dict(age=age, tokens=[p.tokens[n:] for p,n in zip(self.players, prior)],
                                   active=active, shields=shields, win=value, lose=lost,
                                   passed=[i for i, p in enumerate(self.players) if p.redirects_defeats()],
                                   **(dict(boardings=boardings) if boardings else {}),
                                   **(dict(fronts=[(i, j, k) for (i, j), k in fronts.items() if i % 2]) if self.teams else {})))

    # -- scoring -----------------------------------------------------------
    def score(self, i: int) -> ScoreBreakdown:
        p = self.players[i]
        ctx = self.context(i)
        b = ScoreBreakdown()
        b.military = sum(p.tokens)
        b.treasury = p.coins // self.rules.coins_per_point - p.debt  # Cities debt tokens are -1 VP each
        symbols, wilds = p.science(), p.science_wilds()
        b.science = self._science(i, symbols, wilds)
        if p.guild_copies():
            copied_vp, symbols, wilds = self._copy_guilds(i, symbols, wilds)
            b.guilds += copied_vp
            b.science = self._science(i, symbols, wilds)

        # Wonder-stage victory points.
        for stage in p.stages_built:
            for effect in stage.effects:
                b.wonders += effect.victory_points(ctx)

        # Card victory points, bucketed by colour for a readable breakdown (each colour names its column).
        for card in p.cards:
            vp = sum(effect.victory_points(ctx) for effect in card.effects)
            if card.color is Color.PURPLE and p.shipyard is not None:
                vp = min(vp, 10)
            if vp:
                column = card.color.score
                setattr(b, column, getattr(b, column) + vp)
        for card in p.copied_leaders:  # Courtesans' Guild copies score as leaders
            b.leaders += sum(effect.victory_points(ctx) for effect in card.effects)
        b.wonders += sum(2 * (card.cost.coins or 3) for card in p.entombed)  # Abu Simbel: twice the leader's cost
        if p.has('Decorators Guild') and p.wonder_stages_built == len(p.slots):
            b.guilds += 7
        b.babel = POINTS[p.tiles_laid]
        self._score_armada(i, b, ctx)
        repeats = p.guild_repeats()
        b.edifices = sum(e.victory_points(ctx) for x in p.edifices for e in x.effects) - sum(p.edifice_debt)
        if repeats:
            repeated_vp, symbols, wilds = self._repeat_guilds(i, symbols, wilds, repeats)
            b.edifices += repeated_vp
            b.science = self._science(i, symbols, wilds)
        if p.leads('Gorgo'):
            b.leaders += sum(v * (p.tokens.count(v) // 2) for v in (1,3,5))
        if p.leads('Agrippina') and not any(c.color is Color.WHITE and c.name != 'Agrippina' for c in p.cards):
            b.leaders += 7
        if p.leads('Cynisca') and -1 not in p.tokens:
            b.leaders += 6
        for name, color in zip(('Cornelia','Theano','Eurypyle','Phryne','Makeda'),
                                ('yellow','green','red','blue',None)):
            if p.leads(name):
                def count(city):
                    return city.coins if not color else sum(c.color.value == color for c in city.cards)
                if count(p) > max(count(self.left_of(i)),count(self.right_of(i))):
                    b.leaders += 5
        if self.goals:  # a goal stays secret until the end
            b.ambitions = AMBITION_POINTS * (self.phase is Phase.FINISHED and self.ambition(i)['met'])
        return b

    def _copy_guilds(self, i: int, symbols: Counter, wilds: int) -> Tuple[int, Counter, int]:
        """Olympia B: copy the best neighbour guild(s) as if built in this city.

        Each copy greedily takes the guild with the largest total gain — its victory
        points plus any science improvement (Scientists Guild). Returns the copied VP
        and the science symbols / wilds including the copies.
        """
        p = self.players[i]
        candidates = [
            card
            for nb in (self.left_of(i), self.right_of(i))
            for card in nb.cards
            if card.color is Color.PURPLE and not p.has(card.name)
        ]
        return self._best_guilds(i, candidates, p.guild_copies(), symbols, wilds)

    def _repeat_guilds(self, i, symbols, wilds, count):
        """Agora: apply the player's own best purple card(s) a second time."""
        own = [card for card in self.players[i].cards if card.color is Color.PURPLE]
        return self._best_guilds(i, own, count, symbols, wilds)

    def _best_guilds(self, i, candidates, count, symbols, wilds):
        p, ctx = self.players[i], self.context(i)
        vp_total = 0
        for _ in range(count):
            current = self._science(i, symbols, wilds)
            best = None
            for card in candidates:
                vp = sum(e.victory_points(ctx) for e in card.effects)
                if card.name == 'Decorators Guild' and p.wonder_stages_built == len(p.slots):
                    vp += 7
                if p.shipyard is not None:
                    vp = min(vp, 10)
                sym = symbols + Counter(e.science() for e in card.effects if e.science() is not None)
                w = wilds + sum(e.science_wild() for e in card.effects)
                gain = vp + self._science(i, sym, w) - current
                if best is None or gain > best[0]:
                    best = (gain, vp, card, sym, w)
            if best is None:
                break
            _gain, vp, card, symbols, wilds = best
            candidates.remove(card)
            vp_total += vp
        return vp_total, symbols, wilds

    def guild_detail(self, i):
        """What each guild in this city counts, and what it scores after the limit of 10."""
        p, ctx = self.players[i], self.context(i)
        found = []
        for card in p.cards:
            if card.color is not Color.PURPLE:
                continue
            counts = sum(effect.uncapped_points(ctx) for effect in card.effects)
            points = sum(effect.victory_points(ctx) for effect in card.effects)
            if p.shipyard is not None:
                points = min(points, 10)
            if card.name == 'Decorators Guild' and p.wonder_stages_built == len(p.slots):
                counts, points = counts + 7, points + 7
            if counts:
                found.append(dict(name=card.name, counts=counts, points=points))
        return found

    def science_detail(self, i):
        p = self.players[i]
        symbols, wilds = p.science(), p.science_wilds()
        if p.guild_copies():
            _, symbols, wilds = self._copy_guilds(i, symbols, wilds)
        if p.guild_repeats():
            _, symbols, wilds = self._repeat_guilds(i, symbols, wilds, p.guild_repeats())
        printed, symbols = symbols, self._majorities(i, symbols, wilds)
        points, counts, copied, removed, doubled, plain = self._science(i, symbols, wilds, True, True)
        result = dict(counts=dict(zip((s.value for s in _SYMBOL_ORDER), counts)),
                      sets=min(counts), bonus=self.rules.science_set_points + p.science_set_bonus(),
                      points=points)
        # Whatever the printed, copied and doubled symbols leave open was a free choice.
        fixed = symbols + Counter(copied) + Counter(doubled) - Counter(removed)
        free = [s for s, n in zip(_SYMBOL_ORDER, counts) for _ in range(n - fixed[s])]
        if p.leads('Aganice') and symbols:
            to = next((s for s in free if s not in removed), None) if removed else None
            if to:
                free.remove(to)
            result['swap'] = [removed[0].value, to.value, points - plain] if to else []
        if doubled:
            result['doubled'] = doubled[0].value
        if p.science_copies():
            result['copied'] = [s.value for s in copied]
        if p.science_majorities():
            result['majority'] = [s.value for s in (symbols - printed).elements()]
        if free:
            result['free'] = [s.value for s in free]
        return result

    def _majorities(self, i: int, symbols: Counter, wilds: int) -> Counter:
        """Armada: one more of the leading symbol for each such effect, any one of a tie."""
        most = [symbols]
        for _ in range(self.players[i].science_majorities()):
            most = [s + Counter([k]) for s in most for k in _SYMBOL_ORDER if s[k] == max(s.values(), default=0)]
        return max(most, key=lambda s: self._science(i, s, wilds, settled=True)) if len(most) > 1 else most[0]

    def _science(self, i: int, symbols: Counter, wilds: int, explain=False, settled=False):
        """Science points for seat ``i``, with its set bonus and neighbour-symbol copies.

        ``explain`` returns the points, the counts, the copied symbols, the one Aganice
        replaced, the one Enheduanna doubled and the points without Aganice's change.
        """
        p = self.players[i]
        if not settled:
            symbols = self._majorities(i, symbols, wilds)
        options: List[Tuple[ScienceSymbol, ...]] = []
        if p.science_copies():
            # Each mask copies the symbol of a *different* green card in a neighbouring city.
            pool = [
                symbol
                for nb in (self.left_of(i), self.right_of(i))
                for card in nb.cards
                if card.color is Color.GREEN
                for symbol in (e.science() for e in card.effects)
                if symbol is not None
            ]
            pool.sort(key=_SYMBOL_ORDER.index)
            # De-duplicate (keeping order) the possible multisets of copied symbols.
            options = list(dict.fromkeys(itertools.combinations(pool, min(len(pool), p.science_copies()))))
        set_value = self.rules.science_set_points + p.science_set_bonus()
        # Each entry: the symbols, the free ones, the one replaced and the one doubled.
        sets = [(symbols, wilds, (), ())]
        if p.leads('Aganice'):
            sets.extend((symbols - Counter([sym]), wilds+1, (sym,), ()) for sym in symbols if symbols[sym])
        if p.leads('Enheduanna') and (symbols or wilds or options):
            sets = [(s+Counter([sym]), n, removed, (sym,)) for s,n,removed,_ in sets for sym in _SYMBOL_ORDER
                    if s[sym] == max(s.values(), default=0)]
        if not explain:
            return max(science_score(s,n,set_value,options) for s,n,_,_ in sets)
        scored = [(*science_score(s,n,set_value,options,True), removed, doubled) for s,n,removed,doubled in sets]
        best = max(scored, key=lambda o: o[0])  # the first of equals changes nothing
        return (*best, max(o[0] for o in scored if not o[3]))

    def cached_breakdowns(self) -> List[Dict[str, int]]:
        """Every seat's score breakdown (``ScoreBreakdown.as_dict``), cached per ``tick``.

        Same validity caveat as :meth:`cached_totals`.
        """
        if self._totals is None or self._totals[0] != self.tick:
            self._totals = (self.tick, [self.score(i).as_dict() for i in range(self.n)])
        return self._totals[1]

    def winner(self) -> int:
        """Seat index of the winner: most points, ties broken by coins. Partners add theirs up."""

        def key(i: int):
            seats = (i, i ^ 1) if self.teams else (i,)
            return (sum(self.score(k).total for k in seats), sum(self.players[k].coins for k in seats))

        return max(range(self.n), key=key)

    # -- draft loop --------------------------------------------------------
    def age_steps(self, age: int, hands: List[List[Card]], first_turn: int = 0) -> AgeSteps:
        """Play one Age as a coroutine that yields every decision point.

        Each yielded :class:`DecisionPoint` lists the seats that must choose and their
        options; send back ``{seat: action}`` to continue. This is the single source of
        truth for turn order — :meth:`play_age` (callback policies), record replay and
        the training environment all drive it.

        With hands of size H, players make H-1 simultaneous plays. On the last play a
        seat with ``plays_last_card`` (Babylon B) also plays its leftover card; every
        other leftover is discarded (no coins). After each turn, owed discard-pile
        builds (Halicarnassus) are resolved one seat at a time, so they see every card
        discarded that turn — including the end-of-Age leftovers.

        ``first_turn`` resumes an Age already in progress (``hands`` are then the hands held
        at that turn, and free builds already spent this Age are kept) — used by search,
        which rebuilds positions mid-Age.
        """
        self.age = age
        self.phase = Phase.for_age(age)
        if first_turn == 0:
            for player in self.players:
                player.free_builds_used = 0
            self._begin_decree()
        pass_left = self.phase.pass_left
        last_turn = first_turn + len(hands[0]) - 2
        self._last_turn = last_turn
        for turn in range(first_turn, last_turn + 1):
            self.turn = turn
            actions = yield self._ask(DecisionKind.PLAY, {i: hands[i] for i in range(self.n)})
            self._resolve(actions, hands)
            yield from self._settlement_steps()
            if turn == last_turn:
                last = {i: hands[i] for i in range(self.n) if hands[i] and self.players[i].plays_last_card()}
                if last:
                    self._resolve((yield self._ask(DecisionKind.LAST_CARD, last)), hands)
                    yield from self._settlement_steps()
                for hand in hands:  # remaining leftovers are discarded
                    self.discard_pile.extend(hand)
                    hand.clear()
            yield from self._end_turn()
            self._raise_tower()
            if not self.frozen_passing:
                hands = self._pass(hands, pass_left)
            self.frozen_passing = False
        self.decision = DecisionKind.PLAY
        yield from self._edifice_steps(age)
        for _ in range((yield from self._war_count())):
            self.resolve_conflict(age)
        yield from self._naval_steps(age)

    def _choose_one(self, question: str, options: Dict[int, Sequence[str]]):
        """Ask each seat to pick one of its named options. Returns ``{seat: name}``."""
        self.question = question
        moves = yield self._ask(DecisionKind.CHOICE, {i: [Card(n, Color.YELLOW) for n in names] for i, names in options.items()})
        self.tick += 1
        self.decision = DecisionKind.PLAY
        return {i: move.card.name for i, move in moves.items()}

    def _war_count(self):
        """How often this Age's wars are fought: once, unless Cédrick & Thomas joined a city this Age."""
        seats = [i for i, p in enumerate(self.players) if p.chooses_war and any(e.war_choice() for e in p.iter_effects())]
        for player in self.players:
            player.chooses_war = False
        if not seats:
            return 1
        answers = yield from self._choose_one('war', {i: WAR_ANSWERS for i in seats})
        return 0 if 'none' in answers.values() else 2

    def draft_steps(self, hands: List[List[Card]]) -> AgeSteps:
        """Draft to the right. Older local saves used the opposite direction."""
        kept: List[List[Card]] = [[] for _ in range(self.n)]
        hands = [list(h) for h in hands]
        for round_ in range(len(hands[0])):
            self.turn = round_
            actions = yield self._ask(DecisionKind.DRAFT, {i: hands[i] for i in range(self.n)})
            for i in range(self.n):
                hands[i].remove(actions[i].card)
                kept[i].append(actions[i].card)
            hands = self._pass(hands, pass_left=not self.pass_leaders_right)
        for player, cards in zip(self.players, kept):
            player.leaders_hand = cards
        self.decision = DecisionKind.PLAY

    def recruit_steps(self, age: int) -> AgeSteps:
        """Leaders recruitment before ``age``: each seat holding leaders plays one, simultaneously."""
        self.age, self.turn = age, 0
        seats = {i: p.leaders_hand for i, p in enumerate(self.players) if p.leaders_hand}
        if seats:
            actions = yield self._ask(DecisionKind.RECRUIT, seats)
            for i in sorted(actions):
                self.players[i].leaders_hand.remove(actions[i].card)
            self._resolve(actions)
            yield from self._settlement_steps()
            yield from self._end_turn()  # e.g. Solomon / a Rome B stage built with a leader
            self._raise_tower()
            if age == 3 and self.return_unused_leaders:
                for player in self.players:
                    if not (player.wonder.name == 'The Colosseum of Rome' and player.wonder.side == 'B'):
                        player.leaders_hand.clear()
        self.decision = DecisionKind.PLAY

    def _ask(self, kind: DecisionKind, options: Dict[int, List[Card]]) -> DecisionPoint:
        self.decision = kind
        self.tick += 1
        return DecisionPoint(self.age, self.turn, kind, options)

    def can_freeze(self, i: int) -> bool:
        """Esteban: once per game, but not on an Age's last turn, after which no hand is passed."""
        player = self.players[i]
        return (
            self.decision is DecisionKind.PLAY and not player.froze and self.turn < getattr(self, '_last_turn', 5)
            and any(effect.freezes() for effect in player.iter_effects())
        )

    def _resolve(
        self, actions: Dict[int, Action], hands: Optional[List[List[Card]]] = None, *, free: bool = False
    ) -> None:
        """Apply simultaneous actions in seat order, then end-of-turn cross-player effects.

        ``free`` builds cards without paying for them (Wil).
        """
        for i, a in actions.items():
            if a.freeze:
                if not self.can_freeze(i):
                    raise IllegalAction(f'{self.players[i].name} cannot freeze the hands')
                self.players[i].froze = self.frozen_passing = True
        # Fix prices before anyone builds. Count income after everyone builds.
        self._frozen, self._payouts = {}, []
        for i, a in actions.items():
            if a.sail and a.kind is not ActionKind.DISCARD:
                bank, ways = self.sail_options(i, a)
                if not ways:
                    raise IllegalAction(f'{self.players[i].name} cannot pay for the naval construction')
                pay = ways[0] if a.payment is None else self._chosen_payment(i, a, a.payment)
                slot = self.players[i].stage_options()[a.stage or 0] if a.kind is ActionKind.WONDER else ()
                self._frozen[i] = (*slot, bank, pay)
            elif a.kind in (ActionKind.BUILD, ActionKind.WONDER):
                result = ((0, _NO_TRADE) if free else self._card_payment(i, a.card, a.stage) if a.kind is ActionKind.BUILD
                          else self._stage_payment(i, a.stage))
                if a.payment is not None:
                    result = (*result[:-1], self._chosen_payment(i, a, a.payment))
                self._frozen[i] = result
                if a.join and not self.payment_options(i, a):
                    raise IllegalAction(f'{self.players[i].name} cannot join the project')
        for i in sorted(actions):
            a = actions[i]
            if hands is not None:
                hands[i].remove(a.card)
            fleet = self.fleet_for(i, a) if a.sail else None
            self._dispatch(i, Action(a.kind, a.card, stage=a.stage, join=a.join, sail=a.sail))
            if fleet:
                self.advance(i, fleet)
        for i, effect, ctx in self._payouts:
            self._gain(i, effect.coins_on_build(ctx))
        self._frozen = self._payouts = None
        self._finish_projects()
        self._flush_pending()

    def _settlement_steps(self):
        # Represent each alternative with a stable name for save / replay.
        if self.token_choices:
            options = {i: [Card(str(v), Color.RED) for v in values]
                       for i, values in self.token_choices.items()}
            moves = yield self._ask(DecisionKind.VICTORY, options)
            for i, move in moves.items():
                self.players[i].tokens.remove(int(move.card.name))
            self.token_choices.clear()
            self.tick += 1
        if self.losses:
            options = {}
            for i, owed in self.losses.items():
                available = min(self.players[i].coins, owed)
                if available:
                    options[i] = [Card(str(pay), Color.BLACK) for pay in range(available, -1, -1)]
                else:
                    self.players[i].debt += owed
            if options:
                moves = yield self._ask(DecisionKind.LOSS, options)
                for i, move in moves.items():
                    pay = int(move.card.name)
                    self.players[i].coins -= pay
                    self.players[i].debt += self.losses[i] - pay
            self.losses.clear()
            self.loss_causes.clear()
            self.tick += 1

    def _power_steps(self) -> AgeSteps:
        """Resolve owed power decisions one seat at a time, until none are left.

        Halicarnassus / Solomon: build a discarded card for free. Courtesans' Guild: copy a
        neighbour's leader. Rome B: recruit an extra leader. A power with no possible
        choice fizzles. Resolving one power can grant another (e.g. copying Solomon), so
        this loops until nothing is owed.
        """
        progress = True
        while progress:
            progress = False
            # Simultaneous discard builds follow the FAQ priority, then seat order.
            while any(p.pending_discard_builds > 0 for p in self.players):
                i = min(
                    (min(p.discard_build_priorities, default=0), k)
                    for k, p in enumerate(self.players)
                    if p.pending_discard_builds > 0
                )[1]
                player = self.players[i]
                options = [c for c in self.discard_pile if not player.has(c.name)]
                if not options:  # nothing to build: the power fizzles
                    self.unused_powers.append((i, DecisionKind.DISCARD_BUILD.value))
                    player.pending_discard_builds = 0
                    player.discard_build_priorities.clear()
                    continue
                player.discard_build_priorities.remove(min(player.discard_build_priorities, default=0))
                actions = yield self._ask(DecisionKind.DISCARD_BUILD, {i: options})
                if actions[i].kind is ActionKind.SKIP:
                    player.pending_discard_builds -= 1
                    self.tick += 1
                    continue
                self._resolve(actions)
                yield from self._settlement_steps()
                progress = True
            for i in range(self.n):
                player = self.players[i]
                while player.pending_entombs > 0:
                    player.pending_entombs -= 1
                    options = [c for c in player.cards if c.color is Color.WHITE]
                    if options:  # no recruited leader: the power fizzles
                        card = (yield self._ask(DecisionKind.ENTOMB_LEADER, {i: options}))[i].card
                        player.entomb(card)
                        self.tick += 1
                        progress = True
                    else:
                        self.unused_powers.append((i, DecisionKind.ENTOMB_LEADER.value))
                while player.pending_leader_copies > 0:
                    player.pending_leader_copies -= 1
                    options = [
                        c for nb in (self.left_of(i), self.right_of(i)) for c in nb.cards
                        if c.color is Color.WHITE and self._copyable(i, c)
                    ]
                    if options:
                        card = (yield self._ask(DecisionKind.COPY_LEADER, {i: options}))[i].card
                        player.add_copied_leader(card, self.copies_by_name)
                        if self.copies_by_name:
                            self._lead(i, card)
                        self._activate(i, card.effects, COPIED_LEADER, card='Courtesans Guild')
                        if card.pays_stage:
                            guild = next(c for c in player.cards if any(e.leader_copies() for e in c.effects))
                            yield from self._cash_steps(i, guild)
                        self._flush_pending()
                        yield from self._settlement_steps()
                        progress = True
                    else:
                        self.unused_powers.append((i, DecisionKind.COPY_LEADER.value))
                while player.pending_leader_swaps > 0:
                    player.pending_leader_swaps -= 1
                    yield from self._swap_steps(i)
                    progress = True
                while player.pending_extra_recruits > 0:
                    player.pending_extra_recruits -= 1
                    self.decision = DecisionKind.LEADER_BUILD
                    if any(self.can_build_card(i, c) for c in player.leaders_hand):
                        actions = yield self._ask(DecisionKind.LEADER_BUILD, {i: player.leaders_hand})
                        if actions[i].kind is ActionKind.SKIP:
                            self.tick += 1
                            continue
                        player.leaders_hand.remove(actions[i].card)
                        self._resolve(actions)
                        yield from self._settlement_steps()
                        progress = True
                    else:
                        self.unused_powers.append((i, DecisionKind.LEADER_BUILD.value))
        self.decision = DecisionKind.PLAY

    def _copyable(self, i: int, leader: Card) -> bool:
        """Esteban cannot be copied, and Stevie only by a player who can pay for a stage."""
        if leader.pays_stage:
            return bool(self.players[i].stage_options()) and self.cash_price(i) <= self.players[i].coins
        return not any(effect.freezes() for effect in leader.effects)

    def _cash_steps(self, i: int, card: Card):
        """A copied Stevie: pay coins for a stage and put ``card`` under it, or decline."""
        player = self.players[i]
        options = [str(k) for k in range(len(player.stage_options())) if self.cash_price(i, k) <= player.coins]
        answer = (yield from self._choose_one('stage', {i: [*options, 'none']}))[i]
        if answer != 'none':
            slot, stage = player.stage_options()[int(answer)]
            player.coins -= self.cash_price(i, int(answer))
            self._build_stage(i, slot, stage, card, _NO_TRADE)

    def _swap_steps(self, i: int):
        """Wil: each opponent gives up a leader in secret, ``i`` plays one free, then they draw a new one."""
        givers = [
            j for j, p in enumerate(self.players)
            if j != i and p.leaders_hand and not (self.teams and j == i ^ 1)
        ]
        if not givers:
            self.unused_powers.append((i, 'give'))
            return
        picks = yield from self._choose_one('give', {j: [c.name for c in self.players[j].leaders_hand] for j in givers})
        given = []
        for j, name in picks.items():
            card = next(c for c in self.players[j].leaders_hand if c.name == name)
            self.players[j].leaders_hand.remove(card)
            given.append(card)
        options = [c.name for c in given if not c.pays_stage or self.players[i].stage_options()]
        if options:
            name = (yield from self._choose_one('take', {i: options}))[i]
            card = next(c for c in given if c.name == name)
            given.remove(card)
            action, stages = Action.build(card), len(self.players[i].stage_options())
            if card.pays_stage and stages > 1:
                action = action.staged(int((yield from self._choose_one('stage', {i: [str(k) for k in range(stages)]}))[i]))
            self._resolve({i: action}, free=True)
            yield from self._settlement_steps()
        for j in givers:
            if self.leader_box:
                self.players[j].leaders_hand.append(self.leader_box.pop())
        self.leader_box[:0] = given  # under the pile, so nobody draws them back

    def play_age(
        self,
        age: int,
        hands: List[List[Card]],
        policy: Policy,
        on_turn: Optional[Callable[[int, int, List[Action]], None]] = None,
        on_extra: Optional[Callable[[DecisionPoint, Dict[int, Action]], None]] = None,
    ) -> None:
        """Play one Age from ``hands`` (one hand per player) using ``policy``.

        ``on_turn(age, turn, actions)`` is called each regular turn with the chosen
        actions (in seat order) before they are applied — used to record a transcript.
        ``on_extra(point, actions)`` is called likewise for the extra decisions granted
        by wonder powers (Babylon's last card, Halicarnassus' discard build).
        """

        def choose(point: DecisionPoint) -> Dict[int, Action]:
            actions = {i: policy(self, i, options) for i, options in point.options.items()}
            if point.kind is DecisionKind.PLAY:
                if on_turn is not None:
                    on_turn(point.age, point.turn, [actions[i] for i in range(self.n)])
            elif on_extra is not None:
                on_extra(point, actions)
            return actions

        drive(self.age_steps(age, hands), choose)

    def _pass(self, hands: List[List[Card]], pass_left: bool) -> List[List[Card]]:
        new: List[Optional[List[Card]]] = [None] * self.n
        for i in range(self.n):
            dest = (i + 1) % self.n if pass_left else (i - 1) % self.n
            new[dest] = hands[i]
        return new  # type: ignore[return-value]

    def play(self, deal: Callable[[int], List[List[Card]]], policy: Policy) -> None:
        """Play all three Ages. ``deal(age)`` returns fresh hands for that Age."""
        for age in (1, 2, 3):
            self.play_age(age, deal(age), policy)
        self.phase = Phase.FINISHED


# Stand in for a card when a player declines, so that no hidden Leader is named.
NO_LEADER = Card('No extra Leader', Color.WHITE)
NO_DISCARD = Card('No discarded card', Color.WHITE)


def _sides(pay: Payment) -> int:
    """How many neighbours a payment bought from (Hatshepsut pays per neighbour)."""
    return int(pay.left > 0) + int(pay.right > 0)


def drive(steps: AgeSteps, choose: Callable[[DecisionPoint], Dict[int, Action]]) -> None:
    """Run an :meth:`Game.age_steps` coroutine to completion, answering with ``choose``."""
    try:
        point = next(steps)
        while True:
            point = steps.send(choose(point))
    except StopIteration:
        pass
