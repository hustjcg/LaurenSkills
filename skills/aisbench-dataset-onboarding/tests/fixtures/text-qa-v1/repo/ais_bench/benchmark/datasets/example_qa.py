"""JSONL loader exposed by the local example configuration."""

import json
from pathlib import Path


def load(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]
