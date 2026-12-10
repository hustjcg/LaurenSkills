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
            bundle = Path(tmp) / "autoeval-guide-evaluation.zip"
            with ZipFile(bundle) as archive:
                names = archive.namelist()
                with ZipFile(ROOT / "packages/autoeval-guide.zip") as install:
                    self.assertCountEqual(names, install.namelist())
                    for name in names:
                        self.assertEqual(archive.read(name), install.read(name))
                entry = "autoeval-guide/SKILL.md"
                self.assertEqual([n for n in names if n.endswith("/SKILL.md")], [entry])
                links = re.findall(r"\]\((references/[^)]+\.md)\)", archive.read(entry).decode())
                self.assertEqual(set(links), {
                    "references/handoffs.md",
                    *(f"references/{name}/guide.md" for name in (
                        "quantize-autoeval", "quantization-diagnostics", "aisbench-dataset-onboarding",
                        "detailed-design", "develop-autoeval", "deploy-autoeval")),
                })
                for link in links:
                    self.assertIn("autoeval-guide/" + link, names)
                module = "autoeval-guide/references/quantize-autoeval/"
                for path in ("scripts/compare_pair.py", "examples/pair.json"):
                    archive.extract(module + path, tmp)
            output = subprocess.check_output(
                [sys.executable, "scripts/compare_pair.py", "examples/pair.json"],
                cwd=Path(tmp) / module)
            self.assertEqual(json.loads(output)["threshold_status"], "pass")
