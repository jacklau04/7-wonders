"""A whole training program to start your own from. It needs only numpy and a C compiler.

    python3 starter.py my.net --minutes 5

The method is simple on purpose: play against yourself, then make the winners' moves more likely. Replace it with any
method you like. Only two things must stay: what the network sees, and the file that save_network writes.
"""
import argparse
import time

import numpy as np

import envs


class Network:
    """One hidden layer. It gives a number to every part of a move, and a move scores the sum of its parts."""

    def __init__(self, hidden=128, seed=0):
        rng = np.random.default_rng(seed)
        self.w1, self.b1 = rng.normal(0, 0.05, (envs.INPUTS, hidden)).astype("f4"), np.zeros(hidden, "f4")
        self.w2, self.b2 = np.zeros((hidden, envs.PARTS), "f4"), np.zeros(envs.PARTS, "f4")
        self.numbers = [self.w1, self.b1, self.w2, self.b2]
        self.speed = [np.zeros_like(n) for n in self.numbers]
        self.size = [np.zeros_like(n) for n in self.numbers]
        self.steps = 0

    def chances(self, seen, parts, legal):
        """How likely it plays each move. seen: (decisions, INPUTS), parts: (decisions, moves, 6), legal: (decisions, moves)."""
        hidden = np.maximum(seen @ self.w1 + self.b1, 0)
        worth = hidden @ self.w2 + self.b2
        worth[:, envs.NO_PART] = 0
        scores = np.take_along_axis(worth, parts.reshape(len(parts), -1), 1).reshape(parts.shape).sum(2)
        scores = np.where(legal, scores, -1e9)
        chance = np.exp(scores - scores.max(1, keepdims=True))
        return hidden, chance / chance.sum(1, keepdims=True)

    def learn(self, seen, parts, legal, played, weight, rate=1e-3):
        """Make the played moves more likely where weight is above 0, and less likely where it is below."""
        hidden, chance = self.chances(seen, parts, legal)
        push = -chance
        push[np.arange(len(played)), played] += 1
        push *= weight[:, None] / len(played)
        at_parts = np.zeros((len(seen), envs.PARTS), "f4")
        rows = np.repeat(np.arange(len(seen)), parts.shape[1] * parts.shape[2])
        np.add.at(at_parts, (rows, parts.reshape(-1)), np.repeat(push.reshape(-1), parts.shape[2]))
        at_parts[:, envs.NO_PART] = 0
        at_hidden = (at_parts @ self.w2.T) * (hidden > 0)
        self.steps += 1
        slopes = [seen.T @ at_hidden, at_hidden.sum(0), hidden.T @ at_parts, at_parts.sum(0)]
        for number, slope, speed, size in zip(self.numbers, slopes, self.speed, self.size):  # Adam
            speed += 0.1 * (slope - speed)
            size += 0.001 * (slope**2 - size)
            number += rate * (speed / (1 - 0.9**self.steps)) / (np.sqrt(size / (1 - 0.999**self.steps)) + 1e-8)

    def save(self, path):
        envs.save_network(path, (self.w1, self.b1), (self.w2, self.b2))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file")
    parser.add_argument("--minutes", type=float, default=5)
    args = parser.parse_args()
    rng, net, tables = np.random.default_rng(), Network(), envs.Tables(128)
    waiting, lessons, games = {}, [], 0  # decisions of games that still run, and those that are ready to learn from
    end = told = time.time()
    end += 60 * args.minutes
    while time.time() < end:
        # 1. Every seat of 128 tables decides.
        seen, parts, legal = tables.look()
        table, seat = np.nonzero(tables.moves > 0)
        most = tables.moves.max()
        seen, parts, legal = seen[table, seat], parts[table, seat, :most].astype(int), legal[table, seat, :most]
        _, chance = net.chances(seen, parts, legal)
        played = (chance.cumsum(1) > rng.random((len(chance), 1)) * 0.9999).argmax(1)
        for k, place in enumerate(zip(table, seat)):
            waiting.setdefault(place, []).append((seen[k], parts[k], legal[k], played[k]))
        choice = np.zeros((tables.count, envs.SEATS), int)
        choice[table, seat] = played
        # 2. When a game is over, its result says how good all of its moves were: about 1 for the winner, -1 for the last.
        reward, over = tables.step(choice)
        for t in np.flatnonzero(over):
            games += 1
            for s in range(envs.SEATS):
                lessons += [(*decision, reward[t, s]) for decision in waiting.pop((t, s), [])]
        # 3. Learn from what was played.
        if len(lessons) >= 4096:
            widest = max(len(row[2]) for row in lessons)
            seen = np.array([row[0] for row in lessons])
            parts = np.array([np.pad(row[1], ((0, widest - len(row[1])), (0, 0)), constant_values=envs.NO_PART) for row in lessons])
            legal = np.array([np.pad(row[2], (0, widest - len(row[2]))) for row in lessons])
            net.learn(seen, parts, legal, np.array([row[3] for row in lessons]), np.array([row[4] for row in lessons], "f4"))
            lessons = []
        if time.time() - told > 10:
            told = time.time()
            net.save(args.file)
            print(f"{games} games", flush=True)
    net.save(args.file)
    print(f"Saved {args.file} after {games} games.")


if __name__ == "__main__":
    main()
