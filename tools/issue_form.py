#!/usr/bin/env python3
"""The fields of upstream's Game problem issue form (upstream/.github/ISSUE_TEMPLATE/1_game_problem.yml).

The yml is written by upstream's issue_forms.py in one fixed layout, so a line reader is enough (no YAML library).
Run as a script, prints the fields as JSON (the Log Doctor's pre-filled issue link uses them).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORM_YML = ROOT / 'upstream/.github/ISSUE_TEMPLATE/1_game_problem.yml'
REQUIRED = ('kind', 'game', 'game_other', 'release', 'device', 'model', 'chip', 'ram', 'android', 'driver', 'driver_version', 'log')


class FormError(Exception):
    pass


def unquote(s: str) -> str:
    s = s.strip()
    if s.startswith('"'):
        return json.loads(s)
    if s.startswith("'"):
        return s[1:-1].replace("''", "'")
    return s


def parse_form(path: Path = FORM_YML) -> list[dict]:
    """[{id, type, label, options, multiple}] in form order; markdown blocks are left out"""
    fields: list[dict] = []
    cur: dict | None = None
    in_options = False
    for line in path.read_text(encoding='utf-8').splitlines():
        s = line.strip()
        indent = len(line) - len(line.lstrip(' '))
        if s.startswith('- type:') and indent == 2:
            cur = {'type': s.split(':', 1)[1].strip(), 'id': None, 'label': None, 'options': [], 'multiple': False}
            fields.append(cur)
            in_options = False
        elif cur is None:
            continue
        elif s.startswith('id:') and indent == 4:
            cur['id'] = s.split(':', 1)[1].strip()
        elif s.startswith('label:') and indent == 6 and cur['label'] is None:
            cur['label'] = unquote(s.split(':', 1)[1])
        elif s == 'multiple: true' and indent == 6:
            cur['multiple'] = True
        elif s == 'options:' and indent == 6:
            in_options = True
        elif in_options and indent == 8 and s.startswith('- ') and cur['type'] == 'dropdown':
            cur['options'].append(unquote(s[2:]))
        elif indent <= 6 and s and not s.startswith('- '):
            in_options = False
    fields = [f for f in fields if f['id'] and f['label']]
    missing = [r for r in REQUIRED if r not in {f['id'] for f in fields}]
    if missing:
        raise FormError(f'{path}: the form has no field {", ".join(missing)}')
    return fields


if __name__ == '__main__':
    json.dump(parse_form(), sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write('\n')
