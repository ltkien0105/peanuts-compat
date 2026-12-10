import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import harvest as hv  # noqa: E402
import issue_form  # noqa: E402

FIX = Path(__file__).parent / 'fixtures'
FIELDS = issue_form.parse_form()


def body(name):
    return (FIX / name).read_text(encoding='utf-8')


def digest_json(kind='cut_short', label='log cut short', error='unknown', stage=8, fps=59.7, driver_kind='system', app='0.1.11 (abc)',
                game='Fire Emblem: Three Houses 010055D009F78000 version 131072'):
    return {'header': {'driver_kind': driver_kind, 'app_version': app, 'game': game}, 'verdict': {'kind': kind, 'label': label},
            'error': {'id': error} if error else None, 'stage': {'number': stage}, 'perf': {'fps_game': {'median': fps}} if fps is not None else {}}


# ---------------------------------------------------------------- the form

def test_form_has_the_fields_the_site_reads():
    ids = {f['id'] for f in FIELDS}
    assert set(issue_form.REQUIRED) <= ids
    chip = next(f for f in FIELDS if f['id'] == 'chip')
    assert 'Snapdragon 8 Gen 2 (Adreno 740), as in the AYN Thor' in chip['options']


def test_form_without_a_field_fails(tmp_path):
    yml = (Path(issue_form.FORM_YML)).read_text(encoding='utf-8').replace('id: chip', 'id: soc')
    (tmp_path / 'f.yml').write_text(yml, encoding='utf-8')
    with pytest.raises(issue_form.FormError, match='chip'):
        issue_form.parse_form(tmp_path / 'f.yml')


def test_current_form_all_fields():
    f = hv.parse_body(body('issue_current.md'), FIELDS)
    assert f['device'] == 'AYN Thor' and f['model'] == 'AYN THOR MAX' and f['ram'] == '16 GB' and f['android'] == 'Android 13'
    assert f['chip'].startswith('Snapdragon 8 Gen 2') and f['driver'].startswith('Turnip by Mr. Purple') and f['driver_version'] == 'T30 R26'
    assert f['game_other'] == ''                                  # _No response_
    assert f['kind'] == ['It runs slowly, stutters or the frame rate drops', 'Sound (crackling, missing, out of sync)']
    assert hv.game_of(f) == ('010055D009F78000', '1.2.0')
    assert hv.app_version(f['release']) == '0.1.11'


def test_game_from_the_not_in_the_list_field():
    f = hv.parse_body(body('issue_other_game.md'), FIELDS)
    assert hv.game_of(f) == ('010015100B514000', '1.2.2')
    assert hv.app_version(f['release']) == 'test build'
    assert hv.attachments(f, body('issue_other_game.md'), []) == []


def test_older_form_layout():
    f = hv.parse_body(body('issue_legacy.md'), FIELDS)
    assert f['model'] == 'AYN Thor Max' and f['chip'].startswith('Snapdragon 8 Gen 2') and f['driver_version'] == 'T30'
    assert hv.game_of(f) == ('01005CA01580E000', '1.0.2')
    assert hv.app_version(f['release']) == '0.1.5'
    logs = hv.attachments(f, body('issue_legacy.md'), [])
    assert [n for _, n in logs] == ['01005CA01580E000-20261120-001654.log']


def test_other_forms_are_skipped():
    assert hv.parse_body(body('issue_build_problem.md'), FIELDS) is None
    assert hv.parse_body('', FIELDS) is None


def test_attachments_skip_saves_and_take_run_logs_from_comments():
    b = body('issue_current.md')
    f = hv.parse_body(b, FIELDS)
    comment = ('Another run: [x](https://github.com/user-attachments/files/444/0100AAAA00000000-20261209-010101.log) and a save [s](https://github.com/user-attachments/files/555/save.zip)'
               ' [d](https://github.com/user-attachments/files/666/0100AAAA00000000-20261209-010101.digest.txt)')
    logs = hv.attachments(f, b, [('someone', comment)], 'reporter')
    assert [n for _, n in logs] == ['010055D009F78000-20261208-100404.zip', '0100AAAA00000000-20261209-010101.log']


def test_the_reporters_own_comments_may_name_a_log_anything():
    zero = 'Here is the crash: [0.zip](https://github.com/user-attachments/files/35971689/0.zip)'
    assert hv.attachments({}, '', [('reporter', zero)], 'reporter') == [('https://github.com/user-attachments/files/35971689/0.zip', '0.zip')]
    assert hv.attachments({}, '', [('someone', zero)], 'reporter') == []          # another user's 0.zip may be a save
    assert hv.attachments({}, '', [('reporter', '[s](https://github.com/user-attachments/files/5/build-log-0100AAAA00000000-1.zip)')], 'reporter') == []


def test_driver_names_in_the_reporters_comments():
    said = [('owner', 'Which driver did you use before, T25?'),
            ('reporter', 'Previously, I was using turnipZ 0.5.0, and now T30 mrpurple [x](https://github.com/user-attachments/files/1/T99.zip)')]
    assert hv.driver_mentions(said, 'reporter') == ['T30', 'Mr. Purple', 'TurnipZ']
    assert hv.driver_mentions(said, '') == []


def test_own_runs_keep_the_issues_game_else_all():
    a, b = hv.digest_fields(digest_json()), hv.digest_fields(digest_json(game='Other 0100AAAA00000000 version 1'))
    assert hv.own_runs([b, a, {'failed': 'not a run log'}, None], '010055D009F78000') == [a]
    assert hv.own_runs([b, a], '0100BBBB00000000') == [b, a]
    assert hv.own_runs([{'failed': 'x'}], '010055D009F78000') == []


def test_build_logs_in_the_log_field_are_skipped():
    f = {'log': '[b](https://github.com/user-attachments/files/7/build-log-010055D009F78000-20261120-230557-bb94.zip)'}
    assert hv.attachments(f, '', []) == []


# ---------------------------------------------------------------- the digest and the result

@pytest.mark.parametrize('kw,result', [
    ({}, 'Runs'),
    ({'kind': 'stopped', 'label': 'stopped by the player', 'error': None}, 'Runs'),
    ({'fps': 12.5}, 'Runs slow'),
    ({'fps': None}, 'Runs'),
    ({'stage': 5}, 'Unclear'),
    ({'kind': 'driver_lost', 'label': 'driver lost', 'error': 'gpu-lost'}, 'Fails: GPU driver lost'),
    ({'kind': 'crashed', 'label': 'crashed', 'error': 'crash-driver', 'stage': 3}, 'Fails: crash'),
    ({'kind': 'something_new', 'label': 'something new', 'error': 'unknown'}, 'Fails: something new'),
    ({'kind': 'out_of_memory', 'label': 'out of memory', 'error': 'oom-android'}, 'Fails: out of memory'),
    ({'kind': 'host_fatal', 'label': 'host FATAL', 'error': 'game-abort'}, 'Fails: game abort'),
])
def test_result_classes(kw, result):
    assert hv.result_of(hv.digest_fields(digest_json(**kw))) == result


def test_no_log_and_failed_digest():
    assert hv.result_of(None) == 'No log'
    assert hv.result_of({'failed': 'digest exit 2'}) == 'No log'


def test_digest_fields_keep_no_log_lines():
    g = hv.digest_fields(digest_json(driver_kind='custom (DM_VK_DRIVER Mesa_Turnip_driver_v26.0.0_-_R8)'))
    assert g == {'title_id': '010055D009F78000', 'game_build': 131072, 'log_driver': 'Mesa_Turnip_driver_v26.0.0_-_R8', 'log_app_version': '0.1.11', 'verdict': 'log cut short', 'verdict_kind': 'cut_short',
                 'error': 'unknown', 'fps_median': 59.7, 'stage': 8}
    assert hv.digest_fields(digest_json(driver_kind='custom (Turnip T30)'))['log_driver'] == 'Turnip T30'
    assert hv.digest_fields(digest_json(game=None)) == {'failed': 'not a run log'}


# ---------------------------------------------------------------- a run

def issue(n, b, updated='2026-12-01T00:00:00Z', comments=0, state='open'):
    return {'number': n, 'html_url': f'https://github.com/igawa6/peanuts-native/issues/{n}', 'state': state, 'labels': [{'name': 'bug'}],
            'created_at': '2026-11-30T00:00:00Z', 'updated_at': updated, 'title': f'issue {n}', 'body': b, 'comments': comments}


class Fake:
    def __init__(self, issues):
        self.issues, self.digests, self.since = issues, [], []

    def fetch(self, since, token):
        self.since.append(since)
        return list(self.issues)   # the fake ignores since; the cache's updated check skips unchanged issues

    def comments(self, n, token):
        return []

    def digest(self, url, name):
        self.digests.append(url)
        return hv.digest_fields(digest_json())


def run(tmp_path, fake, version='v1'):
    return hv.harvest(None, tmp_path, fetch=fake.fetch, comments=fake.comments, digest=fake.digest, jobs=2, version=version)


def test_run_writes_records_and_is_incremental(tmp_path):
    fake = Fake([issue(1, body('issue_current.md')), issue(2, body('issue_build_problem.md')), issue(3, body('issue_other_game.md'), state='closed')])
    stats = run(tmp_path, fake)
    assert stats == {'fetched': 3, 'changed': 2, 'digested': 1, 'records': 2}
    rep = json.loads((tmp_path / 'reports.json').read_text(encoding='utf-8'))
    r1, r3 = rep['records']
    assert r1['issue'] == 1 and r1['result'] == 'Runs' and r1['log_driver'] == 'system' and r1['logs'] == 1 and r1['fps_median'] == 59.7
    assert r3['issue'] == 3 and r3['result'] == 'No log' and r3['state'] == 'closed' and r3['title_id'] == '010015100B514000'
    assert 'generated' in rep and 'upstream_commit' in rep and r1['title_from_log'] is False
    assert {f['id'] for f in json.loads((tmp_path / 'form.json').read_text(encoding='utf-8'))} >= set(issue_form.REQUIRED)
    # nothing changed: nothing parsed or digested again
    stats = run(tmp_path, fake)
    assert stats['changed'] == 0 and stats['digested'] == 0 and fake.since[-1] is not None
    assert json.loads((tmp_path / 'reports.json').read_text(encoding='utf-8'))['generated'] == rep['generated']   # nothing changed, nothing to commit
    # an update re-reads the issue but not its already digested log
    fake.issues[0] = issue(1, body('issue_current.md'), updated='2026-12-02T00:00:00Z', state='closed')
    stats = run(tmp_path, fake)
    assert stats['changed'] == 1 and stats['digested'] == 0 and len(fake.digests) == 1
    assert json.loads((tmp_path / 'reports.json').read_text(encoding='utf-8'))['records'][0]['state'] == 'closed'


def test_the_game_comes_from_the_log_when_the_form_names_another(tmp_path):
    b = body('issue_current.md').replace('Fire Emblem: Three Houses 1.2.0 (010055D009F78000)', '13 Sentinels: Aegis Rim 1.10 (01003FC01670C000)')
    run(tmp_path, Fake([issue(1, b)]))
    r = json.loads((tmp_path / 'reports.json').read_text(encoding='utf-8'))['records'][0]
    assert r['title_id'] == '010055D009F78000' and r['title_from_log'] is True
    assert r['game_version'] == hv.build_names().get(('010055D009F78000', 131072), 'v131072')


def test_every_run_log_is_a_record_with_its_own_driver(tmp_path):
    """A reporter who tries another driver and posts its logs in comments: each log is a row with the driver the log loaded"""
    class Two(Fake):
        def comments(self, n, token):
            return [('reporter', 'With T30 mrpurple: [0.zip](https://github.com/user-attachments/files/21/0.zip)'
                                 ' [r](https://github.com/user-attachments/files/22/010055D009F78000-20261207-160737.zip)')]

        def digest(self, url, name):
            self.digests.append(url)
            if '/21/' in url:
                return hv.digest_fields(digest_json(kind='crashed', label='crashed', error='crash-game-null', stage=7, fps=None, driver_kind='custom (Turnip_T30)'))
            if '/22/' in url:
                return hv.digest_fields(digest_json(fps=35.2, driver_kind='custom (Turnip_T30)'))
            return hv.digest_fields(digest_json())
    it = issue(1, body('issue_current.md'), comments=2)
    it['user'] = {'login': 'reporter'}
    stats = run(tmp_path, Two([it]))
    rows = json.loads((tmp_path / 'reports.json').read_text(encoding='utf-8'))['records']
    assert stats['digested'] == 3 and stats['records'] == 3
    assert [(r['run'], r['runs'], r['log_driver'], r['result']) for r in rows] == [
        (1, 3, 'system', 'Runs'), (2, 3, 'Turnip_T30', 'Fails: crash'), (3, 3, 'Turnip_T30', 'Runs')]
    assert [r['stage'] for r in rows] == [8, 7, 8]          # the crash came before the frame loop: at start
    assert all(r['issue'] == 1 and r['driver_version'] == 'T30 R26' for r in rows)
    assert rows[0]['driver_mentions'] == ['T30', 'Mr. Purple']


def test_a_changed_form_stops_the_run(tmp_path):
    other = body('issue_current.md').replace('### What goes wrong', '### What went wrong').replace('### Game and version', '### Game')
    fake = Fake([issue(n, other) for n in range(1, hv.RECENT + 1)])
    with pytest.raises(hv.HarvestError, match='form'):
        run(tmp_path, fake)
    assert not (tmp_path / 'reports.json').exists()


def test_new_digest_rules_read_everything_again(tmp_path):
    fake = Fake([issue(1, body('issue_current.md'))])
    run(tmp_path, fake)
    stats = run(tmp_path, fake, version='v2')
    assert stats['changed'] == 1 and stats['digested'] == 1 and fake.since[-1] is None


def test_a_digest_that_times_out_or_prints_junk_is_a_failed_digest(monkeypatch, tmp_path):
    class R:
        def __init__(self, data):
            self.data = data
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def read(self, n=-1):
            return self.data
        headers = {}
    monkeypatch.setattr(hv.urllib.request, 'urlopen', lambda req, timeout=0: R(b'log'))
    def timeout(*a, **k):
        raise hv.subprocess.TimeoutExpired('x', 1)
    monkeypatch.setattr(hv.subprocess, 'run', timeout)
    assert hv.run_digest('https://x/a.log', 'a.log') == {'failed': 'digest timed out'}
    monkeypatch.setattr(hv.subprocess, 'run', lambda *a, **k: type('P', (), {'returncode': 0, 'stdout': b'not json'})())
    assert hv.run_digest('https://x/a.log', 'a.log')['failed'].startswith('digest output')


def test_a_network_failure_keeps_finished_logs_and_rereads_the_issues(tmp_path):
    a = body('issue_current.md')
    b = a.replace('files/111/', 'files/999/')
    fake = Fake([issue(1, a), issue(2, b)])
    run(tmp_path, Fake([issue(9, body('issue_other_game.md'))]))      # an earlier good run
    calls = []
    def digest(url, name):
        calls.append(url)
        if '999' in url:
            raise hv.HarvestError('HTTP 502')
        return hv.digest_fields(digest_json())
    with pytest.raises(hv.HarvestError):
        hv.harvest(None, tmp_path, fetch=fake.fetch, comments=fake.comments, digest=digest, jobs=1, version='v1')
    cache = json.loads((tmp_path / 'cache.json').read_text(encoding='utf-8'))
    assert any('111' in u for u in cache['logs']) and '1' not in cache['issues']
