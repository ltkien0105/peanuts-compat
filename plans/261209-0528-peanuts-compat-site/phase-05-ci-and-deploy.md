---
phase: 5
title: "CI and deploy"
status: completed
priority: P2
effort: "4h"
dependencies: [1, 2, 3, 4]
---

# Phase 5: CI and deploy

## Goal

A GitHub Actions workflow that syncs, harvests, tests, builds and deploys to GitHub Pages every day and on demand.

## Files to create

- `.github/workflows/site.yml`
- `tools/check_no_game_data.py`

## Steps

1. Triggers: `schedule` (once a day), `workflow_dispatch`, push to main.
2. Jobs: set up Python and Node (`actions/setup-node`, cached `npm ci`), sync upstream, harvest with the workflow's `GITHUB_TOKEN`, `pytest`, the doctor smoke test (Playwright), `npm run build` to `dist/`, `check_no_game_data.py`, deploy with `actions/deploy-pages`.
3. `check_no_game_data.py` fails the build on `.log`, `.zip`, `.nup`, `.keys` files or key-like lines in `dist/` or `data/`.
4. Commit `data/reports.json` and `data/cache.json` back only when they changed, so the next run is incremental.
5. A failure leaves the last good site up.

## Verification

- Two scheduled runs in a row pass; the second fetches only changed issues (count in the log).
- Breaking one form label in a test copy of the yml fails the run before deploy.
- The Pages URL serves the home, a game page and the doctor.

## Done (2026-12-09)

- Pages source set to GitHub Actions; site at <https://ltkien0105.github.io/peanuts-compat/>.
- Three runs in a row green (one push, one push, one manual); the later ones harvested incrementally (`fetched 1, changed 0`). The data commit happens every run because `generated` changes.
- After review: the build job has a read-only token and no stored credentials (it runs upstream code on untrusted logs); a separate `commit` job with write access commits the checked `data/` artifact.
- Not yet seen: two *scheduled* runs in a row (first one due 03:17 UTC).

## After this plan

Show it on the Peanuts Discord; ask then whether upstream wants to link it from README or the wiki.
