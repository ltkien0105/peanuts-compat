import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import sync_upstream as su  # noqa: E402


def fake_upstream(root: Path, ids=('0100AAAA00000000',), skip=()):
    files = {p: f'{p}\n' for p in su.FIXED}
    files['peanuts/games.json'] = json.dumps({'games': [{'title_id': t} for t in ids]})
    for t in ids:
        files[f'dm/games/{t}/game.tsv'] = 'name\tx\n'
        files[f'dm/games/{t}/README.md'] = '# x\n'
    files['dm/games/0100BBBB00000000/patches.py'] = 'not copied\n'
    for p, text in files.items():
        if p in skip:
            continue
        (root / p).parent.mkdir(parents=True, exist_ok=True)
        (root / p).write_text(text, encoding='utf-8')
    return root


def listing(d: Path):
    return sorted(p.relative_to(d).as_posix() for p in d.rglob('*') if p.is_file())


def test_copies_listed_files_only(tmp_path):
    src = fake_upstream(tmp_path / 'src')
    dest = tmp_path / 'upstream'
    su.sync(dest, src)
    got = listing(dest)
    assert 'COMMIT' in got
    assert 'dm/games/0100AAAA00000000/game.tsv' in got and 'dm/games/0100AAAA00000000/README.md' in got
    assert not any('0100BBBB' in p for p in got)
    assert set(got) == set(su.FIXED) | {'COMMIT', 'dm/games/0100AAAA00000000/game.tsv', 'dm/games/0100AAAA00000000/README.md'}


def test_second_run_is_identical_and_drops_stale(tmp_path):
    src = fake_upstream(tmp_path / 'src')
    dest = tmp_path / 'upstream'
    su.sync(dest, src)
    (dest / 'stale.txt').write_text('old')
    first = {p: (dest / p).read_bytes() for p in listing(dest) if p != 'stale.txt'}
    su.sync(dest, src)
    assert {p: (dest / p).read_bytes() for p in listing(dest)} == first


def test_a_game_without_a_note_is_skipped(tmp_path):
    src = fake_upstream(tmp_path / 'src', skip=('dm/games/0100AAAA00000000/README.md',))
    dest = tmp_path / 'upstream'
    su.sync(dest, src)
    assert (dest / 'dm/games/0100AAAA00000000/game.tsv').exists()
    assert not (dest / 'dm/games/0100AAAA00000000/README.md').exists()


def test_missing_file_fails_with_its_path(tmp_path):
    src = fake_upstream(tmp_path / 'src', skip=('dm/tools/errors.tsv',))
    with pytest.raises(su.SyncError, match='dm/tools/errors.tsv'):
        su.sync(tmp_path / 'upstream', src)
    assert su.main(['--source', str(src), '--dest', str(tmp_path / 'u2')]) == 1
