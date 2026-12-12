import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugin/skills/kicad-guided-routing/scripts"
EXAMPLE = ROOT / "examples/two-pads"


def helper(name, *args):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / name), *map(str, args)],
        capture_output=True, text=True, check=False,
    )


class VerificationTests(unittest.TestCase):
    def test_real_reports_distinguish_a_missing_connection(self):
        for name, expected in [("placed", 1), ("routed", 0)]:
            with self.subTest(name=name):
                result = helper("drc_summary.py", "--require-all", EXAMPLE / f"{name}.json")
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertIn(f"errors {expected}", result.stdout.split("Unconnected items")[1].splitlines()[0])

    def test_exclusions_and_incomplete_severity_coverage(self):
        report = json.loads((EXAMPLE / "placed.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            report["unconnected_items"][0]["excluded"] = True
            path.write_text(json.dumps(report), encoding="utf-8")
            result = helper("drc_summary.py", "--require-all", path)
            self.assertEqual(result.returncode, 0)
            self.assertIn("exclusions 1", result.stdout)
            report["included_severities"] = ["error"]
            path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(helper("drc_summary.py", "--require-all", path).returncode, 2)

    @unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python bindings unavailable")
    def test_added_track_preserves_placement(self):
        boards = [EXAMPLE / "placed.kicad_pcb", EXAMPLE / "routed.kicad_pcb"]
        self.assertEqual(helper("compare_layout.py", *boards).returncode, 0)
        result = helper("compare_layout.py", "--same-routing", *boards)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("removed 0, added 1", result.stdout)
        self.assertEqual(helper("compare_layout.py", "--same-routing", boards[1], boards[1]).returncode, 0)

    @unittest.skipUnless(shutil.which("kicad-cli"), "KiCad CLI unavailable")
    def test_native_drc_reproduces_the_example(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "example"
            shutil.copytree(EXAMPLE, project)
            for name, opens in [("placed", 1), ("routed", 0)]:
                with self.subTest(name=name):
                    subprocess.run(
                        ["kicad-cli", "pcb", "drc", "--severity-all", "--format", "json",
                         "-o", "result.json", f"{name}.kicad_pcb"],
                        cwd=project, capture_output=True, check=True,
                    )
                    report = json.loads((project / "result.json").read_text(encoding="utf-8"))
                    self.assertEqual(len(report["unconnected_items"]), opens)
                    self.assertEqual(report["violations"], [])


if __name__ == "__main__":
    unittest.main()
