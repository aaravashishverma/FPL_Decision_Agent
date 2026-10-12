"""Milestone 0 - data reconnaissance for the public FPL API.

Fetches the endpoints, saves raw snapshots, checks the top-level shape, then
profiles every field and writes a readable report to data/reports/.

Run from the project root:
    python src/recon.py                              fetch live data
    python src/recon.py data/raw/20261011T173533Z    re-read a saved snapshot (no network)
"""

import json
import sys
from collections import Counter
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
REPORT_DIR = PROJECT_ROOT / "data" / "reports"

# Player fields later milestones hope to use. This is a wish list, not a claim:
# the report checks each one against the real response.
PLAYER_FIELDS_OF_INTEREST = {
    "identity": ["id", "code", "web_name", "team", "element_type"],
    "points": ["total_points", "event_points", "points_per_game", "form", "bonus", "bps"],
    "price": ["now_cost", "cost_change_event", "cost_change_start"],
    "ownership": ["selected_by_percent", "transfers_in_event", "transfers_out_event"],
    "minutes": ["minutes", "starts"],
    "expected stats": [
        "expected_goals",
        "expected_assists",
        "expected_goal_involvements",
        "expected_goals_conceded",
    ],
    "availability": [
        "status",
        "chance_of_playing_this_round",
        "chance_of_playing_next_round",
        "news",
        "news_added",
    ],
}

PROFILE_HEADERS = ["Field", "Types", "Numeric range", "Example", "Flags"]
EXAMPLE_MAX_CHARS = 40


class ReconError(Exception):
    """A failure we anticipated and can describe clearly to the user."""


# --- Getting the data -------------------------------------------------------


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


def load_snapshot(folder):
    """Read a previously saved snapshot folder back into memory."""
    snapshots = {}
    for name in ENDPOINTS:
        path = folder / f"{name}.json"
        try:
            with open(path, encoding="utf-8") as file:
                snapshots[name] = json.load(file)
        except FileNotFoundError as error:
            raise ReconError(f"Snapshot file not found: {folder.name}/{path.name}") from error
        except ValueError as error:
            raise ReconError(f"{folder.name}/{path.name} is not valid JSON") from error
    return snapshots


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


# --- Profiling: counts what is in the data, knows nothing about FPL ----------


def as_number(value):
    """Return `value` as a float if it is a number or numeric text, else None."""
    if isinstance(value, bool):  # bool is a subclass of int in Python; exclude it
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def profile_records(records):
    """Describe every field seen across `records` (a list of dicts).

    Returns {field: info}, where info holds the types seen, null and missing
    counts, the numeric range, the number of distinct values and one example.
    """
    profile = {}
    for record in records:
        for field, value in record.items():
            if field not in profile:
                profile[field] = {
                    "present": 0,
                    "types": Counter(),
                    "numeric_text": 0,
                    "distinct": set(),
                    "low": None,
                    "high": None,
                    "example": None,
                }
            info = profile[field]
            info["present"] += 1
            info["types"]["null" if value is None else type(value).__name__] += 1
            # repr() so unhashable values (lists, dicts) can still go in a set.
            info["distinct"].add(repr(value))

            number = as_number(value)
            if number is not None:
                if isinstance(value, str):
                    info["numeric_text"] += 1
                if info["low"] is None or number < info["low"]:
                    info["low"] = number
                if info["high"] is None or number > info["high"]:
                    info["high"] = number

            if info["example"] is None and value not in (None, "", [], {}):
                info["example"] = value

    for info in profile.values():
        info["missing"] = len(records) - info["present"]
        info["nulls"] = info["types"]["null"]
    return profile


def field_flags(info, total):
    """List the things about one profiled field that a reader should notice."""
    flags = []
    if info["missing"] > 0:
        flags.append(f"missing in {info['missing']}/{total}")
    if info["nulls"] > 0:
        flags.append(f"null in {info['nulls']}/{total}")

    real_types = [name for name in info["types"] if name != "null"]
    if len(real_types) > 1:
        flags.append("mixed types")
    if info["types"]["str"] > 0 and info["numeric_text"] == info["types"]["str"]:
        flags.append("number stored as text")
    if total > 1 and info["missing"] == 0 and len(info["distinct"]) == 1:
        flags.append("same value in every record")
    return flags


# --- Markdown helpers --------------------------------------------------------


def md_cell(value):
    """Make a value safe to put inside one Markdown table cell."""
    return str(value).replace("|", "/").replace("\n", " ")


def md_table(headers, rows):
    """Return the lines of a Markdown table."""
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for row in rows:
        lines.append("| " + " | ".join(md_cell(cell) for cell in row) + " |")
    return lines


def profile_row(field, info, total):
    """One table row describing a profiled field."""
    types = ", ".join(name for name, _ in info["types"].most_common())
    if info["low"] is None:
        value_range = ""
    else:
        value_range = f"{info['low']:g} to {info['high']:g}"
    example = "" if info["example"] is None else str(info["example"])
    if len(example) > EXAMPLE_MAX_CHARS:
        example = example[: EXAMPLE_MAX_CHARS - 3] + "..."
    return [field, types, value_range, example, "; ".join(field_flags(info, total))]


# --- Report sections ---------------------------------------------------------


def summarise_gameweeks(events):
    """Which gameweek is previous / current / next, and the deadlines."""
    rows = []
    for label, flag in [("Previous", "is_previous"), ("Current", "is_current"), ("Next", "is_next")]:
        matches = [event for event in events if event.get(flag)]
        if not matches:
            rows.append([label, "none flagged", "", ""])
        for event in matches:
            rows.append(
                [label, event.get("id"), event.get("deadline_time"), event.get("finished")]
            )
    lines = ["## Gameweek state", ""]
    return lines + md_table(["Which", "Gameweek id", "Deadline (UTC)", "Finished"], rows) + [""]


def summarise_players_of_interest(players):
    """Check the wish-list fields against what the response really contains."""
    profile = profile_records(players)
    total = len(players)
    rows = []
    for purpose, fields in PLAYER_FIELDS_OF_INTEREST.items():
        for field in fields:
            if field in profile:
                rows.append([purpose] + profile_row(field, profile[field], total))
            else:
                rows.append([purpose, field, "", "", "", "NOT IN RESPONSE"])
    lines = ["## Player fields of interest", "", f"{total} players.", ""]
    return lines + md_table(["Purpose"] + PROFILE_HEADERS, rows) + [""]


def summarise_availability(players):
    """How the availability fields are actually populated."""
    total = len(players)
    status_counts = Counter(player.get("status") for player in players)
    lines = ["## Availability", "", "Values of `status` (the API does not say what they mean):", ""]
    lines += md_table(["status", "Players"], status_counts.most_common())
    lines.append("")

    rows = []
    for field in ["chance_of_playing_this_round", "chance_of_playing_next_round"]:
        values = Counter(player.get(field) for player in players)
        nulls = values.pop(None, 0)
        seen = ", ".join(f"{value} ({count})" for value, count in sorted(values.items()))
        rows.append([field, f"{nulls}/{total}", seen])
    lines += md_table(["Field", "Null", "Non-null values (player count)"], rows)

    with_news = sum(1 for player in players if player.get("news"))
    lines += ["", f"Players with non-empty `news`: {with_news}/{total}.", ""]
    return lines


def summarise_fixtures(fixtures, teams, events):
    """Upcoming fixtures by gameweek, plus blank and double gameweeks."""
    short_names = {team.get("id"): team.get("short_name", "?") for team in teams}
    unscheduled = [fixture for fixture in fixtures if fixture.get("event") is None]
    # "Upcoming" means not started. `finished` is not used for this: it stays
    # False for a while after full time, until the result is confirmed.
    upcoming = [
        fixture
        for fixture in fixtures
        if fixture.get("event") is not None and not fixture.get("started")
    ]
    unconfirmed = [
        fixture
        for fixture in fixtures
        if fixture.get("finished_provisional") and not fixture.get("finished")
    ]
    upcoming_gameweeks = sorted({fixture["event"] for fixture in upcoming})

    lines = [
        "## Upcoming fixtures",
        "",
        f"{len(fixtures)} fixtures in total: {len(upcoming)} not started, "
        f"{len(unscheduled)} with no gameweek assigned (`event` is null), "
        f"{len(unconfirmed)} played but not yet confirmed "
        "(`finished_provisional` true, `finished` false).",
        "",
    ]

    rows = []
    irregular = []
    for gameweek in upcoming_gameweeks:
        # Count every fixture in the gameweek, played or not, so a
        # half-played gameweek is not mistaken for a blank.
        in_gameweek = [fixture for fixture in fixtures if fixture.get("event") == gameweek]
        remaining = [fixture for fixture in in_gameweek if not fixture.get("started")]
        kickoffs = sorted(f["kickoff_time"] for f in remaining if f.get("kickoff_time"))
        rows.append(
            [gameweek, len(in_gameweek), len(remaining), kickoffs[0] if kickoffs else "unknown"]
        )

        appearances = Counter()
        for fixture in in_gameweek:
            appearances[fixture.get("team_h")] += 1
            appearances[fixture.get("team_a")] += 1
        for team_id, name in short_names.items():
            if appearances[team_id] != 1:
                irregular.append([gameweek, name, appearances[team_id]])

    lines += md_table(
        ["Gameweek", "Fixtures", "Not started", "First remaining kickoff (UTC)"], rows
    )
    lines += ["", "### Blank and double gameweeks", ""]
    if irregular:
        lines += md_table(["Gameweek", "Team", "Fixtures"], irregular)
    else:
        lines.append("Every team has exactly one fixture in every upcoming gameweek.")
    lines.append("")

    next_ids = [event.get("id") for event in events if event.get("is_next")]
    if next_ids:
        rows = []
        for fixture in fixtures:
            if fixture.get("event") == next_ids[0]:
                rows.append(
                    [
                        fixture.get("kickoff_time"),
                        short_names.get(fixture.get("team_h"), "?"),
                        fixture.get("team_h_difficulty"),
                        short_names.get(fixture.get("team_a"), "?"),
                        fixture.get("team_a_difficulty"),
                    ]
                )
        rows.sort(key=lambda row: str(row[0]))
        lines += [f"### Next gameweek ({next_ids[0]}) fixtures", ""]
        lines += md_table(
            ["Kickoff (UTC)", "Home", "Home difficulty", "Away", "Away difficulty"], rows
        )
        lines.append("")
    return lines


def summarise_flags(structures):
    """Collect flagged fields across all structures into one place."""
    lines = ["## Data notes", "", "Generated from the data, not from assumptions.", ""]
    for flag in ["number stored as text", "same value in every record", "mixed types"]:
        lines += [f"### Fields flagged: {flag}", ""]
        found = False
        for title, records in structures.items():
            profile = profile_records(records)
            fields = [
                field for field, info in profile.items() if flag in field_flags(info, len(records))
            ]
            if fields:
                found = True
                names = ", ".join(f"`{field}`" for field in fields)
                lines.append(f"- **{title}** ({len(fields)}): {names}")
        if not found:
            lines.append("- none")
        lines.append("")
    return lines


def profile_section(title, records):
    """A full field-by-field table for one list of records."""
    profile = profile_records(records)
    rows = [profile_row(field, info, len(records)) for field, info in profile.items()]
    lines = [f"## {title}", "", f"{len(records)} records, {len(profile)} fields.", ""]
    return lines + md_table(PROFILE_HEADERS, rows) + [""]


def build_report(snapshot_name, bootstrap, fixtures):
    """Return the whole report as one Markdown string."""
    players = bootstrap["elements"]
    teams = bootstrap["teams"]
    events = bootstrap["events"]
    structures = {
        "Players (`elements`)": players,
        "Teams (`teams`)": teams,
        "Gameweeks (`events`)": events,
        "Positions (`element_types`)": bootstrap["element_types"],
        "Fixtures": fixtures,
    }

    lines = [
        "# FPL data reconnaissance report",
        "",
        f"Snapshot: `data/raw/{snapshot_name}/` (the folder name is the UTC fetch time).",
        "",
        "Source: public FPL API, `bootstrap-static` and `fixtures`. "
        "No account, squad or credential data is used.",
        "",
        "Top-level keys in `bootstrap-static`: " + ", ".join(f"`{key}`" for key in bootstrap),
        "",
    ]
    lines += summarise_gameweeks(events)
    lines += summarise_players_of_interest(players)
    lines += summarise_availability(players)
    lines += summarise_fixtures(fixtures, teams, events)
    lines += summarise_flags(structures)
    lines += [
        "## Not covered by this report",
        "",
        "- Per-gameweek history for each player: `bootstrap-static` has one row per player.",
        "- Any manager's squad, budget or transfers.",
        "- Previous seasons.",
        "",
        "# Appendix: every field",
        "",
    ]
    for title, records in structures.items():
        lines += profile_section(title, records)
    return "\n".join(lines)


# --- Entry point -------------------------------------------------------------


def main():
    if len(sys.argv) > 2:
        raise ReconError("Usage: python src/recon.py [snapshot_folder]")

    if len(sys.argv) == 2:
        snapshot_dir = Path(sys.argv[1]).resolve()
        snapshots = load_snapshot(snapshot_dir)
        print(f"Loaded snapshot {snapshot_dir.name}")
    else:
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

    # Named after the snapshot, so re-running on the same snapshot rewrites the same report.
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"recon_{snapshot_dir.name}.md"
    report_path.write_text(build_report(snapshot_dir.name, bootstrap, fixtures), encoding="utf-8")
    print(f"Report written to {report_path.relative_to(PROJECT_ROOT).as_posix()}")


if __name__ == "__main__":
    try:
        main()
    except ReconError as error:
        print(f"RECON FAILED: {error}", file=sys.stderr)
        sys.exit(1)
