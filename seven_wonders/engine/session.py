"""A game that is played one decision at a time.

:class:`Deal` sets a game up from a seed and stops at each decision. :class:`Session` adds the players' names,
the scripted bots and a log of every move. The same seed deals the same game, so a saved log rebuilds it.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Callable, Dict, Generator, List, Mapping, Optional, Sequence

from seven_wonders.engine.bots import BOTS
from seven_wonders.engine.bots.base import Agent
from seven_wonders.engine.cards.base import Card
from seven_wonders.engine.cards.content import Content, build_age_deck, deal_hands, deal_leaders, load_content
from seven_wonders.engine.rules.actions import Action, ActionKind, DecisionKind, DecisionPoint
from seven_wonders.engine.rules.babel import TILES
from seven_wonders.engine.rules.game import Game
from seven_wonders.engine.rules.observation import Observation, ObservationBuilder
from seven_wonders.engine.rules.phase import Phase
from seven_wonders.engine.rules.player import Player
from seven_wonders.engine.ruleset import rules_of, with_base
from seven_wonders.engine.text import RES_NAME, cost_text, effect_lines

Decisions = Generator[DecisionPoint, Dict[int, Action], None]


@dataclass
class PlayerSetup:
    """Which wonder (and side) a seat plays."""

    name: str
    wonder: str
    side: str = 'A'


class Deal:
    """One game from the first deal to the last score. :meth:`step` moves it to the next decision."""

    def __init__(self, setups: Sequence[PlayerSetup], expansions: Sequence[str], content: Content, seed: int):
        self.expansions = tuple(expansions)
        self.content = content
        self.leaders = 'leaders' in expansions
        coins = rules_of(expansions).starting_coins
        players = [Player.starting(s.name, content.wonder(s.wonder, s.side), coins) for s in setups]
        self.game = Game(players, expansions=self.expansions)
        self.decks: Dict[int, List[str]] = {}  # the shuffled cards of each Age so far
        self._observations = ObservationBuilder()
        self._obs_cache: Dict[int, Observation] = {}  # what each seat sees at the current decision
        self._steps = self._run(random.Random(seed))
        self._point: Optional[DecisionPoint] = next(self._steps)

    @property
    def acting(self) -> List[int]:
        """Seats that must choose in the next :meth:`step`."""
        return list(self._point.options) if self._point is not None else []

    @property
    def decision(self) -> Optional[DecisionKind]:
        """What they choose (``None`` once the game is over)."""
        return self._point.kind if self._point is not None else None

    @property
    def done(self) -> bool:
        return self._point is None

    def step(self, actions: Mapping[int, Action]) -> None:
        """Play one action for each acting seat."""
        if self._point is None:
            raise RuntimeError('the game is over')
        if set(actions) != set(self._point.options):
            raise ValueError(f'expected actions for seats {sorted(self._point.options)}, got {sorted(actions)}')
        for seat, action in actions.items():
            self._check(seat, action)
        try:
            self._point = self._steps.send(dict(actions))
        except StopIteration:
            self._point = None
        self._obs_cache = {}

    def observation(self, seat: int) -> Observation:
        """What an acting ``seat`` may see at the current decision."""
        if seat not in self._obs_cache:
            self._obs_cache[seat] = self._observations.build(self.game, seat, self.options(seat))
        return self._obs_cache[seat]

    def options(self, seat: int) -> List[Card]:
        """The cards an acting ``seat`` is choosing from (hand, discard pile or leaders)."""
        if self._point is None or seat not in self._point.options:
            raise ValueError(f'seat {seat} is not acting')
        return list(self._point.options[seat])

    def _check(self, seat: int, action: Action) -> None:
        cards = self._point.options[seat]
        if action.kind is ActionKind.TOWER:
            if action.card not in cards or not self.game.can_lay(seat, action.stage):
                raise ValueError(f'seat {seat}: tile {action.stage} cannot be laid')
        elif action not in self.game.legal_actions(seat, cards):
            raise ValueError(f'seat {seat}: {action.kind.value} {action.card.name} is not legal')

    def _run(self, rng: random.Random) -> Decisions:
        """The whole game: deal each Age and pass on its decisions."""
        game = self.game
        if self.content.edifices:
            game.set_projects([rng.choice([e for e in self.content.edifices if e.age == age]) for age in (1, 2, 3)])
        if self.leaders:
            hands, box = deal_leaders(self.content, game.n, rng)
            game.leader_box = list(box)
            yield from game.draft_steps(hands)
        if self.content.islands:
            game.set_shipyards(self.content.islands, rng, early=self.content.early_shipyards)
        if 'babel' in self.expansions:
            tiles = rng.sample(sorted(TILES), 3 * game.n)
            yield from game.tile_steps([tiles[3 * i:3 * i + 3] for i in range(game.n)])
        for age in (1, 2, 3):
            if age > game.last_age:
                break
            if self.leaders:
                yield from self._relay(game.recruit_steps(age), lambda point: point.kind is not DecisionKind.RECRUIT)
            deck = build_age_deck(self.content, age, game.n, rng, game.rules.extra_guilds)
            self.decks[age] = [c.name for c in deck]
            yield from self._relay(game.age_steps(age, deal_hands(deck, game.n)), lambda point: True)
        game.phase = Phase.FINISHED

    def _relay(self, steps: Decisions, public: Callable[[DecisionPoint], bool]) -> Decisions:
        """Pass decisions on, and add the public ones to the history that every seat sees."""
        try:
            point = next(steps)
            while True:
                actions = yield point
                if public(point):
                    moves = [(actions[i].kind, actions[i].card.name) if i in actions else None for i in range(self.game.n)]
                    self._observations.record(point.age, point.turn, moves)
                point = steps.send(actions)
        except StopIteration:
            return


class Session:
    """A game with named seats, bots and a log of every step.

    ``bots`` names the bot (from :data:`~seven_wonders.engine.bots.BOTS`) that can choose for each seat.
    """

    def __init__(self, bots: Sequence[str], seed: int, expansions: Sequence[str]):
        self.expansions = with_base(expansions)
        self.log: List[Dict[str, Any]] = []  # every step: {'decision': kind, 'moves': {seat: move}}
        rng = random.Random(seed)
        self.content = load_content(*self.expansions)
        self.cards = {c.name: c for c in self.content.cards}
        self.setups = self._setups(rng)
        # Seat 0 draws no number. Saved games were dealt that way, and must be dealt so again.
        self.agents: Dict[int, Agent] = {
            i: BOTS[bot](random.Random(rng.random() if i else seed)) for i, bot in enumerate(bots)
        }
        self.env = Deal(self.setups, self.expansions, self.content, rng.randrange(2**31))

    def _setups(self, rng: random.Random) -> List[PlayerSetup]:
        """The name, wonder and side of every seat."""
        raise NotImplementedError

    @property
    def done(self) -> bool:
        return self.env.done

    def _choose(self, seat: int) -> Action:
        """The bot's move for an acting seat."""
        return self.agents[seat].act(self.env.observation(seat), self.env.options(seat))

    def _step(self, actions: Dict[int, Action]) -> None:
        """Play one step and log it."""
        moves = {str(s): _move(a) for s, a in sorted(actions.items())}
        self.log.append({'decision': self.env.decision.value, 'moves': moves})
        self.env.step(actions)

    def _replay(self, step: Dict[str, Any]) -> None:
        """Play a logged step again (restoring a saved game)."""
        env = self.env
        moves = {int(seat): move for seat, move in step['moves'].items()}
        if env.done or set(moves) != set(env.acting) or env.decision != DecisionKind(step['decision']):
            raise ValueError('the saved game no longer matches the rules: it cannot be restored')
        actions = {}
        for seat, move in moves.items():
            freeze = move[-1] == 'freeze'
            move = move[:-1] if freeze else move
            sail = move[-1] == 'sail'
            move = move[:-1] if sail else move
            kind, card = ActionKind(move[0]), move[1]
            if kind is ActionKind.TOWER:
                held = next((c for c in env.options(seat) if c.name == card), None)
                if held is None or not env.game.can_lay(seat, int(move[4])):
                    raise ValueError(f'the saved game no longer matches the rules (tile {move[4]} cannot be laid)')
                actions[seat] = Action.tower(held, int(move[4]))
                if freeze:
                    actions[seat] = actions[seat].freezing()
                continue
            found = next(
                (a for a in env.observation(seat).legal_actions if a.kind is kind and a.card.name == card), None
            )
            if found is None:
                raise ValueError(f'the saved game no longer matches the rules ({kind.value} {card} is not legal)')
            if len(move) > 3 and move[2] is not None:
                found = found.paying(int(move[2]), int(move[3]))
            if len(move) > 4 and move[4] is not None:
                found = found.staged(int(move[4]))
            if len(move) > 5:
                found = found.joining()
            found = found.sailing() if sail else found
            actions[seat] = found.freezing() if freeze else found
        self._step(actions)

    def card_info(self, name: str) -> Dict[str, Any]:
        """Colour, Age and what the card says, line by line."""
        card = self.cards.get(name)
        if card is None:
            return {'name': name, 'title': name, 'color': 'unknown'}
        text = [f'Cost: {cost_text(card.cost)}', *effect_lines(card.effects)]
        if card.chain_requires:
            text.append(f'Free if you own {card.chain_requires}')
        if card.chain_enables:
            text.append(f"Unlocks {', '.join(card.chain_enables)}")
        return {'name': name, 'title': name, 'color': card.color.value, 'age': card.age, 'text': text}

    def boards(self, built: Sequence[Sequence[int]]) -> List[Dict[str, Any]]:
        """Every seat's wonder board: its starting resource and stages.

        ``built[seat]`` holds the places of the stages built, counted from 0. The Great Wall builds in any
        order. A stage that the Manneken Pis copies shows the copied stage.
        """
        out = []
        for seat, setup in enumerate(self.setups):
            wonder = self.content.wonder(setup.wonder, setup.side)
            stages = []
            for k, variants in enumerate(self.env.game.players[seat].slots):
                cost = ' / '.join(dict.fromkeys(cost_text(v.cost) for v in variants))
                lines = [line for v in variants for line in effect_lines(v.effects)]
                stages.append({'index': k + 1, 'cost': cost or '?', 'effects': lines, 'built': k in built[seat]})
            powers = effect_lines(wonder.effects)
            if wonder.any_order:
                powers.append('Its stages may be built in any order.')
            resource = wonder.starting_resource
            out.append(
                {
                    'seat': seat,
                    'title': setup.wonder,
                    'produces': RES_NAME[resource] if resource is not None else 'nothing',
                    'powers': powers,
                    'stages': stages,
                }
            )
        return out


def _move(action: Action) -> List[Any]:
    """A logged move: ``[kind, card]`` plus any choices made.

    ``left, right`` coins when the payment was chosen, then the wonder stage option when that was
    chosen (``null, null`` for the cheapest payment), then ``'join'`` for an Edifice project
    and ``'sail'`` for an Armada fleet that moves too. ``'freeze'`` comes last (Esteban).
    """
    move: List[Any] = [action.kind.value, action.card.name]
    if action.payment is not None or action.stage is not None:
        move += list(action.payment) if action.payment is not None else [None, None]
    if action.stage is not None:
        move.append(action.stage)
    if action.join:
        move += [None] * (5 - len(move)) + ['join']
    if action.sail:
        move.append('sail')
    if action.freeze:
        move.append('freeze')
    return move
