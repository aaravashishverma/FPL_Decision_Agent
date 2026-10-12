"""Milestone 0 - data reconnaissance for the public FPL API.

Step 1 (this file so far): fetch the endpoints, save raw snapshots, check the
top-level shape. Field profiling and the readable report come in step 2.

Run from the project root:  python src/recon.py
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://fantasy.premierleague.com/api/"
ENDPOINTS = {
    "bootstrap-static": BASE_URL + "bootstrap-static/",
    "fixtures": BASE_URL + "fixtures/",
}
TIMEOUT_SECONDS = 20

# Lists we rely on inside bootstrap-static. If one is absent the API has changed.
BOOTSTRAP_REQUIRED_LISTS = ["elements", "teams", "events", "element_types"]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"


class ReconError(Exception):
    """A failure we anticipated and can describe clearly to the user."""


def fetch_json(url):
    """Return the parsed JSON at `url`, or raise ReconError saying what went wrong."""
    try:
        response = requests.get(url, timeout=TIMEOUT_SECONDS)
    except requests.RequestException as error:
        raise ReconError(f"Could not reach {url}: {error}") from error

    if response.status_code != 200:
        raise ReconError(f"{url} returned HTTP {response.status_code}, expected 200")

    try:
        return response.json()
    except ValueError as error:
        raise ReconError(f"{url} returned a body that is not valid JSON") from error


def save_snapshot(folder, name, data):
    """Write `data` to <folder>/<name>.json and return the path."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False)
    return path


def check_bootstrap_shape(data):
    """Raise ReconError unless bootstrap-static has the structure we depend on."""
    if not isinstance(data, dict):
        raise ReconError(f"bootstrap-static: expected a dict, got {type(data).__name__}")

    for key in BOOTSTRAP_REQUIRED_LISTS:
        if key not in data:
            raise ReconError(f"bootstrap-static: required key '{key}' is missing")
        if not isinstance(data[key], list) or len(data[key]) == 0:
            raise ReconError(f"bootstrap-static: '{key}' should be a non-empty list")


def check_fixtures_shape(data):
    """Raise ReconError unless fixtures is a non-empty list of dicts."""
    if not isinstance(data, list) or len(data) == 0:
        raise ReconError("fixtures: expected a non-empty list")
    if not isinstance(data[0], dict):
        raise ReconError("fixtures: expected each fixture to be a dict")


def main():
    # No colons in the folder name: Windows does not allow them in paths.
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snapshot_dir = RAW_DIR / timestamp

    # Save each response before validating it, so a surprising response is
    # still on disk to look at when a check fails.
    snapshots = {}
    for name, url in ENDPOINTS.items():
        data = fetch_json(url)
        path = save_snapshot(snapshot_dir, name, data)
        snapshots[name] = data
        # Relative path: keeps the local username out of anything we print or report.
        print(f"Saved {path.relative_to(PROJECT_ROOT).as_posix()}")

    bootstrap = snapshots["bootstrap-static"]
    fixtures = snapshots["fixtures"]
    check_bootstrap_shape(bootstrap)
    check_fixtures_shape(fixtures)

    print(
        f"Shape OK: {len(bootstrap['elements'])} players, "
        f"{len(bootstrap['teams'])} teams, "
        f"{len(bootstrap['events'])} gameweeks, "
        f"{len(fixtures)} fixtures"
    )


if __name__ == "__main__":
    try:
        main()
    except ReconError as error:
        print(f"RECON FAILED: {error}", file=sys.stderr)
        sys.exit(1)
