# The C engine and the Expert bot

This folder holds the game a second time, in C: the base game, all seven expansions, teams of two and the optional Leaders. It is made for training. The site itself runs the Python rules, and the network trained here plays there as the **Expert** bot.

| | Python engine (`table.py`, `vendor/`) | C engine (`native/`) |
| --- | --- | --- |
| Used for | Playing online | Training on your own computer |
| Speed | A few games a second | About 15,000 base games or 8,600 games with every expansion a second, on one core of an Apple M5 |
| Knows | Names, texts, logs, hints, saves | Only the rules |

The two must never disagree. `test/test_native.py` plays random games with every mix of expansions in both, and compares each decision, legal move, price, score and winner, and what the network sees.

## Try it

You need a C compiler. On a Mac, `xcode-select --install` provides one.

```sh
cd native
make                                # build the trainer
./train my.net --minutes 60         # learn by self-play, or continue from my.net
python3 match.py my.net 400         # play it against Hard bots, with every expansion
make speed && ./speed 5             # time the rules alone
make check                          # look for memory and arithmetic errors
```

`--threads` sets the processor cores to use, `--hidden` the size of a new network, and `--modules 0` trains on the base game only. Ctrl-C saves and stops. To put a network online, copy it to `neural.bin` in the main folder and publish.

The network that is online now won, as one player against Hard bots at tables of 3 to 7, where an equal player would win 22%:

| Games | Won |
| --- | --- |
| Every expansion | 93% of 400 |
| A random mix of expansions | 82% of 400 |
| Base game only | 67% of 400 |

It beats Easy and Medium bots in 97% and 98% of 200 games with every expansion. It chooses a move in about 3 milliseconds in plain Python.

It learned from 2.97 million games against itself, with 421 million decisions, in 40 minutes on an Apple M5.

### Does it know who is winning?

The network also estimates how well each seat will do. `make judge && ./judge ../neural.bin` lets it play itself and compares that estimate with the result. In 1,500 games at tables of 3 to 7:

| Asked at the start of | Its favorite won | The leader on points won | A guess would win |
| --- | --- | --- | --- |
| Age I | 39% | 21% | 22% |
| Age II | 49% | 29% | 22% |
| Age III | 61% | 48% | 22% |

All seats play equally well here, so nobody could be right every time. The hidden cards still decide much.

## How it learns

Every seat of 48 tables per core is played by the same network, so all of its experience comes from games against itself and earlier versions of itself. A fifth of the tables play the base game, a third use every expansion, and the rest a random mix. First place earns 1 and last place -1, plus a little for each point of lead. Partners share their result. After each round, proximal policy optimization (PPO) makes the moves that turned out better than expected more likely.

The network sees what a player in that seat may see: its own hand, every city, the discard count, the tower, the fleets and the projects. It does not know the other hands or a hidden pick.

It gives a number to each *part* of a move, such as "take this card", "give up that card", "build stage 2" or "pay 3 coins", and the score of a move is the sum of its parts. That is how one small network can handle hundreds of possible moves, and how something learned about one card helps with every way to use it.

## Files

| File | What it holds |
| --- | --- |
| `rules.h`, `rules.c` | The rules: set up a game, list the legal moves, take a turn, score |
| `cards.py` | Writes `cards.h`, all cards and boards, from the Python engine's data |
| `network.h`, `network.c` | What the network sees, and its arithmetic |
| `train.c` | Self-play and learning |
| `match.py` | Plays a trained network against the online bots |
| `judge.c` | Tests whether the network knows who is winning |
| `speed.c` | Times the rules, and runs `make check` |
| `api.c` | The functions that the test calls from Python |

## Change something

- **A card or board:** run `python3 native/cards.py`. The test fails while `cards.h` is out of date.
- **A rule:** change it in both engines, then run `python3 -S test/test_native.py` from the main folder. `NATIVE_GAMES=2000` compares more games.
- **What the network sees or the parts of a move:** change `look` or `parts_of` in `network.c` and the same function in [neural.py](../neural.py), then train a new network. An old one no longer fits.
