"""Check released skill packages against the Git index, or rebuild one skill."""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]


def release_formats():
    entries = subprocess.check_output(
        ["git", "ls-files", "-z", "--", ":(glob)skills/*/SKILL.md"], cwd=ROOT,
    ).decode("utf-8").split("\0")
    skills = [Path(entry).parent.name for entry in entries if entry]
    return {skill: (".zip", ".skill") if skill == "detailed-design" else (".zip",) for skill in skills}


def source_files(skill):
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", f"skills/{skill}/"], cwd=ROOT,
    ).decode("utf-8").split("\0")
    files = {
        path.removeprefix("skills/"): subprocess.check_output(["git", "show", f":{path}"], cwd=ROOT)
        for path in paths if path
    }
    if f"{skill}/SKILL.md" not in files:
        raise ValueError(f"{skill}/SKILL.md is missing from the Git index")
    return files


def rebuild(package, files):
    with NamedTemporaryFile(dir=package.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        with ZipFile(temporary, "w") as archive:
            for name, content in sorted(files.items()):
                info = ZipInfo(name)  # The default timestamp is fixed.
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, content, compress_type=ZIP_DEFLATED)
        temporary.replace(package)
    finally:
        temporary.unlink(missing_ok=True)


def check(package, files):
    with ZipFile(package) as archive:
        seen = set()
        for member in archive.infolist():
            name = member.filename
            if member.is_dir():
                if not any(path.startswith(name) for path in files):
                    raise ValueError(f"unexpected directory: {name}")
                continue
            if name not in files or name in seen:
                raise ValueError(f"unexpected or duplicate entry: {name}")
            if member.file_size != len(files[name]) or archive.read(member) != files[name]:
                raise ValueError(f"contents differ: {name}")
            seen.add(name)
        if missing := files.keys() - seen:
            raise ValueError(f"missing entries: {sorted(missing)}")


def main():
    releases = release_formats()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", choices=releases, metavar="SKILL", help="rebuild this skill before checking")
    args = parser.parse_args()
    folder = ROOT / "packages"
    if args.build:
        files = source_files(args.build)
        for ext in releases[args.build]:
            rebuild(folder / (args.build + ext), files)

    required = {folder / (name + ext) for name, exts in releases.items() for ext in exts}
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for link in re.findall(r"\]\((packages/[^)]+)\)", readme):
        if not (ROOT / link).is_file():
            raise ValueError(f"README links to missing package {link}")
    packages = required | {path for path in folder.iterdir() if path.suffix in (".zip", ".skill")}
    for package in sorted(packages):
        files = source_files(package.stem)
        try:
            check(package, files)
        except (OSError, BadZipFile, ValueError) as exc:
            raise ValueError(f"{package.name}: {exc}") from exc
        print(f"{package.name}: {len(files)} files match")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
