"""The Tower of Babel expansion: tiles that change the rules for everyone.

Before Age I every player drafts three of the 24 tiles. Discarding the chosen card lays one of them.
New tiles are placed at the end of the turn, lowest number first, and cover the oldest once the board
is full. The visible ones apply to all players from the next turn.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from seven_wonders.engine.cards.base import Card, Color, Cost
from seven_wonders.engine.rules.actions import Action, DecisionKind

TILES = {
    1: 'Pay 1 coin per Age to build a red card',
    2: 'Red cards cost no resources',
    3: 'Brown cards with two symbols do not work',
    4: 'Trading Posts, Marketplace, Caravansery and Forum do not work',
    5: 'Take 1 coin per Age when you build a blue card',
    6: 'Pay 1 coin per Age to build a blue card',
    7: 'You can also use the chains of your neighbors',
    8: 'Blue cards cost 1 coin per resource instead of the resources',
    9: 'Glass, loom and papyrus from neighbors cost 1 coin less',
    10: 'Glass, loom and papyrus from neighbors cost 1 coin more',
    11: 'Wood, stone, clay and ore from neighbors cost 1 coin less',
    12: 'Wood, stone, clay and ore from neighbors cost 1 coin more',
    13: 'Pay 1 coin per Age to build with a chain',
    14: 'Take 1 coin per Age when you build with a chain',
    15: 'Wonder stages cost no resources',
    16: 'Pay 1 coin per Age to build a Wonder stage',
    17: 'Everyone has 1 extra wood or stone each turn',
    18: 'Everyone has 1 extra clay or ore each turn',
    19: 'Victory tokens are one Age lower: 5 becomes 3, 3 becomes 1, 1 becomes nothing',
    20: 'Brown cards with one symbol make as many as you need',
    21: 'Everyone has 1 extra glass, loom or papyrus each turn',
    22: 'Defeat tokens count twice',
    23: 'Guilds cost 1 coin per resource instead of the resources',
    24: 'Take 5 coins when you build a guild',
}
POINTS = (0, 2, 5, 10)  # for the tiles a player laid


class BabelRules:
    """The part of :class:`~seven_wonders.engine.rules.game.Game` that runs the tower (inert without tiles)."""

    def _start_tower(self) -> None:
        self.tower: List[Tuple[int, int]] = []  # (seat, tile) in the order they were placed
        self.tower_events: List[Dict[str, object]] = []
        self._laid: List[Tuple[int, int]] = []  # this turn, still face down
        self.tower_spaces = 3 if self.n <= 4 else 4

    @property
    def visible_tiles(self) -> List[int]:
        """The tiles that apply now, oldest first."""
        return [tile for _, tile in self.tower[-self.tower_spaces:]]

    def tile_steps(self, deal: List[List[int]]):
        """Keep one tile, pass the rest to the right, until everyone has three."""
        self.age = 0
        hands = [sorted(tiles) for tiles in deal]
        for player in self.players:
            player.tiles = []
        while len(hands[0]) > 1:
            self.turn = 3 - len(hands[0])
            moves = yield self._ask(DecisionKind.TILE, {i: [Card(str(t), Color.YELLOW) for t in h] for i, h in enumerate(hands)})
            for i, move in moves.items():
                tile = int(move.card.name)
                hands[i].remove(tile)
                self.players[i].tiles.append(tile)
            hands = self._pass(hands, pass_left=False)
            self.tick += 1
        for player, hand in zip(self.players, hands):
            player.tiles = sorted(player.tiles + hand)
        self.decision = DecisionKind.PLAY

    def can_lay(self, i: int, tile: int) -> bool:
        return tile in self.players[i].tiles and self.decision in (
            DecisionKind.PLAY, DecisionKind.LAST_CARD, DecisionKind.RECRUIT)

    def _do_tower(self, i: int, action: Action) -> None:
        player = self.players[i]
        player.tiles.remove(action.stage)
        player.tiles_laid += 1
        self._gain(i, sum(effect.tile_income() for effect in player.iter_effects()))
        self._laid.append((i, action.stage))
        if action.card.color is not Color.WHITE:
            self.discard_pile.append(action.card)

    def _raise_tower(self) -> None:
        """The end of a turn: reveal the tiles laid this turn."""
        if not self._laid:
            return
        placed = sorted(self._laid, key=lambda move: move[1])
        self._laid = []
        self.tower += placed
        self.tower_events.append(dict(tiles=placed))
        for player in self.players:
            player.set_tower(self.visible_tiles)
        self.tick += 1

    # -- prices ------------------------------------------------------------
    def _tile(self, number: int) -> bool:
        return number in self.players[0].tower

    def build_tax(self, card: Card, chained: bool = False) -> int:
        """Coins the tower asks for when this card is built, even for free."""
        taxed = card.color is Color.RED and self._tile(1) or card.color is Color.BLUE and self._tile(6)
        return self.age * (bool(taxed) + bool(chained and self._tile(13)))

    def card_price(self, i: int, card: Card, stage: Optional[int] = None) -> Tuple[Cost, int]:
        """The resources and the coins to the bank for a card that is not free."""
        cost, coins = card.cost, self._coin_cost(i, card, stage) + self.build_tax(card)
        if card.color is Color.BLUE and self._tile(8) or card.color is Color.PURPLE and self._tile(23):
            return Cost(), coins + sum(cost.resources.values())
        if card.color is Color.RED and self._tile(2):
            return Cost(), coins
        return cost, coins

    def stage_tax(self) -> int:
        return self.age * self._tile(16)

    def stage_price(self, stage) -> Tuple[Cost, int]:
        coins = stage.cost.coins + self.stage_tax()
        return (Cost() if self._tile(15) else stage.cost), coins

    def _tower_bonus(self, color, chained: bool) -> int:
        """Coins the tower gives for a card that was just built."""
        return (
            self.age * (color == 'blue' and self._tile(5))
            + self.age * (chained and self._tile(14))
            + 5 * (color == 'purple' and self._tile(24))
        )

    def _victory_value(self, age: int) -> int:
        """The victory token of an Age, 0 if the tower takes it away."""
        if not self._tile(19):
            return self.rules.victory(age)
        return self.rules.victory(age - 1) if age > 1 else 0
