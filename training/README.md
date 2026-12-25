# Train a network

This folder holds the game a second time, in C: the base game, all seven expansions, teams of two and the optional Leaders. It is made for training. The site runs the Python rules, and the network trained here plays there as the **Expert** bot and gives the **coach** its advice.

| | Python engine (`seven_wonders/engine/`) | C engine (`training/src/`) |
| --- | --- | --- |
| Used for | Playing online | Training on your own computer |
| Speed | A few games a second | About 15,000 base games or 8,600 games with every expansion a second, on one core of an Apple M5 |
| Knows | Names, texts, logs, hints, saves | Only the rules |

The two must never disagree. `tests/test_native.py` plays random games with every mix of expansions in both, and compares each decision, legal move, price, score and winner, and what the network sees.

## Use your own method

You get the game and a simple example. How you train is up to you: any method, any library, any number of games. Everyone sends the same kind of file, and [the leaderboard](#send-it-to-the-leaderboard) compares all of them in the same way.

You need a C compiler ([how to get one](#use-the-ready-trainer)) and Python 3.11 or later.

```sh
cd training
python3 -m venv env && source env/bin/activate
pip install numpy
python3 starter.py my.net --minutes 5            # a whole training program, to change or replace
python3 match.py my.net expert hard medium       # check the file, and play like on the leaderboard
```

[starter.py](starter.py) plays against itself and makes the winners' moves more likely. After 72 seconds on an Apple M5 its network was about as good as the Hard bot, and finished ahead of the Expert in 6% of 2,000 games.

### After the example

How often each way finished ahead of the Expert, in 2,000 games on an Apple M5. An equal network gets 50%.

| Way | Time | Ahead of the Expert |
| --- | --- | --- |
| `starter.py` as it is | 48 seconds | 7% |
| `starter.py` with a learning rate of `3e-3` instead of `1e-3` | 48 seconds | 2% |
| `starter.py`, learning three times from each game with PPO | 48 seconds | 8%, from half as many games |
| [`train`](#use-the-ready-trainer), from nothing | 10 minutes | 33% |
| [`learn.py --imitate 1.5 --minutes 1.5`](#try-your-own-ideas-in-python) | 3 minutes | 45% |

The three runs of `starter.py` ran at the same time, so each had only a part of the computer. The last one is so strong because it first copies what the Expert plays. The leaderboard marks networks that continue from the Expert's file, but it cannot see this kind of copying. Say so in the name if you use it.

### What a network sees and answers

`tables.look()` in [envs.py](envs.py) returns three arrays for every seat, and `tables.step(choice)` plays the chosen moves.

| Array | What it holds |
| --- | --- |
| `seen` | `INPUTS` numbers: what a player in that seat can see. `look` in [expert.py](../seven_wonders/expert.py) lists them in order |
| `parts` | Up to six numbers for each legal move, such as "take Baths" or "pay 3 coins" |
| `legal` | Which places in the list of moves are filled |

The network turns `seen` into one number for each of the `PARTS`. A move scores the sum of its parts, and the highest score is played.

`envs.save_network("my.net", (w1, b1), (w2, b2))` writes the file, from arrays of any library. It takes one or two hidden layers, up to 512 wide, with ReLU between them. That limit is the same for everyone, so a better method wins and not a bigger computer at play time.

## Use the ready trainer

You need a C compiler. On a Mac, `xcode-select --install` provides one. On Debian and Ubuntu, also in WSL on Windows, run `sudo apt install git build-essential libopenblas-dev python3-venv`.

```sh
cd training
make train versus                                # build the trainer and the comparison
./train my.net --minutes 10                      # learn by self-play, or continue from my.net
./versus my.net ../seven_wonders/expert.bin      # play 2,000 games against the Expert
```

On an Apple M5, a network finished ahead of the Expert 12% of the time after 1 minute and 33% after 10. The Expert learned for 40. `./versus` compares any two networks, so use it to see whether a change helped.

`--threads` sets the processor cores to use, `--hidden` the size of a new network, and `--modules 0` trains on the base game only. Ctrl-C saves and stops.

No computer to train on? [The notebook](https://colab.research.google.com/github/itsjacklau/7-wonders/blob/main/training/train.ipynb) does the same on Google Colab.

## Write a bot, and let bots play each other

`match.py` plays the online game with networks, built-in bots and your own bots at the same tables, in the mix of games that the leaderboard uses. It needs Python 3.11 or later and no packages. It also prints the result for each kind of game, so you see what to train next. To compare only two networks, `./versus` is hundreds of times faster.

```sh
python3 match.py my.net expert hard --games 200
python3 match.py ../web/play_agent.py hard easy
python3 match.py my.net --output games.jsonl     # keep every game, with all its moves and scores
```

The first player sits at every table and the others fill the rest. [play_agent.py](../web/play_agent.py) is a complete bot. Change its function `choose`, which gets [what a player in its seat can see](../web/agent.md). It beats Easy and loses to Hard, so there is room to improve it. The same file can [join a game on the site](../docs/ai-agents.md#run-a-local-agent).

## Send it to the leaderboard

Every copy of the game has a leaderboard. If a friend runs one, use theirs. To run your own, start the game in the main folder with `python3 -m seven_wonders` and open <http://127.0.0.1:4173>. [Hosting](../docs/hosting.md) explains how others can join.

There, open **Train an AI**, choose the file and give it a name. It appears under **Leaderboard → Neural networks**, where anyone can also play against it. You can have three networks there.

- Any method is welcome. The site takes the files that `save_network`, `train` and `learn.py` write.
- A network that started from the Expert is welcome too, but the leaderboard says so.
- A file holds only numbers. The site never runs code that you send, so a bot written in Python cannot join the leaderboard.
- Select a network to see how it does against each of the others, in each kind of game, and next to your earlier versions. A step that is smaller than the ± says **About equal**. **Watch** replays any of the last 300 games, step by step.
- Each network plays at least 400 games at tables of 3 to 7. The Expert sits at every one, with other networks and the Hard and Medium bots. The mix of expansions is the one that `train` learns on.
- After 400 games a network can show **Beats the Hard bot**. That needs a rating above the bot by more than the ±. The highest one is the **Champion**.
- The rating comes from who finished ahead of whom, with the Expert fixed at 2000. 400 points more means finishing ahead 10 times out of 11.
- The ± after a rating holds the true strength at least 19 times out of 20. After 400 games it is about 35. Networks that are closer than that are about equal.
- To test this, slightly changed copies of the Expert played four separate seasons. After only 200 games each, all twelve ratings were between 1975 and 2048, where 2000 is right.
- Every game is a new deal. Playing the same deal from every seat, as in poker contests, did not help here: between networks of different strength, the results of 200 games spread 3.7 points instead of 3.0.

[arena.py](../seven_wonders/arena.py) does all of this. To play against a network without the leaderboard, copy it to `seven_wonders/expert.bin` and start the game. The Expert bot and the coach then use it.

## Try your own ideas in Python

The C engine also comes as Python environments, and `learn.py` is a small PyTorch trainer that is easy to change. They need a few packages:

```sh
python3 -m venv env && source env/bin/activate
pip install numpy torch gymnasium pettingzoo
python3 learn.py my.net --imitate 1.5 --minutes 1.5
python3 match.py my.net
```

Those three minutes made a network that won 89 of 100 games against Hard bots, where an equal player would win 22. Most of that comes from copying the Expert. From nothing, `--minutes 1.5 --expansions base` won 75 of 100 base games against Easy bots and 48 of 100 against Medium. Networks from `learn.py` and `train` have the same file format, so you can start with one and go on with the other.

| Step | Where | What happens |
| --- | --- | --- |
| Imitation learning | `imitate` in `learn.py` | The network guesses what a teacher plays. The teacher is the Expert or any file you give with `--teacher` |
| Self-play with PPO | `learn` in `learn.py`, or all of `train.c` | Moves that turned out better than expected become more likely |
| League | `self_play` in `learn.py` | At a quarter of the tables, some seats play as one of the last 12 versions of the network, so it does not forget how to beat them |
| Search | `search.c` | Looks ahead before each move, see below |

### Environments

| Use | Class | Interface |
| --- | --- | --- |
| Train fast | `envs.Tables` | Many games at once in numpy arrays, on every core. About 14,000 games a second with random moves on an M5 |
| One seat, with networks or chance in the others | `SevenWonders-v0` in `gym_env` | Gymnasium, also in `AsyncVectorEnv` with a process for each game |
| Every seat | `pettingzoo_env.AllSeats` | PettingZoo, parallel |

```python
import gymnasium
import numpy as np
from gym_env import EXPERT

env = gymnasium.make("SevenWonders-v0", players=4, expansions=["leaders", "cities"], opponents=[EXPERT, "my.net"])
seen, info = env.reset(seed=1)
over = False
while not over:
    seen, reward, over, _, info = env.step(np.random.choice(info["valid_actions"]))
print(info["place"], reward)            # place 0 is the winner
```

`reward=lambda place, players: float(place == 0)` counts only wins.

An action is a place in the list of legal moves. `valid_actions` and `action_mask` both say which places are filled. The list differs every time, so look at `parts` to know what a move does. It gives up to six numbers for each move, such as "take Baths" or "pay 3 coins". The network adds up the worth of the parts.

### Look ahead

`search` in `src/search.c` thinks before it moves. It deals the cards that its seat cannot see again at random, tries up to six moves that the network likes, plays every game to the end with the network, and changes the move only for a clear gain. It never reads the real hidden cards.

`make duel && ./duel ../seven_wonders/expert.bin 700` plays one seat with the search against the same network without it. With 32 imagined games for each move:

| Games | With the search | The same seat without it | An equal share |
| --- | --- | --- | --- |
| 700 with every expansion | 29% | 22% | 22% |
| 400 of the base game | 29% | 22% | 22% |

From Python, `Tables.search(network, table, seat)` gives its move. The site does not use it yet.

## How strong is it?

The network that is online now won, as one player against Hard bots at tables of 3 to 7, where an equal player would win 22%:

| Games | Won |
| --- | --- |
| Every expansion | 93% of 400 |
| A random mix of expansions | 82% of 400 |
| Base game only | 67% of 400 |

It beats Easy and Medium bots in 97% and 98% of 200 games with every expansion. It chooses a move in about 3 milliseconds in plain Python.

The network has two hidden layers of 256 and learned from 2.97 million games against itself, with 421 million decisions, in 40 minutes on an Apple M5.

### Does it know who is winning?

The network also estimates how well each seat will do. `make judge && ./judge ../seven_wonders/expert.bin` lets it play itself and compares that estimate with the result. In 1,500 games at tables of 3 to 7:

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
| `src/rules.h`, `src/rules.c` | The rules: set up a game, list the legal moves, take a turn, score, and deal the hidden cards again |
| `tables.py` | Writes `src/cards.h`, all cards and boards, from the Python engine's data |
| `src/network.h`, `src/network.c` | What the network sees, and its arithmetic |
| `src/train.c` | Self-play and learning, all in C |
| `src/search.h`, `src/search.c` | Looks ahead with the network |
| `src/batch.c`, `envs.py` | Many games at once, from Python |
| `gym_env.py`, `pettingzoo_env.py` | The two standard interfaces |
| `starter.py` | A simple training program in numpy, to start your own from |
| `learn.py` | Imitation learning and PPO in PyTorch |
| `match.py` | Lets networks, built-in bots and your own play each other |
| `train.ipynb` | Trains a network on Google Colab |
| `src/judge.c` | Tests whether the network knows who is winning, and fits the coach's chance to win |
| `src/versus.c` | Compares two networks |
| `src/duel.c` | Tests whether the search helps |
| `src/speed.c` | Times the rules, and runs `make check` |
| `src/api.c` | The functions that the test calls from Python |

## Change something

- **A card or board:** run `python3 training/tables.py`. The test fails while `cards.h` is out of date.
- **A rule:** change it in both engines, then run `python3 -S tests/test_native.py` from the main folder. `NATIVE_GAMES=2000` compares more games.
- **What the network sees or the parts of a move:** change `look` or `parts_of` in `network.c` and the same function in [expert.py](../seven_wonders/expert.py), then train a new network. An old one no longer fits.
- **The network that is online:** run `make judge && ./judge ../seven_wonders/expert.bin 6000` and put the numbers of its last formula in `advice` in `expert.py`, so that the coach's chance to win stays right.
