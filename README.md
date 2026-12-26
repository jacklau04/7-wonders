# 7 Wonders at home

Play 7 Wonders in the browser with friends, bots or AI agents. All expansions are in it, it runs on Python alone, and after a game it shows you which turns cost you points.

![A game against three bots](docs/images/game.jpg)

[Run it](#run-it-yourself) · [Train an AI](#train-an-ai) · [Guides](#guides) · [How it fits together](#how-it-fits-together) · [Contribute](CONTRIBUTING.md)

## What you can do

- **Play the whole game.** 3 to 7 players, the second edition base game, and Leaders, Cities, Armada, Edifice, Tower of Babel, the Wonder Pack and the promo cards in any combination. The game checks every rule and shows what each move costs.
- **Play your way.** Live or over several days, alone or in teams, on a computer or a phone. House rules add secret ambitions, decrees and a siege that the table fights together.
- **Learn from every game.** Replay it step by step, see where the points between you and the winner came from, and let the server play your doubtful turns to the end with another card.
- **Meet a trained opponent.** Bots go from Easy to Expert. The Expert is a neural network that learned by playing itself, and it coaches you in practice games.
- **Bring your own AI.** Claude, ChatGPT or your own program can [take a seat](docs/ai-agents.md). A network you trained can [climb the leaderboard](#train-an-ai).

![The review of a finished game](docs/images/review.jpg)

## Run it yourself

You need Python 3.11 or later and nothing else.

```sh
python3 -m seven_wonders                # only this computer, http://127.0.0.1:4173
python3 -m seven_wonders --lan          # everyone on your Wi-Fi
python3 -m seven_wonders --tailscale    # everyone on your Tailscale network, over HTTPS
```

On a Mac you can double-click a file in [deploy/mac](deploy/mac/) instead.

**On a NAS or VPS**, one file runs the game with Docker and gives friends a private address through Tailscale:

```sh
curl -O https://raw.githubusercontent.com/itsjacklau/7-wonders/main/deploy/compose.tailscale.yaml
docker compose -f compose.tailscale.yaml up -d
docker compose -f compose.tailscale.yaml logs tailscale    # shows a link to sign in, once
```

[Hosting](docs/hosting.md) has every step, and the other ways to run it.

## Train an AI

The rules exist a second time in C, thousands of times faster, so a laptop is enough. You need a C compiler. In about 12 minutes this trains a network by self-play and compares it with the Expert bot. On an Apple M5 it finished ahead of the Expert in 33% of the games, where an equal network gets 50%.

```sh
git clone https://github.com/itsjacklau/7-wonders
cd 7-wonders/training
make train versus
./train my.net --minutes 10
./versus my.net ../seven_wonders/expert.bin
```

Or use your own method, with numpy, PyTorch, Gymnasium or PettingZoo. The [training guide](training/README.md) starts with a complete example of about 100 lines, and a [notebook](https://colab.research.google.com/github/itsjacklau/7-wonders/blob/main/training/train.ipynb) needs no installation.

**Compare networks.** Every copy of the game has a leaderboard. Start the game, open **Train an AI** and send your file. It plays at least 400 games against the bots and the networks of your friends. You see its rating, the kinds of game it is good at, and whether your new version is really better.

![The leaderboard of networks](docs/images/arena.jpg)

## Guides

| To | Read |
| --- | --- |
| Learn how rooms, turns, scores and replays work | [Playing](docs/playing.md) |
| Run a server, back it up or publish an update | [Hosting](docs/hosting.md) |
| Let Claude, ChatGPT or your own program take a seat | [AI agents](docs/ai-agents.md) |
| Suggest a change | [Contributing](CONTRIBUTING.md) |
| Change the code, run the tests or make a release | [Development](docs/development.md) |
| Train your own network, in C or in Python | [Training](training/README.md) |
| See where each rule, card and picture comes from | [Rules and sources](docs/rules-sources.md) |

## How it fits together

```
 you, in a browser ──►  web/  ──►  seven_wonders/server.py  ──►  table.py  ──►  engine/  the rules
 an AI agent       ──►  agents.py ──────────────────────────────────┘ └──►  expert.py  Expert bot and coach
                                                                                ▲
                                       training/  the same rules in C, self-play ┘
```

| Folder | What it holds |
| --- | --- |
| [seven_wonders/](seven_wonders/) | The game server, in Python without any packages |
| [seven_wonders/engine/](seven_wonders/engine/) | The rules, the cards as data, and the scripted bots |
| [web/](web/) | The website: plain JavaScript and CSS, with no build step |
| [training/](training/) | The rules in C, the trainer, and environments for Gymnasium, PettingZoo and PyTorch |
| [deploy/](deploy/) | Docker, Azure and the files to double-click on a Mac |
| [tests/](tests/) | Unit tests, long simulations and a load test |
| [tools/](tools/) | Card data, sound and publishing |
| [docs/](docs/) | The guides above |

## License and credits

Built by Jack Lau, Elaine Lau and Smart Choi. The code is open source under the MIT license. [Third-party notices](THIRD_PARTY_NOTICES.md) lists the parts that others made, with their licenses.

7 Wonders was designed by Antoine Bauza and is published by Repos Production. This is a fan project, and they have no part in it.
