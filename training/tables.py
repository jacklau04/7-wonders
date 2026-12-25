"""Write cards.h, every card and board of every expansion, from the Python engine's own data."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from seven_wonders.table import BONUS, EXPERT  # noqa: E402
from seven_wonders.engine.cards.content import build_card, build_edifice, build_wonder, read_expansion  # noqa: E402
from seven_wonders.engine.rules.armada import SHIPYARDS, TRACKS  # noqa: E402

MODULES = ["leaders", "cities", "wonderpack", "edifice", "promos", "babel", "armada"]
RESOURCES = ["wood", "stone", "bricks", "ore", "glass", "linen", "paper"]
COLORS = ["brown", "grey", "blue", "yellow", "red", "green", "purple", "black", "white"]
SCIENCE = ["tablet", "gear", "compass"]
SCOPES = {"self": 1, "neighbours": 2, "both": 3, "others": 4}
OLYMPIA = {"first-color": 1, "first": 2, "last": 4}
COUNTS = ["", "colors", "wonder_stages", "defeat_tokens", "tokens", "victory_tokens", "coins", "resource_symbols"]
FLEET_POWERS = {"immune": 1, "sit_out": 2, "discount": 4, "income": 8, "free_fleet": 16}
COLUMNS = {"civilian": 3, "commercial": 4, "guilds": 5, "leaders": 7, "cities": 8}
# Fields that only the first of these reads. A card with any other field is looked at more closely.
PLAIN = {"slots", "makes", "science", "shields", "points", "coins", "tallies", "tally"}


def mask(items, order):
    return sum(1 << order.index(getattr(x, "value", x)) for x in items)


def fx(effects):
    """One struct Fx with everything a card, stage, reward or island does."""
    f, slots, tallies = {}, [], []

    def put(name, value):
        assert name not in f, name
        f[name] = value

    for e in effects:
        kind = type(e).__name__
        if kind in ("Production", "MultiProduction"):
            slots += [mask(s, RESOURCES) for s in e.production()]
        elif kind == "Tally":
            tallies.append("{%d, %d, %d, %d, %d, %d, %d, %d}" % (
                COUNTS.index(e.what), SCOPES[e.scope], mask(e.colors, COLORS), e.coins_each, e.vp_each, e.limit or 0,
                e.token_value or 0, 1 << RESOURCES.index(e.resource.value) if e.resource else 0))
        elif kind == "Special":
            if e.power in OLYMPIA:
                put("olympia", OLYMPIA[e.power])
            elif e.power == "finish":
                put("finish", 7)
        elif kind == "Trade":
            assert e.price == 1
            if e.category != "both":  # the Wharfs discount the whole purchase instead
                put("trade_side", {"left": 1, "right": 2, "both": 3}[e.side])
                put("trade_goods", {"raw": 15, "manufactured": 112}[e.category])
        elif kind == "BuildFromDiscard":
            assert e.count == 1
            put("discard", 1)
            put("discard_order", e.priority)
        elif kind in ("Debt", "Plunder", "Grant"):
            put(kind.lower(), e.amount)
            put(kind.lower() + "_scope", SCOPES[e.scope])
        elif kind == "PlunderPer":
            put("per", e.amount), put("per_what", COUNTS.index(e.what)), put("per_scope", SCOPES[e.scope])
        elif kind == "CashDefeats":
            put("cash_defeats", 1 + e.coins_each)
        elif kind == "ColorSets":
            put("set_colors", mask(e.colors, COLORS)), put("set_points", e.vp_each)
        elif kind == "BuildIncome":
            put("income", e.coins), put("income_color", 1 + COLORS.index(e.color) if e.color else 0)
            put("income_chain", int(e.via_chain)), put("income_trade", int(e.after_trade))
        elif kind == "ResourceDiscount":
            put("cheap", 1 + (9 if e.target == "wonder" else COLORS.index(e.target))), put("cheap_units", e.amount)
        elif kind == "BuildFree":
            put("free_colors", mask(e.colors, COLORS))
        elif kind == "CoinDiscount":
            assert [c.value for c in e.colors] == ["white"]
            put("leader_off", e.amount), put("leader_off_near", e.neighbours_amount)
        elif kind == "TileRewards":
            put("tile_coins", e.coins), put("tile_points", e.vp_each)
        elif kind == "AdvanceFleet":
            put("fleet", 1 + TRACKS.index(e.fleet) if e.fleet else 0), put("moves", e.count)
        elif kind == "FarTrade":
            put("far_side", {"left": 1, "right": 2}[e.side]), put("far_count", e.count)
        elif kind == "FleetPower":
            put("fleet_power", FLEET_POWERS[e.power])
        elif kind == "StartingResourceDiscount":
            assert e.amount == 1  # Smugglers Cache, known by its name
        else:
            name, value = {
                "Coins": ("coins", lambda: e.amount), "Military": ("shields", lambda: e.shields_count),
                "Science": ("science", lambda: 1 + SCIENCE.index(e.symbol.value)), "ScienceWild": ("wild", lambda: e.count),
                "VictoryPoints": ("points", lambda: e.points), "PlayLastCard": ("last", lambda: 1), "Naval": ("naval", lambda: e.strength),
                "FreeBuildPerAge": ("free_builds", lambda: e.count), "CopyGuild": ("copy_guild", lambda: e.count),
                "Diplomacy": ("diplomacy", lambda: e.count), "GainToken": ("token", lambda: e.value),
                "ScienceSetBonus": ("set_bonus", lambda: e.points), "ScienceCopy": ("copy_science", lambda: e.count),
                "VictoryIncome": ("nero", lambda: e.coins), "RedirectDefeats": ("redirect", lambda: 1), "BankPurchase": ("bank", lambda: e.count),
                "ProduceUnowned": ("private_slot", lambda: 1), "ProduceOwned": ("private_slot", lambda: 2),
                "LeaderDraw": ("draw_leaders", lambda: e.count), "ExtraRecruit": ("recruit", lambda: e.count), "CopyLeader": ("copy_leader", lambda: e.count),
                "EntombLeader": ("bury", lambda: e.count), "BuriedColorTally": ("under", lambda: e.vp_each), "ParticipationPawn": ("pawn", lambda: e.age),
                "RepeatGuild": ("repeat_guild", lambda: e.count), "ColorVariety": ("variety", lambda: e.vp_each), "PawnSet": ("pawn_set", lambda: e.points),
                "FewerVictories": ("fewer", lambda: e.points), "Harbor": ("harbor", lambda: 1), "WarChoice": ("war_choice", lambda: 1),
                "LeaderSwap": ("swap", lambda: 1), "CashStage": ("stevie", lambda: 1), "FreezePassing": ("freeze", lambda: 1),
                "Boarding": ("board", lambda: e.boards()), "Pirates": ("pirates", lambda: 1), "DrawIsland": ("island", lambda: e.level),
                "ScienceMajority": ("majority", lambda: 1), "CommercialPoints": ("level_points", lambda: e.vp_each),
                "IslandPoints": ("island_points", lambda: e.vp_each), "BestColor": ("best_color", lambda: 1),
            }[kind]
            put(name, value())
    assert len(slots) <= 2 and len(tallies) <= 2
    if slots:
        f.update(slots=len(slots), makes="{%s}" % ", ".join(map(str, slots)))
    if tallies:
        f.update(tallies=len(tallies), tally="{%s}" % ", ".join(tallies))
    f = {k: v for k, v in f.items() if v}
    if set(f) - PLAIN:
        f["special"] = 1
    return "{%s}" % (", ".join(f".{k} = {v}" for k, v in f.items()) or "0")


def cost(c):
    units = [RESOURCES.index(r.value) for r in c.resources.elements()]
    return "%d, %d, {%s}" % (c.coins, len(units), ", ".join(map(str, units or [0])))


def bit(modules):
    return sum(1 << MODULES.index(m) for m in set(modules) - {"base"})


raw = {m: read_expansion(m) for m in ["base", *MODULES]}
cards, need, deals = [], [], []  # deals: age, card, players needed
for module, data in raw.items():
    for spec in data.get("cards", []):
        card = build_card(spec, module)
        if card.name not in [c.name for c in cards]:
            cards.append(card)
            need.append(bit([module, *spec.get("requires", ()), *(["cities"] if spec.get("bonus") else [])]))
        k = [c.name for c in cards].index(card.name)
        if not card.guild and card.color.value not in ("white", "black"):
            deals += [(card.age, k, p) for p in card.at_players]
names = [c.name for c in cards]
islands = [build_card(c, "armada") for c in raw["armada"]["islands"]]
edifices = [build_edifice(e) for e in raw["edifice"]["edifices"]]
wonders = {}
for module, data in raw.items():
    for spec in data.get("wonders", []):
        w = build_wonder(spec)
        # Abu Simbel belongs to Leaders, although its data is in the Wonder Pack.
        wonders.setdefault(w.name, [bit(w.requires if w.name == "Abu Simbel" else [module, *w.requires]), {}])[1][w.side] = w
boards = list(wonders)


def stage(s):
    return "{%s, %s}" % (cost(s.cost), fx(s.effects))


def main():
    named = ["Berenice", "Nitocris", "Telesilla", "Arsinoe", "Solomon", "Octavia", "Caligula", "Smugglers Cache", "West Clandestine Wharf",
             "East Clandestine Wharf", "Decorators Guild", "Gorgo", "Agrippina", "Cynisca", "Cornelia", "Theano", "Eurypyle", "Phryne", "Makeda",
             "Aganice", "Enheduanna", "Courtesans Guild"]
    out = ["/* Made by tables.py from seven_wonders/engine. Do not edit. */",
           f"enum {{ ISLES = {len(islands)}, PROJECTS = {len(edifices)}, DEALS = {len(deals)} }};",
           "enum { %s };" % ", ".join(f"C_{n.upper().replace(' ', '_')} = {names.index(n)}" for n in named),
           f"static const Card CARD[CARDS] = {{"]
    for k, c in enumerate(cards):
        opens = [0, 0, 0, 0]
        for n in c.chain_enables:
            if n in names:
                opens[names.index(n) >> 6] |= 1 << (names.index(n) & 63)
        silent = c.name in ("East Trading Post", "West Trading Post", "Marketplace", "Caravansery", "Forum")
        out.append("  {%d, %d, %d, %d, %d, %d, %d, %s, {%s}, %s}, /* %d %s */" % (
            COLORS.index(c.color.value), c.age or 0, need[k], int(c.guild), int(c.name in EXPERT), int(c.name in BONUS), int(silent),
            cost(c.cost), ", ".join(f"{o}ull" for o in opens), fx(c.effects), k, c.name))
    out += ["};", "static const uint8_t DEAL[DEALS][3] = {%s};" % ", ".join("{%d, %d, %d}" % d for d in deals),
            "static const struct { uint8_t level; Fx fx; } ISLE[ISLES] = {"]
    out += [f"  {{{c.age}, {fx(c.effects)}}}, /* {c.name} */" for c in islands]
    out += ["};", "static const Project PROJECT[PROJECTS] = {"]
    for e in edifices:
        p = e.penalty
        out.append(f"  {{{e.age}, {e.cost}, {1 + COLORS.index(p.color.value) if p.color else 0}, {p.coins}, {p.tokens}, {fx(e.effects)}}}, /* {e.name} */")
    out += ["};", "static const Board BOARD[BOARDS][2] = {"]
    for name in boards:
        sides = []
        for side in "AB":
            w = wonders[name][1][side]
            start = 1 << RESOURCES.index(w.starting_resource.value) if w.starting_resource else 0
            copies = [f"{{{('left', 'right').index(s.copy[0]) + 1}, {0 if s.copy[1] == 'last' else s.copy[1]}}}" if s.copy else "{0, 0}" for s in w.stages]
            forms = ["{%s}" % ", ".join(map(stage, s.forms)) for s in w.stages]
            assert len(w.stages) <= 4 and all(len(s.forms) <= 3 for s in w.stages)
            sides.append("{%d, %d, %d, %d, %d, %s, {%s}, {%s},\n   {%s}}" % (
                wonders[name][0], start, len(w.stages), int(w.any_order), w.extra_coins, fx(w.effects),
                ", ".join(str(0 if s.copy else len(s.forms)) for s in w.stages), ", ".join(copies), ",\n    ".join(forms)))
        out.append("  {%s}, /* %s */" % (",\n   ".join(sides), name))
    yards = []
    for y in SHIPYARDS:
        steps = [[f"{{{s}, 0}}" if isinstance(s, int) else f"{{0, {mask([s[0]], RESOURCES)}, {mask([s[1]], RESOURCES) if len(s) > 1 else 0}}}"
                  for s in y.costs[t]] for t in TRACKS]
        yards.append("  {%d, {%s}}," % (TRACKS.index(y.linked), ", ".join("{%s}" % ", ".join(t) for t in steps)))
    out += ["};", "static const Yard YARD[7] = { /* the linked fleet; each step's coins, or its one or two resources as bits */", *yards, "};"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":  # rules.h names the first two and network.h the rest
    assert (len(cards), len(boards)) == (213, 18) and (len(edifices), len(islands)) == (15, 27)
    Path(__file__).with_name("src").joinpath("cards.h").write_text(main())
