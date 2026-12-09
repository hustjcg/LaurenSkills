"""Exercise installed CLI and local/CI package validation through their public entry points."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


def run(root, script, *args):
    return subprocess.run([sys.executable, "-B", script, *args], cwd=root, capture_output=True, text=True)


class DistributionTests(unittest.TestCase):
    def test_only_the_main_quantization_skill_is_discoverable(self):
        skills = ROOT / "skills"
        self.assertTrue((skills / "quantize-autoeval/SKILL.md").is_file())
        old = skills / "quantize-and-evaluate"
        self.assertFalse((old / "SKILL.md").exists())
        self.assertFalse((old / "agents/openai.yaml").exists())

    def test_old_cli_works_when_copied_alone(self):
        old = ROOT / "skills/quantize-and-evaluate"
        current = ROOT / "skills/quantize-autoeval/scripts/compare_pair.py"
        self.assertEqual((old / "scripts/compare_pair.py").read_text(encoding="utf-8"),
                         current.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as temp:
            install = Path(temp) / old.name
            shutil.copytree(old, install)
            result = run(install, "scripts/compare_pair.py", "examples/pair.json")
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["threshold_status"], "pass")
            self.assertEqual(report["throughput_ratio"], 1.25)
            self.assertEqual(set(report["threshold_results"]), {"min_throughput_ratio", "max_accuracy_loss_pp"})

    def test_local_and_ci_enforce_identical_archive_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = ("scripts/skill_packages.py", ".github/scripts/validate_skills.py")
            for name in scripts:
                (root / name).parent.mkdir(parents=True)
                shutil.copyfile(ROOT / name, root / name)
            (root / "README.md").touch()
            (root / "packages").mkdir()
            for skill in ("quantize-autoeval", "aisbench-dataset-onboarding", "detailed-design"):
                source = root / "skills" / skill / "SKILL.md"
                source.parent.mkdir(parents=True)
                raw = f"---\nname: {skill}\ndescription: sample\n---\n".encode()
                source.write_bytes(raw)
                for ext in ((".skill", ".zip") if skill == "detailed-design" else (".zip",)):
                    with ZipFile(root / "packages" / (skill + ext), "w") as z:
                        z.writestr(f"{skill}/SKILL.md", raw)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "-c", "core.autocrlf=false", "add", "skills"], cwd=root, check=True)
            for name in scripts:
                result = run(root, name)
                self.assertEqual(result.returncode, 0, result.stderr)
            skill = "quantize-autoeval"
            raw = (root / "skills" / skill / "SKILL.md").read_bytes()
            with ZipFile(root / "packages" / (skill + ".zip"), "w") as z:
                z.writestr(f"{skill}/SKILL.md", raw.replace(b"\n", b"\r\n"))
            for name in scripts:
                result = run(root, name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("contents differ: quantize-autoeval/SKILL.md", result.stderr)
