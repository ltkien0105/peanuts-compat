---
phase: 1
title: "Repo and upstream sync"
status: completed
priority: P2
effort: "4h"
dependencies: []
---

# Phase 1: Repo and upstream sync

## Goal

The public repo `ltkien0105/peanuts-compat`, an Astro scaffold, and a script that copies the upstream files the site needs, pinned to one upstream commit.

## Files to create

- `README.md`: what the site is, "unofficial, not affiliated with the Peanuts Native project", data sources, privacy (logs stay in the browser), GPL-3.0.
- `LICENSE` (MIT, as upstream).
- `tools/sync_upstream.py`: shallow, sparse clone of `https://github.com/igawa6/peanuts-native` (branch `main`), then copy into `upstream/`:
  - `peanuts/games.json`
  - `dm/games/<id>/game.tsv` and `dm/games/<id>/README.md` for the title IDs in `games.json` only
  - `dm/tools/log_digest.py` and every file it reads (found: `errors.tsv`, `log_noise.tsv`, `log_rules.tsv`, `docs/agents/symptoms.md`, and `scripts/bug_report.py` imported through `importlib`), and upstream's `LICENSE`
  - `.github/ISSUE_TEMPLATE/1_game_problem.yml`
  - writes `upstream/COMMIT` with the commit hash.
- `tests/test_sync.py`.
- Astro project: `package.json`, `astro.config.mjs` (`output: 'static'`, `site` and `base` for `https://ltkien0105.github.io/peanuts-compat`, i18n with locales `en` (default) and `vi`), `src/i18n/en.json`, `src/i18n/vi.json`.
<!-- Updated: Validation Session 1 - repo name, Astro scaffold, en/vi -->

## Steps

1. Create the repo with `gh repo create ltkien0105/peanuts-compat --public` (ask the user before running it), its README and LICENSE, and `npm create astro` with the minimal template.
2. Move this plan folder into the new repo's `plans/` (commit it there), then delete it from the peanuts-native worktree, where it was never committed.
3. Write `sync_upstream.py` with a list of paths; fail with a clear message if any listed file is missing.
4. Run it; run `python upstream/dm/tools/log_digest.py --json <one of our own logs>` from the copied tree to prove the vendored digest has everything it needs (our Dark Souls or Ori logs on D:, never committed).

## Verification

- `python tools/sync_upstream.py` twice: second run changes nothing but `COMMIT` when upstream moved.
- The log digest runs from `upstream/` alone and prints JSON with `verdict`.
- `git status` shows no file outside the list.
- The plan is in the new repo and gone from `Peanuts-Native-Support-2/plans/`.
- `npm run build` (Node LTS) builds the empty Astro site at both `/` and `/vi/`.

## Risks

- `log_digest.py` may import more modules from `dm/tools`. The step 3 run finds them; add them to the list.
