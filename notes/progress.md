Finished with v0, set up git repo, didn't code the entire v0.py script but I have enough clarity to be able to read the script and know what's going on. I have a good understanding of the architecture of v0 and what it does.


## 2026-10-11 - Milestone 0, step 1

Restarted the project as FPL Copilot. Old code moved to `prototypes/`.
`src/recon.py` fetches `bootstrap-static` and `fixtures`, saves raw snapshots to `data/raw/<timestamp>/` (not in Git) and checks the top-level shape.

Next: step 2 - profile every field (types, nulls, missing) and write the report to `data/reports/`.

## 2026-10-12 - Milestone 0, step 2

`src/recon.py` now profiles every field (types, nulls, missing, numeric range, distinct values) and writes `data/reports/recon_<snapshot>.md`.
It can also re-read a saved snapshot with no network: `python src/recon.py data/raw/<folder>`.

### Findings from snapshot 20261012T124556Z (GW6 in progress)

All wish-list player fields exist. Things to account for later:

- 16 player fields are numbers stored as text, including `expected_goals`, `expected_assists`, `form`, `points_per_game`, `selected_by_percent`, `ep_next`. Convert before any arithmetic.
- `now_cost` is an integer ranging 39 to 156, so it is in tenths of a million.
- `chance_of_playing_this_round` / `_next_round` are null for more than half the players. Null is not the same as 100.
- `status` has five codes (a, u, i, d, s) with no meanings supplied by the API.
- Fixture `finished` lags behind `finished_provisional`: 9 played GW6 matches still had `finished` false. Use `started` to decide what is upcoming.
- Team table fields `played`, `win`, `draw`, `loss`, `points`, `form` and the four `strength_attack/defence_*` fields hold the same value for every team (0 or null). Only `strength_overall_home/away` vary.
- The `*_per_90` fields reach implausible values (`expected_goals_per_90` up to 15.3), which points to players with very few minutes. They need a minutes threshold.
- No blank or double gameweeks in the current schedule; every fixture has a gameweek.
- `bootstrap-static` holds season-to-date totals only: one row per player, no per-gameweek history.

### Still open before Milestone 0 is done

- Developer walkthrough, checkpoint question and break-it exercise for step 2.
- Review these findings together and choose the first scanner signals.

## 2026-10-24 - Milestone 0 closed

Developer completed the step 2 walkthrough, checkpoint and break-it exercise. Findings reviewed.

### Extra finding: per-player history (`element-summary/<id>/`)

Probed by hand during GW8, not yet part of `recon.py`.

- Returns `history` (one row per match this season, 41 fields incl. `minutes`, `starts`, `expected_goals`, `value`, `selected`), `fixtures` (remaining) and `history_past` (one summary row per previous season).
- Season totals in `bootstrap-static` matched the sum of `history` minutes for the 12 players checked.
- `history` already contains a row for a current-gameweek match that has not kicked off, with 0 minutes. Join each row to `fixtures` and drop rows whose fixture has not `started`, or a "0 minutes" trend will be fake.
- One request per player, about 0.5 s each: all 667 players is roughly 6 minutes.

Next: choose the first scanner signals (Phase 1).
