"""The web server: the page and its files, requests from browsers and AI agents, and the command line."""

import argparse
import atexit
import gzip
import hashlib
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import traceback
from functools import lru_cache
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl

from seven_wonders import accounts, agents, arena, rooms
from seven_wonders.lobby import board_pools, check
from seven_wonders.rooms import BUILD, ROOT

WEB = ROOT / "web"
MEDIA = ("/art/", "/pieces/", "/sounds/", "/rulebooks/", "/voices/", "/videos/", "/preview.jpg", "/logo.png", "/favicon.png", "/touch-icon.png")
TEXT = {".js": "text/javascript", ".css": "text/css", ".json": "application/json"}
# Inline styles place the art. Scripts only ever come from this server.
POLICY = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "font-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
)


@lru_cache(maxsize=256)
def packed(path, changed):
    """A script or style sheet as ``(bytes, gzipped, version)``. ``changed`` is its modification time."""
    raw = path.read_bytes()
    return raw, gzip.compress(raw, 9), hashlib.sha256(raw).hexdigest()[:12]


def asset(name):
    path = WEB / name
    return packed(path, path.stat().st_mtime_ns)


# Every page of the site has its own address. The page itself reads which one to show, see pagePaths in web/js/app.js.
PAGES = re.compile(r"/(?:index\.html|create|leaderboard(?:/[\w-]+){0,2}|games|rulebooks|how-to-play(?:/\w+)?|train-an-ai|credits|profile|room/[A-Za-z2-9]{5})?/?")


def page(site=""):
    """The page with versioned links, so browsers keep every file until that file changes.

    ``site`` is its own address. Link previews need the full one."""
    html = asset("index.html")[0].decode().replace("<html", f'<html data-build="{BUILD}"', 1)
    # Links start at the root, because the page also opens at addresses such as /leaderboard/agents.
    return re.sub(
        r'(href|src)="([\w-]+\.\w+|(?:css|js)/[\w-]+\.(?:css|js))"',
        lambda link: f'{link[1]}="/{link[2]}' + (f'?v={asset(link[2])[2]}"' if "/" in link[2] else '"'),
        html.replace("{site}", site),
    ).encode()


class Server(ThreadingHTTPServer):
    request_queue_size = 128


class Handler(SimpleHTTPRequestHandler):
    # Keep connections open. Azure's proxy returned 502s when each request closed one.
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 600

    def __init__(self, *args, **kw):
        super().__init__(*args, directory=str(WEB), **kw)

    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, *args):
        pass

    def address(self):
        """The caller's address and the address of this site, also behind Azure's proxy."""
        forwarded = self.headers.get("X-Forwarded-For")
        # The proxy appends the real "address:port" last.
        client = forwarded.split(",")[-1].strip().rsplit(":", 1)[0] if forwarded else ""
        scheme = "https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"
        return client, f"{scheme}://{self.headers['Host']}"

    def site(self):
        """This site's address for the page. A visitor can send any name, so odd ones are left out."""
        return self.address()[1] if re.fullmatch(r"[\w.\-:\[\]]+", self.headers["Host"] or "") else ""

    def accepts_gzip(self):
        for entry in self.headers.get("Accept-Encoding", "").lower().split(","):
            coding, _, params = entry.partition(";")
            if coding.strip() == "gzip":
                return not re.fullmatch(r"\s*q\s*=\s*0(?:\.0*)?\s*", params)
        return False

    def reply(self, status, body, kind="application/json", headers={}, zipped=None):
        """Send a whole body, gzipped if that helps and the caller can read it."""
        data = body.encode() if isinstance(body, str) else body
        headers = {"Content-Type": kind + "; charset=utf-8", "Cache-Control": "no-store", **headers}
        if len(data) > 1000 and self.accepts_gzip():
            data = zipped or gzip.compress(data, 5)
            headers["Content-Encoding"] = "gzip"
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def handle(self):
        try:
            super().handle()
        except ConnectionError:
            pass  # The browser went away, for example while its request was waiting.

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if agents.handles(path):
            return self.reply(*agents.respond(rooms, path, dict(parse_qsl(query)), *self.address()))
        if path.startswith("/photo/"):
            return self.photo(path.removeprefix("/photo/"))
        if not self.text_file() and not self.part(path):
            super().do_GET()

    def part(self, path):
        """Send the part of a video that the browser asks for. Safari plays nothing without this."""
        asked = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        video = WEB / path.removeprefix("/")
        if not (asked and re.fullmatch(r"/videos/[\w-]+\.mp4", path) and video.is_file()):
            return False
        size = video.stat().st_size
        first, last = int(asked[1]), min(int(asked[2] or size), size - 1)
        if first > last:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return True
        self.send_response(206)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Content-Length", str(last - first + 1))
        self.end_headers()
        with video.open("rb") as file:
            file.seek(first)
            left = last - first + 1
            while left:
                block = file.read(min(left, 1 << 16))
                self.wfile.write(block)
                left -= len(block)
        return True

    def health(self):
        try:
            if not os.access(rooms.DATA, os.W_OK | os.X_OK):
                raise PermissionError
            with accounts.database(rooms.DATA) as db:
                db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        except (OSError, sqlite3.Error):
            return self.reply(503, '{"status":"unavailable"}')
        self.reply(200, json.dumps(dict(status="ok", build=BUILD)))

    def photo(self, key):
        """A player's own photo. A new photo gets a new address, so browsers can keep it."""
        with accounts.database(rooms.DATA) as db:
            image = accounts.photo(db, key)
        if not image:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Cache-Control", "private, max-age=31536000, immutable")
        self.send_header("Content-Length", str(len(image)))
        self.end_headers()
        self.wfile.write(image)

    def do_HEAD(self):
        if not self.text_file():
            super().do_HEAD()

    def text_file(self):
        """Serve the page, scripts, styles and the health check. Returns whether the address was one of them."""
        path, _, query = self.path.partition("?")
        if path == "/healthz":
            self.health()
            return True
        if PAGES.fullmatch(path):
            self.reply(200, page(self.site()), "text/html", {"Cache-Control": "no-cache", "Content-Security-Policy": POLICY})
            return True
        name = path.removeprefix("/")
        kind = TEXT.get(Path(name).suffix)
        if not (kind and re.fullmatch(r"(?:(?:css|js)/)?[\w-]+\.\w+", name) and (WEB / name).is_file()):
            return False
        raw, zipped, version = asset(name)
        fresh = "public, max-age=31536000, immutable" if query == "v=" + version else "no-cache"
        headers = {"Cache-Control": fresh, "ETag": f'W/"{version}"'}
        if self.headers.get("If-None-Match") == headers["ETag"]:
            self.send_response(304)
            for item in headers.items():
                self.send_header(*item)
            self.end_headers()
        else:
            self.reply(200, raw, kind, headers, zipped)
        return True

    status = None  # curl asks "Expect: 100-continue" before a large file, and that answer has no send_response

    def send_response(self, code, message=None):
        self.status = code
        super().send_response(code, message)

    def end_headers(self):
        self.send_header("X-Robots-Tag", "noindex")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        path = getattr(self, "path", "").split("?")[0]
        # Art, sounds and fonts rarely change. After a day a browser shows its copy and checks for a new one.
        if self.status in (200, 206, 304) and path.startswith(MEDIA):
            self.send_header("Cache-Control", "public, max-age=86400, stale-while-revalidate=2592000")
        super().end_headers()

    def session(self):
        """The name of this server's cookie, and the caller's sign-in from it."""
        name = "table7_" + str(self.server.server_port)
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        return name, cookies[name].value if name in cookies else ""

    def receive_network(self, size, origin):
        """A network file for the arena: POST /api/network?name=..., with the file as the body."""
        if self.headers.get_content_type() != "application/octet-stream" or self.headers.get("Origin", origin) != origin:
            return self.send_error(403)
        if not 0 < size <= arena.largest():
            # The file stays unread, so this connection cannot carry another request.
            self.close_connection = True
            return self.reply(200, json.dumps(dict(error=f"This file is not a network, or its layers are wider than {arena.WIDEST}.")))
        data = self.rfile.read(size)
        try:
            check(len(data) == size, "The file did not arrive completely. Try again.")
            result = rooms.receive_network(self.session()[1], dict(parse_qsl(self.path.partition("?")[2])).get("name", ""), data)
        except ValueError as e:
            result = dict(error=str(e))
        except Exception:
            traceback.print_exc()
            result = dict(error="Could not save the network. Try again.")
        self.reply(200, json.dumps(result, separators=(",", ":")))

    def do_POST(self):
        # Azure terminates HTTPS and passes the original scheme and address on.
        client, origin = self.address()
        https = origin.startswith("https")
        path = self.path.partition("?")[0]
        try:
            size = int(self.headers.get("Content-Length", 0))
        except ValueError:
            return self.send_error(400)
        if agents.handles(path):
            if self.headers.get("Origin", origin) != origin:
                return self.send_error(403)
            if not 0 < size <= 8192:
                return self.send_error(400)
            return self.reply(*agents.respond(rooms, path, self.rfile.read(size), client, origin))
        if path == "/api/network":
            return self.receive_network(size, origin)
        if (
            self.path != "/api"
            or self.headers.get_content_type() != "application/json"
            or self.headers.get("Origin", origin) != origin
        ):
            return self.send_error(403)
        if not 0 < size <= 65536:
            return self.send_error(400)
        raw = self.rfile.read(size)
        cookie_name, token = self.session()
        try:
            q = json.loads(raw)
            check(isinstance(q, dict) and isinstance(q.get("op"), str), "Send an action.")
            if client and q["op"] in ("register", "login", "password"):
                rooms.throttle(client)
            result = rooms.api(q, token)
            wait = q.get("wait")
            if q["op"] in ("sync", "watch") and result.get("unchanged") and type(wait) in (int, float) and wait > 0:
                rooms.wait_for_change(rooms.room_code(q), q["version"], min(wait, rooms.HOLD), result["deadline"])
                result = rooms.api(q, token)
        except ValueError as e:
            result = dict(error=str(e))
        except Exception:
            traceback.print_exc()
            result = dict(error="Could not process that move. Refresh to reconnect.")
        cookie = result.pop("_cookie", None)
        headers = {}
        if cookie is not None:
            headers["Set-Cookie"] = (
                f"{cookie_name}={cookie}; Path=/api; HttpOnly; SameSite=Strict; Max-Age={accounts.TTL if cookie else 0}"
                + ("; Secure" if https else "")
            )
        self.reply(200, json.dumps(result, separators=(",", ":")), headers=headers)


def tailscale(*command):
    """Run the Tailscale program. Its Mac app keeps it out of the usual places."""
    program = shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    return subprocess.run([program, *command], check=True, capture_output=True, text=True, timeout=30).stdout


def share_on_tailscale(port):
    """Give the devices on the owner's Tailscale network an HTTPS address for this server. Returns the address."""
    try:
        name = json.loads(tailscale("status", "--json"))["Self"]["DNSName"].rstrip(".")
        if json.loads(tailscale("serve", "status", "--json") or "{}"):
            sys.exit("Tailscale already shares something on this computer. Look at it with: tailscale serve status")
        tailscale("serve", "--bg", str(port))
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        reason = (getattr(error, "stderr", "") or str(error)).strip()
        sys.exit(f"Tailscale could not share the game. Is it installed and connected?\n{reason}")
    atexit.register(stop_sharing)
    return f"https://{name}/"


def stop_sharing():
    try:
        tailscale("serve", "--https=443", "off")
    except (OSError, subprocess.SubprocessError):
        print("Stop sharing with: tailscale serve --https=443 off")


def main():
    """The command line: python3 -m seven_wonders [--lan] [--tailscale] [--port N] [--open] [--data FOLDER]"""
    parser = argparse.ArgumentParser(description="Serve the game. Without options only this computer can open it.")
    parser.add_argument("--lan", action="store_true", help="let everyone on this network open it")
    parser.add_argument("--tailscale", action="store_true", help="let your Tailscale network open it, over HTTPS")
    parser.add_argument("--port", type=int)
    parser.add_argument("--open", action="store_true", help="open it in the browser")
    parser.add_argument("--data", type=Path, help="folder for accounts and saves")
    args = parser.parse_args()
    shared = args.lan or args.tailscale
    if shared:
        rooms.DATA = ROOT / "data" / "family"
    rooms.DATA = args.data or rooms.DATA
    rooms.DATA.mkdir(mode=0o700, exist_ok=True, parents=True)
    args.port = args.port or (4174 if shared else 4173)
    address = "127.0.0.1"
    board_pools()  # takes a moment, so do it before the first visitor
    server = Server(
        ("0.0.0.0" if args.lan else "127.0.0.1", args.port), Handler
    )
    print(f"Open http://127.0.0.1:{args.port}/ on this computer.", flush=True)
    if args.tailscale:
        print(f"On your Tailscale network: {share_on_tailscale(args.port)}", flush=True)
    if args.lan:
        try:
            hosts = socket.gethostbyname_ex(socket.gethostname())[2]
        except OSError:
            hosts = []
        if sys.platform == "darwin":
            for adapter in ("en0", "en1"):
                ip = subprocess.run(
                    ["/usr/sbin/ipconfig", "getifaddr", adapter],
                    capture_output=True,
                    text=True,
                ).stdout.strip()
                if ip:
                    hosts.append(ip)
        for host in dict.fromkeys(reversed(hosts)):
            if not host.startswith("127."):
                if address == "127.0.0.1":
                    address = host
                print(f"Same Wi-Fi: http://{host}:{args.port}/")
        print("Use a trusted home network. Press Control-C to stop.")
    if args.open:
        import webbrowser

        webbrowser.open(f"http://{address}:{args.port}/")
    threading.Thread(target=rooms.keep_closing_empty_rooms, daemon=True).start()
    threading.Thread(target=rooms.keep_playing_networks, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
