---
phase: 2
title: "Issue harvester"
status: completed
priority: P2
effort: "1d"
dependencies: [1]
---

# Phase 2: Issue harvester

## Goal

`data/reports.json`: one record per game-problem issue (open and closed), built from the issue form and, where a log is attached, from the log's digest. Only derived fields are stored.

## Files to create

- `tools/harvest.py`
- `tests/test_harvest.py`, `tests/fixtures/` (issue bodies written for the tests; no real logs)
- `data/reports.json`, `data/cache.json` (written by the script)

## Record schema

`issue`, `url`, `state`, `labels`, `created`, `updated`, `title_id`, `game_version`, `app_version`, `device`, `model`, `chip`, `ram`, `android`,
`driver` (form), `driver_version`, `kind` (What goes wrong), and from the digest when there is one: `log_driver`, `log_app_version`, `verdict`, `error`, `fps_median`, `result`.

`result` follows the wording of upstream `wiki/Device-Reports.md`: Runs, Runs slow (log median under 20 fps), Fails: <reason>, Unclear. Without a log: "No log".

## Steps

1. Fetch issues with the GitHub REST API (`GET /repos/igawa6/peanuts-native/issues?state=all&since=...`, paginated, `GITHUB_TOKEN` when set). Keep only issues whose body has the game-problem form's headings. Pull requests are skipped.
2. Parse the body: read each field's label from the vendored `1_game_problem.yml` and take the text under `### <label>`. `_No response_` becomes empty. `title_id` comes from the parentheses in "Game and version", or from `game_other`.
3. Attachments: find `user-attachments/files/...` links ending in `.log`, `.txt` or `.zip` in the body and comments. Download each to a temporary folder, run the vendored `log_digest.py --json`, keep the fields above, delete the folder. Cap at 64 MiB per file as upstream does. Where an issue has several logs, keep the first log of the issue's own title ID and count the rest.
4. Incremental: `cache.json` keeps `updated` per issue; an issue not updated since is not fetched again.
5. Write `reports.json` sorted by issue number, with `generated` and the upstream `COMMIT`.

## Found while building (2026-12-09)

- Two form layouts: issues up to late November use an older form (`Phone`, `Chip and RAM`, `Game title ID and version`, `Log`); `LEGACY_LABELS` in `tools/harvest.py` maps them.
- Save zips and build logs share the attachment URL form: only files in the log field, or named like a run log (`<title ID>-<date>-<time>`), are digested; `build-log-*` and `*.digest.*` are skipped.
- Some reporters leave the form's first game picked: when no log names the form's title ID, the first log is used and the game and its version come from the log (`title_from_log`).
- Network errors and 5xx are retried; an attachment that is gone (403/404/410) is cached as a failed digest; anything else stops the run.
- The cache carries a digest version (a hash of `log_digest.py`, its rule files and `harvest.py`): when it changes, every issue and log is read again, and issues gone upstream drop out. A digest timeout or junk output is a failed digest; a network failure keeps the logs read so far and stops the run.
- `since` is the run's start minus 5 minutes, so an issue updated mid-run is not skipped; `generated` only moves when the records change.
- First full run: 1,081 issues, 480 Game problem records, 320 logs digested in about 6 minutes.

## Verification

- `pytest tests/test_harvest.py`: form parsing (all fields, `_No response_`, game from the "not in the list" field), result classes from digest JSON samples.
- A full live run: compare 10 records by hand with their issues (including #2185: Three Houses 1.2.0, AYN Thor, Turnip T30 R26).
- `grep` the data folder for log lines (`[nxlaunch]`, `[dm]`): none.

## Risks

- A form label changes upstream: labels are read from the synced yml, and a test fails when fewer than half the recent issues parse.
- Rate limits: the incremental cache keeps a daily run under a few hundred requests.
- A log with personal paths: only digest fields are kept, and `log_digest` already shortens home folders.
