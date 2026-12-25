"""The scripted bots. Each takes a random number generator and plays from what its seat may see."""

from seven_wonders.engine.bots.adaptive import AdaptiveAgent
from seven_wonders.engine.bots.baselines import GreedyAgent, RandomAgent
from seven_wonders.engine.bots.characters import CHARACTERS

BOTS = {
    'random': RandomAgent,
    'greedy': lambda rng: GreedyAgent(),
    'adaptive': lambda rng: AdaptiveAgent(),
    **{name: (lambda rng, weights=weights: AdaptiveAgent(weights)) for name, weights in CHARACTERS.items()},
}
