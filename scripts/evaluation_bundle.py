"""Build the single-entry evaluation ZIP from staged sources."""
import argparse
import re
import subprocess
from pathlib import Path

from skill_packages import ROOT, check, rebuild, skill_names, source_files


def build(folder):
    root = "quantize-autoeval"
    entry = subprocess.check_output(
        ["git", "show", ":scripts/evaluation-entry.md"], cwd=ROOT
    ).decode()
    files = {}
    for module in skill_names():
        if module == "autoeval-guide":
            continue
        prefix = f"references/{module}/"
        if f"]({prefix}guide.md)" not in entry:
            raise ValueError(f"Missing entry link for {module}")
        for path, data in source_files(module).items():
            relative = path.split("/", 1)[1]
            if relative == "agents/openai.yaml":
                continue
            if relative == "SKILL.md":
                if module == root:
                    version = re.search(rb'^  version: "([^"]+)"$', data, re.M)[1].decode()
                    entry = entry.replace("{version}", version)
                relative = "guide.md"
            if relative.endswith(".md"):
                # Local module entry files are renamed. Keep external source URLs intact.
                data = re.sub(rb'https?://[^\s)]+|SKILL\.md',
                              lambda m: b"guide.md" if m[0] == b"SKILL.md" else m[0], data)
            files[f"{root}/{prefix}{relative}"] = data
    files[f"{root}/SKILL.md"] = entry.encode()
    folder.mkdir(parents=True, exist_ok=True)
    package = folder / "quantize-autoeval-evaluation.zip"
    rebuild(package, files)
    check(package, files)
    return package


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(build(parser.parse_args().directory))
