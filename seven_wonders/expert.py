"""The network trained in training/, in plain Python: the Expert bot and the coach, with every expansion.

`look` and `parts` must read the online game exactly as training/src/network.c reads the C game.
tests/test_native.py compares the two at every decision.
"""
import struct
from math import exp, log
from array import array
from functools import lru_cache
from operator import mul
from pathlib import Path

from seven_wonders.engine.cards.content import read_expansion
from seven_wonders.engine.rules.actions import Action, ActionKind
from seven_wonders.engine.rules.armada import SHIPYARDS, TRACKS

WEIGHTS = Path(__file__).with_name("expert.bin")
MODULES = ["leaders", "cities", "wonderpack", "edifice", "promos", "babel", "armada"]
RESOURCES = ["wood", "stone", "bricks", "ore", "glass", "linen", "paper"]
COLORS = ["brown", "grey", "blue", "yellow", "red", "green", "purple", "black", "white"]
SCIENCE = ["tablet", "gear", "compass"]
OLYMPIA = ["first-color", "first", "last"]
STATES = ["open", "built", "failed"]
STAGES_SEEN = 8

# The order of these lists is part of what the network learned.
BUILD, FREE, STAGE, SELL, LAY, SKIP, PICK = range(7)
JOIN, SAIL, FREEZE = 1, 2, 4
DECISIONS = ["draft", "tile", "recruit", "play", "last_card", "discard_build", "leader_build", "copy_leader", "entomb_leader", "loss",
             "victory", "penalty", "fleet", "island", "war", "naval", "give", "take", "stage"]


@lru_cache(1)
def lists():
    """The place of every card, board, island and project in the network's lists."""
    data = [read_expansion(m) for m in ["base", *MODULES]]

    def order(key):
        return {n: k for k, n in enumerate(dict.fromkeys(item["name"] for d in data for item in d.get(key, ())))}

    return tuple(order(key) for key in ("cards", "wonders", "islands", "edifices"))


# ---- the moves, as the C rules write them: (kind, card or pick, option, flags) -> (action, price) ----
NO_PRICE = (0, 0, 0, 0, 0, 0)


def price(pay, bank=0):
    """All coins, then those for the left and right neighbor, the two players beyond, and how many sellers asked nothing."""
    return bank + pay.total, pay.left, pay.right, *pay.far, len(pay.free_sides)


def question(game):
    kind = game.decision.value
    return game.question if kind == "choice" else kind


def pick_code(ask, name):
    if ask == "fleet":
        return TRACKS.index(name)
    if ask == "island":
        return lists()[2][name]
    if ask in ("war", "naval"):
        return int(name in ("twice", "stay"))
    if ask in ("tile", "loss", "victory", "stage"):
        return int(name)
    cards = lists()[0]
    return cards[name] if name in cards else int(name.replace("+", ""))


def legal_moves(game, seat, cards):
    """Every legal move of a seat, each at its cheapest price."""
    ask, moves = question(game), {}
    if ask not in ("recruit", "play", "last_card", "discard_build", "leader_build"):
        for action in game.legal_actions(seat, cards):
            name = action.card.name
            moves[(SKIP, 0, 0, 0) if ask == "stage" and name == "none" else (PICK, pick_code(ask, name), 0, 0)] = action, NO_PRICE
        return moves
    index, player = lists()[0], game.players[seat]
    stages = range(len(game.stage_options(seat)))
    may_sail = player.shipyard is not None and ask in ("play", "last_card", "recruit")

    def sail(kind, option, move):
        bank, ways = game.sail_options(seat, move) if may_sail else (0, [])
        if ways:
            moves[kind, index[move.card.name], option, SAIL] = move, price(ways[0], bank)

    for action in game.legal_actions(seat, cards):
        if action.kind is ActionKind.SKIP:
            moves[SKIP, 0, 0, 0] = action, NO_PRICE
            continue
        card, k = action.card, index[action.card.name]
        if action.kind is ActionKind.BUILD and card.pays_stage:
            for option in stages:
                if paid := game._card_payment(seat, card, option):
                    moves[BUILD, k, option, 0] = action.staged(option), price(paid[1], paid[0])
        elif action.kind is ActionKind.BUILD:
            bank, pay = game._card_payment(seat, card)
            moves[BUILD, k, 0, 0] = action, price(pay, bank)
            sail(BUILD, 0, action.sailing())
        elif action.kind is ActionKind.FREE:
            moves[FREE, k, 0, 0] = action, (game.build_tax(card), 0, 0, 0, 0, 0)
            sail(FREE, 0, action.sailing())
        elif action.kind is ActionKind.WONDER:
            for option in stages:
                if not (paid := game._stage_payment(seat, option)):
                    continue
                move, cost = action.staged(option), price(paid[3], paid[2])
                moves[STAGE, k, option, 0] = move, cost
                if game.payment_options(seat, move.joining()):
                    moves[STAGE, k, option, JOIN] = move.joining(), cost
                sail(STAGE, option, move.sailing())
        else:
            moves[SELL, k, 0, 0] = action, NO_PRICE
            if may_sail and player.fleets["yellow"] < 6:
                moves[SELL, k, 0, SAIL] = action.sailing(), NO_PRICE
    for card in {c.name: c for c in cards}.values():
        for tile in player.tiles:
            if game.can_lay(seat, tile):
                moves[LAY, index[card.name], tile, 0] = Action.tower(card, tile), NO_PRICE
    if game.can_freeze(seat):
        moves.update({(*m[:3], m[3] | FREEZE): (a.freezing(), p) for m, (a, p) in list(moves.items())})
    return moves


# ---- what the network sees ----
def one_of(size, *places):
    return [int(k in places) for k in range(size)]


def city(game, i, score):
    p, counts = game.players[i], game.players[i].science()
    science, colors = {s.value: n for s, n in counts.items()}, [c.color.value for c in p.cards]
    x = [score / 30, min(p.coins, 60) / 10, p.shields() / 5, sum(t for t in p.tokens if t > 0) / 10, sum(t < 0 for t in p.tokens) / 3]
    x += [science.get(s, 0) / 3 for s in SCIENCE]
    x += [p.science_wilds(), p.wonder_stages_built / 3, (len(p.slots) - p.wonder_stages_built) / 3]
    x += [colors.count(c) / 4 for c in COLORS]
    for slots in (p.production_slots() + p.private_production_slots(), p.tradeable_slots()):
        made = [r.value for slot in slots for r in slot]
        x += [min(made.count(r), 6) / 2 for r in RESOURCES]
    boards = lists()[1]
    x += one_of(2 * len(boards), 2 * boards[p.wonder.name] + (p.wonder.side == "B"))
    powers = {getattr(e, "power", "") for e in p.iter_effects()}
    x += [int(power in powers) for power in OLYMPIA]
    x += [int(p.plays_last_card()), int(p.free_builds_left > 0), p.debt / 5, p.diplomacy, p.naval() / 5]
    x += [p.fleets[track] / 6 for track in TRACKS]
    x += [len(p.islands) / 3, p.tiles_laid / 3, len(p.tiles) / 3, (0 if game.decision.value == "draft" else len(p.leaders_hand)) / 4]
    return x + [p.pawns[age] for age in (1, 2, 3)] + [sum(p.naval_tokens) / 10]


def look(game, seat, moves):
    """What this seat may know, as numbers. No other hand and no hidden card is read."""
    n, players, me = game.n, game.players, game.players[seat]
    cards, _boards, islands, projects = lists()
    scores = [game.score(i).total for i in range(n)]
    x = []
    for i in (seat, (seat + 1) % n, (seat - 1) % n):
        x += city(game, i, scores[i])
    for k in range(2, 6):
        if k > n - 2:
            x += [0] * 9
            continue
        i = (seat + k) % n
        p = players[i]
        x += [1, scores[i] / 30, min(p.coins, 60) / 10, p.shields() / 5, p.wonder_stages_built / 3, sum(p.science().values()) / 6,
              p.naval() / 5, p.fleets["yellow"] / 6, int(game.teams and i == seat ^ 1)]
    own, hand, can, cost = ([0] * len(cards) for _ in range(4))
    stages = [0] * (2 * STAGES_SEEN)
    for card in me.cards:
        own[cards[card.name]] = 1
    for card in me.leaders_hand:
        hand[cards[card.name]] = 0.5
    for (kind, c, option, flags), (_action, paid) in moves.items():
        if kind >= SKIP or flags:
            continue
        hand[c] = 1
        if kind == BUILD:
            cost[c] = min(cost[c], paid[0] / 5) if can[c] else paid[0] / 5
        if kind in (BUILD, FREE):
            can[c] = 1
        if kind == STAGE and option < STAGES_SEEN:
            stages[2 * option:2 * option + 2] = 1, paid[0] / 5
    x += own + hand + can + cost + stages
    x += one_of(19, DECISIONS.index(question(game))) + one_of(3, game.age - 1) + one_of(8, game.turn) + one_of(5, n - 3)
    x += [int(m in game.expansions) for m in MODULES]
    x += [int(game.teams), int(game.teams and not seat & 1), (game.losses.get(seat, 0) if game.decision.value == "loss" else 0) / 10]
    x += one_of(25, *(game.visible_tiles)) + one_of(25, *me.tiles) + one_of(len(islands), *(islands[c.name] for c in me.islands))
    x += one_of(len(projects), *(projects[p.edifice.name] for p in game.projects))
    for p in game.projects:
        x += one_of(3, STATES.index(p.state)) + [p.pawns / 5]
    x += [0] * (4 * (3 - len(game.projects)))
    x += one_of(7, SHIPYARDS.index(me.shipyard)) if me.shipyard in SHIPYARDS else [0] * 7
    return x + [int(game.age in me.joined)]


# ---- the parts of a move, see network.h ----
def starts():
    cards, _boards, islands, _projects = lists()
    sizes = dict(take=len(cards), give=len(cards), action=56, choice=16, tile_laid=25, tile_kept=25, sails=4, fleet=4, island=len(islands),
                 cost=16, pays=4, loss=16, victory=16, war=2, naval=2)
    at, out = 0, {}
    for name, size in sizes.items():
        out[name], at = at, at + size
    return out


PICKS = dict(draft="take", copy_leader="take", take="take", entomb_leader="give", give="give", tile="tile_kept", stage="choice")


def parts(game, seat, move, paid, at):
    kind, card, option, flags = move
    out = [at["action"] + kind * 8 + flags]
    if kind == PICK:
        ask = question(game)
        if ask == "loss":
            card = min(card, 15)
        elif ask == "victory":
            card //= 2
        elif ask == "penalty":
            if game.project(game.age).edifice.penalty.color is not None:
                return [*out, at["give"] + card]
            return [*out, at["victory"] + 4 + card // 10 // 2 * 3 + card % 10 // 2]
        return [*out, at[PICKS.get(ask, ask)] + card]
    if kind == SKIP:
        return out
    out.append(at["take" if kind in (BUILD, FREE) else "give"] + card)
    out.append(at["tile_laid"] + option if kind == LAY else at["cost"] + min(paid[0], 15))
    if kind == STAGE:
        out.append(at["choice"] + option)
    if paid[1] or paid[2]:
        out.append(at["pays"] + (paid[1] > 0) + 2 * (paid[2] > 0))
    if flags & SAIL and kind != STAGE:
        out.append(at["sails"] + (1 if kind == SELL else TRACKS.index(card_color(card))))
    return out


@lru_cache(1)
def colors_of_cards():
    colors = {}
    for module in ["base", *MODULES]:
        for card in read_expansion(module).get("cards", ()):
            colors.setdefault(card["name"], card["color"])
    return list(colors.values())


def card_color(card):
    return colors_of_cards()[card]


class Network:
    def __init__(self, path=WEIGHTS):
        data = Path(path).read_bytes()
        magic, inputs, hidden, outputs = struct.unpack_from("<4i", data)
        if magic != 0x57374E33:
            raise ValueError(f"{path} is not a network")
        numbers = array("f")
        numbers.frombytes(data[16:])
        at = 0

        def block(rows, width):
            nonlocal at
            table = [numbers[at + r * width:at + (r + 1) * width] for r in range(rows)]
            at += rows * width
            return table

        self.first, (self.first_bias,) = block(inputs, hidden), block(1, hidden)
        self.second, (self.second_bias,) = block(hidden, hidden), block(1, hidden)
        self.parts = block(outputs, hidden)
        (self.parts_bias,), (self.worth,), ((self.worth_bias,),) = block(1, outputs), block(1, hidden), block(1, 1)

    @staticmethod
    def layer(x, rows, bias):
        out = bias
        for v, row in zip(x, rows):
            if v:
                out = [a + v * b for a, b in zip(out, row)]
        return [v if v > 0 else 0 for v in out]

    def scores(self, x, moves):
        """The score of each move, given as a list of its parts, and how good the seat's position is."""
        h = self.layer(self.layer(x, self.first, self.first_bias), self.second, self.second_bias)
        worth = {k: self.parts_bias[k] + sum(map(mul, h, self.parts[k])) for k in {k for move in moves for k in move}}
        return [sum(worth[k] for k in move) for move in moves], self.worth_bias + sum(map(mul, h, self.worth))


@lru_cache(1)
def network():
    return Network()


def think(game, seat, cards, net=None):
    """Every legal move at its cheapest price, the network's score for each, and how good it finds the position."""
    moves, at = legal_moves(game, seat, cards), starts()
    scores, value = (net or network()).scores(look(game, seat, moves), [parts(game, seat, m, paid, at) for m, (_, paid) in moves.items()])
    return [action for action, _paid in moves.values()], scores, value


def choose(game, seat, cards, net=None):
    """The move the network likes most, as an action that pays the cheapest way. Without `net` the Expert plays."""
    actions, scores, _value = think(game, seat, cards, net)
    return actions[max(range(len(actions)), key=scores.__getitem__)]


def advice(game, seat, cards):
    """For the coach: each move with how often the network would play it, best first, and the seat's chance to win.

    `training/judge` fitted the chance on the network's games against itself, so it holds at a table of equally good players."""
    actions, scores, value = think(game, seat, cards)
    top = max(scores)
    weights = [exp(s - top) for s in scores]
    chance = 1 / (1 + exp(0.073 - 2.411 * value + 1.248 * log(game.n - 1)))
    return sorted(((w / sum(weights), a) for w, a in zip(weights, actions)), key=lambda move: -move[0]), chance
