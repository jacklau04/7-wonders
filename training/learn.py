"""Train a network in PyTorch: first by copying a teacher, then by playing against itself.

    python3 learn.py my.net --imitate 3 --minutes 20
    python3 match.py my.net 200          # play it against the bots of the site

train.c does the second part much faster. This file is the one to read and change when you want to try an idea.
It saves the same file format, so its networks also play in C and on the site.

Needs torch and numpy.
"""
import argparse
import copy
import random
import struct
import time

import numpy as np
import torch
from torch import nn

import envs

MAGIC = 0x57374E33


class Net(nn.Module):
    """Two hidden layers. A move scores the sum of its parts, and `value` says how well the seat is doing."""

    def __init__(self, hidden=256):
        super().__init__()
        self.first, self.second = nn.Linear(envs.INPUTS, hidden), nn.Linear(hidden, hidden)
        self.parts, self.value = nn.Linear(hidden, envs.PARTS), nn.Linear(hidden, 1)
        nn.init.normal_(self.parts.weight, std=0.01 / hidden**0.5)

    def forward(self, x, parts, mask):
        h = torch.relu(self.second(torch.relu(self.first(x))))
        worth = self.parts(h)
        worth = torch.cat([worth[:, : envs.NO_PART], torch.zeros_like(worth[:, :1]), worth[:, envs.NO_PART + 1 :]], 1)
        scores = worth.gather(1, parts.flatten(1)).view(parts.shape).sum(-1)
        return scores.masked_fill(~mask, -1e9), self.value(h).squeeze(-1)

    def blocks(self):
        """The weights in the order of the file."""
        return [self.first.weight.T, self.first.bias, self.second.weight.T, self.second.bias, self.parts.weight, self.parts.bias, self.value.weight, self.value.bias]

    def save(self, path):
        with open(path, "wb") as f:
            f.write(struct.pack("<4i", MAGIC, envs.INPUTS, self.first.out_features, envs.PARTS))
            for block in self.blocks():
                f.write(block.detach().contiguous().numpy().astype("<f4").tobytes())

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            magic, inputs, hidden, parts = struct.unpack("<4i", f.read(16))
            if (magic, inputs, parts) != (MAGIC, envs.INPUTS, envs.PARTS):
                raise ValueError(f"{path} is not a network of this version")
            net, numbers = cls(hidden), np.frombuffer(f.read(), "<f4").copy()
        at = 0
        with torch.no_grad():
            for block in net.blocks():
                block.copy_(torch.from_numpy(numbers[at : at + block.numel()]).view(block.shape))
                at += block.numel()
        return net


def rows(tables):
    """Every decision with a real choice, as tensors, and where each one belongs."""
    x, parts, mask = tables.look()
    where = np.nonzero(tables.moves > 1)
    most = max(int(tables.moves.max()), 1)  # no need to carry empty places along
    return where, [torch.from_numpy(a) for a in (x[where], parts[where][:, :most].astype(np.int64), mask[where][:, :most])]


def pad(batches):
    """Batches with a different number of moves, as one."""
    most = max(b[1].shape[1] for b in batches)
    x = torch.cat([b[0] for b in batches])
    parts = torch.cat([nn.functional.pad(b[1], (0, 0, 0, most - b[1].shape[1]), value=envs.NO_PART) for b in batches])
    mask = torch.cat([nn.functional.pad(b[2], (0, most - b[2].shape[1])) for b in batches])
    return x, parts, mask


def imitate(net, teacher, tables, minutes, rate=1e-3):
    """Imitation learning: guess what the teacher plays, at tables where the teacher plays every seat."""
    adam, end, told = torch.optim.Adam(net.parameters(), rate), time.time() + 60 * minutes, 0
    while time.time() < end:
        batches, answers = [], []
        while sum(map(len, answers)) < 4096:
            where, row = rows(tables)
            choice = tables.think(teacher, best=False)
            batches.append(row), answers.append(torch.from_numpy(choice[where]).long())
            tables.step(choice)
        scores, _ = net(*pad(batches))
        answer = torch.cat(answers)
        loss = nn.functional.cross_entropy(scores, answer)
        adam.zero_grad(), loss.backward(), adam.step()
        if time.time() - told > 10:
            told = time.time()
            print(f"copying: loss {loss.item():.3f}, the same move {(scores.argmax(1) == answer).float().mean():.0%}", flush=True)


def self_play(net, league, tables, steps):
    """Play every seat. At a quarter of the tables some seats belong to an earlier self from the league, and teach nothing."""
    old = random.choice(league)
    earlier = np.zeros((tables.count, envs.SEATS), bool)
    earlier[::4] = np.random.random(earlier[::4].shape) < 0.5
    open_, lessons = {}, []
    for _ in range(steps):
        where, row = rows(tables)
        mine = torch.from_numpy(~earlier[where])
        with torch.no_grad():
            scores, value = net(*row)
            if not mine.all():
                scores[~mine] = old(*(r[~mine] for r in row))[0]
            chance = torch.log_softmax(scores, 1)
            pick = torch.multinomial(chance.exp(), 1).squeeze(1)
        choice = np.zeros((tables.count, envs.SEATS), np.int32)
        choice[where] = pick.numpy()
        said = chance.gather(1, pick[:, None]).squeeze(1)
        for k, (table, seat) in enumerate(zip(*where)):
            if mine[k]:
                open_.setdefault((table, seat), []).append([row[0][k], row[1][k], row[2][k], pick[k], said[k], value[k].item()])
        reward, done = tables.step(choice)
        for table in np.flatnonzero(done):
            for seat in range(envs.SEATS):
                gain, after = 0.0, float(reward[table, seat])
                for step in reversed(open_.pop((table, seat), [])):  # how much better than expected each move turned out
                    gain = after - step[5] + 0.97 * gain
                    after = step[5]
                    lessons.append(step + [gain])
    return lessons  # games that are not over yet count for nothing


def learn(net, adam, lessons, epochs=2, size=4096, clip=0.2, entropy=0.01):
    """Proximal policy optimization (PPO): make the moves that went better than expected more likely, in small steps."""
    gains = torch.tensor([s[6] for s in lessons])
    mean, spread = gains.mean(), gains.std() + 1e-6
    for _ in range(epochs):
        random.shuffle(lessons)
        for k in range(0, len(lessons), size):
            some = lessons[k : k + size]
            scores, value = net(*pad([[t[None] for t in s[:3]] for s in some]))
            pick, said = torch.stack([s[3] for s in some]), torch.stack([s[4] for s in some])
            before, gain = torch.tensor([s[5] for s in some]), torch.tensor([s[6] for s in some])
            chance = torch.log_softmax(scores, 1)
            ratio = (chance.gather(1, pick[:, None]).squeeze(1) - said).exp()
            good = (gain - mean) / spread
            loss = -torch.min(good * ratio, good * ratio.clamp(1 - clip, 1 + clip)).mean()
            loss = loss + 0.5 * (value - before - gain).pow(2).mean() + entropy * (chance.exp() * chance.clamp_min(-20)).sum(1).mean()
            adam.zero_grad(), loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 0.5)
            adam.step()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("file", help="the network to make, or to continue from")
    parser.add_argument("--minutes", type=float, default=20, help="of self-play")
    parser.add_argument("--imitate", type=float, default=0, metavar="MINUTES", help="first copy the teacher")
    parser.add_argument("--teacher", default=str(envs.EXPERT))
    parser.add_argument("--expansions", default="mixed", help='"mixed", "all", "base", or names such as leaders,cities')
    parser.add_argument("--tables", type=int, default=128)
    parser.add_argument("--hidden", type=int, default=256)
    parser.add_argument("--rate", type=float, default=3e-4)
    args = parser.parse_args()
    expansions = args.expansions if args.expansions in ("mixed", "all", "base") else args.expansions.split(",")
    tables = envs.Tables(args.tables, expansions=expansions, seed=random.randrange(2**32))
    try:
        net = Net.load(args.file)
    except FileNotFoundError:
        net = Net(args.hidden)
    if args.imitate:
        imitate(net, envs.Network(args.teacher), tables, args.imitate)
        net.save(args.file)
    adam, league = torch.optim.Adam(net.parameters(), args.rate, eps=1e-5), [copy.deepcopy(net)]
    start, turn = time.time(), 0
    while time.time() - start < 60 * args.minutes:
        lessons = self_play(net, league, tables, 120)
        learn(net, adam, lessons)
        turn += 1
        if turn % 10 == 0:
            league = (league + [copy.deepcopy(net)])[-12:]
        net.save(args.file)
        print(f"{(time.time() - start) / 60:5.1f} min  round {turn}: {len(lessons)} decisions", flush=True)
    net.save(args.file)
    print(f"Saved {args.file}")


if __name__ == "__main__":
    main()
