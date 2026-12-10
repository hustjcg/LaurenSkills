"""Choose the next budgeted tests from probe evidence and supported candidates."""

import argparse
import json
import math
import sys
from pathlib import Path


FACTORS = ("weight", "activation_quantization", "interaction")


def metric(layer, factor):
    if factor not in layer:
        return None
    value = layer[factor]["relative_l2"]
    if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or value < 0):
        raise ValueError(f"invalid relative L2 for {layer['layer']} / {factor}")
    return value


def next_experiments(summary, catalog, budget, minimum, gap_tolerance):
    if summary["schema_version"] != 1:
        raise ValueError("expected probe summary schema_version 1")
    if budget < 1 or not all(math.isfinite(v) and v > 0 for v in (minimum, gap_tolerance)):
        raise ValueError("budget and thresholds must be positive and finite")
    if not isinstance(catalog["candidates"], list):
        raise ValueError("catalog candidates must be a list")

    layers = {item["layer"]: item for item in summary["layers"]}
    parity = []
    for name, layer in layers.items():
        if "kernel_gap" not in layer:
            continue
        gap = metric(layer, "kernel_gap")
        rms = layer["kernel_gap"]["rms"]
        if (gap is None and rms > 0) or (gap is not None and gap > gap_tolerance):
            parity.append({
                "kind": "kernel_parity",
                "layer": name,
                "fake_normalized_l2": gap,
                "absolute_rms": rms,
                "test": (
                    "Replay with identical inputs and quantization settings. "
                    "Check scale, layout, rounding, accumulation dtype and kernel fallback."
                ),
            })
    parity.sort(key=lambda test: (test["fake_normalized_l2"] is None, -(test["fake_normalized_l2"] or 0)))
    parity_layers = {test["layer"] for test in parity}

    ranked = []
    ids = set()
    tested = set(catalog.get("tested_ids", []))
    for candidate in catalog["candidates"]:
        name, factor, candidate_id = candidate["layer"], candidate["factor"], candidate["id"]
        patch = candidate["patch"]
        if not isinstance(candidate_id, str) or not candidate_id or candidate_id in ids:
            raise ValueError(f"empty or repeated candidate id: {candidate_id!r}")
        ids.add(candidate_id)
        if name not in layers or factor not in FACTORS or not isinstance(patch, dict) or not patch:
            raise ValueError(f"candidate {candidate_id} needs a measured layer, valid factor and nonempty patch")
        if candidate_id in tested or name in parity_layers:
            continue
        effect = metric(layers[name], factor)
        if effect is not None and effect >= minimum:
            ranked.append({
                "kind": "quantization_ablation",
                "id": candidate_id,
                "layer": name,
                "factor": factor,
                "fp_normalized_l2": effect,
                "patch": patch,
            })
    ranked.sort(key=lambda test: -test["fp_normalized_l2"])
    return (parity + ranked)[:budget]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--budget", type=int, required=True)
    parser.add_argument("--min-relative-l2", type=float, required=True)
    parser.add_argument("--kernel-gap-tolerance", type=float, required=True)
    args = parser.parse_args()
    try:
        summary = json.loads(args.summary.read_text(encoding="utf-8-sig"))
        catalog = json.loads(args.catalog.read_text(encoding="utf-8-sig"))
        tests = next_experiments(summary, catalog, args.budget, args.min_relative_l2, args.kernel_gap_tolerance)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        print(f"experiment planning failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"experiments": tests}, ensure_ascii=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
