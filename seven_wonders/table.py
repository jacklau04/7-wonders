"""One simultaneous game. Only view() and lobby_boards() go to browsers."""

from collections import Counter
from itertools import combinations
from functools import lru_cache

from seven_wonders import expert as neural
from seven_wonders.engine.session import PlayerSetup, Session
from seven_wonders.engine.cards.content import load_content
from seven_wonders.engine.bots.baselines import GreedyAgent
from seven_wonders.engine.bots.leader_values import LEADER_VALUES
from seven_wonders.engine.cards.base import Cost
from seven_wonders.engine.effects.base import BuildEvent
from seven_wonders.engine.effects.library import CashDefeats, GainToken, Plunder, PlunderPer, _targets
from seven_wonders.engine.rules.actions import Action
from seven_wonders.engine.rules.armada import COINS, ISLANDS, TAX, TRACKS
from seven_wonders.engine.rules.armada import POINTS as FLEET_POINTS
from seven_wonders.engine.rules.babel import POINTS
from seven_wonders.engine.rules.edifice import PAWNS
from seven_wonders.engine.rules.game import Game
from seven_wonders.engine.rules.observation import public_table
from seven_wonders.engine.rules.player import LEVEL, NAVAL, PLENTY, SILENCED, Player
from seven_wonders.engine.rules.variants import DECREES
from seven_wonders.engine.text import RES_NAME, cost_text, effect_lines


# Grouping from the supplied Leaders effect sheet. Bonus Cities leaders
# are included only when Cities is also active.
EXPERT = frozenset(
    "Hatshepsut Tomyris Aganice Enheduanna Gorgo Cynisca Agrippina Nitocris Berenice Telesilla Cornelia Theano Eurypyle Phryne Makeda".split()
)
EXPANSIONS = ("cities", "leaders", "wonderpack", "edifice", "promos", "babel", "armada")
BONUS = frozenset("Darius Diocletian Caligula Octavia Aspasia Arsinoe".split())
# Promos added in rules revision 5. Older saves were dealt without them.
LATER_PROMOS = frozenset(["Courtesans Guild", "Societas Pictorium", "Stevie", "Esteban", "Wil", "Nimrod"])


def stage_info(forms):
    """The cost and effects of a stage. ``choices`` appears when its builder picks one of several."""
    each = [
        dict(
            cost=cost_text(s.cost),
            effects=effect_lines(s.effects),
        )
        for s in forms
    ]
    return dict(each[0], choices=each) if len(each) > 1 else each[0]


@lru_cache
def lobby_boards(expansions):
    boards = {}

    def copied(s):
        side, stage = s.copy
        which = "last stage" if stage == "last" else f"stage {stage}"
        return f"Copy {side} neighbor’s {which}"

    for w in load_content(*expansions).wonders:
        stages = [
            dict(cost="Same cost", effects=[copied(s)]) if s.copy else stage_info(s.forms)
            for s in w.stages
        ]
        boards.setdefault(w.name, {})[w.side] = dict(
            stages=stages,
            powers=effect_lines(w.effects),
            produces=RES_NAME[w.starting_resource]
            if w.starting_resource
            else "No resource",
        )
    return boards


TRADE_HELP = {
    "West Clandestine Wharf": "Once per turn, pay 1 less on a purchase from the left",
    "East Clandestine Wharf": "Once per turn, pay 1 less on a purchase from the right",
    "Smugglers Cache": "Pay 1 less when buying a neighbor’s starting board resource",
    "Hatshepsut": "Gain 1 coin per neighbor you buy from each turn, including zero-coin purchases",
}


# How an effect tells that it grants each of these decisions.
POWERS = dict(
    discard_build=lambda e: e.discard_builds(),
    leader_build=lambda e: e.extra_recruits(),
    entomb_leader=lambda e: e.leader_entombs(),
    loss=lambda e: isinstance(e, (Plunder, PlunderPer)) or e.pirates(),
    war=lambda e: e.war_choice(),
    copy_leader=lambda e: e.leader_copies(),
    give=lambda e: e.leader_swaps(),
    take=lambda e: e.leader_swaps(),
    stage=lambda e: e.cash_stage(),
)
# The answers to a named choice, in words. "said" completes the log line "You …".
ANSWERS = dict(
    war=dict(
        none=dict(label="No military conflict this Age", said="called off this Age’s military conflicts"),
        twice=dict(label="Two military conflicts this Age", said="made this Age’s military conflicts count twice"),
    ),
    naval=dict(
        fight=dict(label="Join the naval conflict", said="joined the naval conflict"),
        stay=dict(label="Stay out of the naval conflict", said="stayed out of the naval conflict"),
    ),
    fleet={
        track: dict(label=f"Move your {track} fleet", said=f"moved the {track} fleet for free")
        for track in TRACKS
    },
)


def leader_price(card):
    """The printed cost of a Leader without a fixed one."""
    return "1 coin for each resource of the Wonder stage" if card.pays_stage else "1 coin per Age"


def penalty_info(penalty):
    if penalty.color:
        return dict(color=penalty.color.value)
    return dict(coins=penalty.coins) if penalty.coins else dict(tokens=penalty.tokens)


def automatic(player):
    """A bot decides for this seat, for good or while its player is away."""
    return player["bot"] or bool(player.get("away"))


def deserted(room):
    """Every person left, so the game waits instead of bots and AI agents finishing it.

    At a table that an agent opened, the agents are the ones to wait for.
    """
    players = room["players"]
    return any(p.get("away") for p in players) and all(
        automatic(p) or (p.get("agent") and not room.get("agents_only")) for p in players
    )


def expert_bot(player):
    return bool(player["bot"]) and player.get("strategy") == "neural"


class Table(Session):
    def __init__(self, room):
        self.seats = room["players"]
        self.networks = {}  # seats where another trained network than the Expert plays
        self.expert = room.get("expert", True)
        self.bonus = room.get("bonus", True)
        revision = room.setdefault("rules_revision", 1 if room["log"] else 6)
        self.later_promos = revision >= 5
        self.early_shipyards = revision < 6
        self.old_pool = revision < 4 and "wonderpack" not in room["expansions"]
        bots = ["adaptive" if expert_bot(p) else p.get("strategy", "adaptive") for p in self.seats]
        super().__init__(bots, room["seed"], room["expansions"])
        # Saved rounds keep their trade prices and action indices until rematch.
        self.env.game.legacy_rules = revision == 1
        self.env.game.player_choices = revision >= 3
        self.env.game.revised_effects = revision >= 4
        self.env.game.return_unused_leaders = revision >= 4
        self.env.game.current_chains = revision >= 4
        self.env.game.pass_leaders_right = revision >= 4
        self.env.game.teams = room.get("teams", False)
        self.env.game.set_variants(room.get("variants", []), room["seed"])
        self.env.game.players[0].coins += room.get("purse", 0)  # saved games of the former campaign
        self.timeouts = room.get("timeouts", {})
        self.covered = room.get("covered", {})
        self.events = []
        self.journal = []
        self.opening = [p.coins for p in self.env.game.players]
        self.cards |= {c.name: c for c in self.content.islands}
        self._views = {}
        for step in room["log"]:
            self._replay(step)
        self.choices = {}

    def _setups(self, rng):
        # Session calls this after loading fresh content and before it
        # deals either the drafting hands or the Rome reserve.
        self.content.early_shipyards = self.early_shipyards
        if not (self.expert and self.bonus and self.later_promos):
            self.content.cards = [
                c
                for c in self.content.cards
                if (self.expert or c.name not in EXPERT)
                and (self.bonus or c.name not in BONUS)
                and (self.later_promos or c.name not in LATER_PROMOS)
            ]
            self.cards = {c.name: c for c in self.content.cards}
        pool = [
            n
            for n in lobby_boards(self.expansions)
            if not (self.old_pool and n == "Abu Simbel")
            and all(n != p["wonder"] for p in self.seats)
        ]
        rng.shuffle(pool)
        return [
            PlayerSetup(p["name"], p["wonder"] or pool.pop(), p["side"])
            for p in self.seats
        ]

    def options(self, i):
        if self.done or i not in self.env.acting:
            return []
        if i in self.choices:
            return self.choices[i]
        g = self.env.game
        out = []

        def add(a, bank=0, pay=None, stage=0, detail="", tax=0):
            if pay and pay.total:
                a = a.paying(pay.left, pay.right)
            join = g.project(g.age).edifice.cost if a.join else 0
            data = dict(
                index=len(out),
                name=a.card.name,
                kind=a.kind.value,
                stage=stage,
                cost=bank + join + (pay.total if pay else 0),
                left=pay.left if pay else 0,
                right=pay.right if pay else 0,
                detail=detail,
            )
            if pay and any(pay.far):
                data["far"] = pay.far
            if pay and pay.goods:
                data["goods"] = [(side, r.value) for side, r in pay.goods]
                if any(side == "bank" for side, _ in pay.goods):
                    data["bank"] = pay.total - pay.traded - sum(pay.far)
            if tax:  # the part of the cost that the Tower of Babel asks for
                data["tax"] = tax
            if a.kind.value == "discard":
                data["gain"] = g.rules.discard_coins + g.extra_coin(i)
            if join:
                data["join"] = join
            out.append((a, data))

        for a in self.env.observation(i).legal_actions:
            if a.kind.value == "wonder":
                for k, (slot, stage) in enumerate(g.stage_options(i)):
                    for move in (a.staged(k), a.staged(k).joining()):
                        for pay in g.payment_options(i, move):
                            add(
                                move,
                                g.stage_price(stage)[1],
                                pay,
                                slot + 1,
                                ", ".join(effect_lines(stage.effects)),
                                g.stage_tax(),
                            )
            elif a.kind.value == "build" and self.env.decision.value in (
                "play",
                "recruit",
                "leader_build",
                "last_card",
            ):
                if a.card.pays_stage:
                    for k, (slot, stage) in enumerate(g.stage_options(i)):
                        for pay in g.payment_options(i, a.staged(k)):
                            add(
                                a.staged(k),
                                g._card_payment(i, a.card, k)[0],
                                pay,
                                slot + 1,
                                ", ".join(effect_lines(stage.effects)),
                            )
                    continue
                for pay in g.payment_options(i, a):
                    add(
                        a,
                        g._card_payment(i, a.card)[0],
                        pay,
                        detail="Chain" if g._chained(i, a.card) else "",
                        tax=g.build_tax(a.card, g._chained(i, a.card)),
                    )
            else:
                # A free build saves the price, never the tower's tax. Losing a card is not a build.
                builds = a.kind.value == "free" and a.card.name in self.cards and self.env.decision.value != "penalty"
                tax = g.build_tax(a.card) if builds else 0
                add(a, tax, tax=tax)
        # These come last, so moves already saved by index keep their meaning.
        for card in {c.name: c for c in self.env.options(i)}.values():
            for tile in g.players[i].tiles:
                if g.can_lay(i, tile):
                    add(Action.tower(card, tile))
                    out[-1][1].update(stage=0, tile=tile)
        if g.players[i].shipyard and self.env.decision.value in ("play", "last_card", "recruit"):
            for a in self.env.observation(i).legal_actions:
                if a.kind.value == "discard":
                    if g.players[i].fleets["yellow"] < len(LEVEL) - 1:
                        add(a.sailing())
                        out[-1][1]["sail"] = "yellow"
                        del out[-1][1]["gain"]
                    continue
                wonder = a.kind.value == "wonder"
                for k, (slot, stage) in enumerate(g.stage_options(i) if wonder else [(-1, None)]):
                    move = (a.staged(k) if wonder else a).sailing()
                    bank, ways = g.sail_options(i, move)
                    for pay in ways:
                        detail = ", ".join(effect_lines(stage.effects)) if wonder else ""
                        if not wonder and g._chained(i, a.card):
                            detail = "Chain"
                        chained = a.kind.value == "build" and g._chained(i, a.card)
                        tax = g.stage_tax() if wonder else g.build_tax(a.card, chained)
                        add(move, bank, pay, slot + 1, detail, tax)
                        out[-1][1]["sail"] = g.fleet_for(i, move)
        # Every move once more with Esteban's freeze, so its index is the plain one plus the number of plain moves.
        if g.can_freeze(i):
            out += [(a.freezing(), dict(data, index=len(out) + data["index"], freeze=True)) for a, data in out]
        self.choices[i] = out
        return out

    def _choose(self, seat):
        if expert_bot(self.seats[seat]):
            return neural.choose(self.env.game, seat, self.env.options(seat), self.networks.get(seat))
        action = self._pick(seat)
        return action.freezing() if self.prefers_freeze(seat, action) else action

    def prefers_freeze(self, seat, action):
        """A bot keeps its hand once, when a second card in it is worth many points right now."""
        g = self.env.game
        if not g.can_freeze(seat):
            return False
        others = [c for c in self.env.options(seat) if c is not action.card and g.can_build_card(seat, c)]
        gains = [self.outlook(seat, c) for c in others]
        return any(gain and gain["points"] >= 5 for gain in gains)

    def _pick(self, seat):
        decision = self.env.decision.value
        if decision in ("loss", "victory"):
            return self.options(seat)[0][0]
        if decision == "choice":
            return self.answer(seat)
        if decision == "penalty":
            return min(self.options(seat), key=lambda o: self.points_lost(seat, o[0].card))[0]
        game = self.env.game
        if decision == "tile":
            return max((move for move, _ in self.options(seat)), key=lambda m: self.tile_worth(seat, int(m.card.name)))
        action = super()._choose(seat)
        if self.prefers_tile(seat, action):
            tiles = game.players[seat].tiles
            return Action.tower(action.card, max(tiles, key=lambda t: self.tile_worth(seat, t)))
        if sailing := self.prefers_fleet(seat, action):
            return sailing
        if action.kind.value != "wonder" or not game.projects:
            return action
        # The agents do not know Edifice. Join whenever it can be paid, and do not
        # let Ur take a pawn for a project that already failed.
        def worth(option):
            move, data = option
            _, stage = game.stage_options(seat)[move.stage]
            pawns = [game.project(age).state for e in stage.effects if (age := e.participation())]
            return (
                -sum(("failed", "open", "built").index(state) for state in pawns),
                not move.join,
                data["cost"],
            )

        moves = [o for o in self.options(seat) if o[0].kind is action.kind and o[0].card is action.card]
        return min(moves, key=worth)[0]

    def prefers_fleet(self, seat, action):
        """The same move with a naval construction, if a fleet is worth more than its price in coins."""
        same = [(m, a) for m, a in self.options(seat) if m.kind is action.kind and m.card is action.card]
        sails = [o for o in same if "sail" in o[1]]
        if not sails:
            return None
        move, data = min(sails, key=lambda o: o[1]["cost"])
        price = min(a["cost"] for _, a in same if "sail" not in a)
        extra = 3 if data["kind"] == "discard" else data["cost"] - price
        return move if self.fleet_worth(seat, data["sail"]) > extra / 3 else None

    def fleet_worth(self, seat, track):
        """Roughly how many points one more space on a track is worth."""
        player = self.env.game.players[seat]
        now = player.fleets[track]
        if now == len(LEVEL) - 1:
            return 0
        gain = player.fleet_income() / 3
        if track == "red":
            return gain + 1.5 * (NAVAL[now + 1] - NAVAL[now])
        if track == "yellow":
            return gain + COINS[now + 1] / 3 + TAX[now + 1] / 2 + LEVEL[now + 1] - LEVEL[now]
        if track == "blue":
            return gain + FLEET_POINTS[now + 1] - FLEET_POINTS[now]
        return gain + 1 + next(level for level in ISLANDS[now + 1:] if level) / 2

    def island_worth(self, seat, name):
        """Points now, plus a rough value for everything an island gives later."""
        g, card = self.env.game, self.cards[name]
        player = g.players[seat]
        before = g.score(seat).total
        player.add_island(card)
        gain = g.score(seat).total - before
        player.islands.pop()
        player._cache.clear()
        player.version += 1
        for e in card.effects:
            track, moves = e.advances()
            gain += 1.5 * (e.naval() + moves + bool(track)) + 3 * bool(e.production())
            gain += 1.5 * getattr(e, "shields_count", 0) + 2 * hasattr(e, "power")
        return gain

    def prefers_tile(self, seat, action):
        """Whether a bot lays a tile instead of the move its strategy picked."""
        g = self.env.game
        player = g.players[seat]
        if not player.tiles or not g.can_lay(seat, player.tiles[0]):
            return False
        if action.kind.value == "discard":  # 3 coins are worth 1 point, a tile at least 2
            return player.coins > 1 or g.age == 3
        if g.age < 3 or action.kind.value != "build" or action.card.color.value == "red":
            return False
        gain = self.outlook(seat, action.card)
        bank, pay = g._card_payment(seat, action.card)
        spent = bank + pay.total
        # Later tiles score more, so count on laying as many as there are turns for.
        more = min(len(player.tiles), g._last_turn - g.turn + 1)
        worth = (POINTS[player.tiles_laid + more] - POINTS[player.tiles_laid]) / more
        return worth > gain["points"] + (gain["coins"] - spent) / 3

    def tile_worth(self, seat, tile):
        """How much more a tile helps this seat than the average opponent."""
        g = self.env.game

        def gain(i):
            p = g.players[i]
            brown = [c for c in p.cards if c.color.value == "brown"]
            single = sum(len(s) == 1 for c in brown for s in [[r for e in c.effects for r in e.production()]] if s and len(s[0]) == 1)
            wars = [p.shields() - city.shields() for city in g.fronts(i)]
            own = len(p.production_slots())
            stages = len(p.slots) - p.wonder_stages_built
            return {
                3: single - len(brown),
                4: -sum(c.name in SILENCED for c in p.cards),
                9: -own,
                10: own,
                11: -own,
                12: own,
                15: stages,
                16: -stages,
                19: -sum(w > 0 for w in wars),
                20: single,
                22: -sum(w < 0 for w in wars),
            }.get(tile, 0)

        others = [gain(i) for i in range(g.n) if i != seat and not (g.teams and i == seat ^ 1)]
        return gain(seat) - sum(others) / len(others)

    def answer(self, seat):
        """A bot's pick for a named choice."""
        g, moves = self.env.game, [move for move, _ in self.options(seat)]
        if g.question == "fleet":
            return max(moves, key=lambda m: self.fleet_worth(seat, m.card.name))
        if g.question == "island":
            return max(moves, key=lambda m: self.island_worth(seat, m.card.name))
        if g.question == "naval":
            mine = g.players[seat].naval()
            last = all(mine < p.naval() for i, p in enumerate(g.players) if i != seat)
            return next(m for m in moves if m.card.name == ("stay" if last else "fight"))
        if g.question in ("give", "take"):
            pick = min if g.question == "give" else max
            return pick(moves, key=lambda m: LEADER_VALUES.get(m.card.name, 0))
        if g.question == "stage":
            return moves[0]
        me = g.players[seat].shields()
        wars = [me - city.shields() for city in g.fronts(seat)]
        win, lose = g.war_worth(g.age)
        gain = sum(win if w > 0 else -lose if w < 0 else 0 for w in wars)
        return next(m for m in moves if m.card.name == ("twice" if gain > 0 else "none"))

    def practice_hint(self, i):
        """Match a Medium bot's choice from this seat to the cheapest legal payment."""
        pick = GreedyAgent().decide(self.env.observation(i))
        matches = (
            a for move, a in self.options(i)
            if move.kind == pick.kind and move.card.name == pick.card.name
        )
        return min(matches, key=lambda a: a["cost"])["index"]

    def coach(self, i):
        """What the trained network would do in this seat, best first, and the seat's chance to win."""
        ranked, chance = neural.advice(self.env.game, i, self.env.options(i))

        def same(a, b):
            return (a.kind, a.card.name, a.stage, a.join, a.sail, a.freeze) == (b.kind, b.card.name, b.stage, b.join, b.sail, b.freeze)

        found = {}
        for share, action in ranked:
            move = min((a for move, a in self.options(i) if same(move, action)), key=lambda a: a["cost"])
            # A card that costs nothing anyway is one choice, with or without a free build. Keep the free build.
            kind = "build" if move["kind"] == "free" and not move["cost"] else move["kind"]
            key = kind, move["cost"] if kind == "build" else 0, action.card.name, action.stage, action.join, action.sail, action.freeze
            index, before = found.get(key, (move["index"], 0))
            found[key] = (move["index"] if move["kind"] == "build" else index), before + share
        moves = []
        for index, share in sorted(found.values(), key=lambda m: -m[1])[:3]:
            if moves and share < 0.03:
                break
            moves.append(dict(index=index, share=round(share, 2)))
        return dict(chance=min(max(round(chance, 2), 0.01), 0.99), moves=moves)

    def on_timeout(self, i):
        """The option taken when the clock runs out: never spend coins on an optional Leader."""
        if self.env.decision.value == "leader_build":
            return len(self.options(i)) - 1
        return 0

    def causes(self, i):
        """The cards or Wonder stages behind the seat's special decision, as the log names them."""
        g, decision = self.env.game, self.env.decision.value
        if decision == "choice":
            decision = g.question
        if decision != "victory" and decision not in POWERS:
            return []
        others = decision in ("loss", "victory", "give")
        for event in reversed(self.journal):
            if event["age"] != g.age:
                break
            found = []
            for m in event["moves"]:
                seat, kind = m["seat"], m["kind"]
                if (seat == i) == others or kind not in ("build", "free", "wonder"):
                    continue
                player, name = g.players[seat], m.get("name")
                if decision == "victory":
                    asks = name == "Telesilla"
                elif kind == "wonder":
                    stage = player.stages_built[player.built_slots.index(m["stage"] - 1)]
                    asks = any(map(POWERS[decision], stage.effects))
                    if decision == "loss" and player.has("Octavia"):
                        found.append(dict(seat=seat, card="Octavia"))
                else:
                    # The Courtesans Guild asks for the Leader it copied.
                    cards = [self.cards[name], *(player.copied_leaders if name == "Courtesans Guild" else [])]
                    asks = name == "Arsinoe" and others or any(POWERS[decision](e) for c in cards for e in c.effects)
                if asks:
                    found.append(dict(seat=seat, **(dict(stage=m["stage"]) if kind == "wonder" else dict(card=name))))
            if decision == "loss":
                for toll in event.get("fleets", []):
                    if toll.get("tax"):
                        found += [dict(seat=seat, fleet="yellow") for seat in toll["seats"]]
                    elif "island" in toll and any(e.pirates() for e in self.cards[toll["island"]].effects):
                        found.append(dict(seat=toll["seat"], card=toll["island"]))
                found = [c for c in found if c["seat"] != i]
            if found:
                return found
        return []

    def points_lost(self, i, card):
        """What an Edifice penalty would cost the seat: a card, or the military tokens it names."""
        game = self.env.game
        player = game.players[i]
        if card not in player.cards:
            return sum(map(int, card.name.split("+")))
        before, place = game.score(i).total, player.cards.index(card)
        player.remove_card(card)
        lost = before - game.score(i).total
        player.cards.insert(place, card)
        player._names.add(card.name)
        player._cache.clear()
        player.version += 1
        return lost

    def _public_move(self, i, action, decision):
        """Record only what can be seen once the whole decision resolves."""
        g = self.env.game
        p = g.players[i]
        card = action.card
        kind = action.kind.value
        data = dict(seat=i, kind=kind)
        if decision == "draft":
            return dict(seat=i, kind="draft")
        if decision == "tile" or kind == "tower":  # the tile stays face down until the turn ends
            return dict(seat=i, kind=decision if decision == "tile" else kind)
        if decision in ("victory", "loss"):
            return dict(seat=i, kind=decision, value=int(card.name))
        if decision == "choice":
            if g.question == "island":
                return dict(seat=i, kind=decision, name=card.name, said="chose")
            if g.question == "give":
                return dict(seat=i, kind=decision, said="gave up a Leader")
            if g.question == "take":
                effects = effect_lines(self.cards[card.name].effects)
                return dict(seat=i, kind="free", name=card.name, effects=effects)
            if g.question == "stage":
                if card.name == "none":
                    return dict(seat=i, kind=decision, said="built no Wonder stage")
                paid = any(move.card.name == "none" for move, _ in self.options(i))
                return self.stage_move(i, int(card.name), g.cash_price(i, int(card.name)) if paid else 0)
            return dict(seat=i, kind=decision, said=ANSWERS[g.question][card.name]["said"])
        if decision == "penalty":
            if card in p.cards:
                return dict(seat=i, kind=decision, name=card.name)
            return dict(seat=i, kind=decision, tokens=[int(v) for v in card.name.split("+")])
        if decision in ("copy_leader", "entomb_leader"):
            return dict(seat=i, kind=decision, name=card.name)
        if action.sail:
            data["sail"] = g.fleet_for(i, action) or "yellow"
        if kind in ("discard", "skip"):
            return data
        if action.sail:
            bank, ways = g.sail_options(i, action)
            naval, pay = bank, ways[0]
        if kind == "wonder":
            if action.sail:
                slot, stage = g.stage_options(i)[action.stage or 0]
            else:
                slot, stage, bank, pay = g._stage_payment(i, action.stage)
            data.update(
                stage=slot + 1, bank=bank, effects=effect_lines(stage.effects)
            )
            if action.join:
                project = g.project(g.age).edifice
                data["join"] = dict(name=project.name, cost=project.cost)
        else:
            data.update(
                name=card.name,
                effects=[TRADE_HELP[card.name]]
                if g.revised_effects and card.name in TRADE_HELP
                else effect_lines(card.effects),
            )
            if kind == "free" and g.build_tax(card):
                data["bank"] = g.build_tax(card)
            if kind == "build":
                if not action.sail:
                    data["bank"], pay = g._card_payment(i, card, action.stage)
                data["chain"] = g.chain_source(i, card)
                if not data["chain"] and p.builds_free(card):
                    data["ability"] = True
        if action.sail:
            data["bank"] = naval
        if kind in ("build", "wonder") or action.sail:
            if action.payment is not None:
                pay = g._chosen_payment(i, action, action.payment)
            data["bank"] += pay.total - pay.traded - sum(pay.far)
        return data

    def stage_move(self, i, option, bank=0):
        """The log entry of a Wonder stage that Stevie builds."""
        slot, stage = self.env.game.cash_stage(i, option)
        return dict(seat=i, kind="wonder", stage=slot + 1, bank=bank, effects=effect_lines(stage.effects))

    def _public_moves(self, i, action, decision):
        """One entry, and a second one for the Wonder stage that comes with Stevie."""
        g, moves = self.env.game, [self._public_move(i, action, decision)]
        if action.freeze:
            moves[0]["freeze"] = True
        if action.kind.value == "build" and action.card.pays_stage and decision in ("recruit", "leader_build"):
            moves.append(self.stage_move(i, action.stage))
        if decision == "choice" and g.question == "take" and self.cards[action.card.name].pays_stage:
            if len(g.stage_options(i)) == 1:
                moves.append(self.stage_move(i, 0))
        return moves

    def _step(self, actions):
        self._views.clear()
        g = self.env.game
        age, turn = g.age, g.turn + 1
        t, c, e = len(g.transfers), len(g.conflicts), len(g.edifice_events)
        unused, floors = len(g.unused_powers), len(g.tower_events)
        moved, battles = len(g.fleet_events), len(g.naval_battles)
        decision = self.env.decision.value
        before = [
            (p.coins, p.debt, p.diplomacy, Counter(p.tokens), sum(p.edifice_debt)) for p in g.players
        ]
        moves = [m for i, a in sorted(actions.items()) for m in self._public_moves(i, a, decision)]
        pile = len(g.discard_pile)
        super()._step(actions)
        event = dict(
            age=age,
            turn=turn,
            main=decision in ("play", "recruit"),
            label="" if decision == "play" else decision.replace("_", " ").title(),
            trades=g.transfers[t:],
            conflicts=g.conflicts[c:],
            step=len(self.log),
        )
        if g.edifice_events[e:]:
            event["edifices"] = g.edifice_events[e:]
        if g.unused_powers[unused:]:
            event["unused"] = g.unused_powers[unused:]
        if g.tower_events[floors:]:
            event["tower"] = [move for e in g.tower_events[floors:] for move in e["tiles"]]
        if g.fleet_events[moved:]:
            event["fleets"] = g.fleet_events[moved:]
        if g.naval_battles[battles:]:
            event["naval"] = g.naval_battles[battles:]
        self.events.append(event)
        # Reconcile each balance independently. Purchases both paid and received
        # in one turn should never be mistaken for an income bonus.
        net = Counter()
        for buyer, seller, amount in event["trades"]:
            net[buyer] -= amount
            net[seller] += amount
        for m in moves:
            net[m["seat"]] -= m.get("bank", 0) + m.get("join", {}).get("cost", 0)
            if m["kind"] == "loss":
                net[m["seat"]] -= m["value"]
        for project in event.get("edifices", []):
            for penalty in project.get("penalties", []):
                net[penalty["seat"]] -= penalty.get("coins", 0)
        for toll in event.get("fleets", []):
            for i, coins in toll.get("paid", []):
                net[i] -= coins
        changes = []
        for i, (p, (coins, debt, diplomacy, tokens, owed)) in enumerate(
            zip(g.players, before)
        ):
            change = {"seat": i}
            income = p.coins - coins - net[i]
            if income:
                change["income"] = income
            if p.debt != debt:
                change["debt"] = p.debt - debt
            if sum(p.edifice_debt) != owed:
                change["edifice_debt"] = sum(p.edifice_debt) - owed
            current = Counter(p.tokens)
            for b in event["conflicts"]:
                current.subtract(b["tokens"][i])
                if i not in b["active"]:
                    diplomacy -= 1
            if p.diplomacy != diplomacy:
                change["diplomacy"] = p.diplomacy - diplomacy
            if current - tokens:
                change["gained"] = sorted((current - tokens).elements())
            if tokens - current:
                change["returned"] = sorted((tokens - current).elements())
            if p.coins != coins or income or net[i]:
                change["balance"] = p.coins
            if len(change) > 1:
                changes.append(change)
        self.journal.append(
            dict(
                **event,
                decision=decision,
                moves=moves,
                changes=changes,
                timeout=self.timeouts.get(str(len(self.log) - 1), []),
                covered=self.covered.get(str(len(self.log) - 1), []),
                pile=len(g.discard_pile),
                pile_delta=len(g.discard_pile) - pile,
                points=[g.score(i).total for i in range(g.n)],
            )
        )

    def shipyard(self, i):
        """A seat's Armada board: what each step costs, and everything it has won at sea."""
        player = self.env.game.players[i]
        return dict(
            fleets=dict(player.fleets),
            linked=player.shipyard.linked,
            costs={
                track: [step if isinstance(step, int) else [r.value for r in step] for step in steps]
                for track, steps in player.shipyard.costs.items()
            },
            naval=player.naval(),
            level=player.commercial_level(),
            tokens=list(player.naval_tokens),
            islands=[card.name for card in player.islands],
            boarded=list(player.boarded_by),
        )

    def outlook(self, i, card):
        """What this card would give the seat if it were in the city right now."""
        g = self.env.game
        player = g.players[i]
        if player.has(card.name):
            return None
        score, shields = g.score(i), player.shields()
        payment = None if self.env.decision.value == "discard_build" else g._card_payment(i, card)
        event = g.build_event(card, g._chained(i, card), payment[1]) if payment else BuildEvent(card.color.value)
        purse, tokens = player.coins, player.tokens
        player.tokens = list(tokens)
        player.add_card(card)
        try:
            context = g.context(i)
            coins = sum(e.coins_on_build(context) for e in card.effects) + g.build_coins(i, event)
            for effect in card.effects:
                if isinstance(effect, (GainToken, CashDefeats)):
                    effect.on_build(context)
            if card.name == "Nitocris":
                GainToken(g.rules.victory(g.age)).on_build(context)
            if card.name == "Telesilla":
                player.tokens = [v for v in player.tokens if v > 0]
            coins += player.coins - purse
            player.coins = purse
            after = g.score(i)
            tally = next((e for e in card.effects if hasattr(e, "_metric")), None)
            result = dict(
                points=after.total - score.total,
                coins=coins + (coins > 0 and g.extra_coin(i)),
                science=[score.science, after.science],
                shields=player.shields() - shields,
            )
            # Agrippina scores only while she is the city's only Leader.
            leaders = [c.name for c in player.cards if c.color.value == "white"]
            if len(leaders) == 2 and leaders[0] == "Agrippina":
                result["ends"] = leaders[0]
            if tally:
                seats = {id(p): j for j, p in enumerate(g.players)}
                result["counts"] = {
                    seats[id(p)]: tally._metric(p)
                    for p in _targets(context, tally.scope)
                }
        finally:
            player.coins, player.tokens = purse, tokens
            # Remove the same card object, since equal copies can be in the city.
            del player.cards[-1]
            player._names.discard(card.name)
            player._cache.clear()
            player.version += 1
        return result

    def build_hint(self, i, card, moves):
        g = self.env.game
        player = g.players[i]
        builds = [
            a
            for a in moves
            if a["kind"] in ("build", "free") and a["name"] == card.name
        ]
        if builds:
            a = min(builds, key=lambda m: m["cost"])
            return dict(
                reason="chain" if a["detail"] == "Chain" else a["kind"],
                cost=a["cost"],
                left=a["left"],
                right=a["right"],
            )
        if player.has(card.name):
            return dict(reason="owned")
        if card.pays_stage and not g.stage_options(i):
            return dict(reason="complete")
        chained = g._chained(i, card)
        if chained or player.builds_free(card):
            tax = g.build_tax(card, chained)
            return dict(reason="coins", missing=[], cost=tax, short=tax - player.coins)
        price, bank = g.card_price(i, card)
        return self.shortage(i, price, player.resource_discount(card.color.value), bank)

    def blocked_stages(self, i):
        """Display-only hints. Never add placeholders to the legal move list."""
        g = self.env.game
        player = g.players[i]
        options = g.stage_options(i)
        if not options:
            complete = player.wonder_stages_built == len(player.slots)
            return [dict(reason="complete" if complete else "unavailable")]
        hints = []
        for k, (slot, stage) in enumerate(options):
            if g._stage_payment(i, k) is not None:
                continue
            price, bank = g.stage_price(stage)
            hint = self.shortage(i, price, player.resource_discount("wonder"), bank)
            hint["stage"] = slot + 1
            # A copied stage can have several possible rewards for one slot.
            if sum(s == slot for s, _ in options) > 1:
                hint["variant"] = ", ".join(effect_lines(stage.effects))
            hints.append(hint)
        return hints

    def shortage(self, i, price, waivers, bank):
        g = self.env.game
        player = g.players[i]
        # Find the smallest missing subset. Each flexible production slot
        # can only pay for one unit, even when it matches multiple resources.
        units = list(price.resources.elements())
        for count in range(len(units) + 1):
            candidates = []
            for missing in dict.fromkeys(combinations(units, count)):
                cost = Cost(resources=price.resources - Counter(missing))
                pay = g.payment_for(i, cost, waivers)
                if pay is not None:
                    candidates.append((bank + pay.total, [r.value for r in missing]))
            if candidates:
                total, missing = min(candidates)
                return dict(
                    reason="resources" if count else "coins",
                    missing=missing,
                    cost=total,
                    short=max(0, total - player.coins),
                )
        return dict(reason="unavailable")

    def resolve(self, room):
        people = room["players"]
        pending = room["pending"]
        self.covered = room.setdefault("covered", {})
        while not self.done:
            seats = self.env.acting
            free = [i for i in seats if str(i) not in pending]
            if deserted(room) or any(not automatic(people[i]) for i in free):
                break
            covered = [i for i in free if not people[i]["bot"]]
            if covered:
                self.covered[str(len(self.log))] = covered
            moves = {
                i: self._choose(i)
                if i in free
                else self.options(i)[pending[str(i)]][0]
                for i in seats
            }
            self._step(moves)
            pending.clear()
            self.choices.clear()
        room["log"] = self.log
        if self.done:
            room["phase"] = "finished"

    def review(self, players):
        """The public record of a finished game, for its replay. ``players`` holds each seat's name and avatar.

        Seat order must be kept for the trades. It holds no private hands, draft picks, seed or account numbers."""
        game = self.env.game
        return dict(
            phase="finished",
            opening=self.opening,
            journal=self.journal,
            draft_direction="right" if game.pass_leaders_right else "left",
            teams=game.teams,
            players=players,
            cities=[
                dict(
                    name=p.name,
                    wonder=p.wonder.name,
                    wonder_side=p.wonder.side,
                    coins=p.coins,
                    debt=p.debt,
                    edifice_debt=sum(p.edifice_debt),
                    score_breakdown=game.score(i).as_dict(),
                    cards=[c.name for c in p.cards],
                    stages=[j + 1 for j in p.built_slots],
                    **({"shipyard": self.shipyard(i)} if p.shipyard else {}),
                )
                for i, p in enumerate(game.players)
            ],
        )

    def projects(self):
        """The Edifice projects, one per Age (public). ``holders`` counts each seat's pawns."""
        game = self.env.game
        return [
            dict(
                name=p.edifice.name,
                age=p.edifice.age,
                cost=p.edifice.cost,
                reward=effect_lines(p.edifice.effects),
                penalty=penalty_info(p.edifice.penalty),
                pawns=p.pawns,
                total=PAWNS[game.n],
                state=p.state,
                holders=[player.pawns[p.edifice.age] for player in game.players],
            )
            for p in game.projects
        ]

    def tower(self, i):
        """The Tower of Babel as seat ``i`` sees it: the laid tiles and its own hand."""
        g = self.env.game
        if "babel" not in g.expansions:
            return None
        return dict(
            spaces=g.tower_spaces,
            laid=list(g.tower),
            active=g.visible_tiles,
            mine=list(g.players[i].tiles),
        )

    def view(self, i, pending, *, cache=False):
        # Other seats locking in a choice never change this seat's hand or city.
        # Only the server reuses views. Engine callers can edit cities between reads.
        if not cache or i not in self._views:
            view = self._seat_view(i)
            if cache:
                self._views[i] = view
        else:
            view = self._views[i]
        return dict(view, locked=list(map(int, pending)), pick=pending.get(str(i)))

    def public_view(self, i, pending):
        """What anyone at the table can see, from the side of seat i, for people who only watch."""
        view = self.view(i, pending, cache=True)
        shown = {n for c in view["cities"] for n in c["cards"] + c.get("shipyard", {}).get("islands", [])}
        nothing = {k: type(view[k])() for k in ("actions", "hand", "reserve", "causes", "hints", "outlook", "blocked_stages", "can_freeze", "can_join", "extra_card")}
        nothing["ambition"] = None
        return dict(
            view,
            **nothing,
            cards={n: card for n, card in view["cards"].items() if n in shown},
            tower=view["tower"] and dict(view["tower"], mine=[]),
            partner=None,
            shown=None,
            pick=None,
        )

    def reserve(self, i):
        """The Leaders a seat holds but has not recruited, or has drafted so far."""
        if not self.done and self.env.decision.value == "draft":
            return [step["moves"][str(i)][1] for step in self.log if step["decision"] == "draft"]
        return [c.name for c in self.env.game.players[i].leaders_hand]

    def stage_label(self, i, option, paid):
        if option == "none":
            return "Build no stage"
        g = self.env.game
        slot, stage = g.cash_stage(i, int(option))
        coins = g.cash_price(i, int(option))
        price = f" for {coins} coin{'' if coins == 1 else 's'}" if paid else ""
        return f"Build stage {slot + 1}{price}: {', '.join(effect_lines(stage.effects))}"

    def variant_view(self, i):
        """The house rules in force. Only seat ``i`` sees its goal before the end."""
        g = self.env.game
        decrees = [
            dict(age=age, name=DECREES[key][0], text=DECREES[key][1])
            for age, key in g.decrees.items()
            if self.done or age <= max(g.age, 1) + 1
        ]
        siege = None
        if "siege" in g.variants:
            next_age = min(len(g.sieges) + 1, g.last_age)
            siege = dict(walls=g.walls, strength=g.siege_strength(next_age), age=next_age, defense=[g.siege_defense(j) for j in range(g.n)], past=g.sieges)
        return dict(
            variants=list(g.variants),
            last_age=g.last_age,
            ambition=g.ambition(i) if g.goals else None,
            ambitions=[g.ambition(j) for j in range(g.n)] if g.goals and self.done else None,
            decrees=decrees,
            siege=siege,
        )

    def _seat_view(self, i):
        g = self.env.game
        cities = [city.to_dict() for city in public_table(g)]
        partner = i ^ 1 if g.teams else None
        boards = self.boards([[k for k, _ in c["stage_slots"]] for c in cities])
        for j, c in enumerate(cities):
            c["score_breakdown"] = g.score(j).as_dict()
            c["science_detail"] = g.science_detail(j)
            c["guild_detail"] = g.guild_detail(j)
            c["board"] = boards[j]
            # Show only the back of a buried card, never its identity.
            player = g.players[j]
            c["production"].extend(
                sorted(r.value for r in slot)
                for slot in player.private_production_slots()
                if slot
            )
            c["plenty"] = sorted({s[0] for s in c["production"] if c["production"].count(s) >= PLENTY})
            for key in ("production", "trade_production"):
                c[key] = [s for k, s in enumerate(c[key]) if len(s) > 1 or s[0] not in c["plenty"] or s not in c[key][:k]]
            c["tiles_laid"], c["tiles_left"] = player.tiles_laid, len(player.tiles)
            c["edifice_debt"] = sum(player.edifice_debt)
            c["passes_defeats"] = player.redirects_defeats()
            if player.shipyard:
                c["shipyard"] = self.shipyard(j)
            for slot, forms in enumerate(player.slots):
                if slot in player.built_slots:
                    forms = [player.stages_built[player.built_slots.index(slot)]]
                if forms:
                    stage = boards[j]["stages"][slot]
                    stage.update(stage_info(forms))
            for slot, buried in zip(player.built_slots, player.stage_cards):
                boards[j]["stages"][slot]["back"] = (
                    "leader" if buried.color.value == "white" else buried.age or 3
                )
        # The page adds the number of moves to an index to freeze the hands as well.
        actions = [data for _, data in self.options(i) if "freeze" not in data]
        # The same structure can occur twice in a deal. Keep both physical
        # cards. A pile search, unlike a deal, offers each legal name once.
        hand = list(dict.fromkeys(a["name"] for a in actions if a["kind"] != "skip"))
        if actions and self.env.decision.value in (
            "play",
            "last_card",
            "draft",
            "recruit",
        ):
            hand = [card.name for card in self.env.options(i)]
        decision = "finished" if self.done else self.env.decision.value
        hints = {}
        if decision in ("play", "last_card", "recruit", "leader_build"):
            hints = {n: self.build_hint(i, self.cards[n], actions) for n in set(hand)}
        outlook = {}
        if decision in ("play", "last_card", "recruit", "leader_build", "discard_build"):
            outlook = {n: self.outlook(i, self.cards[n]) for n in set(hand)}
        prices = {
            side: {
                r.value: g.players[i].ordinary_price(side, r)
                for slot in seat.tradeable_slots()
                for r in slot
            }
            for side, seat in (("left", g.left_of(i)), ("right", g.right_of(i)))
        }
        if decision in ("loss", "victory"):
            hand = []
            for a in actions:
                a["kind"] = decision
                a["value"] = int(a["name"])
                a["debt"] = g.losses[i] - a["value"] if decision == "loss" else 0
        if decision == "tile":
            hand = []
            for a in actions:
                a.update(kind="tile", tile=int(a["name"]))
        if decision == "choice":
            hand = []
            for a in actions:
                if g.question == "island":
                    a.update(kind="choice", label=a["name"], effects=effect_lines(self.cards[a["name"]].effects))
                elif g.question in ("give", "take"):
                    a.update(kind="choice", label=a["name"], effects=effect_lines(self.cards[a["name"]].effects))
                elif g.question == "stage":
                    a.update(kind="choice", label=self.stage_label(i, a["name"], any(m["name"] == "none" for m in actions)))
                else:
                    a.update(kind="choice", label=ANSWERS[g.question][a["name"]]["label"])
        if decision == "entomb_leader":
            for a in actions:
                a["points"] = 2 * (self.cards[a["name"]].cost.coins or 3)
        if decision == "penalty":
            hand = [a["name"] for a in actions if a["name"] in self.cards]
            for a, (move, _) in zip(actions, self.options(i)):
                a.update(kind="penalty", loses=self.points_lost(i, move.card))
                if not hand:
                    a["tokens"] = [int(v) for v in a["name"].split("+")]
        reserve = self.reserve(i)
        shown = None
        if partner is not None and not self.done:
            # Partners may show each other their cards, Leaders included. Babel tiles stay hidden.
            shares = decision in ("play", "last_card", "draft") and partner in self.env.acting
            shown = dict(
                hand=[card.name for card in self.env.options(partner)] if shares else [],
                reserve=self.reserve(partner),
            )
        visible = set(hand + reserve + [n for names in (shown or {}).values() for n in names] + [n for c in cities for n in c["cards"] + c.get("shipyard", {}).get("islands", [])])
        if decision == "choice" and g.question in ("island", "give", "take"):
            visible |= {a["name"] for a in actions}
        cards = {n: self.card_info(n) for n in visible}
        for n, card in cards.items():
            if self.cards[n] in self.content.islands:
                card["color"] = "island"
                del card["text"][0]  # an island has no price
            if not g.legacy_rules and n in TRADE_HELP:
                card["text"][1:] = [TRADE_HELP[n]]
            if card["color"] == "white" and not self.cards[n].cost.coins:
                card["text"][0] = "Cost: " + leader_price(self.cards[n])
        recent = []
        events = []
        for step, event in zip(reversed(self.log), reversed(self.events)):
            if step["decision"] in ("draft", "tile"):
                continue
            events.append(event)
            recent.append(
                [
                    [
                        int(j),
                        step["decision"]
                        if step["decision"]
                        in ("entomb_leader", "copy_leader", "loss", "victory", "penalty", "choice")
                        else a[0],
                        a[1] if a[0] in ("build", "free") else "",
                    ]
                    for j, a in step["moves"].items()
                ]
            )
        return dict(
            cities=cities,
            actions=actions,
            cards=cards,
            hand=hand,
            reserve=reserve,
            partner=partner,
            shown=shown,
            can_freeze=bool(actions) and g.can_freeze(i),
            age=g.age,
            turn=g.turn + 1,
            step=len(self.log),
            projects=self.projects(),
            tower=self.tower(i),
            can_join=decision in ("play", "last_card") and g.can_join(i),
            recent=recent,
            journal=list(self.journal),
            opening=self.opening,
            causes=self.causes(i) if actions else [],
            discard_size=len(g.discard_pile),
            extra_card=not self.done
            and self.env.decision.value == "play"
            and len(hand) == 2
            and g.players[i].plays_last_card(),
            current_chains=g.current_chains,
            draft_direction="right" if g.pass_leaders_right else "left",
            events=events,
            hints=hints,
            outlook=outlook,
            prices=prices,
            war=dict(zip(("win", "lose"), g.war_worth(max(g.age, 1)))),
            blocked_stages=self.blocked_stages(i)
            if hand and decision in ("play", "last_card", "recruit")
            else [],
            **self.variant_view(i),
            acting=[] if self.done else list(self.env.acting),
            decision="finished" if self.done else self.env.decision.value,
            question=g.question if not self.done and self.env.decision.value == "choice" else "",
        )


@lru_cache(1)
def every_card():
    return load_content("base", "leaders", "cities", "wonderpack", "edifice", "promos")


def past_points(review):
    """Every seat's score after each step of a saved game whose log has none.

    The public log rebuilds the cities. Returns None if they do not end on the recorded
    scores, as when Stonehenge scores for a buried card that the log keeps secret.
    """
    content = every_card()
    players = [Player(c["name"], content.wonder(c["wonder"], c["wonder_side"])) for c in review["cities"]]
    game = Game(players)
    projects = {e.name: e for e in content.edifices}
    built = {}
    points = []

    def score():
        return [game.score(i).total for i in range(game.n)]

    for p, coins in zip(players, review["opening"]):
        p.coins = coins
    for event in review["journal"]:
        for m in event["moves"]:
            p, kind = players[m["seat"]], m["kind"]
            if kind in ("build", "free"):
                p.add_card(content.card(m["name"]))
            elif kind == "copy_leader":
                p.add_copied_leader(content.card(m["name"]))
            elif kind == "entomb_leader":
                p.entomb(next(c for c in p.cards if c.name == m["name"]))
            elif kind == "penalty" and m.get("name"):
                p.remove_card(next(c for c in p.cards if c.name == m["name"]))
            elif kind == "wonder":
                forms = p.slots[m["stage"] - 1]
                stage = next((f for f in forms if effect_lines(f.effects) == m["effects"]), forms[0])
                p.add_stage(stage, m["stage"] - 1)
                p.pawns[event["age"]] += bool(m.get("join"))
                for age in filter(None, (e.participation() for e in stage.effects)):
                    p.pawns[age] += 1
                    if age in built:
                        p.add_edifice(built[age])
        for project in event.get("edifices", []):
            if project["kind"] == "built":
                built[project["age"]] = projects[project["name"]]
                for seat in project["seats"]:
                    players[seat].add_edifice(built[project["age"]])
            for loss in project.get("penalties", []):
                if loss.get("card"):
                    p = players[loss["seat"]]
                    p.remove_card(next(c for c in p.cards if c.name == loss["card"]))
        for conflict in event["conflicts"]:
            for p, tokens in zip(players, conflict["tokens"]):
                p.tokens += tokens
        for change in event["changes"]:
            p = players[change["seat"]]
            p.coins = change.get("balance", p.coins)
            p.debt += change.get("debt", 0)
            p.edifice_debt.append(change.get("edifice_debt", 0))
            p.tokens += change.get("gained", [])
            for token in change.get("returned", []):
                p.tokens.remove(token)
        points.append(score())
    if score() != [c["score_breakdown"]["total"] for c in review["cities"]]:
        return None
    return points
