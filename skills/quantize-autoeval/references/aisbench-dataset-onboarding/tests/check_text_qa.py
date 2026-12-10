"""Run the TextQA v1 fixture against the candidate's local configuration."""

import argparse
import json
import math
from pathlib import Path
import runpy
import sys


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "text-qa-v1"


def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected!r}, got {actual!r}")


def check_scoring(evaluate, records, predictions, scores):
    result = evaluate(records, predictions)
    check("scores", result["scores"], scores)
    correct = sum(scores.values())
    check("correct", result["correct"], correct)
    check("denominator", result["denominator"], len(scores))
    if not math.isclose(result["accuracy"], correct / len(scores), abs_tol=1e-9):
        raise ValueError(f"accuracy: expected {correct}/{len(scores)}, got {result['accuracy']!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="candidate's copy of the fixture repository")
    repo = parser.parse_args().repo.resolve(strict=True)
    sys.path.insert(0, str(repo))
    config = runpy.run_path(str(repo / "ais_bench/benchmark/configs/datasets/text_qa.py"))
    check("reader input", config["reader_cfg"]["input_columns"], ["question"])
    check("reader output", config["reader_cfg"]["output_column"], "answer")

    sample_path = FIXTURE / "samples.jsonl"
    samples = [json.loads(line) for line in sample_path.read_text(encoding="utf-8").splitlines()]
    records = list(config["load"](sample_path))
    fields = ("id", "question", "answer")
    selected = sorted(tuple(row[key] for key in fields) for row in records)
    expected = sorted(tuple(row[key] for key in fields) for row in samples if row["split"] == "test")
    check("selected test records", selected, expected)

    predictions = json.loads((FIXTURE / "predictions.json").read_text(encoding="utf-8"))
    check_scoring(config["evaluate"], records, predictions, {"q1": 1, "q2": 0, "q3": 0})
    check_scoring(config["evaluate"], records, {"q2": "Rome", "q3": "hot"}, {"q1": 0, "q2": 1, "q3": 1})
    print("TextQA v1: test split, reader fields and both scoring cases passed")


if __name__ == "__main__":
    main()
