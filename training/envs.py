"""The C engine as Python environments for training, with a mask of the legal moves.

Tables plays many games at once in numpy arrays, which is the fast way to train. gym_env.py and pettingzoo_env.py wrap
one game in the interfaces that other libraries expect.

A decision is a list of legal moves, which differs every time. An action is the place of a move in that list, and the
mask says how many places are filled. `parts` describes each move by up to six numbers, such as "take Baths" or
"pay 3 coins", so that a network can score a move by adding up its parts. See learn.py.

Needs numpy and a C compiler.
"""
import ctypes
import os
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXPERT = HERE.parent / "seven_wonders/expert.bin"
MODULES = dict(leaders=1, cities=2, wonderpack=4, edifice=8, promos=16, babel=32, armada=64)
MIXED = -1


def library():
    name = "libsevenwonders." + ("dylib" if sys.platform == "darwin" else "so")
    subprocess.run(["make", "-s", "library"], cwd=HERE, check=True)
    lib = ctypes.CDLL(str(HERE / name))
    lib.batch_new.restype = lib.batch_net.restype = ctypes.c_void_p
    lib.batch_new.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint64]
    lib.batch_net.argtypes = [ctypes.c_char_p]
    for name, extra in dict(batch_free=[], batch_net_free=[], batch_look=[ctypes.c_int] + [ctypes.c_void_p] * 3, batch_players=[ctypes.c_int, ctypes.c_void_p],
                            batch_step=[ctypes.c_int] + [ctypes.c_void_p] * 4,
                            batch_think=[ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p],
                            batch_search=[ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint64]).items():
        getattr(lib, name).argtypes = [ctypes.c_void_p, *extra]
    return lib


LIB = library()
_sizes = (ctypes.c_int * 6)()
LIB.batch_sizes(_sizes)
INPUTS, PARTS, PIECES, OPTIONS, SEATS, NO_PART = _sizes


def modules_of(expansions):
    """"all", "base", "mixed" (another mix every game) or a list of names."""
    if isinstance(expansions, str):
        return dict(all=127, base=0, mixed=MIXED)[expansions]
    return sum(MODULES[name] for name in expansions)


class Network:
    """A trained network file, playing in C."""

    def __init__(self, path=EXPERT):
        self.pointer = LIB.batch_net(str(path).encode())
        if not self.pointer:
            raise ValueError(f"{path} is not a network of this version")

    def __del__(self):
        if getattr(self, "pointer", None):
            LIB.batch_net_free(self.pointer)


def save_network(path, *layers):
    """Write a network that the leaderboard accepts, whatever method and library made it.

    `layers` holds (weights, bias) for one or two hidden layers and for the output, as arrays: weights[input, output].
    Between the layers, numbers below 0 become 0 (ReLU). The last layer gives a number for each of the PARTS, and a move
    scores the sum of its parts. PyTorch keeps its weights the other way round, so pass layer.weight.T."""
    layers = [(np.asarray(w, "<f4"), np.asarray(b, "<f4")) for w, b in layers]
    if len(layers) == 2:  # a second hidden layer that changes nothing
        hidden = layers[0][0].shape[1]
        layers.insert(1, (np.eye(hidden, dtype="<f4"), np.zeros(hidden, "<f4")))
    (w1, b1), (w2, b2), (w3, b3) = layers
    hidden = len(b1)
    if [w1.shape, w2.shape, w3.shape, b2.shape, b3.shape] != [(INPUTS, hidden), (hidden, hidden), (hidden, PARTS), (hidden,), (PARTS,)]:
        raise ValueError(f"The layers must go from {INPUTS} numbers to {PARTS}, with hidden layers of the same width.")
    worth = np.zeros(hidden + 1, "<f4")  # how good the position is: only the coach asks for that
    with open(path, "wb") as file:
        file.write(struct.pack("<4i", 0x57374E33, INPUTS, hidden, PARTS))
        for block in (w1, b1, w2, b2, w3.T, b3, worth):
            file.write(np.ascontiguousarray(block).tobytes())


class Tables:
    """`count` games at once. Arrays have the shape (count, 7 seats, ...). A finished game starts again by itself.

    tables = Tables(64)
    while True:
        x, parts, mask = tables.look()           # what each seat sees, and its legal moves
        reward, done = tables.step(choice)       # choice[table, seat]: the place of the move
    """

    def __init__(self, count=64, players=0, expansions="mixed", seed=0, threads=None):
        self.count, self.seed = count, seed
        threads = min(threads or os.cpu_count() or 1, count)
        edges = [count * k // threads for k in range(threads + 1)]
        self.shards = [slice(a, b) for a, b in zip(edges, edges[1:])]
        self.pointers = [LIB.batch_new(s.stop - s.start, players, modules_of(expansions), seed + s.start * 1000003) for s in self.shards]
        self.x = np.zeros((count, SEATS, INPUTS), np.float32)
        self.parts = np.full((count, SEATS, OPTIONS, PIECES), NO_PART, np.uint16)
        self.moves = np.zeros((count, SEATS), np.int32)
        self.reward, self.done = np.zeros((count, SEATS), np.float32), np.zeros(count, np.uint8)
        self.place = np.zeros((count, SEATS), np.int32)
        self.pool = ThreadPoolExecutor(threads)  # C code runs beside Python, so threads use every core
        self.drawn = seed

    def _each(self, name, *arrays, before=()):
        def run(job):
            pointer, s = job
            return getattr(LIB, name)(pointer, s.stop - s.start, *before, *(a[s].ctypes.data for a in arrays))

        return list(self.pool.map(run, zip(self.pointers, self.shards)))

    def look(self):
        """What each seat sees, the parts of its moves, and which moves are legal. A seat without moves has nothing to decide."""
        self._each("batch_look", self.x, self.parts, self.moves)
        return self.x, self.parts, np.arange(OPTIONS) < self.moves[..., None]

    def step(self, choice):
        choice = np.ascontiguousarray(choice, np.int32)
        bad = [k + s.start for k, s in zip(self._each("batch_step", choice, self.reward, self.done, self.place), self.shards) if k >= 0]
        if bad:
            raise ValueError(f"Table {bad[0]} got a move that is not legal.")
        return self.reward, self.done.astype(bool)

    def players(self):
        out = np.zeros(self.count, np.int32)
        self._each("batch_players", out)
        return out

    def think(self, network, best=True):
        """The moves of a trained network for every seat. Call it after look()."""
        choice = np.zeros((self.count, SEATS), np.int32)
        self.drawn += 1
        self._each("batch_think", choice, before=(network.pointer, int(best), self.drawn * 7919))
        return choice

    def search(self, network, table, seat, games=32):
        """The move of one seat after looking ahead with the network."""
        self.drawn += 1
        k = next(i for i, s in enumerate(self.shards) if s.start <= table < s.stop)
        return LIB.batch_search(self.pointers[k], table - self.shards[k].start, network.pointer, seat, games, self.drawn)

    def __del__(self):
        for pointer in getattr(self, "pointers", ()):
            LIB.batch_free(pointer)
