#!/usr/bin/env python3
"""Copy the upstream Peanuts Native files the site needs into upstream/, pinned to one commit.

Reads https://github.com/igawa6/peanuts-native (branch main) through a shallow, sparse clone, or a local checkout with --source.
Only the files listed here are copied; a listed file that is missing fails the run.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM_URL = 'https://github.com/igawa6/peanuts-native'
BRANCH = 'main'

# Fixed files: the catalog, the issue form, and log_digest.py with every file it reads (REPO / ... and importlib in the script).
FIXED = [
    'LICENSE',
    'peanuts/games.json',
    '.github/ISSUE_TEMPLATE/1_game_problem.yml',
    'dm/tools/log_digest.py',
    'dm/tools/errors.tsv',
    'dm/tools/log_noise.tsv',
    'dm/tools/log_rules.tsv',
    'docs/agents/symptoms.md',
    'scripts/bug_report.py',
]


class SyncError(Exception):
    pass


def game_paths(games_json: Path) -> list[str]:
    """dm/games/<id>/game.tsv and README.md for every title ID in games.json (a missing README.md is skipped: the game page then has no note links)"""
    games = json.loads(games_json.read_text(encoding='utf-8'))['games']
    out = []
    for g in games:
        tid = g['title_id']
        out += [f'dm/games/{tid}/game.tsv', f'dm/games/{tid}/README.md']
    return out


def git(*args: str, cwd: Path | None = None) -> str:
    r = subprocess.run(['git', '-c', 'core.autocrlf=false', *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise SyncError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def sparse(src: Path, paths: list[str]) -> None:
    git('sparse-checkout', 'set', '--no-cone', *('/' + p for p in paths), cwd=src)
    git('checkout', cwd=src)


def copy(src: Path, dest: Path, paths: list[str], commit: str) -> None:
    paths = [p for p in paths if not (p.startswith('dm/games/') and p.endswith('/README.md') and not (src / p).is_file())]
    missing = [p for p in paths if not (src / p).is_file()]
    if missing:
        raise SyncError('upstream is missing listed files:\n  ' + '\n  '.join(missing))
    if dest.exists():
        shutil.rmtree(dest)
    for p in paths:
        (dest / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / p, dest / p)
    (dest / 'COMMIT').write_text(commit + '\n', encoding='utf-8', newline='\n')


def sync(dest: Path, source: Path | None = None) -> str:
    """Fill dest from a local checkout (source) or a fresh sparse clone; returns the upstream commit"""
    if source is not None:
        paths = FIXED + game_paths(source / 'peanuts/games.json')
        commit = git('rev-parse', 'HEAD', cwd=source) if (source / '.git').exists() else 'local'
        copy(source, dest, paths, commit)
        return commit
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'peanuts-native'
        git('clone', '--depth', '1', '--filter=blob:none', '--no-checkout', '--branch', BRANCH, UPSTREAM_URL, str(src))
        sparse(src, FIXED)
        paths = FIXED + game_paths(src / 'peanuts/games.json')
        sparse(src, paths)
        commit = git('rev-parse', 'HEAD', cwd=src)
        copy(src, dest, paths, commit)
        return commit


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--source', type=Path, help='a local peanuts-native checkout instead of a clone')
    ap.add_argument('--dest', type=Path, default=ROOT / 'upstream', help='where to copy (default upstream/)')
    a = ap.parse_args(argv)
    try:
        commit = sync(a.dest, a.source)
    except (SyncError, KeyError, json.JSONDecodeError) as e:
        print(f'sync_upstream: {e}', file=sys.stderr)
        return 1
    print(f'sync_upstream: {a.dest} at {commit}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
