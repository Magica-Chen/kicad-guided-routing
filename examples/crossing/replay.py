#!/usr/bin/env python3
"""Replay two fixed plans and audit all four pairings. No path selection or repair."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / 'plugin/skills/kicad-guided-routing/scripts'
BOARD = 'crossing.kicad_pcb'
PLANS = ('attempt', 'revision')


def tool(script, *args, expected=0):
    command = [sys.executable, '-B', str(SCRIPTS / script), *map(str, args)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != expected:
        raise RuntimeError(f'{script}: expected exit {expected}, got {result.returncode}\n'
                           f'{result.stdout}\n{result.stderr}')
    return json.loads(result.stdout)


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def replay(destination):
    destination = Path(destination).resolve()
    destination.mkdir()  # Never merge a replay with an existing checkpoint.
    shutil.copytree(HERE.parent / 'two-pads/Demo.pretty', destination / 'two-pads/Demo.pretty')
    baseline = destination / 'baseline' / BOARD
    summary = {}
    for stage in ('baseline', *PLANS):
        project = destination / stage
        project.mkdir()
        for name in ('crossing.kicad_pro', 'crossing.kicad_dru', 'fp-lib-table'):
            shutil.copyfile(HERE / name, project / name)
        board = project / BOARD
        record = summary[stage] = {}
        if stage == 'baseline':
            shutil.copyfile(HERE / BOARD, board)
        else:
            record['added'] = tool('explicit_geometry.py', baseline, HERE / f'{stage}.json', board)
            record['audit'] = {}
            for name in PLANS:
                audit = tool('audit_plan.py', baseline, HERE / f'{name}.json', board,
                             expected=int(name != stage))
                save(project / f'audit-{name}.json', audit)
                record['audit'][name] = audit['matches']
        subprocess.run(['kicad-cli', 'pcb', 'drc', '--severity-all', '--all-track-errors',
                        '--format', 'json', '-o', 'drc.json', BOARD], cwd=project, check=True,
                       env={**os.environ, 'LC_ALL': 'C'})
        report = project / 'drc.json'
        drc = json.loads(report.read_text(encoding='utf-8'))
        record.update(kicad=drc['kicad_version'], opens=len(drc['unconnected_items']),
                      violations=[v['type'] for v in drc['violations']])
        save(project / 'details.json', tool('conflict_report.py', report, '--board', board))
    save(destination / 'summary.json', summary)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='new output directory')
    print(json.dumps(replay(parser.parse_args().destination), indent=2))
