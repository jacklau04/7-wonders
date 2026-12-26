"""Local-only accounts, sessions, presence and short chat histories."""

import argparse
import base64
import json
from contextlib import closing, contextmanager
from hashlib import sha256, scrypt
from hmac import compare_digest
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time

TTL = 30 * 86400
# One scrypt takes 32 MB, so a crowd that signs in takes turns.
HASHING = threading.Lock()

# How networks did against the Expert (number -1) in each kind of game, from the games that were kept. See arena.kinds.
OLDER_GAMES = """
INSERT OR REPLACE INTO network_kinds
WITH seat AS (SELECT g.id AS game, json_extract(s.value, '$.id') AS id, json_extract(s.value, '$.place') AS place,
    CASE json_array_length(g.expansions) WHEN 0 THEN 'base' WHEN 7 THEN 'all' ELSE 'some' END AS mix,
    CASE WHEN json_array_length(g.seats) < 5 THEN 'few' ELSE 'many' END AS size
  FROM network_games g, json_each(g.seats) s),
met AS (SELECT a.id, a.mix, a.size, CASE WHEN a.place < e.place THEN 1 WHEN a.place = e.place THEN 0.5 ELSE 0 END AS ahead
  FROM seat a JOIN seat e ON a.game = e.game AND e.id = -1 WHERE a.id <> -1)
SELECT id, mix, count(*), sum(ahead) FROM met GROUP BY id, mix
UNION ALL SELECT id, size, count(*), sum(ahead) FROM met GROUP BY id, size
"""


@contextmanager
def database(folder):
    with closing(sqlite3.connect(folder / "accounts.sqlite", timeout=30)) as db, db:
        db.row_factory = sqlite3.Row
        if db.execute("PRAGMA user_version").fetchone()[0] < 9:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY, name TEXT, normalized TEXT UNIQUE, salt BLOB, verifier BLOB);
            CREATE TABLE IF NOT EXISTS portraits (uid INTEGER PRIMARY KEY, avatar INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS photos (key TEXT PRIMARY KEY, uid INTEGER, image BLOB);
            CREATE TABLE IF NOT EXISTS sessions (
              hash TEXT PRIMARY KEY, uid INTEGER, expires INT, seen INT, playing INT);
            CREATE TABLE IF NOT EXISTS messages (
              id INTEGER PRIMARY KEY, channel TEXT, uid INT, body TEXT, sent INT);
            CREATE TABLE IF NOT EXISTS admins (uid INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value INT);
            CREATE TABLE IF NOT EXISTS guests (uid TEXT PRIMARY KEY, name TEXT);
            CREATE TABLE IF NOT EXISTS links (uid INTEGER, site TEXT, handle TEXT, PRIMARY KEY (uid, site));
            CREATE INDEX IF NOT EXISTS channel_idx ON messages(channel, id);
            CREATE TABLE IF NOT EXISTS networks (
              id INTEGER PRIMARY KEY, uid INTEGER, name TEXT, digest TEXT UNIQUE, hidden INT, sent INT,
              games INT NOT NULL DEFAULT 0, rating REAL NOT NULL DEFAULT 2000, active INT NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS network_pairs (a INTEGER, b INTEGER, games INT, ahead REAL, PRIMARY KEY (a, b));
            INSERT OR IGNORE INTO networks (id, name) VALUES (-1, 'Expert bot'), (-2, 'Hard bot'), (-3, 'Medium bot');
            CREATE TABLE IF NOT EXISTS network_games (id INTEGER PRIMARY KEY, played INT, expansions TEXT, seats TEXT, review BLOB);
            CREATE TABLE IF NOT EXISTS network_kinds (id INTEGER, kind TEXT, games INT, ahead REAL, PRIMARY KEY (id, kind));
            """)
            if "expert" not in [column["name"] for column in db.execute("PRAGMA table_info(networks)")]:
                db.execute("ALTER TABLE networks ADD COLUMN expert INT NOT NULL DEFAULT 0")  # it started from the Expert
            if "agent" not in [column["name"] for column in db.execute("PRAGMA table_info(networks)")]:
                db.execute("ALTER TABLE networks ADD COLUMN agent TEXT")  # the digest of its pass, only for an AI agent
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA user_version").fetchone()[0] < 6:  # nobody else was faster
                db.execute(OLDER_GAMES)
            if "agent" not in [column["name"] for column in db.execute("PRAGMA table_info(users)")]:
                db.execute("ALTER TABLE users ADD COLUMN agent INT NOT NULL DEFAULT 0")  # an AI agent plays with this account
            if "readers" not in [column["name"] for column in db.execute("PRAGMA table_info(messages)")]:
                db.execute("ALTER TABLE messages ADD COLUMN readers TEXT")  # who was online when it was sent, only in the lobby
            db.execute("PRAGMA user_version = 9")
            db.commit()
        yield db


def get(db, key, default):
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, value))


def session_id(token):
    return sha256(token.encode()).hexdigest()


def verifier(password, salt):
    with HASHING:
        return scrypt(
            password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024 * 1024
        )


def check_new(password):
    if not 8 <= len(password) <= 128:
        raise ValueError("Choose a password with 8–128 characters.")


def change_password(db, user, token, q):
    """Other devices are signed out, in case someone else knew the old password."""
    row = db.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()
    if not compare_digest(
        verifier(str(q.get("current", "")), row["salt"]), row["verifier"]
    ):
        raise ValueError("Your current password is incorrect.")
    password = str(q.get("password", ""))
    check_new(password)
    salt = secrets.token_bytes(16)
    db.execute(
        "UPDATE users SET salt=?, verifier=? WHERE id=?",
        (salt, verifier(password, salt), user["id"]),
    )
    db.execute(
        "DELETE FROM sessions WHERE uid=? AND hash!=?", (user["id"], session_id(token))
    )


def player_name(q):
    name = str(q.get("name", "")).strip()
    if not re.fullmatch(r"[\w .-]{2,20}", name):
        raise ValueError(
            "Use 2–20 letters, numbers, spaces, dots, underscores or dashes."
        )
    return name


def set_portrait(db, user, q):
    """Use a painted portrait (a number) or an uploaded photo (the key of its address)."""
    choice = q.get("avatar")
    if q.get("photo"):
        try:
            image = base64.b64decode(str(q["photo"]), validate=True)
        except ValueError:
            image = b""
        # The page has already cut the photo to a small square JPEG.
        if not (image.startswith(b"\xff\xd8\xff") and len(image) <= 45000):
            raise ValueError("Choose another photo.")
        choice = "p" + secrets.token_hex(12)
    elif choice != user["avatar"] and not (type(choice) is int and choice in range(55)):
        raise ValueError("Choose a portrait.")
    if choice != user["avatar"]:
        db.execute("DELETE FROM photos WHERE uid=?", (user["id"],))
        db.execute("INSERT OR REPLACE INTO portraits VALUES (?,?)", (user["id"], choice))
    if q.get("photo"):
        db.execute("INSERT INTO photos VALUES (?,?,?)", (choice, user["id"], image))
    return choice


# The profiles a player can link to. Only the handle is stored, so a link can never lead anywhere else.
SITES = {
    "linkedin": ("LinkedIn", r"linkedin\.com/in/", r"[A-Za-z0-9_%-]{3,100}"),
    "x": ("X", r"(?:x|twitter)\.com/", r"[A-Za-z0-9_]{1,15}"),
    "instagram": ("Instagram", r"instagram\.com/", r"[A-Za-z0-9_.]{1,30}"),
    "github": ("GitHub", r"github\.com/", r"[A-Za-z0-9-]{1,39}"),
}


def social_handle(site, text):
    """The handle in what someone typed: a name, @name or the address of the profile."""
    title, address, handle = SITES[site]
    text = str(text or "").strip()
    if not text:
        return ""
    found = re.fullmatch(rf"(?:(?:https?://)?(?:[a-z]+\.)?{address}|@)?({handle})/?(?:[?#].*)?", text, re.I | re.A)
    if not found:
        raise ValueError(f"Enter your {title} name or the address of your {title} profile.")
    return found[1]


def set_links(db, user, links):
    if not isinstance(links, dict):
        raise ValueError("Check your profile links.")
    for site in SITES:
        handle = social_handle(site, links.get(site))
        db.execute("DELETE FROM links WHERE uid=? AND site=?", (user["id"], site))
        if handle:
            db.execute("INSERT INTO links VALUES (?,?,?)", (user["id"], site, handle))


def all_links(db):
    """``{user id: {site: handle}}`` for everyone who added a link."""
    links = {}
    for uid, site, handle in db.execute("SELECT uid,site,handle FROM links ORDER BY uid,site"):
        links.setdefault(uid, {})[site] = handle
    return links


def agents(db):
    """The accounts that an AI agent plays with, as a set of ids. The arena has its own agents, see arena.enter."""
    return {uid for uid, in db.execute("SELECT id FROM users WHERE agent")}


def set_agent(db, user, agent):
    db.execute("UPDATE users SET agent=? WHERE id=?", (agent, user["id"]))


def photo(db, key):
    row = db.execute("SELECT image FROM photos WHERE key=?", (key,)).fetchone()
    return row and row["image"]


def rename(db, user, name):
    if db.execute(
        "SELECT 1 FROM users WHERE normalized=? AND id!=?", (name.casefold(), user["id"])
    ).fetchone():
        raise ValueError("That player name is taken.")
    try:
        db.execute(
            "UPDATE users SET name=?, normalized=? WHERE id=?",
            (name, name.casefold(), user["id"]),
        )
    except sqlite3.IntegrityError:  # someone took it since the check
        raise ValueError("That player name is taken.")


def sign_in(db, q):
    name = player_name(q)
    password = str(q.get("password", ""))
    register = q["op"] == "register"
    if register:
        check_new(password)
    user = db.execute(
        "SELECT * FROM users WHERE normalized=?", (name.casefold(),)
    ).fetchone()
    if register and user:
        raise ValueError("That player name is taken. Log in or choose another name.")
    salt = user["salt"] if user else secrets.token_bytes(16)
    key = verifier(password, salt)
    if register:
        try:
            uid = db.execute(
                "INSERT INTO users(name,normalized,salt,verifier,agent) VALUES(?,?,?,?,?)",
                (name, name.casefold(), salt, key, q.get("agent") is True),
            ).lastrowid
        except sqlite3.IntegrityError:  # someone took it during the hashing
            raise ValueError("That player name is taken. Log in or choose another name.")
    else:
        if not user or not compare_digest(key, user["verifier"]):
            raise ValueError("Incorrect username or password.")
        uid = user["id"]
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?,?,0)",
        (session_id(token), uid, now + TTL, now),
    )
    return token


def identify(db, token):
    if not token:
        return None
    return db.execute(
        "SELECT id,name,id IN (SELECT uid FROM admins) AS admin FROM users JOIN sessions ON users.id=uid WHERE hash=? AND expires>?",
        (session_id(token), int(time.time())),
    ).fetchone()


def with_portrait(db, user):
    row = db.execute("SELECT avatar FROM portraits WHERE uid=?", (user["id"],)).fetchone()
    return dict(user, avatar=row[0] if row else user["id"] % 55)


def portraits(db, names):
    """The portrait of each named account. The leaderboard shows the same ones."""
    found = {}
    for name in names:
        user = db.execute("SELECT id FROM users WHERE normalized=?", (name.casefold(),)).fetchone()
        if user:
            found[name] = with_portrait(db, user)["avatar"]
    return found


def presence(db, token, playing, *, counts=True):
    now = int(time.time())
    db.execute(
        "UPDATE sessions SET seen=?,playing=? WHERE hash=? AND (seen<? OR playing!=?)",
        (now, playing, session_id(token), now - 6, playing),
    )
    if not counts:
        return
    users = online(db)
    return dict(online=len(users), playing=sum(users.values()))


def online(db):
    """Everyone whose page was in touch within 35 seconds, and whether they are in a game."""
    now = int(time.time())
    return dict(db.execute("SELECT uid,max(playing) FROM sessions WHERE seen>? AND expires>? GROUP BY uid", (now - 35, now)).fetchall())


LOBBY = ""  # the channel of the lobby chat. The others are rooms


def chat(db, user, channel, body, *, limit=60, everything=True):
    """Send a message if there is one, and return the newest ones.

    Without ``everything`` the lobby shows only what was said while this user was online.
    """
    if body is not None:
        text = str(body).strip()
        if not 1 <= len(text) <= 300:
            raise ValueError("Write a message of up to 300 characters.")
        db.execute(
            "INSERT INTO messages(channel,uid,body,sent,readers) VALUES(?,?,?,?,?)",
            (channel, user["id"], text, int(time.time()), json.dumps(sorted(online(db))) if channel == LOBBY else None),
        )
        if channel != LOBBY:
            db.execute(
                "DELETE FROM messages WHERE channel=? AND id NOT IN (SELECT id FROM messages WHERE channel=? ORDER BY id DESC LIMIT 60)",
                (channel, channel),
            )
    rows = db.execute(
        """SELECT COALESCE(users.name, guests.name) AS name, body, sent FROM messages
        LEFT JOIN users ON users.id=messages.uid LEFT JOIN guests ON guests.uid=messages.uid
        WHERE channel=? AND COALESCE(users.name, guests.name) IS NOT NULL
        AND (? OR messages.uid=? OR EXISTS (SELECT 1 FROM json_each(readers) WHERE value=?))
        ORDER BY messages.id DESC LIMIT ?""",
        (channel, everything or channel != LOBBY, user["id"], user["id"], limit),
    )
    return [dict(m) for m in rows][::-1]


def main():
    """Look after the accounts of a server: python3 -m seven_wonders.accounts list | admin NAME | password NAME"""
    parser = argparse.ArgumentParser(description="Look after the accounts of a server.")
    parser.add_argument("command", choices=["list", "admin", "password"], help="show the accounts, make someone an admin, or give someone a new password")
    parser.add_argument("name", nargs="?", default="")
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parent.parent / "data" / "family")
    args = parser.parse_args()
    if not (args.data / "accounts.sqlite").is_file():
        parser.exit(1, f"No accounts in {args.data}. Choose the folder with --data.\n")
    with database(args.data) as db:
        if args.command == "list":
            for uid, name, admin in db.execute("SELECT id,name,id IN (SELECT uid FROM admins) FROM users ORDER BY id"):
                print(uid, name, "(admin)" if admin else "")
            return
        user = db.execute("SELECT * FROM users WHERE normalized=?", (args.name.casefold(),)).fetchone()
        if not user:
            parser.exit(1, f"There is no account named {args.name!r}.\n")
        if args.command == "admin":
            db.execute("INSERT OR IGNORE INTO admins VALUES (?)", (user["id"],))
            print(user["name"], "is an admin.")
        else:
            password, salt = secrets.token_urlsafe(9), secrets.token_bytes(16)
            db.execute("UPDATE users SET salt=?, verifier=? WHERE id=?", (salt, verifier(password, salt), user["id"]))
            db.execute("DELETE FROM sessions WHERE uid=?", (user["id"],))
            print(f"The new password of {user['name']} is {password}. They can change it under Profile.")


if __name__ == "__main__":
    main()
