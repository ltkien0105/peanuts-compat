---
title: peanuts-compat site and Log Doctor delivered
date: 2026-12-09
summary: "Plan 261209-0528 executed in ltkien0105/peanuts-compat; live, daily CI, review fixes applied"
---

# peanuts-compat site and Log Doctor delivered

## What happened
Executed plan 261209-0528 (Peanuts compatibility site and Log Doctor) in a new public repo, ltkien0105/peanuts-compat (local D:/Development/peanuts-compat). All five phases landed and deploy daily to https://ltkien0105.github.io/peanuts-compat/.

- Upstream sync: tools/sync_upstream.py does a sparse clone; log_digest.py also needs docs/agents/symptoms.md and scripts/bug_report.py, which the plan had not listed.
- Harvester: there are two Game problem form layouts (an older one with Phone, Chip and RAM, and Log headings). Save zips and build logs share the attachment URL form, and some reporters leave the first game in the list picked, so the game is taken from the log when no log names the form's title ID. Result: 480 records and 320 digested logs from 1,081 issues.
- Pages: Astro, English and Vietnamese, 312 pages, with report filters and a devices page grouped by chip.
- Log Doctor: Pyodide 314.0.8 runs upstream's log_digest.py and the site's harvest.py, so the result words match the pages. Its output matches the Python CLI line for line on a real log and on a bug-report zip, and it makes no request with the log.

## Decision
- MIT license, as upstream. The plan said GPL because it misread upstream's license; the user chose MIT.
- After code review:
  - The cache is versioned by a hash of the digest inputs.
  - A digest timeout or junk output is cached as a failed digest.
  - The CI build job is read-only and a separate job commits the data.
  - Pyodide is loaded with an integrity hash, and a connection policy limits the doctor's requests to the site and jsDelivr.
  - Issues outside the catalog are not linked.

## Next steps
- Watch two scheduled runs in a row (03:17 UTC).
- Open a pre-filled form link while signed in to GitHub.
- Test the doctor on the AYN Thor.
- Drop records of deleted or transferred issues, which are still kept between digest-version changes.
- Post on the Discord.

> Historical work record — not durable authority. Prefer docs/specs/ADRs for current decisions.
