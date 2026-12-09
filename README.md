# Peanuts Native compatibility (unofficial)

A static site that shows which [Peanuts Native](https://github.com/igawa6/peanuts-native) games run on which devices and GPU drivers, and a **Log Doctor** that reads a run log in your browser.

**Unofficial.** This site is not affiliated with or endorsed by the Peanuts Native project. Report problems with the app in [its own issue tracker](https://github.com/igawa6/peanuts-native/issues), not here.

Site: <https://ltkien0105.github.io/peanuts-compat/> (English and Tiếng Việt)

## Where the data comes from

Only public data from `igawa6/peanuts-native` is read; nothing is written to that repository.

- The game catalog (`peanuts/games.json`) and each game's profile and note (`dm/games/<title ID>/`).
- Its issues opened with the **Game problem** form, open and closed. Where an issue has a log attached, the log is read by upstream's own `dm/tools/log_digest.py` and only the digest's fields (driver, app version, verdict, error, frame rate) are kept.

`tools/sync_upstream.py` copies the upstream files the site needs into `upstream/`, pinned to the commit in `upstream/COMMIT`.

## Privacy

The Log Doctor runs `log_digest.py` in your browser with Pyodide. **Your log never leaves your device**: the page makes no request with it, and the site has no analytics.

No game files, keys, packs, shader libraries or raw logs are stored on the site or in this repository.

## Develop

Needs Node 22 or newer and [uv](https://docs.astral.sh/uv/).

```sh
uv run tools/sync_upstream.py   # refresh upstream/
uv run --group dev pytest       # Python tests
uv run tools/harvest.py         # refresh data/ (set GITHUB_TOKEN to avoid the 60 requests an hour limit)
npm ci && npm run build         # the site, into dist/
PYTHON="$(uv python find)" npx playwright test   # Log Doctor smoke test
uv run tools/check_no_game_data.py
```

`.github/workflows/site.yml` does all of this every day and on each push to main, commits the refreshed `data/` back, and deploys to GitHub Pages.

## License

MIT, see [LICENSE](LICENSE). The files in `upstream/` come from Peanuts Native and keep its MIT license ([upstream/LICENSE](upstream/LICENSE)).
