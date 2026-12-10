"""Verify the standalone evaluation artifact through its release command."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


class EvaluationBundleTest(unittest.TestCase):
    def test_standalone_entry_and_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-B", "scripts/evaluation_bundle.py", tmp],
                           cwd=ROOT, check=True)
            with ZipFile(Path(tmp) / "quantize-autoeval-evaluation.zip") as archive:
                names = archive.namelist()
                entry = "quantize-autoeval/SKILL.md"
                self.assertEqual([n for n in names if n.endswith("/SKILL.md")], [entry])
                links = re.findall(r"\]\((references/[^)]+/guide\.md)\)", archive.read(entry).decode())
                self.assertEqual(len(set(links)), 6)
                for link in links:
                    self.assertIn("quantize-autoeval/" + link, names)
                module = "quantize-autoeval/references/quantize-autoeval/"
                for path in ("scripts/compare_pair.py", "examples/pair.json"):
                    archive.extract(module + path, tmp)
            output = subprocess.check_output(
                [sys.executable, "scripts/compare_pair.py", "examples/pair.json"],
                cwd=Path(tmp) / module)
            self.assertEqual(json.loads(output)["threshold_status"], "pass")
