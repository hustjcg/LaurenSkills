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
        self.assertEqual(list(skills.rglob("SKILL.md")), [skills / "quantize-autoeval/SKILL.md"])

    def test_evaluation_bundle_contains_every_module_and_one_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            result = run(ROOT, "scripts/skill_packages.py", "--build", "quantize-autoeval",
                         "--output-dir", temp)
            self.assertEqual(result.returncode, 0, result.stderr)
            with ZipFile(Path(temp) / "quantize-autoeval.zip") as archive:
                entries = archive.namelist()
                self.assertEqual([n for n in entries if n.endswith("/SKILL.md")],
                                 ["quantize-autoeval/SKILL.md"])
                entry = archive.read("quantize-autoeval/SKILL.md").decode("utf-8")
                for module in ("quantization-diagnostics", "aisbench-dataset-onboarding",
                               "detailed-design", "develop-autoeval", "deploy-autoeval"):
                    guide = f"references/{module}/guide.md"
                    self.assertIn("quantize-autoeval/" + guide, entries)
                    self.assertIn(f"]({guide})", entry)

    def test_standalone_skill_can_read_a_legacy_pair(self):
        skill = ROOT / "skills/quantize-autoeval"
        # Windows sandbox temp paths can exceed MAX_PATH with the nested AISBench fixture.
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            install = Path(temp) / skill.name
            shutil.copytree(skill, install)
            result = run(install, "scripts/compare_pair.py", str(ROOT / "tests/fixtures/legacy-quantization-pair.json"))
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
            for skill in (
                "quantize-autoeval", "quantization-diagnostics", "aisbench-dataset-onboarding", "detailed-design"
            ):
                source = root / "skills" / skill / "SKILL.md"
                source.parent.mkdir(parents=True)
                raw = f"---\nname: {skill}\ndescription: sample\n---\n".encode()
                source.write_bytes(raw)
                with ZipFile(root / "packages" / (skill + ".zip"), "w") as z:
                    z.writestr(f"{skill}/SKILL.md", raw)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "-c", "core.autocrlf=false", "add", "skills"], cwd=root, check=True)
            for name in scripts:
                result = run(root, name)
                self.assertEqual(result.returncode, 0, result.stderr)
            legacy = root / "packages/detailed-design.skill"
            shutil.copyfile(legacy.with_suffix(".zip"), legacy)
            result = run(root, scripts[0])
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unexpected packages: detailed-design.skill", result.stderr)
            legacy.unlink()
            source = root / "skills/deploy-autoeval/SKILL.md"
            source.parent.mkdir()
            source.write_bytes(b"---\nname: deploy-autoeval\ndescription: sample\n---\n")
            subprocess.run(["git", "add", "skills/deploy-autoeval"], cwd=root, check=True)
            for name in scripts:
                result = run(root, name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("deploy-autoeval.zip", result.stderr)
            result = run(root, scripts[0], "--build", "deploy-autoeval")
            self.assertEqual(result.returncode, 0, result.stderr)
            skill = "quantize-autoeval"
            raw = (root / "skills" / skill / "SKILL.md").read_bytes()
            with ZipFile(root / "packages" / (skill + ".zip"), "w") as z:
                z.writestr(f"{skill}/SKILL.md", raw.replace(b"\n", b"\r\n"))
            for name in scripts:
                result = run(root, name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("contents differ: quantize-autoeval/SKILL.md", result.stderr)
