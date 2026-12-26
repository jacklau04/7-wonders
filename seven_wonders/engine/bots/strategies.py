"""Characterful strategy agents for varied self-play and as opponents.

All read only the :class:`~seven_wonders.engine.rules.observation.Observation`, so they respect
partial observability (opponents' hands are hidden; their tableaus are public).

* :class:`OpportunistAgent` — commits to a focus, then switches to a fresh one every
  few turns.
* :class:`BlockerAgent` — denies the neighbor who will receive this hand the card
  they most want, by taking it (building) or trashing it (discarding).
* :class:`TableAgent` — builds the best affordable card by a fixed value lookup table.
* :class:`BalancedAgent` — builds toward an even spread of card colors.
"""

from __future__ import annotations


from seven_wonders.engine.rules.observation import CardView, CityView

def _num(value: object) -> float:
    """Effect-summary values are loosely typed; read numbers safely."""
    return float(value) if isinstance(value, (int, float)) else 0.0


def _appeal_to(card: CardView, neighbor: CityView) -> float:
    """Rough estimate of how much ``neighbor`` would want ``card`` (for denial)."""
    appeal = float(neighbor.cards_by_color.get(card.color, 0))  # fits their current focus
    for e in card.effects:
        appeal += _num(e.get('victory_points')) * 0.5
        appeal += _num(e.get('shields')) * 1.5  # escalates a military neighbor
        if e.get('science'):
            appeal += 3.0 + sum(neighbor.science.values())  # science compounds hard
        if e.get('science_wild'):
            appeal += 3.0
    return appeal
