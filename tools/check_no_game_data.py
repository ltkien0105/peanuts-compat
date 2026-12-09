#!/usr/bin/env python3
"""Fail when the built site or the data holds what upstream's AGENTS.md forbids sharing: game files, packs, keys or raw logs.

Key-like lines use upstream's own patterns (scripts/bug_report.py KEY_LINE and KEY_LINE2, the ones its bug reports are cleaned with).
Run log lines ([nxlaunch] or [dm] at a line start) are looked for in data/ only: the site's copy of the digest has examples of them in its rules.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUG_REPORT = ROOT / 'upstream/scripts/bug_report.py'
FORBIDDEN = {'.log', '.zip', '.nup', '.keys', '.nsp', '.xci', '.nca', '.nso'}
TEXT = {'.html', '.json', '.js', '.mjs', '.css', '.txt', '.md', '.py', '.tsv', '.yml', '.xml', '.svg'}
LOG_LINE = re.compile(r'^\s*\[(?:nxlaunch|dm)\] ', re.M)


def strings(obj):
    """Every string inside a JSON value"""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def log_line_in(p: Path, text: str) -> bool:
    if p.suffix.lower() == '.json':
        try:
            return any(LOG_LINE.search(s) for s in strings(json.loads(text)))
        except ValueError:
            pass
    return bool(LOG_LINE.search(text))


def key_patterns(path: Path = BUG_REPORT) -> list[re.Pattern]:
    spec = importlib.util.spec_from_file_location('bug_report', path)
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return [m.KEY_LINE, m.KEY_LINE2]


def problems(folder: Path, keys: list[re.Pattern], log_lines: bool) -> list[str]:
    out = []
    for p in sorted(folder.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(folder.parent).as_posix()
        if p.suffix.lower() in FORBIDDEN:
            out.append(f'{rel}: a {p.suffix} file')
            continue
        if p.suffix.lower() not in TEXT:
            continue
        text = p.read_text(encoding='utf-8', errors='replace')
        for rx in keys:
            if m := rx.search(text):
                out.append(f'{rel}: key-like text at offset {m.start()}')
        if log_lines and log_line_in(p, text):
            out.append(f'{rel}: a run log line')
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--site', type=Path, default=ROOT / 'dist')
    ap.add_argument('--data', type=Path, default=ROOT / 'data')
    a = ap.parse_args(argv)
    keys = key_patterns()
    found = []
    for folder, logs in ((a.site, False), (a.data, True)):
        if not folder.is_dir():
            found.append(f'{folder}: missing')
            continue
        found += problems(folder, keys, logs)
    for f in found:
        print(f'check_no_game_data: {f}', file=sys.stderr)
    if not found:
        print('check_no_game_data: clean')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
