"""Validate skill metadata and distribution archives from the repository root."""

import re
from pathlib import Path
import subprocess
import sys

import yaml


def validate_skill(folder):
    entry = folder / "SKILL.md"
    lines = entry.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError(f"{entry}: expected YAML frontmatter")
    meta = yaml.safe_load("\n".join(lines[1:lines.index("---", 1)]))
    if not isinstance(meta, dict) or meta.get("name") != folder.name:
        raise ValueError(f"{entry}: name must match directory")
    if len(folder.name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", folder.name):
        raise ValueError(f"{entry}: invalid skill name")
    desc = meta.get("description")
    if not isinstance(desc, str) or not desc.strip():
        raise ValueError(f"{entry}: expected a nonempty description")


def main():
    # This directory preserves the standalone Python CLI at its historical path.
    folders = {p.name: p for p in Path("skills").iterdir()
               if p.is_dir() and p.name != "quantize-and-evaluate"}
    if not folders:
        raise ValueError("No skill directories found")
    for folder in folders.values():
        validate_skill(folder)
    subprocess.run([sys.executable, "scripts/skill_packages.py"], check=True)
    print(f"Validated {len(folders)} skills.")


if __name__ == "__main__":
    main()
