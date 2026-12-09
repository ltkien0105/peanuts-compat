---
title: "Peanuts compatibility site and Log Doctor"
description: "An unofficial static site that shows which Peanuts Native games run on which devices and drivers, and reads a run log in the browser."
status: in-progress
priority: P2
effort: 4d
branch: ltkien0105/Peanuts-Native-Support-2
tags: [feature, frontend, infra]
blockedBy: []
blocks: []
created: 2026-12-09
---

# Peanuts compatibility site and Log Doctor

## Overview

An unofficial static site that shows which Peanuts Native games run on which devices and drivers, and reads a run log in the browser.
It lives in the public repository `ltkien0105/peanuts-compat`, is built with Astro (one static page per game), has English and Vietnamese pages, and is served by GitHub Pages. It only reads public data from
`igawa6/peanuts-native`: the game catalog and profiles in the repo, and the issues. Nothing is written to the upstream repository.

## Outcome and acceptance

- A player can pick a game and see every report for it: device, chip, Android, driver, app version, result and frame rate, each linked to its issue.
- A player can filter by device, chip or driver to see how a phone like theirs did.
- A player can drop a run log (`.log` or bug-report `.zip`) and get the same digest the app and the maintainers use, with matching known issues and a pre-filled "new issue" link. The log never leaves the browser.
- Data refreshes daily without a hand step; a broken upstream format fails the build loudly instead of publishing wrong rows.

## Constraints and non-goals

- No game files, keys, packs, `.nup`s, shader libraries or raw logs anywhere on the site or in its repo (upstream `AGENTS.md` hard rules).
- The site says it is unofficial and does not use the project's logo.
- Reuse upstream's own code instead of porting it: `dm/tools/log_digest.py` runs in the browser through Pyodide; issue form fields come from `.github/ISSUE_TEMPLATE/1_game_problem.yml`. The repo is MIT, like upstream (upstream's `LICENSE` is MIT; the plan first assumed GPL); `upstream/LICENSE` keeps upstream's notice beside the vendored files.
- Non-goals: accounts, comments or uploads on the site; a bot in the upstream repo; Banana Native's Forgejo issues.

## Phases

| # | Phase | Status | Effort |
|---|-------|--------|--------|
| 1 | [Repo and upstream sync](./phase-01-repo-and-upstream-sync.md) | Completed | 4h |
| 2 | [Issue harvester](./phase-02-issue-harvester.md) | Completed | 1d |
| 3 | [Compatibility pages](./phase-03-compatibility-pages.md) | Completed | 1d |
| 4 | [Log Doctor](./phase-04-log-doctor.md) | Completed | 1d |
| 5 | [CI and deploy](./phase-05-ci-and-deploy.md) | Completed | 4h |

Phase 2 needs 1; phases 3 and 4 need 2's data file (4 also needs 1's vendored digest); 5 needs all.
Five phases because the data pipeline, two pages and the deploy have separate tests and can ship one by one.

## Evidence this plan rests on (checked 2026-12-09)

- `peanuts/games.json` is written by `peanuts/scripts/games_catalog.py` (names, builds, companion flag) and refreshed daily on main by `.github/workflows/catalog.yml`.
- Bug reports use the GitHub issue form `1_game_problem.yml` with fields `game`, `release`, `device`, `model`, `chip`, `ram`, `android`, `driver`, `driver_version`, `log`; issue bodies carry them as `### <label>` sections (seen on #2185).
- Logs are attached as `https://github.com/user-attachments/files/<id>/<titleid>-<date>.zip`.
- `dm/tools/log_digest.py` (1,178 lines, standard library only) has `--json` with `app_version`, `device`, `gpu`, `driver`, `verdict`, `error`, `fps_game`; it reads `dm/tools/errors.tsv` and other TSVs beside it.
- 446 open issues on 2026-12-09, 217 labelled `logs-provided`.

## Extension trace

The likely next source is Banana Native's Forgejo tracker (`scripts/issue_digest.py` already reads it). The report record schema in phase 2 stays the same; only the fetch function and the body parser change. Phase 2 keeps fetching in one function so that swap stays local; no plugin layer is built for it.

## Validation Log

### Session 1 (2026-12-09)

| Question | Answer |
|---|---|
| Repo | `ltkien0105/peanuts-compat`, public |
| Site language | English and Vietnamese |
| Frontend | Astro (static output, a page per game) |
| Issues | Open and closed, status shown |
| Build runtime | Node (not Bun): Astro and Playwright are tested on Node; `actions/setup-node` in CI |
| Plan location | Moves into the new repo's `plans/` once it exists; removed from the peanuts-native worktree |
| License (cook, 2026-12-09) | MIT, as upstream; GPL was based on a wrong reading of upstream's license |
| Local clone | `D:/Development/peanuts-compat`; repo created and pushed as phases land |

Propagated: phase 1 (repo name, Astro scaffold, i18n), phase 3 (Astro pages, two languages), phase 4 (doctor as an Astro page, two languages), phase 5 (Node build step).

## Success Criteria

- [x] All acceptance items above shown on the deployed site (pre-filled form link not yet opened in a signed-in browser).
- [ ] `pytest` green in CI; the daily workflow ran twice in a row without a hand step.
- [x] Every page exists in English and Vietnamese, with a language switch.
- [x] A search of the built site and repo finds no `.log`, `.zip`, `.nup` or key-like text (`tools/check_no_game_data.py` in CI, `git ls-files`).

<!-- slug: peanuts-compat-site -->
