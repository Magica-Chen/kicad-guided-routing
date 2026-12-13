"""Self-contained conversion checks with synthetic records and the public example."""

import importlib.util
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

from test_verification import EXAMPLE, SCRIPTS, helper

sys.path.insert(0, str(SCRIPTS))
import inspect_altium_records as native


def block(body):
    return struct.pack("<I", len(body)) + body


class Streams:
    """Small, in-memory stand-in for the OLE stream API."""

    def __init__(self):
        self.data = {}
        self.add("Board6", 1, block(b"|LAYER1NEXT=32|LAYER1DIELHEIGHT=12mil|LAYER1DIELCONST=4.5\0"))

    def add(self, name, count, body):
        self.data[name + "/Header"] = struct.pack("<I", count)
        self.data[name + "/Data"] = body

    def exists(self, path):
        return path in self.data

    def openstream(self, path):
        return io.BytesIO(self.data[path])

    def get_size(self, path):
        return len(self.data[path])


class RecordTests(unittest.TestCase):
    def test_scoped_rules_and_polygon_net_indices(self):
        doc = Streams()
        doc.add("Nets6", 2, block(b"|NAME=GND") + block(b"|NAME=RETURN"))
        doc.add("Classes6", 1, block(b"|NAME=Power|KIND=0|M0=RETURN"))
        doc.add("Rules6", 2,
                b"\x01\0" + block(b"|RULEKIND=Width|SCOPE1EXPRESSION=InNetClass('Power')"
                                  b"|MINLIMIT=10mil|PREFEREDWIDTH=20mil|MAXLIMIT=20mil\0")
                + b"\x02\0" + block(b"|RULEKIND=Clearance|GAP=10mil"))
        doc.add("Polygons6", 1, block(b"|NET=1|LAYER=BOTTOM"))
        result = native.inventory(doc)
        width, gap = result["rules"]
        self.assertEqual(width["SCOPE1EXPRESSION"], "InNetClass('Power')")
        self.assertNotEqual(width["PREFEREDWIDTH"], width["MINLIMIT"])
        self.assertEqual(gap["GAP"], "10mil")
        self.assertEqual(result["net_classes"][0]["M0"], "RETURN")
        self.assertEqual(result["polygons"][0]["net"], "RETURN")
        self.assertEqual(result["layer_fields"]["LAYER1DIELHEIGHT"], "12mil")
        self.assertIsNone(result["via_tent_flags"])
        self.assertIn("Vias6", result["missing"])

    def test_geometry_codes_tent_flags_and_copper_widths(self):
        doc = Streams()
        pad = bytearray(120)
        pad[0], pad[60] = 74, 1
        pad[49:52] = bytes([3, 3, 3])
        doc.add("Pads6", 1, b"\x02" + block(b"\1A") + block(b"") * 3 + block(pad) + block(b""))
        doc.add("Vias6", 4, b"".join(b"\x03" + block(bytes([0, f]) + bytes(29))
                                     for f in (0, 32, 64, 96)))
        line = bytearray(45)
        struct.pack_into("<i", line, 29, 100000)
        line[0] = 32
        copper = b"\x04" + block(line)
        line[0] = 33
        doc.add("Tracks6", 2, copper + b"\x04" + block(line))
        result = native.inventory(doc)
        self.assertEqual(result["via_tent_flags"], {"front": 1, "back": 1, "both": 1, "none": 1})
        self.assertEqual(result["copper_layer_widths_mm"]["Tracks6"], {"0.254": 1})
        self.assertEqual(result["plated_multilayer_pad_codes"][0]["top_middle_bottom"], (3, 3, 3))

    def test_corrupt_or_unknown_records_do_not_pass(self):
        for name, data in (("Vias6", b"\x03"), ("Pads6", b"\x02"+block(b"")*5),
                           ("Tracks6", b"\x04"+block(bytes(20))), ("Arcs6", b"\x04"+block(bytes(60))),
                           ("Rules6", b"\0\0\xff\xff\xff\xff"), ("Nets6", block(b"") + b"x")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                doc = Streams()
                doc.add(name, 1, data)
                native.inventory(doc)
        self.assertEqual(helper("inspect_altium_records.py", EXAMPLE/"routed.kicad_pcb").returncode, 2)


def insert(board, item):
    return board.rstrip()[:-1] + item + "\n)\n"


def polygon(x):
    return f"(pts (xy {x} 8) (xy {x+2} 8) (xy {x+2} 10) (xy {x} 10))"


def zone(x):
    fill = "" if x is None else f'(filled_polygon (layer "F.Cu") {polygon(x)})'
    return f'''(zone (net "SIGNAL") (layer "F.Cu") (hatch edge 0.5)
        (connect_pads (clearance 0.25)) (min_thickness 0.25)
        (fill yes (thermal_gap 0.25) (thermal_bridge_width 0.4))
        (polygon (pts (xy 6 7) (xy 27 7) (xy 27 11) (xy 6 11))) {fill})'''


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python bindings unavailable")
class ReadbackTests(unittest.TestCase):
    board = (EXAMPLE/"routed.kicad_pcb").read_text(encoding="utf-8")

    def check(self, before, after, code):
        with tempfile.TemporaryDirectory() as folder:
            a, b = [Path(folder)/(s+".kicad_pcb") for s in ("before", "after")]
            for file, data in ((a, before), (b, after)):
                file.write_text(data, encoding="utf-8")
            result = helper("compare_geometry.py", a, b)
            self.assertEqual(result.returncode, code, result.stderr + result.stdout[:500])
            self.assertEqual(a.read_text(encoding="utf-8"), before)
            self.assertEqual(b.read_text(encoding="utf-8"), after)
            return json.loads(result.stdout)

    def test_same_geometry_and_routing_change(self):
        self.assertFalse(self.check(self.board, self.board, 0)["different"])
        placed = (EXAMPLE/"placed.kicad_pcb").read_text(encoding="utf-8")
        result = self.check(placed, self.board, 1)
        self.assertEqual(result["objects"]["Straight tracks"]["added"], 1)

    def test_chamfer_mask_and_via_tenting_with_unchanged_counts(self):
        via = '(via (at 18 10) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (net "SIGNAL"))'
        board = insert(self.board, via).replace("thru_hole circle", "thru_hole roundrect", 1)
        board = board.replace("(drill 0.8)", "(drill 0.8) (roundrect_rratio 0.25)", 1)
        chamfer = "(chamfer_ratio 0.25) (chamfer top_left top_right bottom_left bottom_right)"
        source = board.replace("(drill 0.8)", "(drill 0.8) " + chamfer, 1)
        edited = board.replace("(front yes)", "(front no)", 1).replace(
            "(pad_to_mask_clearance 0)", "(pad_to_mask_clearance 0.1)")
        result = self.check(source, edited, 1)
        self.assertEqual(result["objects"]["Pad geometry"]["removed"], 1)
        self.assertEqual(result["objects"]["Pad mask expansion"]["added"], 2)
        self.assertEqual(result["tenting_counts"], {"before": {"both": 1}, "after": {"back": 1}})
        self.assertEqual(result["objects"]["Vias"]["added"], 0)

    def test_footprint_keepout_is_included(self):
        restriction = f'''(zone (layer "F.Cu") (hatch edge 0.5)
            (keepout (tracks allowed) (vias allowed) (pads allowed)
                     (copperpour not_allowed) (footprints allowed))
            (polygon {polygon(10)}))'''
        before = self.board.replace("(embedded_fonts no)", restriction+" (embedded_fonts no)", 1)
        after = self.board.replace("(thickness 1.6)", "(thickness 1.8)")
        report = self.check(insert(before, zone(21)), insert(after, zone(10)), 1)
        self.assertEqual(report["objects"]["Board thickness"]["added"], 1)
        keepout, = [row for row in report["regions"] if row["kind"] == "keepout"]
        self.assertEqual(keepout["net_or_restriction"], "ZoneFills")
        self.assertAlmostEqual(keepout["xor_mm2"], 4)
        fill, = [row for row in report["regions"] if row["kind"] == "fill"]
        self.assertAlmostEqual(fill["before_in_source_keepouts_mm2"], 0)
        self.assertAlmostEqual(fill["after_in_source_keepouts_mm2"], 4)

    def test_equal_area_different_copper_and_missing_fill(self):
        before = insert(self.board, zone(9))
        result = self.check(before, insert(self.board, zone(21)), 1)
        fill, = [r for r in result["regions"] if r["kind"] == "fill"]
        self.assertEqual(fill["before_mm2"], fill["after_mm2"])
        self.assertAlmostEqual(fill["xor_mm2"], 8)
        empty = insert(self.board, zone(None))
        self.assertTrue(self.check(empty, empty, 2)["incomplete"])
