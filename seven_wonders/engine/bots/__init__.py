"""The scripted bots. Each takes a random number generator and plays from what its seat may see."""

from seven_wonders.engine.bots.adaptive import AdaptiveAgent
from seven_wonders.engine.bots.baselines import GreedyAgent, RandomAgent

BOTS = {
    'random': RandomAgent,
    'greedy': lambda rng: GreedyAgent(),
    'adaptive': lambda rng: AdaptiveAgent(),
}
