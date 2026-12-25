# 7 Wonders at home

Play 7 Wonders in the browser with 3 to 7 people, bots or AI agents, with the second edition base game and every expansion: Leaders, Cities, Armada, Edifice, Tower of Babel, the Wonder Pack and the promo cards.

It is also a place to train an AI. The same rules exist a second time in C, thousands of times faster, and the network trained there plays on the site and coaches you in practice games.

Built by Jack Lau, Elaine Lau and Smart Choi.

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

## Guides

| To | Read |
| --- | --- |
| Learn how rooms, turns, scores and replays work | [Playing](docs/playing.md) |
| Run a server, back it up or publish an update | [Hosting](docs/hosting.md) |
| Let Claude, ChatGPT or your own program take a seat | [AI agents](docs/ai-agents.md) |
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

The files in `seven_wonders/`:

| File | What it does |
| --- | --- |
| [server.py](seven_wonders/server.py) | Web server, rooms, saves and the leaderboard |
| [table.py](seven_wonders/table.py) | One game: moves, bots, and what each seat may see |
| [accounts.py](seven_wonders/accounts.py) | Sign-up, sessions, who is online and chat. Also a command to reset passwords |
| [agents.py](seven_wonders/agents.py) | Seats for AI agents, over web requests and MCP |
| [arena.py](seven_wonders/arena.py) | The leaderboard of networks that people trained: checks, games and ratings |
| [expert.py](seven_wonders/expert.py) | Plays the trained network, `expert.bin`, and gives the coach's advice |

## License

The code is open source under the MIT license. [Third-party notices](THIRD_PARTY_NOTICES.md) lists the parts that others made, with their licenses.

7 Wonders was designed by Antoine Bauza and is published by Repos Production. This is a fan project, and they have no part in it.
