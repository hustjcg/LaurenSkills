"""Replay symmetric integer Q/DQ on aligned captures from plain linear layers."""

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np


def quantize_dequantize(values, spec):
    if spec is None:
        return values
    if not isinstance(spec, dict) or spec.keys() - {"bits", "granularity", "group_size"}:
        raise ValueError("quantizer expects bits, granularity and optional group_size")
    bits = spec["bits"]
    if type(bits) is not int or not 2 <= bits <= 8:
        raise ValueError("bits must be an integer from 2 through 8")
    granularity = spec["granularity"]
    if granularity != "per_group" and "group_size" in spec:
        raise ValueError("group_size is only valid for per_group")
    if granularity == "per_tensor":
        groups = values.reshape(1, -1)
    elif granularity == "per_row":
        groups = values
    elif granularity == "per_group":
        size = spec["group_size"]
        if type(size) is not int or size < 1 or values.shape[-1] % size:
            raise ValueError("group_size must evenly divide the input feature count")
        groups = values.reshape(-1, size)
    else:
        raise ValueError(f"unsupported granularity: {granularity}")
    limit = (1 << (bits - 1)) - 1
    scale = np.max(np.abs(groups), axis=1, keepdims=True) / limit
    scale = np.where(scale == 0, 1, scale)
    return (np.rint(groups / scale).clip(-limit, limit) * scale).reshape(values.shape)


def probe_layer(entry, manifest_dir):
    source = manifest_dir / entry["tensor_file"]
    with np.load(source, allow_pickle=False) as capture:
        x = capture["x"].astype(np.float64)
        w = capture["w"].astype(np.float64)
        bias = capture["bias"].astype(np.float64) if "bias" in capture else 0.0
    if x.ndim != 2 or w.ndim != 2 or min(*x.shape, *w.shape) < 1:
        raise ValueError("x and w must be nonempty two-dimensional arrays")
    if x.shape[1] != w.shape[1]:
        raise ValueError("x and w must have the same input feature count")
    if np.shape(bias) not in ((), (w.shape[0],)):
        raise ValueError("bias must be a scalar or have one entry per output feature")
    if not all(np.all(np.isfinite(array)) for array in (x, w, bias)):
        raise ValueError("capture contains non-finite values")

    wq = quantize_dequantize(w, entry["weight"])
    aq = quantize_dequantize(x, entry["activation"])
    return {
        "layer": entry["layer"],
        "fp": (x @ w.T + bias).ravel().tolist(),
        "wq": (x @ wq.T + bias).ravel().tolist(),
        "aq": (aq @ w.T + bias).ravel().tolist(),
        "waq": (aq @ wq.T + bias).ravel().tolist(),
        "activation": x.ravel().tolist(),
    }


def select_experiment(entries, plan_file, experiment_id):
    plan = json.loads(plan_file.read_text(encoding="utf-8-sig"))
    matching = [test for test in plan["experiments"] if test.get("id") == experiment_id]
    if len(matching) != 1 or matching[0]["kind"] != "quantization_ablation":
        raise ValueError("expected one quantization_ablation with that experiment id")
    experiment = matching[0]
    scoped = [entry for entry in entries if entry["layer"] == experiment["layer"]]
    if not scoped:
        raise ValueError(f"no replay capture for {experiment['layer']}")
    for entry in scoped:
        for path, value in experiment["patch"].items():
            field, _, option = path.partition(".")
            if field not in {"weight", "activation"}:
                raise ValueError(f"unsupported replay patch: {path}")
            if option:
                if not isinstance(entry[field], dict):
                    raise ValueError(f"replace the complete {field} spec when enabling quantization")
                entry[field][option] = value
            else:
                entry[field] = value
    return scoped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--experiment-id")
    parser.add_argument("--timing", action="store_true", help="report offline replay wall time to stderr")
    args = parser.parse_args()
    if (args.plan is None) != (args.experiment_id is None):
        parser.error("--plan and --experiment-id must be supplied together")
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        entries = manifest["layers"]
        if not isinstance(entries, list) or not entries:
            raise ValueError("manifest.layers must be a nonempty list")
        if args.plan is not None:
            entries = select_experiment(entries, args.plan, args.experiment_id)
        start = perf_counter()
        for entry in entries:
            row = probe_layer(entry, args.manifest.parent)
            print(json.dumps(row, ensure_ascii=True, allow_nan=False))
        if args.timing:
            print(f"offline replay wall time: {perf_counter() - start:.6f} s", file=sys.stderr)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        print(f"linear replay failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
