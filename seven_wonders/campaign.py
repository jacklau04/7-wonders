"""Five linked games against bots. Each one adds a house rule, and a good result starts the next one richer."""

CHAPTERS = [
    dict(title="The first stones", story="Two villages share your river. Show them which one will be a city.",
         goal=2, bots=["greedy", "greedy"], variants=["quick"]),
    dict(title="Whispers at court", story="Every ruler now wants something they will not say aloud. So do you.",
         goal=2, bots=["scholar", "greedy", "merchant"], variants=["ambitions"]),
    dict(title="The year of decrees", story="The council announces a new law for each Age. Plan for it before your rivals do.",
         goal=2, bots=["merchant", "scholar", "adaptive"], variants=["decrees"]),
    dict(title="Ships on the horizon", story="An empire lands on the coast. Yesterday’s rivals man the walls beside you.",
         goal="siege", bots=["warlord", "adaptive", "warlord"], variants=["siege"]),
    dict(title="A wonder for the ages", story="The empire is gone and the world is watching. Only one city will be remembered.",
         goal=1, bots=["warlord", "scholar", "merchant"], variants=["ambitions", "decrees"]),
]
# Coins at the start of the next chapter, by place.
PURSE = {1: 3, 2: 1}


def passed(chapter, place, held):
    goal = CHAPTERS[chapter]["goal"]
    return held if goal == "siege" else place <= goal


def describe(room, i, table):
    """What the page shows about the chapter of this room."""
    at = room["campaign"]["chapter"]
    chapter = CHAPTERS[at]
    shown = dict(number=at + 1, total=len(CHAPTERS), title=chapter["title"], story=chapter["story"], goal=chapter["goal"], purse=room.get("purse", 0))
    if room["phase"] == "finished":
        place = place_of(table, i)
        shown.update(passed=passed(at, place, table.env.game.siege_won()), last=at + 1 == len(CHAPTERS), reward=PURSE.get(place, 0))
    return shown


def place_of(table, i):
    game = table.env.game
    rank = [(game.score(j).total, game.players[j].coins) for j in range(game.n)]
    return 1 + sum(r > rank[i] for r in rank)
