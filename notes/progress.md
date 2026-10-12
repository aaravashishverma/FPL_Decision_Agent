Finished with v0, set up git repo, didn't code the entire v0.py script but I have enough clarity to be able to read the script and know what's going on. I have a good understanding of the architecture of v0 and what it does.


## 2026-10-11 - Milestone 0, step 1

Restarted the project as FPL Copilot. Old code moved to `prototypes/`.
`src/recon.py` fetches `bootstrap-static` and `fixtures`, saves raw snapshots to `data/raw/<timestamp>/` (not in Git) and checks the top-level shape.

Next: step 2 - profile every field (types, nulls, missing) and write the report to `data/reports/`.
