"""Build the single-entry evaluation ZIP from staged sources."""
import argparse
from pathlib import Path

from skill_packages import check, rebuild, source_files


def build(folder):
    files = source_files("quantize-autoeval")
    folder.mkdir(parents=True, exist_ok=True)
    package = folder / "quantize-autoeval-evaluation.zip"
    rebuild(package, files)
    check(package, files)
    return package


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(build(parser.parse_args().directory))
