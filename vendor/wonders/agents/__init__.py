"""The scripted bots. Each takes a random number generator and plays from what its seat may see."""

from wonders.agents.adaptive import AdaptiveAgent
from wonders.agents.baselines import GreedyAgent, RandomAgent

BOTS = {
    'random': RandomAgent,
    'greedy': lambda rng: GreedyAgent(),
    'adaptive': lambda rng: AdaptiveAgent(),
}
