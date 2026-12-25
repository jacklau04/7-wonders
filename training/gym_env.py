"""One seat as a Gymnasium environment. Needs gymnasium and numpy.

    import gymnasium, gym_env
    env = gymnasium.make("SevenWonders-v0", players=4, opponents=["my.net", gym_env.EXPERT])
"""
import gymnasium as gym
import numpy as np

import envs
from envs import EXPERT


SEEN = gym.spaces.Dict(
    seen=gym.spaces.Box(-np.inf, np.inf, (envs.INPUTS,), np.float32),
    parts=gym.spaces.Box(0, envs.PARTS, (envs.OPTIONS, envs.PIECES), np.uint16),
    action_mask=gym.spaces.MultiBinary(envs.OPTIONS),
)
MOVES = gym.spaces.Discrete(envs.OPTIONS)


def blank():
    """What a seat sees when it has nothing to decide."""
    return dict(seen=np.zeros(envs.INPUTS, np.float32), parts=np.full((envs.OPTIONS, envs.PIECES), envs.NO_PART, np.uint16), action_mask=np.zeros(envs.OPTIONS, np.int8))


class Seat(gym.Env):
    """You play one seat. The reward comes at the end: about 1 for a win and -1 for the last place.

    opponents: a network file, or a list of which every other seat gets one for each game. None plays at random.
    reward: your own function of (place, players), where place 0 is the winner.
    `info["valid_actions"]` lists the legal actions, and `action_mask` marks the same ones.
    """

    metadata = {"render_modes": []}

    def __init__(self, players=0, expansions="mixed", opponents=EXPERT, reward=None, seed=0):
        self.setup = dict(players=players, expansions=expansions, threads=1)
        files = opponents if isinstance(opponents, (list, tuple)) else [opponents] if opponents else []
        self.networks, self.reward = [envs.Network(f) for f in files], reward
        self.observation_space, self.action_space = SEEN, MOVES
        self.tables, self.start_seed = None, seed

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        if self.tables is None or seed is not None:
            self.tables = envs.Tables(1, seed=self.start_seed if seed is None else seed, **self.setup)
        self.players = int(self.tables.players()[0])
        self.seat = int(self.np_random.integers(self.players))
        if self.networks:
            self.plays = self.np_random.integers(len(self.networks), size=envs.SEATS)
        seen = self._wait()[0]
        return seen, self._valid(seen)

    def _valid(self, seen):
        return dict(valid_actions=np.flatnonzero(seen["action_mask"]))

    def _wait(self):
        """Let the others play until it is your turn or the game is over."""
        reward, done = 0.0, False
        while True:
            x, parts, mask = self.tables.look()
            if done or mask[0, self.seat].any():
                break
            rewards, over = self.tables.step(self._answers())
            reward, done = float(rewards[0, self.seat]), bool(over[0])
        here = 0, self.seat
        return dict(seen=x[here].copy(), parts=parts[here].copy(), action_mask=mask[here].astype(np.int8)), reward, done

    def _answers(self):
        if self.networks:
            choice = np.zeros((1, envs.SEATS), np.int32)
            for k in set(self.plays.tolist()):
                mine = self.plays == k
                choice[0, mine] = self.tables.think(self.networks[k], best=False)[0, mine]
            return choice
        return (self.np_random.random((1, envs.SEATS)) * self.tables.moves).astype(np.int32)

    def step(self, action):
        choice = self._answers()
        choice[0, self.seat] = action
        rewards, over = self.tables.step(choice)
        if over[0]:  # the next game already waits, for reset()
            return self._end(float(rewards[0, self.seat]))
        seen, reward, done = self._wait()
        return self._end(reward) if done else (seen, reward, False, False, self._valid(seen))

    def _end(self, reward):
        place = int(self.tables.place[0, self.seat])
        if self.reward:
            reward = float(self.reward(place, self.players))
        return blank(), reward, True, False, dict(place=place, valid_actions=np.arange(0))


gym.register("SevenWonders-v0", entry_point=Seat)
