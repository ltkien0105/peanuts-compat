---
phase: 4
title: "Log Doctor"
status: completed
priority: P2
effort: "1d"
dependencies: [1, 2]
---

# Phase 4: Log Doctor

## Goal

The doctor page: drop a run log or bug-report zip, get upstream's digest in the browser, the known issues that match it, and a pre-filled issue link. Nothing is uploaded.

## Files to create

- `src/pages/[...lang]/doctor.astro`, `src/scripts/doctor.ts` (client-side only)
- Upstream digest files copied to `public/digest/` by the build so the page can fetch them
<!-- Updated: Validation Session 1 - doctor as an Astro page in en/vi -->
- `tests/doctor.spec` (a browser smoke test; tool chosen in phase 5)

## Steps

1. Load Pyodide from its CDN only when the page opens (it is about 10 MB; say so on the page and show progress). Pin the version.
2. Write the vendored `log_digest.py` and its TSVs into Pyodide's file system at the same relative paths as upstream.
3. On drop: write the file into Pyodide's file system, run `log_digest.main([path, '--json'])` and the text form; show the text digest (verdict, error, crash, fps, driver) and a copy button.
4. Known issues: from `reports.json`, list issues with the same `title_id` and the same `error` or verdict class, newest first, open ones on top.
5. "Report this": a link to `https://github.com/igawa6/peanuts-native/issues/new?template=1_game_problem.yml` with the form fields filled from the digest (`game`, `release`, `device`, `chip`, `android`, `driver`), plus a note to attach the log file by hand (a URL cannot carry a file). Check which dropdown values GitHub accepts in a URL; skip a field rather than send a value that is not an option.
6. Page text in English and Vietnamese; the digest itself stays in English as upstream writes it.
7. Privacy line on the page: the log is read on this device only. No analytics.

## Built (2026-12-09)

- Pyodide v314.0.8 from jsDelivr; `tools/copy-digest.mjs` (npm `prebuild`/`predev`) copies the vendored digest files and the site's `harvest.py` into `public/digest/` with a `files.json` manifest.
- The browser runs the site's own `harvest.digest_fields`/`result_of`, so the result words match the compatibility pages.
- Pre-filled link: only values that are options of the synced form are sent (`data/form.json`, written by the harvester); `device` only for the handhelds the form names.
- Checked: the Dark Souls Remastered log and the #2185 bug-report zip give the Python digest line for line, and no request while reading. Pre-filled link, checked signed in on 2026-12-09: GitHub fills text fields only (title, Model, Driver name, Anything else); dropdowns stay unset, so their picks are written into "Anything else". Phone, checked 2026-12-09 on the OnePlus CPH2691 (Android 15, Chrome 158; the AYN Thor is not at hand): both the Dark Souls log and the #2185 zip give the Python digest line for line, in 0.7 s and 0.4 s, with no request and about 48 MiB of JS heap.

## Verification

- With one of our own logs (Dark Souls Remastered or Ori, from the D: work folders, not committed): the browser digest equals `python upstream/dm/tools/log_digest.py <log>` line for line.
- A bug-report `.zip` works the same.
- With the network panel open, dropping a log makes no request.
- The pre-filled link opens the form with the expected fields set.

## Risks

- Pyodide size and phone memory: load only on this page; test on the Thor.
- `log_digest.py` uses a path API that Pyodide lacks: fix it with a small wrapper on the site side, never by editing the vendored file.
