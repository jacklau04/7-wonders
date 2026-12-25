"""Every seat as a PettingZoo parallel environment. Needs pettingzoo and numpy."""
import numpy as np
from gymnasium import spaces
from pettingzoo import ParallelEnv

import envs


class AllSeats(ParallelEnv):
    """You play every seat. A seat that has nothing to decide has only move 0, which does nothing."""

    metadata = {"name": "seven_wonders_v0", "render_modes": []}

    def __init__(self, players=3, expansions="mixed", seed=0):
        self.setup, self.start_seed, self.tables = dict(players=players, expansions=expansions, threads=1), seed, None
        self.possible_agents = [f"seat_{i}" for i in range(players)]
        self.agents = []
        self.spaces = spaces.Dict(
            seen=spaces.Box(-np.inf, np.inf, (envs.INPUTS,), np.float32),
            parts=spaces.Box(0, envs.PARTS, (envs.OPTIONS, envs.PIECES), np.uint16),
            action_mask=spaces.MultiBinary(envs.OPTIONS),
        )
        self.moves_space = spaces.Discrete(envs.OPTIONS)

    def observation_space(self, agent):
        return self.spaces

    def action_space(self, agent):
        return self.moves_space

    def _look(self):
        x, parts, mask = self.tables.look()
        self.waiting = ~mask[0].any(-1)
        mask[0, self.waiting, 0] = True
        blank = np.full((envs.OPTIONS, envs.PIECES), envs.NO_PART, np.uint16)
        return {
            agent: dict(
                seen=np.zeros(envs.INPUTS, np.float32) if self.waiting[i] else x[0, i].copy(),
                parts=blank.copy() if self.waiting[i] else parts[0, i].copy(),
                action_mask=mask[0, i].astype(np.int8),
            )
            for i, agent in enumerate(self.possible_agents)
        }

    def reset(self, seed=None, options=None):
        if self.tables is None or seed is not None:
            self.tables = envs.Tables(1, seed=self.start_seed if seed is None else seed, **self.setup)
        self.agents = list(self.possible_agents)
        return self._look(), {agent: {} for agent in self.agents}

    def step(self, actions):
        choice = np.zeros((1, envs.SEATS), np.int32)
        for i, agent in enumerate(self.possible_agents):
            choice[0, i] = actions[agent]
        rewards, over = self.tables.step(choice)
        agents, done = self.agents, bool(over[0])
        seen = self._look()
        if done:
            self.agents = []
        return (
            seen,
            {a: float(rewards[0, i]) for i, a in enumerate(agents)},
            dict.fromkeys(agents, done),
            dict.fromkeys(agents, False),
            {a: dict(place=int(self.tables.place[0, i])) if done else {} for i, a in enumerate(agents)},
        )
