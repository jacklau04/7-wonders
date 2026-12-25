"""A bot of your own in a few lines. Change choose() and let it play: python3 match.py my_bot.py hard medium"""

LIKES = {"free": 3, "wonder": 4, "build": 2, "discard": -5}


def choose(moves, game, seat):
    """Return the place in `moves` of the move to make.

    Each move is a dict: name (the card), kind ("build", "free", "wonder", "discard", ...), cost (all coins it takes)
    and more. `game` is the whole table: game.players[seat] has your cards, coins and shields(), and game.age the Age.
    It also holds the hands of the others. A fair bot does not look at those.
    """
    def worth(move):
        return LIKES.get(move["kind"], 0) - move["cost"] / 2

    return max(range(len(moves)), key=lambda k: worth(moves[k]))
