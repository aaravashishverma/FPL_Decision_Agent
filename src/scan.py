"""Phase 1 - weekly opportunity scanner.

Reads a saved snapshot (it never fetches: run recon.py first) and writes
data/reports/scan_<snapshot>.md.

Run from the project root:
    python src/scan.py                              newest snapshot in data/raw/
    python src/scan.py data/raw/20261023T201432Z    a specific snapshot
"""

import sys
from pathlib import Path

from recon import (
    PROJECT_ROOT,
    RAW_DIR,
    REPORT_DIR,
    ReconError,
    check_bootstrap_shape,
    load_snapshot,
    md_table,
)
from signals import FINISHING_GAP_THRESHOLD, MIN_MINUTES, finishing_gaps, league_ratio

# (label, actual field, expected field, short name, flag players?)
# Assists are checked for calibration only: see the calibration table in the report.
FINISHING_STATS = [
    ("Goals", "goals_scored", "expected_goals", "xG", True),
    ("Assists", "assists", "expected_assists", "xA", False),
]

# How far the league-wide actual/expected ratio may drift from 1 before the
# per-player comparison is treated as biased rather than informative.
CALIBRATION_TOLERANCE = 0.25


def latest_snapshot_dir():
    """The newest folder in data/raw/. Folder names are UTC timestamps, so they sort by time."""
    folders = sorted(path for path in RAW_DIR.iterdir() if path.is_dir()) if RAW_DIR.exists() else []
    if not folders:
        raise ReconError("No snapshots in data/raw/. Run python src/recon.py first.")
    return folders[-1]


def lookups(bootstrap):
    """Map team ids and position ids to short names for display."""
    teams = {team["id"]: team.get("short_name", "?") for team in bootstrap["teams"]}
    positions = {
        position["id"]: position.get("singular_name_short", "?")
        for position in bootstrap["element_types"]
    }
    return teams, positions


def finishing_gap_rows(flagged, teams, positions):
    """Turn flagged results into table rows with context columns."""
    rows = []
    for result in flagged:
        player = result["player"]
        row = [
            player.get("web_name"),
            teams.get(player.get("team"), "?"),
            positions.get(player.get("element_type"), "?"),
            player.get("minutes"),
            result["actual"],
            f"{result['expected']:.2f}",
            f"{result['gap']:+.2f}",
            f"{result['probability']:.3f}",
            f"{player.get('now_cost', 0) / 10:.1f}",
            player.get("selected_by_percent"),
            "yes" if player.get("penalties_order") == 1 else "",
        ]
        rows.append(row)
    return rows


def calibration_lines(players):
    """League-wide actual vs expected totals, to check the comparison is fair at all."""
    rows = []
    for label, actual_field, expected_field, short, _ in FINISHING_STATS:
        ratio = league_ratio(players, actual_field, expected_field)
        if ratio is None:
            verdict = "no expected total"
        elif abs(ratio - 1) <= CALIBRATION_TOLERANCE:
            verdict = "comparable"
        else:
            verdict = "not comparable: per-player gaps would be biased"
        shown = "n/a" if ratio is None else f"{ratio:.2f}"
        rows.append([f"{label} / {short}", shown, verdict])
    return [
        "### Calibration check",
        "",
        "Before comparing players, compare the whole league. If FPL's count and the "
        "expected stat measure the same thing, their totals should be close (ratio near 1). "
        f"Treated as comparable within {CALIBRATION_TOLERANCE:.2f} of 1.",
        "",
    ] + md_table(["Stat", "League actual / expected", "Verdict"], rows) + [
        "",
        "Assists are not flagged per player: FPL credits assists that xA does not "
        "measure, so a raw comparison makes nearly everyone look like an over-performer.",
        "",
    ]


def finishing_gap_section(players, teams, positions):
    lines = [
        "## Signal: finishing gap",
        "",
        "Compares each player's season goals with their xG. "
        "The probability column asks: if the player's true rate equalled their xG "
        "(modelled as a Poisson count), how often would a result at least this far off happen? "
        f"Flagged at {FINISHING_GAP_THRESHOLD:.2f} or below. "
        f"Only players with at least {MIN_MINUTES} minutes are considered.",
        "",
        "- **Below expected** is a reason to investigate, not to buy: the chances may be "
        "genuine, or the player may be a poor finisher, or the xG may come from a role they "
        "no longer have.",
        "- **Above expected** is a reason to ask whether recent returns can last.",
        "",
    ]
    lines += calibration_lines(players)

    for label, actual_field, expected_field, short, flag_players in FINISHING_STATS:
        if not flag_players:
            continue
        flagged, tested, skipped = finishing_gaps(players, actual_field, expected_field)
        lines += [
            f"### {label} vs {short}",
            "",
            f"{tested} players tested, {skipped} skipped for missing or non-numeric data. "
            f"Even if every gap were pure luck, up to about {FINISHING_GAP_THRESHOLD * tested:.0f} "
            "of them could be flagged at this threshold, so treat this as a ranked "
            "list to investigate.",
            "",
        ]
        headers = [
            "Player", "Team", "Pos", "Minutes", label, short, "Gap",
            "Probability", "Price", "Owned %", "1st pen taker",
        ]
        for direction, title in [("below", "Below expected"), ("above", "Above expected")]:
            subset = [result for result in flagged if result["direction"] == direction]
            lines += [f"**{title}** ({len(subset)})", ""]
            if subset:
                lines += md_table(headers, finishing_gap_rows(subset, teams, positions))
            else:
                lines.append("None flagged.")
            lines.append("")

    lines += [
        "Known limitations:",
        "",
        "- xG includes penalties, so a regular taker's xG is inflated by chances that are not "
        "comparable with open play. The data has no non-penalty xG.",
        "- Early in the season, under-performance is hard to detect: scoring 0 is only "
        "flagged once xG reaches about 2.3 (e^-2.3 is about 0.10).",
        "- Poisson treats every chance as equally sized. Real chances differ, which makes the "
        "true spread a little narrower than Poisson, so these probabilities lean "
        "conservative.",
        "",
    ]
    return lines


def build_scan_report(snapshot_name, bootstrap):
    teams, positions = lookups(bootstrap)
    current = [event.get("id") for event in bootstrap["events"] if event.get("is_current")]
    lines = [
        "# FPL opportunity scan",
        "",
        f"Snapshot: `data/raw/{snapshot_name}/`. "
        f"Current gameweek: {current[0] if current else 'none flagged'}.",
        "",
        "Every finding below is an observation about past data and a prompt to investigate. "
        "None of it is a prediction.",
        "",
    ]
    lines += finishing_gap_section(bootstrap["elements"], teams, positions)
    return "\n".join(lines)


def main():
    if len(sys.argv) > 2:
        raise ReconError("Usage: python src/scan.py [snapshot_folder]")
    snapshot_dir = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else latest_snapshot_dir()

    bootstrap = load_snapshot(snapshot_dir)["bootstrap-static"]
    check_bootstrap_shape(bootstrap)
    print(f"Scanning snapshot {snapshot_dir.name}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"scan_{snapshot_dir.name}.md"
    report_path.write_text(build_scan_report(snapshot_dir.name, bootstrap), encoding="utf-8")
    print(f"Report written to {report_path.relative_to(PROJECT_ROOT).as_posix()}")


if __name__ == "__main__":
    try:
        main()
    except ReconError as error:
        print(f"SCAN FAILED: {error}", file=sys.stderr)
        sys.exit(1)
