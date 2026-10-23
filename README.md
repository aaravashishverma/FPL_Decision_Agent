# FPL Copilot

A data-driven Fantasy Premier League decision-support system, built in small evidence-backed milestones.

Code calculates. Evidence informs. The LLM assists with investigation and explanation.

## Status

Milestone 0 (data reconnaissance) done. Phase 1 (opportunity scanner) in progress. See `notes/progress.md`.

## Setup

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```
python src/recon.py
```

Fetches the public FPL API, saves raw JSON snapshots to `data/raw/<UTC timestamp>/` and writes an inspection report to `data/reports/`.

To rebuild a report from a saved snapshot without using the network:

```
python src/recon.py data/raw/<UTC timestamp>
```

Scan the newest snapshot for opportunity signals (reads saved data only, never fetches):

```
python src/scan.py
```

Writes `data/reports/scan_<UTC timestamp>.md`.

Run the tests:

```
python -m pytest
```

## Layout

| Path | Purpose | In Git? |
|---|---|---|
| `src/` | Project code | yes |
| `data/raw/` | Raw API snapshots, one folder per run | no (local only) |
| `data/reports/` | Generated inspection reports | yes |
| `tests/` | Unit tests for reusable logic | yes |
| `notes/` | Progress log and decisions | yes |
| `prototypes/` | Earlier experiments, kept for reference | yes |

Secrets live in `.env`, which is never committed. Nothing in `src/` currently needs one: the FPL endpoints used are public.
