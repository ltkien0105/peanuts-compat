#!/usr/bin/env python3
"""Build data/reports.json: one record per Game problem issue of igawa6/peanuts-native, open and closed.

Fields come from the issue form; where a run log is attached, upstream's own log_digest.py reads it and only its fields are kept
(never log lines). data/cache.json keeps each issue's last update and each log's digest, so a daily run fetches only what changed.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from issue_form import parse_form  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPO = 'igawa6/peanuts-native'
API = 'https://api.github.com'
DIGEST = ROOT / 'upstream/dm/tools/log_digest.py'
COMMIT_FILE = ROOT / 'upstream/COMMIT'
GAMES_JSON = ROOT / 'upstream/peanuts/games.json'
DATA = ROOT / 'data'
MAX_LOG = 64 << 20          # upstream's cap for a log file
RECENT = 40                 # the newest issues that must hold at least one Game problem form
TRIES = 4                   # attempts for a request that fails on the network or with a 5xx
GONE = (404, 410)           # an attachment that is gone stays gone: cached as a failed digest
OVERLAP = datetime.timedelta(minutes=5)   # the next run starts this long before this one did: an issue updated mid-run is not skipped
# A change to any of these re-reads every issue and log: the digest's rules, or how this script turns a digest into a result
DIGEST_INPUTS = [DIGEST, *sorted((ROOT / 'upstream/dm/tools').glob('*.tsv')), ROOT / 'upstream/docs/agents/symptoms.md',
                 ROOT / 'upstream/scripts/bug_report.py', Path(__file__).resolve()]

# The form before its current layout (issues up to late November 2026): heading -> field id
LEGACY_LABELS = {
    'Phone': 'model',
    'Chip and RAM': 'chip',
    'Android version': 'android',
    'GPU driver (Settings › GPU driver)': 'driver',
    'Driver version, if custom': 'driver_version',
    'Game title ID and version': 'game_other',
    'Peanuts Native release': 'release',
    'Log': 'log',
}
LEGACY_MARK = 'Game title ID and version'

LOG_BUILD = re.compile(r'\bversion (\d+)\b')
HEADING = re.compile(r'^### (.+?)\s*$', re.M)
TID = re.compile(r'\b(0100[0-9A-Fa-f]{12})\b')
GAME_PICK = re.compile(r'^(.*?)\s+(\S+)\s+\((0100[0-9A-Fa-f]{12})\)$')
VERSION = re.compile(r'\b(v\d{4,}|\d+(?:\.\d+)+[a-z]?)\b')
ATTACHMENT = re.compile(r'https://github\.com/user-attachments/files/\d+/([^\s)\]>"]+)')
RUN_LOG_NAME = re.compile(r'^0100[0-9A-Fa-f]{12}-\d{8}-\d{6}.*\.(?:log|txt|zip)$', re.I)
LOG_EXT = re.compile(r'\.(?:log|txt|zip)$', re.I)
NOT_RUN_LOG = re.compile(r'^build-log-|\.digest\.', re.I)     # build logs and saved digests are not run logs
CUSTOM_DRIVER = re.compile(r'^custom \((?:DM_VK_DRIVER )?(.+)\)$')
FINE = ('stopped', 'normal_exit', 'cut_short')
# log_digest verdict kinds in wiki/Device-Reports.md's words
FAIL_WORDS = {'driver_lost': 'GPU driver lost', 'crashed': 'crash', 'java_crash': 'crash (the app)', 'out_of_memory': 'out of memory',
              'killed': 'killed by Android', 'hang': 'hang', 'anr': 'not responding', 'host_fatal': 'host error', 'host_error': 'host error'}
FRAME_LOOP = 8              # log_digest's stage number of the game's frame loop
SLOW_FPS = 20
MAX_RUNS = 8                # run logs read per issue, the body's and the comments' together
# driver names a reporter writes in a comment ("better with T30 mrpurple"): shown as a hint, never read as a result
DRIVER_WORDS = [(re.compile(r'\bT\d{2}\b'), None), (re.compile(r'mr\.?\s*purple', re.I), 'Mr. Purple'), (re.compile(r'turnip\s*z\b', re.I), 'TurnipZ'),
                (re.compile(r'turnip\s*duo', re.I), 'Turnip Duo'), (re.compile(r'\bgen\s*8\b', re.I), 'Gen8'),
                (re.compile(r'\b(?:qualcomm|system) driver', re.I), 'System driver'), (re.compile(r'\bpanvk\b', re.I), 'PanVK'),
                (re.compile(r'\bradv\b', re.I), 'RADV')]


class HarvestError(Exception):
    pass


# ------------------------------------------------------------------ the issue body

def form_labels(fields: list[dict]) -> dict[str, str]:
    """heading text -> field id, the current form's labels and the older form's"""
    return {**LEGACY_LABELS, **{f['label']: f['id'] for f in fields}}


def sections(body: str) -> dict[str, str]:
    """### heading -> the text under it, _No response_ as empty"""
    parts = HEADING.split(body or '')
    out = {}
    for i in range(1, len(parts) - 1, 2):
        text = parts[i + 1].strip()
        out[parts[i].strip()] = '' if text == '_No response_' else text
    return out


def parse_body(body: str, fields: list[dict]) -> dict | None:
    """The form's fields by id, or None when the body is not a Game problem form"""
    secs = sections(body)
    kind_label = next(f['label'] for f in fields if f['id'] == 'kind')
    if kind_label not in secs and LEGACY_MARK not in secs:
        return None
    labels = form_labels(fields)
    out = {fid: '' for fid in set(labels.values())}
    for heading, text in secs.items():
        if heading in labels:
            out[labels[heading]] = text
    kinds = next(f['options'] for f in fields if f['id'] == 'kind')
    out['kind'] = [k for k in kinds if k in out['kind']]
    return out


def game_of(f: dict) -> tuple[str, str]:
    """(title ID, game version) from the game pick, else from the "not in the list" text"""
    m = GAME_PICK.match(f.get('game', '').strip())
    if m:
        return m.group(3).upper(), m.group(2)
    other = f.get('game_other', '')
    t = TID.search(other)
    rest = other.replace(t.group(1), ' ') if t else other
    v = VERSION.search(rest)
    return (t.group(1).upper() if t else ''), (v.group(1) if v else '')


def app_version(release: str) -> str:
    m = re.match(r'v?(\d+\.\d+\.\d+)', release.strip())
    if m:
        return m.group(1) + (' or older' if 'older' in release else '')
    return 'test build' if 'test' in release.lower() else release.strip()


def attachments(f: dict, body: str, comments: list[tuple[str, str]], author: str = '') -> list[tuple[str, str]]:
    """(url, file name) of the run logs: any log-like file in the form's log field or in the reporter's own comments ("0.zip"),
    and files named like a run log anywhere; the digest drops what is not a run log"""
    seen, out = set(), []
    for text, any_name in [(f.get('log', ''), True), (body, False), *((c, bool(author) and who == author) for who, c in comments)]:
        for m in ATTACHMENT.finditer(text or ''):
            url, name = m.group(0), urllib.parse.unquote(m.group(1))
            ok = LOG_EXT.search(name) if any_name else RUN_LOG_NAME.match(name)
            if ok and not NOT_RUN_LOG.search(name) and url not in seen:
                seen.add(url)
                out.append((url, name))
    return out


def driver_mentions(comments: list[tuple[str, str]], author: str) -> list[str]:
    """Driver names the reporter wrote in their comments, links left out"""
    text = ' '.join(ATTACHMENT.sub('', c) for who, c in comments if author and who == author)
    out = []
    for rx, name in DRIVER_WORDS:
        for m in rx.finditer(text):
            v = name or m.group(0).upper()
            if v not in out:
                out.append(v)
    return out


def own_runs(digests: list[dict], title_id: str) -> list[dict]:
    """The run logs that were read, of the issue's own game; when none is, all of them: the game is then read from each log"""
    ok = [g for g in digests if g and not g.get('failed')]
    mine = [g for g in ok if g['title_id'] == title_id]
    return mine or ok


# ------------------------------------------------------------------ the digest

def digest_fields(d: dict) -> dict:
    """What the site keeps of log_digest.py --json: no log lines"""
    h = d.get('header') or {}
    game = TID.search(h.get('game') or '')
    if not game:
        return {'failed': 'not a run log'}
    drv = h.get('driver_kind') or ''
    m = CUSTOM_DRIVER.match(drv)
    fps = ((d.get('perf') or {}).get('fps_game') or {}).get('median')
    v = d.get('verdict') or {}
    return {
        'title_id': game.group(1).upper(),
        'game_build': int(b.group(1)) if (b := LOG_BUILD.search(h.get('game') or '')) else None,
        'log_driver': m.group(1) if m else drv,
        'log_app_version': (h.get('app_version') or '').split(' ')[0],
        'verdict': v.get('label') or '',
        'verdict_kind': v.get('kind') or '',
        'error': (d.get('error') or {}).get('id') or '',
        'fps_median': fps,
        'stage': (d.get('stage') or {}).get('number'),
    }


def result_of(g: dict | None) -> str:
    """upstream wiki/Device-Reports.md's words: Runs, Runs slow, Fails: <what>, Unclear; No log without a digest"""
    if not g or g.get('failed'):
        return 'No log'
    if g['verdict_kind'] not in FINE:
        return 'Fails: ' + ('game abort' if g['error'] == 'game-abort' else FAIL_WORDS.get(g['verdict_kind'], g['verdict']))
    if (g.get('stage') or 0) < FRAME_LOOP:
        return 'Unclear'
    if g.get('fps_median') is not None and g['fps_median'] < SLOW_FPS:
        return 'Runs slow'
    return 'Runs'


def fetch(req: urllib.request.Request, limit: int = -1):
    """(body bytes, response headers), retried on network errors and 5xx; other HTTP errors are raised at once"""
    for i in range(TRIES):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read(limit), r.headers
        except urllib.error.HTTPError as e:
            if e.code < 500 or i == TRIES - 1:
                raise
        except (urllib.error.URLError, OSError):
            if i == TRIES - 1:
                raise
        time.sleep(2 ** i)
    raise AssertionError('unreachable')


def run_digest(url: str, name: str) -> dict:
    """Download one log to a temporary folder, digest it, delete it"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / Path(name).name
        try:
            data, _ = fetch(urllib.request.Request(url, headers={'User-Agent': 'peanuts-compat'}), MAX_LOG + 1)
        except urllib.error.HTTPError as e:
            if e.code in GONE:
                return {'failed': f'download: HTTP {e.code}'}
            raise HarvestError(f'{url}: HTTP {e.code}') from e
        except OSError as e:
            raise HarvestError(f'{url}: {e}') from e
        if len(data) > MAX_LOG:
            return {'failed': 'larger than 64 MiB'}
        path.write_bytes(data)
        try:
            p = subprocess.run([sys.executable, str(DIGEST), '--json', str(path)], capture_output=True, timeout=600,
                               env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
            if p.returncode:
                return {'failed': f'digest exit {p.returncode}'}
            return digest_fields(json.loads(p.stdout.decode('utf-8')))
        except subprocess.TimeoutExpired:
            return {'failed': 'digest timed out'}
        except ValueError as e:          # not JSON, or not UTF-8
            return {'failed': f'digest output: {type(e).__name__}'}


# ------------------------------------------------------------------ GitHub (the one place that knows the tracker)

def gh_get(url: str, token: str | None):
    """(json, next page url)"""
    h = {'Accept': 'application/vnd.github+json', 'User-Agent': 'peanuts-compat', 'X-GitHub-Api-Version': '2022-11-28'}
    if token:
        h['Authorization'] = f'Bearer {token}'
    try:
        data, headers = fetch(urllib.request.Request(url, headers=h))
    except OSError as e:
        raise HarvestError(f'{url}: {e}') from e
    nxt = re.search(r'<([^>]+)>;\s*rel="next"', headers.get('Link') or '')
    return json.loads(data.decode('utf-8')), (nxt.group(1) if nxt else None)


def fetch_issues(since: str | None, token: str | None):
    q = {'state': 'all', 'per_page': 100, 'sort': 'updated', 'direction': 'asc'}
    if since:
        q['since'] = since
    url: str | None = f'{API}/repos/{REPO}/issues?{urllib.parse.urlencode(q)}'
    while url:
        page, url = gh_get(url, token)
        yield from (i for i in page if 'pull_request' not in i)


def fetch_comments(number: int, token: str | None) -> list[str]:
    """(author login, body) of each comment, oldest first"""
    out, url = [], f'{API}/repos/{REPO}/issues/{number}/comments?per_page=100'
    while url:
        page, url = gh_get(url, token)
        out += [((c.get('user') or {}).get('login') or '', c.get('body') or '') for c in page]
    return out


# ------------------------------------------------------------------ the run

def build_names(path: Path = GAMES_JSON) -> dict[tuple[str, int], str]:
    """(title ID, build number) -> the version players see, from upstream's catalog"""
    games = load(path, {'games': []})['games']
    return {(g['title_id'], b['number']): b['display'] for g in games for b in g.get('builds', [])}


def records(issue: dict, f: dict, logs: list, digests: list[dict], builds: dict | None = None, mentions: list[str] | None = None) -> list[dict]:
    """One record per run log of the issue's game, in the order they were posted; one with no result when no run log was read"""
    runs = own_runs(digests, game_of(f)[0]) or [None]
    return [{**record(issue, f, logs, g, builds), 'run': i + 1, 'runs': len(runs), 'driver_mentions': mentions or []} for i, g in enumerate(runs)]


def record(issue: dict, f: dict, logs: list, g: dict | None, builds: dict | None = None) -> dict:
    tid, gver = game_of(f)
    r = {
        'issue': issue['number'], 'url': issue['html_url'], 'state': issue['state'], 'labels': [lb['name'] for lb in issue.get('labels', [])],
        'created': issue['created_at'], 'updated': issue['updated_at'], 'title': issue['title'],
        'title_id': tid, 'game_version': gver, 'app_version': app_version(f.get('release', '')),
        'device': f.get('device', ''), 'model': f.get('model', ''), 'chip': f.get('chip', ''), 'ram': f.get('ram', ''), 'android': f.get('android', ''),
        'driver': f.get('driver', ''), 'driver_version': f.get('driver_version', ''), 'kind': f.get('kind', []),
        'logs': len(logs), 'title_from_log': False,
        'log_driver': '', 'log_app_version': '', 'verdict': '', 'error': '', 'fps_median': None, 'stage': None,
        'result': result_of(g),
    }
    if g and not g.get('failed'):
        r.update({k: g[k] for k in ('title_id', 'log_driver', 'log_app_version', 'verdict', 'error', 'fps_median', 'stage')})
        r['title_from_log'] = g['title_id'] != tid
        if r['title_from_log']:
            n = g.get('game_build')
            r['game_version'] = (builds or {}).get((g['title_id'], n)) or (f'v{n}' if n is not None else '')
    return r


def write_json(path: Path, obj, sort_keys: bool = False) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=sort_keys) + '\n', encoding='utf-8', newline='\n')


def load(path: Path, default):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def check_recent(seen: dict) -> None:
    """A renamed form label shows as no Game problem form among the newest issues: stop before publishing wrong rows"""
    newest = sorted(seen, key=int)[-RECENT:]
    if len(newest) == RECENT and not any(seen[n]['form'] for n in newest):
        raise HarvestError(f'none of the newest {RECENT} issues parse as a Game problem form: did the form change upstream?')


def digest_version(paths: list[Path] | None = None) -> str:
    h = hashlib.sha256()
    for p in paths if paths is not None else DIGEST_INPUTS:
        h.update(p.read_bytes() if p.exists() else b'-')
    return h.hexdigest()[:16]


def stamp(t: datetime.datetime) -> str:
    return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def harvest(token: str | None, data: Path = DATA, fetch=fetch_issues, comments=fetch_comments, digest=run_digest, jobs: int = 8,
            version: str | None = None) -> dict:
    started = datetime.datetime.now(datetime.timezone.utc)
    fields = parse_form()
    builds = build_names()
    version = version or digest_version()
    cache = load(data / 'cache.json', {})
    old = load(data / 'reports.json', {'records': []})
    if cache.get('version') != version:
        # new digest rules or result code: every issue and log is read again, and issues gone upstream drop out
        cache, old = {'version': version, 'since': None, 'issues': {}, 'logs': {}}, {'records': []}
    reports: dict[int, list[dict]] = {}
    for r in old['records']:
        reports.setdefault(r['issue'], []).append(r)
    todo, fetched = [], 0
    for issue in fetch(cache['since'], token):
        fetched += 1
        n = str(issue['number'])
        if cache['issues'].get(n, {}).get('updated') == issue['updated_at']:
            continue
        f = parse_body(issue.get('body') or '', fields)
        cache['issues'][n] = {'updated': issue['updated_at'], 'form': f is not None}
        if f is None:
            reports.pop(issue['number'], None)
            continue
        author = (issue.get('user') or {}).get('login') or ''
        said = comments(issue['number'], token) if issue.get('comments') else []
        logs = attachments(f, issue.get('body') or '', said, author)[:MAX_RUNS]
        todo.append((issue, f, logs, driver_mentions(said, author)))
    want = {u: n for *_, logs, _m in todo for u, n in logs if u not in cache['logs']}
    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        futures = {ex.submit(digest, u, want[u]): u for u in want}
        try:
            for fu in concurrent.futures.as_completed(futures):
                cache['logs'][futures[fu]] = fu.result()
        except HarvestError:
            # keep the logs read so far, but not the issues or since: the next run reads those issues again
            ex.shutdown(cancel_futures=True)
            saved = load(data / 'cache.json', {}) if (data / 'cache.json').exists() else {}
            if saved.get('version') == version:
                saved['logs'] = {**saved.get('logs', {}), **cache['logs']}
                data.mkdir(parents=True, exist_ok=True)
                write_json(data / 'cache.json', saved, sort_keys=True)
            raise
    for issue, f, logs, mentions in todo:
        reports[issue['number']] = records(issue, f, logs, [cache['logs'].get(u) for u, _ in logs], builds, mentions)
    check_recent(cache['issues'])
    cache['since'] = stamp(started - OVERLAP)
    commit = COMMIT_FILE.read_text(encoding='utf-8').strip() if COMMIT_FILE.exists() else ''
    rows = [r for k in sorted(reports) for r in reports[k]]
    same = rows == old['records'] and commit == old.get('upstream_commit')
    # "generated" is when the data last changed, so a run that changed nothing commits nothing
    out = {'generated': old['generated'] if same and old.get('generated') else stamp(started), 'upstream_commit': commit, 'records': rows}
    data.mkdir(parents=True, exist_ok=True)
    write_json(data / 'reports.json', out)
    write_json(data / 'cache.json', cache, sort_keys=True)
    write_json(data / 'form.json', fields)          # the Log Doctor's pre-filled issue link checks its values against these
    return {'fetched': fetched, 'changed': len(todo), 'digested': len(want), 'records': len(out['records'])}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--data', type=Path, default=DATA)
    ap.add_argument('--jobs', type=int, default=8, help='logs digested at once')
    a = ap.parse_args(argv)
    try:
        stats = harvest(os.environ.get('GITHUB_TOKEN'), a.data, jobs=a.jobs)
    except HarvestError as e:
        print(f'harvest: {e}', file=sys.stderr)
        return 1
    print('harvest: ' + ', '.join(f'{k} {v}' for k, v in stats.items()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
