"""One seat as a Gymnasium environment. Needs gymnasium and numpy."""
import gymnasium as gym
import numpy as np

import envs


class Seat(gym.Env):
    """You play one seat. The reward comes at the end: about 1 for a win and -1 for the last place."""

    metadata = {"render_modes": []}

    def __init__(self, players=0, expansions="mixed", opponents=envs.EXPERT, seed=0):
        self.setup = dict(players=players, expansions=expansions, threads=1)
        self.others = envs.Network(opponents) if opponents else None
        self.observation_space = gym.spaces.Dict(
            seen=gym.spaces.Box(-np.inf, np.inf, (envs.INPUTS,), np.float32),
            parts=gym.spaces.Box(0, envs.PARTS, (envs.OPTIONS, envs.PIECES), np.uint16),
            action_mask=gym.spaces.MultiBinary(envs.OPTIONS),
        )
        self.action_space = gym.spaces.Discrete(envs.OPTIONS)
        self.tables, self.start_seed = None, seed

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        if self.tables is None or seed is not None:
            self.tables = envs.Tables(1, seed=self.start_seed if seed is None else seed, **self.setup)
        self.seat = int(self.np_random.integers(self.tables.players()[0]))
        return self._wait()[0], {}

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
        if self.others:
            return self.tables.think(self.others, best=False)
        return (self.np_random.random((1, envs.SEATS)) * self.tables.moves).astype(np.int32)

    def step(self, action):
        choice = self._answers()
        choice[0, self.seat] = action
        rewards, over = self.tables.step(choice)
        if over[0]:  # the next game already waits, for reset()
            seen = self._blank()
            return seen, float(rewards[0, self.seat]), True, False, dict(place=int(self.tables.place[0, self.seat]))
        seen, reward, done = self._wait()
        info = dict(place=int(self.tables.place[0, self.seat])) if done else {}
        return (self._blank() if done else seen), reward, done, False, info

    def _blank(self):
        return dict(seen=np.zeros(envs.INPUTS, np.float32), parts=np.full((envs.OPTIONS, envs.PIECES), envs.NO_PART, np.uint16), action_mask=np.zeros(envs.OPTIONS, np.int8))
