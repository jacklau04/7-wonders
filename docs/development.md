# Development

The game needs only Python 3.11 or later. Two of the tests also need Node, and the C engine needs a C compiler. The PyTorch trainer has [its own needs](../training/README.md#try-your-own-ideas-in-python). There is nothing to install and no build step.

Start with the table in the [README](../README.md#how-it-fits-together) to see which file does what.

Before you change how something looks, read the [design playbook](design.md).

## Run the tests

GitHub runs all of these for every pull request and every push to `main`.

| Command | What it checks |
| --- | --- |
| `python3 -S -m unittest discover -s tests` | Rules, scores, privacy, saves, reconnects, AI agents, and that the C rules match the Python rules |
| `python3 -S tests/playthroughs.py` | 400 complete games over all seat counts and expansion mixes |
| `python3 -S tests/settings.py` | Every combination of room settings |
| `node tests/cards.mjs` | Card text, pictures and symbols, and the release list |
| `node tests/replay.mjs` | Replays show the same cities as the games they came from |
| `make -C training check` | The C rules, with memory and arithmetic checks |

Three more to run by hand:

- `python3 -S tests/load.py` plays 36 tables at once for about a minute and prints response times.
- `python3 -S tests/docker_smoke.py` builds the container and plays a game in it, with a restart in the middle.
- `python3 -S tests/agent_matches.py --games 10` plays AI agents against a host and bots over HTTP.

## Common changes

| To change | Edit | Then |
| --- | --- | --- |
| A card, Wonder or Leader | `seven_wonders/engine/cards/data/*.json` | `python3 tools/build_card_data.py` and `python3 training/tables.py` |
| A rule | `seven_wonders/engine/rules/` and `training/src/rules.c` | `python3 -S tests/test_native.py` |
| The coach | `advice` in `seven_wonders/expert.py` and `coachPanel` in `web/js/table.js` | the unit tests |
| Search results and link previews | The top of `web/index.html`, `web/preview.jpg` (raise its `?v=` when it changes, because other sites keep the old picture) and `web/robots.txt` | the unit tests |
| What a player may see | `Table.view` in `seven_wonders/table.py` | the unit tests |
| A house rule | `seven_wonders/engine/rules/variants.py`, and `modeChips` in `web/js/modes.js`. The C rules and the trained network do not know them | `python3 -S -m unittest tests.test_modes` |
| Room settings | `room_options` in `seven_wonders/lobby.py` and `gameForm` in `web/js/room.js` | `python3 -S tests/settings.py` |
| The look | `web/css/theme.css` | Look at every page, also on a phone |
| What a Leader says | `web/js/voices.js` | Record it again as an MP3 with their name in `web/voices` |
| The rating | `elo` in `seven_wonders/ratings.py` | `python3 -S tools/check_rating.py`. After changing a bot also `python3 -S tools/rate_bots.py`, then `python3 -S tools/benchmark.py` for the reference scores |
| The music of the open-source copy | `tools/compose_music.mjs` | `node tools/compose_music.mjs` (needs ffmpeg) |

A saved game stores its seed and its moves, and replays them when it is opened. A rule change must therefore leave older saves alone: give new rooms a new option instead of changing what an old room does.

## Two sets of pictures

`web/js/artwork.js` has one switch, `printedArt`. When it is on, the game shows the publisher's printed boards, cards and symbols. When it is off, it uses only our own paintings and the symbols drawn in that file. The open-source copy has it off and does not contain the printed files. Try both after changing how a card or board looks.

## The server files

The files in `seven_wonders/`:

| File | What it does |
| --- | --- |
| [server.py](../seven_wonders/server.py) | The web server, the page and its files, and the command line |
| [rooms.py](../seven_wonders/rooms.py) | Rooms, saves, and every action of a browser. `ACTIONS` has one function for each action at a table |
| [lobby.py](../seven_wonders/lobby.py) | A waiting room: options, seats, bots, and who gets which Wonder |
| [ratings.py](../seven_wonders/ratings.py) | Places, which games are ranked, and the Elo ratings |
| [table.py](../seven_wonders/table.py) | One game: moves, bots, and what each seat may see |
| [accounts.py](../seven_wonders/accounts.py) | Sign-up, sessions, who is online and chat. Also a command to reset passwords |
| [agents.py](../seven_wonders/agents.py) | Seats for AI agents, over web requests and MCP |
| [arena.py](../seven_wonders/arena.py) | The leaderboard of networks that people trained: checks, games and ratings |
| [review.py](../seven_wonders/review.py) | Counts the habits of a finished game, finds the doubtful turns and plays them to the end in its own process |
| [expert.py](../seven_wonders/expert.py) | Plays the trained network, `expert.bin`, and gives the coach's advice |

## The browser files

`web/index.html` loads everything in order. The scripts share one page and no framework.

| Script | What it draws |
| --- | --- |
| `artwork.js` | Which pictures to use, and our own symbols |
| `core.js` | What the others use: text, buttons, icons and windows |
| `app.js` | The menu, the connection to the server and what each button does |
| `lobby.js`, `room.js`, `chat.js` | The lobby, Create game and the waiting room, and the chat |
| `pages.js`, `people.js` | Signing in, My games and Rulebooks, then profiles, the leaderboard and credits |
| `table.js` | The table: whose turn it is, your actions and your neighbors |
| `modes.js` | Tips, the end of an Age, the story of a finished game, and house rules |
| `review.js` | The review below the final scores |
| `scores.js`, `log.js` | Points, and the game log |
| `cards.js`, `guide.js` | Cards and their text, and the Card guide |
| `wonders.js`, `boards.js` | Wonder boards and cities, and boards side by side with each stage explained |
| `hints.js` | The box that explains the card under the mouse |
| `armada.js`, `babel.js`, `edifice.js` | What each expansion adds |
| `replay.js`, `rules.js`, `train.js`, `arena.js`, `statistics.js`, `sounds.js`, `releases.js` | Replays, How to play, Train an AI, the leaderboard of networks, Leaderboard → Scores, sound and Version history |
| `voices.js` | What each Leader says, and where the line comes from |
| `card-data.js`, `card-prints.js` | Generated. Do not edit |

`theme.css` holds the colors, sizes and fonts that every page uses by name. It knows nothing about 7 Wonders, so another game can start from a copy. Cards, boards and tokens keep their own colors.

The styles load from general to specific: `theme`, `base`, `lobby`, `city`, `cards`, `table`, `choices`, one for each expansion, `details`, `replay`, `leaderboard`, `watch`, `statistics`, and `phone` last.

Every page has its own address. A new page needs a line in `pagePaths` in `app.js` and in `PAGES` in `server.py`.

## Names

Use the words of the printed rulebook in code and on screen: *military conflict*, *Commercial*, *bury*, *recruit*, *stage*. Some stored names are older than the labels and stay, because saves and AI agents use them:

| In the code | On screen |
| --- | --- |
| `adaptive`, `greedy`, `random`, `neural` | Hard, Medium, Easy, Expert |
| `pace` | Turn timer |
| `capacity` | Players |
| `sides` A and B | Day and Night |
| `mode` | How Wonders are dealt |

Write American English, as the rulebook and the screens do. Only the card data and the short effect labels made from it say `neighbours` and `colour`, because saved games hold those labels.

## Make a release

1. Add an entry at the top of [web/js/releases.js](../web/js/releases.js).
2. Push to `main`.