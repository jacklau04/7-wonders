# Hosting

One person runs the game, and everyone else opens its address in a browser. Each server has its own accounts, games and leaderboard, so friends who want to play together need the same address.

| Where it runs | Who can join | Start here |
| --- | --- | --- |
| A NAS, a VPS or any computer with Docker | Friends anywhere, by invitation | [Docker and Tailscale](#on-a-nas-or-vps-with-docker-and-tailscale) |
| Your own computer | Friends anywhere, by invitation | [Python and Tailscale](#on-your-computer-with-tailscale) |
| Your own computer | People on your Wi-Fi | [Home network](#on-your-home-network) |
| A web host | Anyone with the address | [Online](#online) |

## On a NAS or VPS, with Docker and Tailscale

[Tailscale](https://tailscale.com/) connects your devices and invited friends in a private network. The game gets an HTTPS address there, and you open no ports on your router or server.

1. In the [Tailscale admin page](https://login.tailscale.com/admin/dns), turn on **MagicDNS** and **HTTPS Certificates**.
2. Put [compose.tailscale.yaml](../deploy/compose.tailscale.yaml) in a new folder on the server and start it:

   ```sh
   docker compose -f compose.tailscale.yaml up -d
   docker compose -f compose.tailscale.yaml logs tailscale
   ```

3. Open the sign-in link in that log once. From then on the game starts with the server.
4. Open `https://7-wonders.YOUR-NETWORK.ts.net`. The admin page shows the name of your network. The first visit can take a minute, while Tailscale fetches the certificate.
5. [Share that one device](https://tailscale.com/kb/1084/sharing) with your friends. They install Tailscale, accept, sign up in the game and play. They see nothing else on your network.

**On a Synology, QNAP, Unraid or TrueNAS** you need no terminal. Create a new Compose project in Container Manager, Container Station, Portainer or Dockge, paste in the contents of the file, and start it. The sign-in link is in the log of the `tailscale` container.

You can put these settings in a file named `.env` beside the Compose file, or in your NAS app's environment settings:

| Setting | What it does |
| --- | --- |
| `FUNNEL=true` | Opens the game to the whole internet at the same address, so friends need no Tailscale. Allow [Funnel](https://tailscale.com/kb/1223/funnel) in your network first. Anyone who finds the address can then sign up |
| `TS_AUTHKEY=…` | Signs in with a [key](https://login.tailscale.com/admin/settings/keys) instead of the link. Keep it secret |
| `GAME_NAME=…` | Another first part of the address |
| `GAME_BIND=192.168.1.40` | Also opens the game on your home network, at this address of the server and port 4174 |
| `EXPERT_BOT=1` | Keeps the [Expert bot](#choose-who-can-use-the-expert-bot) to account 1 |

### Get new versions

A server does not update by itself. Run these two commands in the folder of the file. Games and accounts stay, and a game in progress continues.

```sh
docker compose -f compose.tailscale.yaml pull
docker compose -f compose.tailscale.yaml up -d
```

To do it every night at 5, add this line with `crontab -e`, or put the commands in a scheduled task of your NAS:

```
0 5 * * * cd /path/to/folder && docker compose -f compose.tailscale.yaml pull -q && docker compose -f compose.tailscale.yaml up -d
```

[Packages](https://github.com/itsjacklau/7-wonders/pkgs/container/7-wonders) lists the newest image. **Version history** at the bottom of the lobby shows what your server runs.

## On your computer, with Tailscale

You need Python 3.11 or later, and Tailscale installed and signed in. Turn on MagicDNS and HTTPS as in step 1 above, then run:

```sh
python3 -m seven_wonders --tailscale
```

It prints the address, such as `https://my-mac.tail1234.ts.net/`. Share your computer with friends as in step 5. Control-C stops the server and the sharing. If Tailscale already shares something on that computer, the server says so and changes nothing.

## On your home network

With Python, run `python3 -m seven_wonders --lan`. On a Mac you can double-click **Host on Wi-Fi.command**.

1. On the host Mac, double-click **Host on Wi-Fi.command** or run `python3 -m seven_wonders --lan` from this folder. Keep the Terminal window open. If macOS asks about incoming connections, allow them only when you want to host on your trusted network.
2. Use the Wi-Fi address printed in Terminal, typically `http://192.168.x.x:4174/`. Everyone, including the host, should open this same address. A localhost address refers to the device opening it.
3. Each person chooses **Sign up** once and creates a local username and a unique password of 8–128 characters. Later use **Log in**. No email, internet connection or external game account is needed. Use separate devices or separate browser profiles for different players.
4. The host picks **Create game** and chooses a **Quick setup** (Base game, Leaders, Leaders and Cities, or All expansions) or sets the players, expansions, Wonder settings and turn timer separately. The name and room password are optional. Anyone signed in on this server can see room names and watch a game in progress, without seeing hands. A room password keeps others out.
5. Friends click **Join** beside the name in **Lobby → Open**, or use the five-character code or invitation link. A locked room also asks for its room password. Use **My games** to resume a seat, including from another device.
6. Guests click **Ready to play**. The host can add bots, remove players before the game, and start when there are at least three seats occupied and all guests are ready. Use the speech bubble in the lobby or **Chat** at the table. The lobby and each table have separate conversations.
7. Press Control-C in the server window to stop. The next launch restores saved games and accounts.

With Docker, download [compose.yaml](../deploy/compose.yaml) and run `docker compose up -d`. In the `deploy` folder of the source code, `docker compose up -d --build` builds the game from your own files. It opens at <http://127.0.0.1:4174> on that computer. To let others in, add `GAME_BIND=192.168.1.40` to `.env`, with the computer's own address.

This way uses plain HTTP and open sign-up. Keep it on a network that you trust, choose passwords that you use nowhere else, and do not forward the port to the internet.

To try the game alone, run `python3 -m seven_wonders` or double-click **Play on this Mac.command**. It keeps separate accounts and games.

## Online

Any host that runs Python and keeps a folder will do. `deploy/azure.py` publishes to an Azure App Service whose names are at the top of that file.

Accounts and saves are in `/home/data` on the app and survive restarts and new versions. Keep the app at one instance, because games are cached in memory.

### Check that it runs

`GET /healthz` checks the data folder permissions and reads the accounts database. It returns the build ID when healthy or HTTP 503 when storage is unavailable. Docker uses this check. `deploy/azure.py` checks both the health response and the homepage for the expected build. If a proxy caches assets, preserve the build query string and `Vary: Accept-Encoding`. Keep pages revalidating and API responses private. The server keeps up to 64 tables in memory and reloads older ones from their saves.

Each room has its own lock, so a slow table or a slow save does not hold up the others. The comment at `ROOMS` in `seven_wonders/server.py` gives the order in which to take locks. `python3 -S tests/load.py` plays 36 tables at once for about a minute and prints response times. Add `--disk 5 --think 5` to act like a server that saves to a network drive.

## Choose who can use the Expert bot and the coach

The Expert bot is a trained network. The other levels follow plain rules. It also gives the advice of the coach in practice games. By default everyone on a server can use both. To keep them to yourself, set `EXPERT_BOT` to your account number, or to several with commas between them. `python3 -m seven_wonders.accounts list` shows the numbers.

Others then see Easy, Medium and Hard. They can still play in a room where you added an Expert bot. AI agents cannot choose it at their own tables.
## The leaderboard of networks

People can send a [network they trained](../training/README.md#send-it-to-the-leaderboard). The server then starts a second program at the lowest priority, which plays the games and stops when every network has played 400. An admin can withdraw any network. Results for each kind of game are counted from version 1.36.0, and from the games that were still kept then. The last 300 games stay in `accounts.sqlite` for people to watch.

## Look after the accounts

```sh
python3 -m seven_wonders.accounts list             # every account and its number
python3 -m seven_wonders.accounts admin NAME       # let someone close and delete any game
python3 -m seven_wonders.accounts password NAME    # make a new password for someone who forgot theirs
```

With Docker, put `docker compose exec game` in front, and add `-f compose.tailscale.yaml` after `compose` if you use that file. For another data folder, add `--data FOLDER`.

## Saves and backups

Everything is in one folder: `data/family/` with Python, or the `game-data` volume with Docker. It holds `accounts.sqlite`, the networks that people sent, and one file for each room, written after every move. Copy the whole folder while the server is stopped. With Docker:

```sh
docker compose stop game
docker compose cp game:/app/data/family/. ./backup
docker compose start game
```

Keep the folder and its backups private. They hold sign-ins, chat, hands and seeds. `docker compose down` keeps the volume, and `down -v` deletes it.

Passwords are stored only as salted scrypt hashes. A sign-in lasts 30 days. A game that is under way keeps the rules it started with after an update.
