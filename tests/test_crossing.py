"""Exercise saved artifacts, not just in-memory board objects."""

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_verification import ROOT, helper


EXAMPLE = ROOT / 'examples/crossing'


@unittest.skipUnless(importlib.util.find_spec('pcbnew') and shutil.which('kicad-cli'),
                     'requires KiCad 10 pcbnew and CLI')
class CrossingTests(unittest.TestCase):
    def test_replay_and_crossed_controls(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'result'
            command = [sys.executable, '-B', str(EXAMPLE / 'replay.py'), str(root)]
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            results = json.loads((root / 'summary.json').read_text())
            self.assertEqual(results['baseline']['opens'], 5)
            self.assertEqual(results['attempt']['violations'], ['clearance'] * 3)
            self.assertEqual(results['revision']['violations'], [])
            for stage, other in [('attempt', 'revision'), ('revision', 'attempt')]:
                self.assertEqual(results[stage]['audit'], {stage: True, other: False})
                self.assertEqual(results[stage]['opens'], 0)
                self.assertEqual(results[stage]['added'], {'segments': 12, 'vias': 4})
                audit = json.loads((root / stage / f'audit-{other}.json').read_text())
                self.assertEqual(set(audit['differences']), {'Straight tracks'})
                delta = audit['differences']['Straight tracks']
                self.assertEqual((delta['missing'], delta['extra']), (3, 3))
            for finding in json.loads((root / 'attempt/details.json').read_text())['findings']:
                self.assertEqual(finding['severity'], 'error')
                self.assertEqual(finding['deficit_mm'], 0.035)
                self.assertEqual({i['net'] for i in finding['items']}, {'DATA', 'PWR'})
                self.assertTrue(all(i['geometry']['kind'] == 'track' for i in finding['items']))
            baseline = root / 'baseline/crossing.kicad_pcb'
            candidate = root / 'revision/crossing.kicad_pcb'
            result = helper('board_inspector.py', candidate, '--net', 'DATA')
            self.assertEqual(result.returncode, 0, result.stderr)
            board = json.loads(result.stdout)
            self.assertEqual(board['pad_records_by_net'], {'DATA': 2})
            self.assertEqual(len(board['routes']), 8)
            data = board['metrics_by_net']['DATA']
            self.assertEqual(set(board['metrics_by_net']), {'DATA'})
            self.assertEqual(data['via_count'], 2)
            self.assertEqual(data['track_counts_by_width_mm'], {'0.254': 6})
            self.assertEqual(data['length_mm_by_layer']['B.Cu'], 6.2)
            self.assertAlmostEqual(data['length_mm_by_layer']['F.Cu'], 4 + 6 + 13.4 + 4.6 * 2**0.5, places=6)
            self.assertTrue(all(set(p['lands']) == {'F.Cu', 'B.Cu'} for p in board['pads']))
            self.assertEqual(helper('board_inspector.py', candidate, '--net', 'MISSING').returncode, 2)

            # A duplicate in the claimed plan cannot disappear in a set comparison.
            claim = json.loads((EXAMPLE / 'revision.json').read_text())
            claim['tracks'].append(claim['tracks'][0])
            path = root / 'duplicated.json'
            path.write_text(json.dumps(claim))
            result = helper('audit_plan.py', baseline, path, candidate)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)['differences']['Straight tracks']['missing'], 1)
            self.assertEqual(helper('audit_plan.py', baseline, root / 'absent', candidate).returncode, 2)


if __name__ == '__main__':
    unittest.main()
