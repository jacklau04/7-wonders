"""The Edifice expansion: one shared project per Age.

Whoever builds a Wonder stage may also pay a project's participation cost, once per Age, and take a
pawn. Taking the last pawn constructs the Edifice and rewards every pawn holder. A project that is
still open at the end of its Age fails, and the players without a pawn suffer its penalty.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from seven_wonders.engine.cards.base import Card
from seven_wonders.engine.cards.edifice import Edifice, Penalty
from seven_wonders.engine.rules.actions import DecisionKind

PAWNS = {2: 2, 3: 2, 4: 3, 5: 3, 6: 4, 7: 5}  # pawns on each project, by number of players
DEBT = {1: 2, 2: 3, 3: 5}  # points lost when a penalty cannot be paid in full, by Age


@dataclass
class Project:
    edifice: Edifice
    pawns: int  # still on the card
    state: str = 'open'  # 'open', 'built' or 'failed'


class EdificeRules:
    """The part of :class:`~seven_wonders.engine.rules.game.Game` that runs the projects (inert without any)."""

    def set_projects(self, edifices: Sequence[Edifice]) -> None:
        self.projects = [Project(e, PAWNS[self.n]) for e in edifices]

    def project(self, age: int) -> Optional[Project]:
        return next((p for p in self.projects if p.edifice.age == age), None)

    def can_join(self, i: int) -> bool:
        """Whether seat ``i`` may join this Age's project with its next Wonder stage."""
        project = self.project(self.age)
        return bool(project and project.state == 'open' and project.pawns and self.age not in self.players[i].joined)

    def _join(self, i: int) -> None:
        project, player = self.project(self.age), self.players[i]
        player.coins -= project.edifice.cost
        player.joined.add(self.age)
        project.pawns = max(0, project.pawns - 1)  # the box covers players who join on the same turn
        self._take_pawn(i, self.age)

    def _take_pawn(self, i: int, age: int) -> None:
        self.players[i].pawns[age] += 1
        project = self.project(age)
        if project and project.state == 'built':
            self._reward(i, project)

    def _reward(self, i: int, project: Project) -> None:
        self.players[i].add_edifice(project.edifice)
        self._activate(i, project.edifice.effects, card=project.edifice.name)

    def _finish_projects(self) -> None:
        for project in self.projects:
            if project.state == 'open' and not project.pawns:
                project.state = 'built'
                age = project.edifice.age
                holders = [i for i, p in enumerate(self.players) for _ in range(p.pawns[age])]
                self.edifice_events.append(dict(kind='built', age=age, name=project.edifice.name, seats=holders))
                for i in holders:
                    self._reward(i, project)

    def _edifice_steps(self, age: int):
        """The end of an Age, before the military conflicts: an unfinished project fails."""
        project = self.project(age)
        if project is None or project.state != 'open':
            return
        project.state = 'failed'
        penalty, penalties = project.edifice.penalty, []
        self.edifice_events.append(dict(kind='failed', age=age, name=project.edifice.name, penalties=penalties))
        choices: Dict[int, List[Card]] = {}
        for i, player in enumerate(self.players):
            if player.pawns[age]:
                continue
            options = penalty.options(player)
            if len(options) > 1:
                choices[i] = options
            elif options:
                penalties.append(dict(seat=i, **self._suffer(i, penalty, options[0])))
            else:
                player.edifice_debt.append(DEBT[age])
                penalties.append(dict(seat=i, debt=DEBT[age]))
        self.tick += 1
        if choices:
            moves = yield self._ask(DecisionKind.PENALTY, choices)
            for i, move in moves.items():
                self._suffer(i, penalty, move.card)
            self.tick += 1
        self.decision = DecisionKind.PLAY

    def _suffer(self, i: int, penalty: Penalty, choice: Card) -> Dict[str, object]:
        player = self.players[i]
        if penalty.color is not None:
            player.remove_card(choice)
            self.discard_pile.append(choice)
            return dict(card=choice.name)
        if penalty.coins:
            player.coins -= penalty.coins
            return dict(coins=penalty.coins)
        tokens = [int(v) for v in choice.name.split('+')]
        for value in tokens:
            player.tokens.remove(value)
        return dict(tokens=tokens)
