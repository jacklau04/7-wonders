"""Time a busy night: many tables with bots, long-polling players, the lobby and sign-ins.

Two people sit at each table and play like the page does: wait for a change, think,
pick, wait again. Every third table is a seven-seat game with every expansion.
Response times are measured from another process, so they include the network code.
"""

import argparse
import http.client
import json
import multiprocessing
import random
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPANSIONS = ["cities", "leaders", "wonderpack", "edifice", "promos", "babel", "armada"]

# Runs server.py with a pause before every open, save or accounts query, like a network drive.
SLOW_DISK = """
import os, runpy, sqlite3, sys, time
from pathlib import Path
pause = float(sys.argv.pop(1)) / 1000
def slow(owner, name):
    work = getattr(owner, name)
    def later(*args, **kw):
        time.sleep(pause)
        return work(*args, **kw)
    setattr(owner, name, later)
for owner, name in ((Path, "read_text"), (Path, "write_text"), (os, "replace"), (sqlite3, "connect")):
    slow(owner, name)
sys.argv.pop(0)
sys.path.insert(0, os.getcwd())
runpy.run_module(sys.argv[0], run_name="__main__")
"""


class Client:
    def __init__(self, port, times, errors):
        self.http = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        self.times, self.errors, self.cookie = times, errors, ""

    def send(self, op, kind=None, **data):
        start = time.monotonic()
        self.http.request(
            "POST", "/api", json.dumps(dict(op=op, **data)),
            {"Content-Type": "application/json", "Cookie": self.cookie},
        )
        response = self.http.getresponse()
        body = response.read()
        self.times[kind or op].append(time.monotonic() - start)
        if response.headers.get("Set-Cookie"):
            self.cookie = response.headers["Set-Cookie"].split(";")[0]
        result = json.loads(body)
        if "error" in result or result.get("signedOut"):
            self.errors.append(f"{op}: {result.get('error', 'signed out')}")
        return result


def play(client, code, host, think, stop, clicks, seen):
    """Play one seat until ``stop``. Note when each version was asked for and when the other seat saw it."""
    view = client.send("sync", "setup", code=code)
    while time.time() < stop:
        if view["phase"] == "finished":
            if host:
                view = client.send("rematch", "other", code=code)
            else:
                time.sleep(0.1)
                view = client.send("sync", "view", code=code)
        elif view["phase"] == "lobby" and not host and not view["players"][view["me"]]["ready"]:
            view = client.send("ready", "other", code=code, ready=True)
        elif view["phase"] == "lobby" and host and not view["waiting"]:
            view = client.send("start", "other", code=code)
        elif view["phase"] == "playing" and view["actions"] and view["pick"] is None:
            time.sleep(random.uniform(0.5, 1.5) * think)
            index = random.randrange(len(view["actions"]))
            step, clicked = view["step"], time.monotonic()
            view = client.send("pick", "move", code=code, step=step, round=view["round"], index=index)
            if "error" not in view and view["step"] == step and view["pick"] != index:
                client.errors.append("A move was lost")
            clicks[code, view.get("version")] = clicked
        else:
            old = view["version"]
            fresh = client.send("sync", "poll", code=code, version=old, wait=20)
            if fresh.get("unchanged"):
                continue
            seen.append(((code, fresh.get("version")), time.monotonic()))
            view = fresh
            # A page that is opened again asks for the whole table.
            if random.random() < 0.3:
                view = client.send("sync", "view", code=code)
        if "error" in view:
            view = client.send("sync", "view", code=code)


def crowd(port, tables, think, seconds, number, ready, results):
    """One process with some of the tables, one lobby visitor and one newcomer after another."""
    times, errors, clicks, seen = defaultdict(list), [], {}, []

    def guarded(work, *args):
        try:
            work(*args)
        except Exception as error:
            errors.append(repr(error))

    seats = []

    def set_up(table):
        full = table % 3 == 0
        host, guest = (Client(port, times, errors) for _ in range(2))
        for who, client in (("Host", host), ("Guest", guest)):
            client.send("register", "setup", name=f"{who} {table}", password="load-test")
        size = 7 if full else 3 + table % 4
        code = host.send("create", "setup", capacity=size, mode="random", sides="A",
                         expansions=EXPANSIONS if full else [])["code"]
        guest.send("join", "setup", code=code)
        for _ in range(size - 2):
            host.send("bot", "setup", code=code)
        guest.send("ready", "setup", code=code, ready=True)
        host.send("start", "setup", code=code)
        seats.extend([(host, code, True), (guest, code, False)])

    for table in tables:
        guarded(set_up, table)
    if errors:
        print("Could not set up the tables:", errors[0], file=sys.stderr)
        return ready.abort()
    ready.wait()
    times.clear()
    stop = time.time() + seconds

    def lobby():
        client = Client(port, times, errors)
        client.send("register", "sign in", name=f"Lobby {number}", password="load-test")
        while time.time() < stop:
            client.send("directory", "lobby")
            time.sleep(1)

    def newcomers():
        time.sleep(number)
        client = Client(port, times, errors)
        client.send("register", "sign in", name=f"New {number}", password="load-test")
        while time.time() < stop - 4:
            time.sleep(4)
            client.send("login", "sign in", name=f"New {number}", password="load-test")

    jobs = [(play, c, code, host, think, stop, clicks, seen) for c, code, host in seats]
    threads = [threading.Thread(target=guarded, args=job) for job in [*jobs, (lobby,), (newcomers,)]]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    times["seen"] = [at - clicks[version] for version, at in seen if version in clicks]
    results.put((dict(times), errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables", type=int, default=36)
    parser.add_argument("--seconds", type=float, default=40)
    parser.add_argument("--think", type=float, default=2, help="average seconds before a pick")
    parser.add_argument("--disk", type=float, default=0, help="milliseconds each file takes, 5 for a network drive")
    parser.add_argument("--python", default=sys.executable, help="the Python that runs the server")
    parser.add_argument("--port", type=int, help="use a disposable server that already runs here")
    args = parser.parse_args()
    server = None
    with tempfile.TemporaryDirectory() as folder:
        if not (port := args.port):
            with socket.socket() as free:
                free.bind(("127.0.0.1", 0))
                port = free.getsockname()[1]
            slow = ["-c", SLOW_DISK, str(args.disk)] if args.disk else []
            server = subprocess.Popen(
                [args.python, "-S", *slow, *(() if args.disk else ("-m",)), "seven_wonders", "--port", str(port), "--data", folder],
                stdout=subprocess.PIPE,
                cwd=ROOT,
            )
            server.stdout.readline()
        try:
            count = 4
            ready, results = multiprocessing.Barrier(count + 1), multiprocessing.Queue()
            crowds = [
                multiprocessing.Process(
                    target=crowd,
                    args=(port, range(i, args.tables, count), args.think, args.seconds, i, ready, results),
                    daemon=True,
                )
                for i in range(count)
            ]
            start = time.monotonic()
            for process in crowds:
                process.start()
            try:
                ready.wait(timeout=180)
            except threading.BrokenBarrierError:
                return 1
            print(f"{args.tables} tables were ready after {time.monotonic() - start:.1f} s")
            times, errors = defaultdict(list), []
            for _ in crowds:
                part, wrong = results.get(timeout=args.seconds + 90)
                errors += wrong
                for kind, values in part.items():
                    times[kind] += values
        finally:
            if server:
                server.terminate()
                server.wait()
    # "seen" is the time from one player's click until the other player has the new table.
    print(f"{'':10}{'count':>7}{'p50 ms':>9}{'p95 ms':>9}{'max ms':>9}")
    for kind in ("move", "seen", "view", "lobby", "sign in"):
        values = sorted(times[kind]) or [0]
        p50, p95 = (values[int(len(values) * p)] for p in (0.5, 0.95))
        print(f"{kind:10}{len(times[kind]):7}{p50 * 1000:9.0f}{p95 * 1000:9.0f}{values[-1] * 1000:9.0f}")
    print(f"Errors: {len(errors)}", *sorted(set(errors))[:10], sep="\n  " if errors else "")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
