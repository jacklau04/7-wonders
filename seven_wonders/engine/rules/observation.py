"""What a bot sees when it must decide.

An :class:`Observation` is everything one seat may know: every city in public, its own hand and
leaders, and the moves it can make. The hands of the others are not in it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from seven_wonders.engine.cards.base import Card
from seven_wonders.engine.rules.actions import Action

if TYPE_CHECKING:  # pragma: no cover - typing only
    from seven_wonders.engine.effects.base import Context
    from seven_wonders.engine.rules.game import Game
    from seven_wonders.engine.rules.player import Player


# Context-independent parts of effect summaries, per effect object (effects are immutable
# content shared by every game, so this is safe to keep for the process lifetime).
_STATIC_SUMMARY: Dict[int, Tuple[object, Dict[str, object]]] = {}


def effect_summary(effect, ctx: 'Context') -> Dict[str, object]:
    """Structured, JSON-able summary of one effect (from the uniform hooks)."""
    hit = _STATIC_SUMMARY.get(id(effect))
    if hit is None or hit[0] is not effect:  # holding the effect keeps its id from being reused
        hit = (effect, _static_summary(effect))
        if len(_STATIC_SUMMARY) >= 4096:  # each game brings effects of its own
            _STATIC_SUMMARY.clear()
        _STATIC_SUMMARY[id(effect)] = hit
    out = dict(hit[1])
    vp = effect.victory_points(ctx)
    if vp:
        out['victory_points'] = vp
    coins = effect.coins_on_build(ctx)
    if coins:
        out['coins'] = coins
    return out


def _static_summary(effect) -> Dict[str, object]:
    """The summary keys that don't depend on the game state."""
    out: Dict[str, object] = {'type': type(effect).__name__}
    production = effect.production()
    if production:
        out['production'] = [sorted(r.value for r in slot) for slot in production]
    if effect.shields():
        out['shields'] = effect.shields()
    symbol = effect.science()
    if symbol is not None:
        out['science'] = symbol.value
    if effect.science_wild():
        out['science_wild'] = effect.science_wild()
    if effect.trade_rules():
        out['trade'] = True
    # Turn-structure / expansion powers (uniform hooks), so agents can value them too.
    for key, value in (
        ('plays_last_card', effect.plays_last_card()),
        ('free_builds_per_age', effect.free_builds_per_age()),
        ('discard_builds', effect.discard_builds()),
        ('guild_copies', effect.guild_copies()),
        ('science_copies', effect.science_copies()),
        ('science_set_bonus', effect.science_set_bonus()),
        ('coins_per_victory', effect.coins_per_victory()),
        ('redirects_defeats', effect.redirects_defeats()),
        ('bank_purchases', effect.bank_purchases()),
        ('leader_draws', effect.leader_draws()),
        ('extra_recruits', effect.extra_recruits()),
        ('leader_copies', effect.leader_copies()),
    ):
        if value:
            out[key] = value
    counts = effect.counts()
    if counts:
        out['counts'] = counts  # what the effect pays per unit (public card text), for combo-aware agents
    return out


def _cost_dict(card_or_stage) -> Dict[str, object]:
    cost = card_or_stage.cost
    return {'coins': cost.coins, 'resources': {r.value: n for r, n in cost.resources.items()}}


@dataclass
class CardView:
    """A card in the agent's hand, with what it would cost/do right now."""

    name: str
    color: str
    cost: Dict[str, object]
    chain_enables: Tuple[str, ...]
    effects: List[Dict[str, object]]
    build_coin_cost: Optional[int]  # coins (bank + trade) to build now, if affordable
    chain_free: bool = False  # buildable for free through a chain
    trade_coins: int = 0  # of build_coin_cost: coins paid to neighbours


@dataclass
class CityView:
    """Public state of one player's city — visible to everyone."""

    seat: int
    name: str
    coins: int
    wonder: str
    wonder_side: str
    stages_built: int
    stages_total: int
    shields: int
    cards: List[str]
    cards_by_color: Dict[str, int]
    science: Dict[str, int]
    score: int
    tokens: List[int] = field(default_factory=list)  # military tokens (1/3/5 victories, -1 defeats)
    debt: int = 0  # Cities debt tokens
    diplomacy: int = 0  # Cities diplomacy tokens held
    science_wilds: int = 0  # choose-any science symbols
    production: List[List[str]] = field(default_factory=list)  # public production slots (options each)
    trade_production: List[List[str]] = field(default_factory=list)  # the slots neighbours may buy from
    score_breakdown: Dict[str, int] = field(default_factory=dict)  # ScoreBreakdown.as_dict()
    copied_leaders: List[str] = field(default_factory=list)  # Courtesans' Guild copies
    # Built stages in build order as [board stage index, variant] (the Great Wall builds in any order; a
    # Manneken Pis stage copying the Great Wall says which of its stages).
    stage_slots: List[List[int]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return self.__dict__.copy()


@dataclass
class WonderStageView:
    """The player's next unbuilt wonder stage (what a WONDER action would gain)."""

    index: int  # 1-based stage number
    cost: Dict[str, object]
    effects: List[Dict[str, object]]


@dataclass
class WonderBoardView:
    """The seat's whole wonder board (public): starting resource and every stage."""

    name: str
    side: str
    starting_resource: Optional[str]  # None for boards producing nothing (Rome)
    stages: List[Dict[str, object]]  # per stage: index (1-based), cost, effects, built
    effects: List[Dict[str, object]]  # passive board powers (e.g. Rome's leader discounts)


@dataclass
class Observation:
    """Full per-seat environment state at a decision point."""

    seat: int
    age: int
    turn: int
    n_players: int
    hand: List[CardView]
    legal_actions: List[Action]
    me: CityView
    left: CityView
    right: CityView
    table: List[CityView]  # every city (public), seat order
    discard_count: int = 0
    next_wonder_stage: Optional[WonderStageView] = None
    decision: str = 'play'  # 'play' | 'last_card' | 'discard_build' (see DecisionKind)
    free_builds_left: int = 0  # Olympia: free builds from hand still available this Age
    wonder_board: Optional[WonderBoardView] = None  # the seat's full board, for board-aware agents
    production: List[List[str]] = field(default_factory=list)  # own production slots (resource options)
    leaders_hand: List[str] = field(default_factory=list)  # own unplayed leaders (private)
    expansions: List[str] = field(default_factory=list)  # expansions in play
    pass_left: bool = True  # this Age's hands pass to the left (clockwise)
    # What a WONDER action may build, ``Action.staged(index)`` picks one: per option index, the board
    # stage (1-based), cost, effects and affordable. One entry unless the board offers a choice.
    stage_options: List[Dict[str, object]] = field(default_factory=list)
    teams: bool = False

    @property
    def fronts(self) -> Tuple[CityView, CityView]:
        """The neighbors this seat fights. In teams the one opposing neighbor counts twice."""
        if not self.teams:
            return self.left, self.right
        return (self.left, self.left) if self.seat % 2 else (self.right, self.right)


def _city_view(game: 'Game', seat: int, breakdown: Optional[Dict[str, int]] = None) -> CityView:
    from collections import Counter

    p: 'Player' = game.players[seat]
    if breakdown is None:
        breakdown = game.score(seat).as_dict()
    return CityView(
        seat=seat,
        name=p.name,
        coins=p.coins,
        wonder=p.wonder.name,
        wonder_side=p.wonder.side,
        stages_built=p.wonder_stages_built,
        stages_total=len(p.wonder.stages),
        shields=p.shields(),
        cards=[c.name for c in p.cards],
        cards_by_color=dict(Counter(c.color.value for c in p.cards)),
        science={s.value: n for s, n in p.science().items()},
        score=breakdown['total'],
        tokens=list(p.tokens),
        debt=p.debt,
        diplomacy=p.diplomacy,
        science_wilds=p.science_wilds(),
        production=[sorted(r.value for r in slot) for slot in p.production_slots()],
        trade_production=[sorted(r.value for r in slot) for slot in p.tradeable_slots()],
        score_breakdown=dict(breakdown),
        copied_leaders=[c.name for c in p.copied_leaders],
        stage_slots=[[slot, variant] for slot, variant in zip(p.built_slots, p.built_variants)],
    )


def _card_view(game: 'Game', seat: int, card: Card) -> CardView:
    ctx = game.context(seat)
    payment = game._card_payment(seat, card)  # (coins_to_bank, Payment) | None
    build_coin_cost = None
    trade = 0
    if payment is not None:
        build_coin_cost = payment[0] + payment[1].total
        trade = payment[1].traded
    return CardView(
        name=card.name,
        color=card.color.value,
        cost=_cost_dict(card),
        chain_enables=card.chain_enables,
        effects=[effect_summary(e, ctx) for e in card.effects],
        build_coin_cost=build_coin_cost,
        chain_free=payment is not None and not game.players[seat].has(card.name) and game._chained(seat, card),
        trade_coins=trade,
    )


def public_table(game: 'Game', breakdowns: Optional[List[Dict[str, int]]] = None) -> List[CityView]:
    """Every city's public view, in seat order (identical for every viewer)."""
    return [_city_view(game, i, None if breakdowns is None else breakdowns[i]) for i in range(game.n)]


def _observe(game: 'Game', seat: int, hand: List[Card], table: List[CityView]) -> Observation:
    default = game._stage_payment(seat)
    options = game.stage_options(seat)
    ctx = game.context(seat)
    stage_options = [
        {
            'index': k,
            'stage': slot + 1,
            'cost': _cost_dict(stage),
            'effects': [effect_summary(e, ctx) for e in stage.effects],
            'affordable': game._stage_payment(seat, k) is not None,
        }
        for k, (slot, stage) in enumerate(options)
    ]
    next_stage_view = None
    if options:
        slot, stage = (default[0], default[1]) if default is not None else options[0]
        next_stage_view = WonderStageView(
            index=slot + 1,
            cost=_cost_dict(stage),
            effects=[effect_summary(e, ctx) for e in stage.effects],
        )
    return Observation(
        seat=seat,
        age=game.age,
        turn=game.turn,
        n_players=game.n,
        hand=[_card_view(game, seat, c) for c in hand],
        legal_actions=game.legal_actions(seat, hand),
        me=table[seat],
        left=table[(seat + 1) % game.n],
        right=table[(seat - 1) % game.n],
        table=table,
        discard_count=len(game.discard_pile),
        next_wonder_stage=next_stage_view,
        decision=game.decision.value,
        free_builds_left=max(0, game.players[seat].free_builds_left),
        wonder_board=_board_view(game, seat),
        production=[
            sorted(r.value for r in slot)
            for slot in game.players[seat].production_slots() + game.players[seat].private_production_slots()
        ],
        leaders_hand=[c.name for c in game.players[seat].leaders_hand],
        expansions=list(game.expansions),
        pass_left=game.phase.pass_left if game.age else True,
        stage_options=stage_options if len(stage_options) > 1 else [],
        teams=game.teams,
    )


def _board_view(game: 'Game', seat: int) -> WonderBoardView:
    player = game.players[seat]
    wonder = player.wonder
    ctx = game.context(seat)
    return WonderBoardView(
        name=wonder.name,
        side=wonder.side,
        starting_resource=wonder.starting_resource.value if wonder.starting_resource is not None else None,
        stages=[_stage_view(player, k, ctx) for k in range(len(wonder.stages))],
        effects=[effect_summary(e, ctx) for e in wonder.effects],
    )


def _stage_view(player: 'Player', k: int, ctx: Any) -> Dict[str, object]:
    """Board stage ``k``: the built stage, else its first possible form (``variants`` > 1: a choice)."""
    built = k in player.built_slots
    variants = player.slots[k]
    stage = player.stages_built[player.built_slots.index(k)] if built else (variants[0] if variants else None)
    copy = player.wonder.stages[k].copy
    return {
        'index': k + 1,
        'cost': _cost_dict(stage) if stage is not None else {},
        'effects': [effect_summary(e, ctx) for e in stage.effects] if stage is not None else [],
        'built': built,
        'variants': len(variants),
        'copies': f'{copy[0]} {copy[1]}' if copy is not None else None,  # e.g. 'left 1', 'right last'
    }


class ObservationBuilder:
    """Builds Observations for a running game.

    The seats that decide at the same moment share one table of cities, which is made again when the
    engine moves on (``Game.tick``). Treat it as read-only. A change to a player that the engine did not
    make does not count as a move, so the table would be out of date.
    """

    def __init__(self) -> None:
        self._table: Optional[List[CityView]] = None
        self._table_key: Optional[Tuple[int, int]] = None

    def table(self, game: 'Game') -> List[CityView]:
        key = (id(game), game.tick)
        if self._table is None or self._table_key != key:
            self._table = public_table(game, game.cached_breakdowns())
            self._table_key = key
        return self._table

    def build(self, game: 'Game', seat: int, hand: List[Card]) -> Observation:
        return _observe(game, seat, hand, self.table(game))
