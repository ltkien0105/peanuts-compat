---
phase: 3
title: "Compatibility pages"
status: completed
priority: P2
effort: "1d"
dependencies: [2]
---

# Phase 3: Compatibility pages

## Goal

Static pages that read `games.json` and `reports.json` and let a player find a game, then filter its reports by device, chip and driver.

## Files to create

- `src/lib/data.ts`: reads `upstream/peanuts/games.json` and `data/reports.json` at build time, computes per-game summary counts
- `src/pages/[...lang]/index.astro`, `src/pages/[...lang]/games/[id].astro` (one static page per title ID, `getStaticPaths`), `src/pages/[...lang]/devices.astro`
- `src/components/ReportTable.astro` with a small client script for the filters, `src/components/Banner.astro`, `src/components/LangSwitch.astro`
- `src/styles/global.css`

<!-- Updated: Validation Session 1 - Astro pages, English and Vietnamese -->
Every page is built for `en` (at `/`) and `vi` (at `/vi/`). UI strings come from `src/i18n/*.json`; data from issues (device names, issue titles) stays as written.

## Steps

1. Home: search box and a table of games (name, title ID, supported versions, companion yes/no, reports, share that "Runs", best median fps), from `games.json` plus the summary counts.
2. Game page (`/games/<title ID>/`): the profile's versions; the "Frame rate" and "Open" sections of upstream `dm/games/<id>/README.md`, as links to GitHub, not copied text; a report table with filters (device, chip, driver kind, app version, result, open/closed). Each row links to its issue.
3. Devices page: the same records grouped by chip, then device, for "how did a phone like mine do".
4. Banner on every page: unofficial, data from public issues, as of `generated`, upstream commit.
5. Readable on a phone (most players visit from their handheld) and keyboard-usable.

## Verification

- `npm run build && npm run preview`; open home, Three Houses (`010055D009F78000`) and Tears of the Kingdom (`0100F2C0115B6000`) pages; filters change the row count as expected.
- Phone-width screenshot check (360 px), in both languages.
- `npm run build` fails when an `en` string has no `vi` twin (a check in `src/i18n`).
- No request to any host but GitHub Pages itself on these pages.
