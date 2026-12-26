"""Publish the last commit to Azure and wait until the site serves it.

Needs the Azure CLI, signed in with access to the web app.
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from seven_wonders.server import BUILD, ROOT  # noqa: E402

GROUP, APP = "your-resource-group", "your-app-name"
SITE = f"https://{APP}.azurewebsites.net/"
SAVES = f"https://{APP}.scm.azurewebsites.net/api/vfs/data/"
FILES = ["seven_wonders", "web"]
# The web app is set up to start this file.
START = "from seven_wonders.server import main\n\nmain()\n"


def run(*command):
    return subprocess.run(
        command, cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True
    ).stdout.strip()


def games_in_progress():
    """Rooms with a move or Wonder pick in the last half hour. A long turn is still a game."""
    token = run(
        *"az account get-access-token --query accessToken -o tsv --resource".split(),
        "https://management.azure.com",
    )

    def read(name=""):
        request = Request(SAVES + name, headers={"Authorization": "Bearer " + token})
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    recent = datetime.now(timezone.utc) - timedelta(minutes=30)
    rooms = [
        read(f["name"])
        for f in read()
        if f["name"].endswith(".json") and datetime.fromisoformat(f["mtime"]) > recent
    ]
    return sum(r["phase"] in ("setup", "playing") or bool(r.get("deal")) for r in rooms)


def is_live():
    try:
        with urlopen(SITE + "healthz", timeout=10) as response:
            health = json.load(response)
        if not isinstance(health, dict) or health.get("status") != "ok" or health.get("build") != BUILD:
            return False
        with urlopen(SITE, timeout=30) as page:
            return f'data-build="{BUILD}"' in page.read().decode()
    except HTTPError as error:
        error.close()
        return False
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--interrupt", action="store_true", help="deploy even if a game is being played"
    )
    args = parser.parse_args()
    if run("git", "status", "--porcelain", "--", *FILES):
        sys.exit("Commit your changes first. Only committed files are published.")
    if is_live():
        return print(f"{SITE} already runs this version.")
    if not args.interrupt and (games := games_in_progress()):
        sys.exit(
            f"Not deployed: {games} game(s) being played. Publishing restarts the "
            "server, so try again after the game or choose to interrupt it."
        )
    with tempfile.TemporaryDirectory() as folder:
        package = str(Path(folder) / "app.zip")
        run("git", "archive", "--format=zip", "-o", package, "HEAD", *FILES)
        with zipfile.ZipFile(package, "a") as files:
            files.writestr("server.py", START)
        # Status tracking can hang long after the site is up, so check the page instead.
        run(
            *f"az webapp deploy -g {GROUP} -n {APP} --type zip --clean true".split(),
            *"--async true --track-status false --only-show-errors -o none".split(),
            *("--src-path", package),
        )
    start = time.monotonic()
    while time.monotonic() - start < 300:
        if is_live():
            return print(f"Live after {time.monotonic() - start:.0f}s: {SITE}")
        time.sleep(3)
    sys.exit("Uploaded, but the site is not serving this version after five minutes.")


if __name__ == "__main__":
    main()
