"""Explicit additions only: precision, preservation, and no-clobber publication."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_verification import EXAMPLE, SCRIPTS, helper

sys.path.insert(0, str(SCRIPTS))
import explicit_geometry as g


TRACK = g.F("SIGNAL", 0.254, [[10, 10], [16.4, 10]])
VIA = g.V("SIGNAL", [16.4, 10], 0.6, 0.3)


class PlanTests(unittest.TestCase):
    def test_rejects_unknown_or_missing_fields_and_bad_geometry(self):
        invalid = [None, [], {}, {"tracks": [], "vias": []}, {"tracks": [TRACK], "fill": True},
                   {"tracks": {}}, {"vias": None}, {"tracks": [None]}, {"vias": [{"net": "N"}]}]
        for changes in ({"layer": "In1.Cu"}, {"layer": []}, {"net": " "}, {"net": 1},
                        {"auto": False}, {"points": [[1, 2]]}, {"points": [[1], [2]]},
                        {"points": [[1, 2], [1, 2]]}, {"points": [[0, 1], [2, 1000.000001]]}):
            invalid.append({"tracks": [{**TRACK, **changes}]})
        for value in (None, True, "0.1", 0, -1, 100.1, 0.0000001, float("inf"), float("nan")):
            invalid.append({"tracks": [{**TRACK, "width_mm": value}]})
        for changes in ({"at": [1, 2, 3]}, {"at": [False, 0]}, {"drill_mm": 0.6}, {"drill_mm": 1},
                        {"drill_mm": -0.2}, {"diameter_mm": 0}, {"layer": "F.Cu"}):
            invalid.append({"vias": [{**VIA, **changes}]})
        for plan in invalid:
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                g.validate(plan)

    def test_json_rejects_duplicates_and_digits_hidden_by_float_rounding(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            text = json.dumps({"tracks": [TRACK]})
            for bad in ('0.254, "width_mm": 0.254', '0.25400000000000000000000000000001',
                        '1e-1000000', '1e1000000', 'NaN', 'Infinity'):
                path.write_text(text.replace('0.254', bad), encoding="utf-8")
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    g.validate(g.load_plan(path))
            path.write_text(text.replace('0.254', '254001e-6'), encoding="utf-8")
            self.assertEqual(g.validate(g.load_plan(path)),
                             ([("SIGNAL", "F.Cu", 254001, [(10000000, 10000000), (16400000, 10000000)])], []))

    def test_fixed_transform_keeps_layers_and_order_without_mutating_template(self):
        template = {"tracks": [g.B("N", 0.25, [[0, 0], [1.1, 2]])], "vias": [g.V("N", [1.1, 2], 0.6, 0.3)]}
        original = json.dumps(template)
        copy = g.transform(template, offset=(0.1, 0.2), mirror=True, rotate=90)
        self.assertEqual(copy, {"tracks": [g.B("N", 0.25, [[0.1, 0.2], [-1.9, -0.9]])],
                                "vias": [g.V("N", [-1.9, -0.9], 0.6, 0.3)]})
        self.assertEqual(g.transform(g.transform(template, rotate=270), rotate=90), template)
        self.assertEqual(g.transform(template, rotate=180)["vias"][0]["at"], [-1.1, -2])
        self.assertEqual(json.dumps(template), original)
        for kwargs in ({"rotate": 45}, {"rotate": False}, {"mirror": 1}, {"offset": [0, 1000]}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                g.transform(template, **kwargs)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python bindings unavailable")
class NativeTests(unittest.TestCase):
    def setUp(self):
        import pcbnew
        self.p = pcbnew
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "input.kicad_pcb"
        self.source.write_bytes((EXAMPLE / "routed.kicad_pcb").read_bytes())
        self.plan = self.root / "plan.json"
        self.target = self.root / "out.kicad_pcb"

    def test_cli_adds_exact_segments_and_through_via_without_touching_originals(self):
        p = self.p
        self.plan.write_text(json.dumps({"tracks": [TRACK, g.B("SIGNAL", 0.203456,
                                         [[16.4, 10], [18, 11.000001], [24, 10]])], "vias": [VIA]}))
        for f in (self.source, self.target):
            f.with_suffix(".kicad_pro").write_bytes(b'{"meta":{"version":1}}\n')
        before = {f: f.read_bytes() for f in self.root.iterdir()}
        result = helper("explicit_geometry.py", self.source, self.plan, self.target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"segments": 3, "vias": 1})
        self.assertEqual(set(self.root.iterdir()), set(before) | {self.target})
        self.assertEqual({f: f.read_bytes() for f in before}, before)
        board = p.LoadBoard(str(self.target))
        self.assertEqual(g.pad(board, "TP2", 1), {"at": [24, 10], "net": "SIGNAL"})
        tracks, vias = [], []
        for obj in board.GetTracks():
            self.assertEqual(obj.GetNetname(), "SIGNAL")
            if obj.GetClass() == "PCB_VIA":
                vias.append((tuple(obj.GetPosition()), obj.TopLayer(), obj.BottomLayer(), obj.GetViaType(),
                             obj.GetWidth(p.F_Cu), obj.GetWidth(p.B_Cu), obj.GetDrillValue()))
            else:
                tracks.append((obj.GetLayer(), obj.GetWidth(), tuple(obj.GetStart()), tuple(obj.GetEnd())))
        # In particular 16.4 mm must not truncate to 16399999 nm via VECTOR2I_MM.
        self.assertCountEqual(tracks, [
            (p.F_Cu, 254000, (10000000, 10000000), (24000000, 10000000)),  # original, not split
            (p.F_Cu, 254000, (10000000, 10000000), (16400000, 10000000)),
            (p.B_Cu, 203456, (16400000, 10000000), (18000000, 11000001)),
            (p.B_Cu, 203456, (18000000, 11000001), (24000000, 10000000)),
        ])
        self.assertEqual(vias, [((16400000, 10000000), p.F_Cu, p.B_Cu, p.VIATYPE_THROUGH,
                                 600000, 600000, 300000)])

    def test_invalid_net_or_ambiguous_pad_is_not_guessed(self):
        self.plan.write_text(json.dumps({"tracks": [TRACK], "vias": [{**VIA, "net": "signal"}]}))
        result = helper("explicit_geometry.py", self.source, self.plan, self.target)
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown board net", result.stderr)
        self.assertFalse(self.target.exists())
        board = self.p.LoadBoard(str(self.source))
        with self.assertRaises(ValueError):
            g.pad(board, "TP1", "2")
        for fp in board.GetFootprints():
            fp.SetReference("TP1")
        with self.assertRaises(ValueError):
            g.pad(board, "TP1", "1")

    def test_existing_paths_failed_save_and_racing_writer_are_safe(self):
        plan = {"vias": [VIA]}
        alias = self.root / "alias.kicad_pcb"
        alias.symlink_to(self.target)
        for existing in (self.source, alias):
            with self.assertRaises(FileExistsError):
                g.execute(self.source, plan, existing)
        self.assertFalse(self.target.exists())
        with patch.object(self.p, "SaveBoard", return_value=False), self.assertRaises(RuntimeError):
            g.execute(self.source, plan, self.target)
        self.assertEqual(set(self.root.iterdir()), {self.source, alias})
        link = os.link

        def race(staged, target):
            target.write_bytes(b"concurrent writer")
            link(staged, target)

        with patch.object(os, "link", race), self.assertRaises(FileExistsError):
            g.execute(self.source, plan, self.target)
        self.assertEqual(self.target.read_bytes(), b"concurrent writer")
        self.assertEqual(set(self.root.iterdir()), {self.source, alias, self.target})
        self.assertEqual(self.source.read_bytes(), (EXAMPLE / "routed.kicad_pcb").read_bytes())


if __name__ == "__main__":
    unittest.main()
