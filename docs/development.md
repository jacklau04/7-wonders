# Development

The game needs only Python 3.11 or later. Two of the tests also need Node, and the C engine needs a C compiler. There is nothing to install and no build step.

Start with the table in the [README](../README.md#how-it-fits-together) to see which file does what.

## Run the tests

GitHub runs all of these for every pull request and every push to `main`.

| Command | What it checks |
| --- | --- |
| `python3 -S -m unittest discover -s test` | Rules, scores, privacy, saves, reconnects, AI agents, and that the C rules match the Python rules |
| `python3 -S test/playthroughs.py` | 400 complete games over all seat counts and expansion mixes |
| `python3 -S test/settings.py` | 15,984 combinations of room settings |
| `node test/cards.mjs` | Card text, pictures and symbols, and the release list |
| `node test/replay.mjs` | Replays show the same cities as the games they came from |
| `make -C native check` | The C rules, with memory and arithmetic checks |

Three more to run by hand:

- `python3 -S test/load.py` plays 36 tables at once for about a minute and prints response times.
- `python3 -S test/docker_smoke.py` builds the container and plays a game in it, with a restart in the middle.
- `python3 -S test/agent_matches.py --games 10` plays AI agents against a host and bots over HTTP.

## Common changes

| To change | Edit | Then |
| --- | --- | --- |
| A card, Wonder or Leader | `vendor/wonders/cards/data/*.json` | `python3 scripts/build_card_data.py` and `python3 native/cards.py` |
| A rule | `vendor/wonders/engine/` and `native/rules.c` | `python3 -S test/test_native.py` |
| What a player may see | `Table.view` in `table.py` | the unit tests |
| Room settings | `room_options` in `server.py` and `gameForm` in `public/app.js` | `python3 -S test/settings.py` |
| The look | `public/theme.css` | Look at every page, also on a phone |
| What a Leader says | `public/voices.js` | Record it again as an MP3 with their name in `public/voices` |
| The rating | `elo` in `server.py` | `python3 -S scripts/check_rating.py` |
| The music of the open-source copy | `scripts/compose_music.mjs` | `node scripts/compose_music.mjs` (needs ffmpeg) |

A saved game stores its seed and its moves, and replays them when it is opened. A rule change must therefore leave older saves alone: give new rooms a new option instead of changing what an old room does.

## Two sets of pictures

`public/artwork.js` has one switch, `printedArt`. When it is on, the game shows the publisher's printed boards, cards and symbols. When it is off, it uses only our own paintings and the symbols drawn in that file. The open-source copy has it off and does not contain the printed files. Try both after changing how a card or board looks.

## The browser files

`public/index.html` loads everything in order. The scripts share one page and no framework.

| Script | What it draws |
| --- | --- |
| `artwork.js` | Which pictures to use, and our own symbols |
| `app.js` | Pages, the lobby, the waiting room and the connection to the server |
| `table-view.js` | The table: actions, hints, scores and the log |
| `cards.js` | Cards and their text |
| `wonders.js` | Wonder boards and cities |
| `armada.js`, `babel.js`, `edifice.js` | What each expansion adds |
| `replay.js`, `rules.js`, `sounds.js`, `releases.js` | Replays, How to play, sound and Version history |
| `voices.js` | What each Leader says, and where the line comes from |
| `card-data.js`, `card-prints.js` | Generated. Do not edit |

`theme.css` holds the colors, sizes and fonts that every page uses by name. It knows nothing about 7 Wonders, so another game can start from a copy. Cards, boards and tokens keep their own colors.

The styles load from general to specific: `theme`, `base`, `lobby`, `city`, `cards`, `table`, `choices`, one for each expansion, `details`, `replay`, `leaderboard`, `watch`, and `phone` last.

## Names

Use the words of the printed rulebook in code and on screen: *military conflict*, *Commercial*, *bury*, *recruit*, *stage*. Some stored names are older than the labels and stay, because saves and AI agents use them:

| In the code | On screen |
| --- | --- |
| `adaptive`, `greedy`, `random`, `neural` | Hard, Medium, Easy, Expert |
| `pace` | Turn timer |
| `capacity` | Players |
| `sides` A and B | Day and Night |
| `mode` | How Wonders are dealt |

## Make a release

1. Add an entry at the top of [public/releases.js](../public/releases.js).
2. Push to `main`.