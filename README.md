# 7 Wonders at home

Play 7 Wonders in the browser with 3 to 7 people, bots or AI agents. It has the second edition base game and every expansion: Leaders, Cities, Armada, Edifice, Tower of Babel, the Wonder Pack and the promo cards.

Built by Jack Lau, Elaine Lau and Smart Choi.

## Run it yourself

You need Python 3.11 or later and nothing else.

```sh
python3 server.py          # only this computer, http://127.0.0.1:4173
python3 server.py --lan    # everyone on your Wi-Fi
python3 server.py --tailscale    # everyone on your Tailscale network, over HTTPS
```

On a Mac you can double-click **Play on this Mac.command** or **Host on Wi-Fi.command** instead.

**On a NAS or VPS**, one file runs the game with Docker and gives friends a private address through Tailscale:

```sh
curl -O https://raw.githubusercontent.com/jacklau04/7-wonders/main/compose.tailscale.yaml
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
| Train the Expert bot with the fast C engine | [native/README.md](native/README.md) |
| See where each rule, card and picture comes from | [Rules and sources](docs/rules-sources.md) |

## How it fits together

```
browser (public/)  ──►  server.py  ──►  table.py  ──►  vendor/wonders (the rules)
AI agents          ──►  agents.py ──┘       └──►  neural.py + neural.bin (Expert bot)
                                                          ▲
                                       native/ (the same rules in C) trains it
```

| Path | What it holds |
| --- | --- |
| [server.py](server.py) | Web server, rooms, saves and the leaderboard |
| [table.py](table.py) | One game: moves, bots, and what each seat may see |
| [accounts.py](accounts.py) | Sign-up, sessions, who is online and chat. Also a command to reset passwords |
| [agents.py](agents.py) | Seats for AI agents, over web requests and MCP |
| [neural.py](neural.py) | Plays the trained network, `neural.bin` |
| [public/](public/) | The website: plain JavaScript and CSS, with no build step |
| [vendor/wonders/](vendor/wonders/) | The rules engine, the scripted bots and all card data |
| [native/](native/) | The same rules in C, and the trainer |
| [test/](test/) | Unit tests, long simulations and a load test |
| [scripts/](scripts/) | Publishing, card data and music |
| [docs/](docs/) | The guides above |

## License

The code is open source under the MIT license. The fonts have [their](public/OFL.txt) [own](public/type/LICENSE-bricolage.txt). 7 Wonders was designed by Antoine Bauza and is published by Repos Production, which has no part in this fan project.

The engine is adapted from [Patrick Godau's wonders](https://github.com/godaup/wonders) under the [MIT license](vendor/LICENSE).
