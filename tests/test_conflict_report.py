"""Original in-memory DRC and pcbnew fixtures; no project or board writes."""

import importlib.util
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from test_verification import SCRIPTS

sys.path.insert(0, str(SCRIPTS))
import conflict_report as cli


def run_cli(report, *args):
    out, err = io.StringIO(), io.StringIO()
    with patch.object(sys, "argv", ["conflict_report.py", "demo.json", *args]), \
            patch.object(Path, "read_text", return_value=json.dumps(report)), \
            redirect_stdout(out), redirect_stderr(err):
        status = cli.main()
    return status, out.getvalue(), err.getvalue()


class ConflictReportTests(unittest.TestCase):
    def test_clearance_and_coordinates(self):
        item = dict(uuid="23882760-6ebc-45ad-b0ca-398302468843", pos=dict(x=-1.5, y=3),
                    description="Track [/BUS[2]] on B.Cu, length 3.9000 mm")
        text = "Clearance violation (netclass 'Lab' clearance 0.2100 mm; actual 0.1250 mm)"
        report = dict(source="demo.kicad_pcb", coordinate_units="mm", included_severities=["error"],
                      violations=[dict(type="clearance", severity="error", description=text,
                                       items=[item, dict(description="Pad 5 [OUT] of U3 on Upper Face")])])
        status, out, err = run_cli(report)
        self.assertEqual((status, err), (0, ""))  # Extraction is not a pass/fail check.
        result = json.loads(out)
        self.assertEqual(result["coordinate_units"], "mm")
        self.assertEqual(result["included_severities"], ["error"])
        finding, = result["findings"]
        self.assertEqual(finding["description"], text)
        self.assertEqual((finding["required_mm"], finding["actual_mm"], finding["deficit_mm"]),
                         (0.21, 0.125, 0.085))
        track, pad = finding["items"]
        self.assertEqual(track, dict(item, net="/BUS[2]", layer="B.Cu", geometry=None))
        self.assertEqual((pad["net"], pad["layer"]), ("OUT", "Upper Face"))
        self.assertIsNone(pad["pos"])
        self.assertIsNone(pad["uuid"])

    def test_sections_and_active_errors(self):
        report = dict(
            violations=[dict(type="silk_overlap", severity="warning"),
                        dict(type="clearance", severity="error", excluded=True),
                        dict(type="hole_clearance", severity="exclusion",
                             description="Hole clearance violation (hole clearance 0.28 mm; actual 0 mm)")],
            unconnected_items=[dict(type="unconnected_items", severity="error",
                                    items=[dict(description="PTH pad 3 [PWR] of J1")])],
            schematic_parity=[dict(type="missing_footprint", severity="error")],
        )
        findings = cli.extract(report)["findings"]
        self.assertEqual([f["excluded"] for f in findings], [False, True, True, False, False])
        self.assertEqual(findings[2]["deficit_mm"], 0.28)
        status, out, err = run_cli(report, "--errors-only")
        self.assertEqual((status, err), (0, ""))
        active = json.loads(out)["findings"]
        self.assertEqual([f["section"] for f in active], ["unconnected_items", "schematic_parity"])
        self.assertEqual(active[0]["items"][0]["net"], "PWR")
        self.assertIsNone(active[0]["items"][0]["layer"])

    def test_uncertain_data_stays_unknown(self):
        for text in ("间距不足 0.2 mm", "clearance 8 mil; actual 3 mil",
                     "clearance 0.5 mm; actual 0.1 mm; clearance 0.3 mm; actual 0.2 mm"):
            entry = dict(type="clearance", severity="error", description=text, items=[
                dict(description="Footprint text [not a net]"),
                dict(description="Via [<no net>] on F.Cu - B.Cu"),
            ])
            result = cli.extract(dict(violations=[entry]))
            self.assertIsNone(result["coordinate_units"])
            finding, = result["findings"]
            self.assertEqual(finding["description"], text)
            for key in ("required_mm", "actual_mm", "deficit_mm"):
                self.assertIsNone(finding[key])
            for original, item in zip(entry["items"], finding["items"]):
                self.assertEqual(item["description"], original["description"])
                self.assertIsNone(item["net"])
                self.assertIsNone(item["layer"])
                self.assertIsNone(item["geometry"])

    def test_bad_inputs_are_not_empty_successes(self):
        for report in ({}, [], dict(violations={}), dict(violations=[{}]),
                       dict(violations=[dict(type="clearance", severity="error", items=[None])])):
            status, out, err = run_cli(report)
            self.assertEqual((status, out), (2, ""))
            self.assertTrue(err)
        with patch.object(cli, "read_board", side_effect=ImportError("missing pcbnew")):
            status, out, err = run_cli(dict(violations=[]), "--board", "demo.kicad_pcb")
            self.assertEqual((status, out), (2, ""))
            self.assertIn("pcbnew", err)

    @unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python bindings unavailable")
    def test_native_board_uses_uuid_not_nearest_point(self):
        import pcbnew as p

        board = p.BOARD()
        board.SetLayerName(p.B_Cu, "Lower Face")
        net = p.NETINFO_ITEM(board, "SENSE")
        board.Add(net)
        track, via, arc = p.PCB_TRACK(board), p.PCB_VIA(board), p.PCB_ARC(board)
        for item in (track, arc):
            item.SetLayer(p.B_Cu)
            item.SetStart(p.VECTOR2I_MM(6, 6))
            item.SetEnd(p.VECTOR2I_MM(8, 8))
            item.SetWidth(p.FromMM(0.245))
        arc.SetMid(p.VECTOR2I_MM(6, 8))
        via.SetPosition(p.VECTOR2I_MM(6, 6))
        via.SetLayerPair(p.F_Cu, p.B_Cu)
        via.SetWidth(p.FromMM(0.65))
        via.SetDrill(p.FromMM(0.32))
        items = []
        for item in (track, via, arc):
            item.SetNet(net)
            board.Add(item)
            items.append(dict(uuid=item.m_Uuid.AsString().upper(), pos=dict(x=6, y=6)))
        items.append(dict(uuid="00000000-0000-4000-8000-000000000000", pos=dict(x=6, y=6)))
        report = dict(violations=[dict(type="clearance", severity="error", items=items)])
        with patch.object(cli, "read_board", return_value=board) as load:
            status, out, err = run_cli(report, "--board", "demo.kicad_pcb")
            load.assert_called_once_with(Path("demo.kicad_pcb"))
        self.assertEqual((status, err), (0, ""))
        line, hole, curve, missing = json.loads(out)["findings"][0]["items"]
        self.assertEqual((line["net"], line["layer"]), ("SENSE", "B.Cu"))
        self.assertEqual(line["geometry"], dict(kind="track", start_mm=[6, 6], end_mm=[8, 8], width_mm=0.245))
        self.assertEqual(hole["geometry"], dict(kind="via", center_mm=[6, 6], drill_mm=0.32,
                                               diameter_mm=0.65, layers=["F.Cu", "B.Cu"]))
        self.assertIsNone(hole["layer"])
        self.assertEqual(curve["geometry"]["kind"], "arc")
        self.assertEqual(curve["geometry"]["mid_mm"], [6, 8])
        self.assertIsNone(missing["geometry"])
        via.Padstack().SetMode(p.PADSTACK.MODE_FRONT_INNER_BACK)
        via.SetWidth(p.B_Cu, p.FromMM(0.55))
        self.assertIsNone(cli.extract(report, board)["findings"][0]["items"][1]["geometry"]["diameter_mm"])


if __name__ == "__main__":
    unittest.main()
