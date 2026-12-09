import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import check_no_game_data as ck  # noqa: E402

KEYS = ck.key_patterns()


def tree(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding='utf-8')
    return root


def test_clean_folder_passes(tmp_path):
    site = tree(tmp_path / 'dist', {'index.html': '<p>Fire Emblem 010055D009F78000</p>', 'a.js': 'x=1'})
    assert ck.problems(site, KEYS, log_lines=False) == []


def test_forbidden_files_and_key_lines_fail(tmp_path):
    hexkey = 'ab' * 16
    site = tree(tmp_path / 'dist', {'game.nup': 'x', 'run.log': 'x', 'k.txt': f'master_key_00 = {hexkey}', 'ok.html': '<p>ok</p>'})
    found = ck.problems(site, KEYS, log_lines=False)
    assert any('game.nup' in f for f in found) and any('run.log' in f for f in found) and any('k.txt: key-like' in f for f in found)
    assert not any('ok.html' in f for f in found)


def test_log_lines_only_in_data(tmp_path):
    data = tree(tmp_path / 'data', {'reports.json': '{"x": 1}\n[dm] [vk] fps: 60\n'})
    assert ck.problems(data, KEYS, log_lines=True) and not ck.problems(data, KEYS, log_lines=False)


def test_main_fails_on_a_missing_folder(tmp_path):
    assert ck.main(['--site', str(tmp_path / 'nope'), '--data', str(tmp_path / 'nope2')]) == 1
