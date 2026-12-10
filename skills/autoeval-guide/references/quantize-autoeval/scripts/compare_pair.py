"""Recompute a paired text-accuracy and generation-throughput report offline."""

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from string import hexdigits


# An increase rule uses the difference from baseline; an absolute rule uses the candidate value.
PERFORMANCE_LIMITS = {
    "max_ttft_p50_ms": ("ttft_p50_ms", False),
    "max_tpot_p50_ms": ("tpot_p50_ms", False),
    "max_peak_memory_gib": ("peak_memory_gib", False),
    "max_ttft_increase_ms": ("ttft_p50_ms", True),
    "max_tpot_increase_ms": ("tpot_p50_ms", True),
    "max_peak_memory_increase_gib": ("peak_memory_gib", True),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def label(value, field):
    require(isinstance(value, str) and value.strip(), f"missing {field}")
    return value


def digest(value, field):
    label(value, field)
    require(len(value) == 64 and all(c in hexdigits for c in value), f"invalid SHA-256: {field}")
    return value.lower()


def ids(values, field):
    require(isinstance(values, list), f"{field} must be a list")
    unique = {label(v, field) for v in values}
    require(len(unique) == len(values), f"duplicate ID in {field}")
    return unique


def number(record, field, *, integer=False):
    value = record[field]
    types = (int,) if integer else (int, Decimal)
    require(type(value) in types and Decimal(value).is_finite() and value >= 0,
            f"{field} must be a finite nonnegative {'integer' if integer else 'number'}")
    return value


def task_ref(task):
    return {k: label(task[k], k) for k in ("run_id", "report_id", "artifact")}


def summarize(side, samples, requests):
    weights = digest(side["weights_sha256"], "weights_sha256")
    require(digest(side["loaded_weights_sha256"], "loaded_weights_sha256") == weights,
            "service loaded different weights")
    fmt = label(side["format"], "format").upper()
    require(label(side["loaded_format"], "loaded_format").upper() == fmt, "service format mismatch")
    accuracy, perf = side["accuracy"], side["performance"]
    cases = accuracy["cases"]
    require(isinstance(cases, dict) and cases.keys() == samples, "accuracy sample IDs differ from plan")
    require(all(v in ("correct", "incorrect", "missing") for v in cases.values()), "unknown verdict")
    correct = sum(v == "correct" for v in cases.values())
    attempted = number(perf, "attempted", integer=True)
    succeeded = number(perf, "succeeded", integer=True)
    require(attempted == requests and succeeded <= attempted, "performance request counts differ from plan")
    tokens = number(perf, "output_tokens", integer=True)
    seconds = number(perf, "elapsed_s")
    require(seconds > 0 and (succeeded > 0 or tokens == 0), "invalid performance totals")
    speed = Decimal(tokens) / Decimal(seconds)
    metrics = {}
    for field in ("ttft_p50_ms", "tpot_p50_ms", "peak_memory_gib"):
        metrics[field] = None if perf[field] is None else float(number(perf, field))
    weight_bytes = number(side, "weight_bytes", integer=True)
    require(weight_bytes > 0, "empty weights")
    summary = {
        "format": fmt, "weights_sha256": weights, "weight_bytes": weight_bytes,
        "service_binding": label(side["service_binding"], "service_binding"),
        "loading_evidence": label(side["loading_evidence"], "loading_evidence"),
        "accuracy": task_ref(accuracy), "performance": task_ref(perf),
        "correct": correct, "total": len(samples), "missing": sum(v == "missing" for v in cases.values()),
        "accuracy_pct": round(100 * correct / len(samples), 6), "failed_requests": attempted - succeeded,
        "attempted": attempted, "succeeded": succeeded, "output_tokens": tokens,
        "elapsed_s": float(seconds), "output_tokens_per_s": round(float(speed), 6), **metrics,
    }
    return summary


def evaluate_limits(limits, accuracy_loss, sample_count, tokens_ratio, baseline_perf, candidate_perf):
    """Return the individual verdict for every configured requirement."""
    if limits is None:
        return {}
    require(isinstance(limits, dict) and limits, "thresholds must contain at least one rule")
    numerator, denominator = tokens_ratio
    results = {}
    for rule in limits:
        limit = number(limits, rule)
        observed = None
        passed = None
        if rule == "max_accuracy_loss_pp":
            require(limit <= 100, "invalid max_accuracy_loss_pp")
            observed = accuracy_loss / sample_count
            passed = accuracy_loss <= limit * sample_count
        elif rule == "min_throughput_ratio":
            require(limit > 0, "invalid min_throughput_ratio")
            if denominator:
                observed = numerator / denominator
                passed = numerator >= limit * denominator
        else:
            require(rule in PERFORMANCE_LIMITS, f"unsupported threshold: {rule}")
            field, compare_increase = PERFORMANCE_LIMITS[rule]
            value = candidate_perf[field]
            baseline = baseline_perf[field]
            if value is not None and (not compare_increase or baseline is not None):
                observed = value - baseline if compare_increase else value
                passed = observed <= limit
        if passed is None:
            status = "incomplete"
        else:
            status = "pass" if passed else "fail"
        results[rule] = {"observed": None if observed is None else float(observed), "status": status}
    return results


def compare(record):
    require(record["schema_version"] == 1 and type(record["schema_version"]) is int, "unknown schema_version")
    require(record["evidence_type"] in ("fixture", "measurement"), "invalid evidence_type")
    require(record["scope"] in ("lite", "full"), "invalid scope")
    samples = ids(record["holdout_ids"], "holdout_ids")
    tuning = ids(record["tuning_ids"], "tuning_ids")
    calibration = ids(record["calibration_ids"], "calibration_ids")
    require(samples and not samples.intersection(calibration | tuning), "empty or contaminated holdout")
    requests = number(record, "expected_requests", integer=True)
    require(requests > 0, "empty performance load")
    base, quant = record["baseline"], record["quantized"]
    left = summarize(base, samples, requests)
    right = summarize(quant, samples, requests)
    require(left["format"] in ("BF16", "FP16") and right["format"] not in ("BF16", "FP16", "FP32"),
            "expected a full-precision baseline and a quantized candidate")
    require(left["weights_sha256"] != right["weights_sha256"], "both services use the same weights")
    parent = digest(quant["parent_weights_sha256"], "parent_weights_sha256")
    require(parent == left["weights_sha256"], "quantized weights have a different parent")
    config = digest(quant["recipe_sha256"], "recipe_sha256")
    toolchain = label(quant["quantizer_version"], "quantizer_version")
    fingerprints = {}
    for key in ("accuracy_protocol_sha256", "hardware_runtime_sha256", "workload_sha256"):
        fingerprints[key] = digest(base[key], key)
        require(fingerprints[key] == digest(quant[key], key), f"comparison conditions differ: {key}")
    refs = [side[k] for side in (left, right) for k in ("accuracy", "performance")]
    if record["evidence_type"] == "measurement":
        evidence = [ref["artifact"] for ref in refs] + [left["loading_evidence"], right["loading_evidence"]]
        require(not any(item.lower().startswith("fixture://") for item in evidence),
                "fixture evidence in a measurement record")
    for key in ("run_id", "report_id"):
        require(len({ref[key] for ref in refs}) == len(refs), f"reused {key} across tasks")

    diff = right["correct"] - left["correct"]
    bp, qp = base["performance"], quant["performance"]
    # Compare products before rounding the displayed ratio or percentage points.
    numerator = Decimal(qp["output_tokens"]) * bp["elapsed_s"]
    denominator = Decimal(bp["output_tokens"]) * qp["elapsed_s"]
    ratio = round(float(numerator / denominator), 6) if denominator else None
    limits = record.get("thresholds")
    checks = evaluate_limits(limits, -100 * diff, len(samples), (numerator, denominator), bp, qp)
    verdicts = {check["status"] for check in checks.values()}
    if left["failed_requests"] or right["failed_requests"] or ratio is None or "incomplete" in verdicts:
        status = "incomplete"
    elif "fail" in verdicts:
        status = "fail"
    else:
        status = "pass" if checks else "not_assessed"
    return {
        "evidence_type": record["evidence_type"], "scope": record["scope"],
        "model_revision": label(record["model_revision"], "model_revision"),
        "parent_weights_sha256": parent, "recipe_sha256": config, "quantizer_version": toolchain,
        **fingerprints, "baseline": left, "quantized": right,
        "accuracy_delta_pp": round(100 * diff / len(samples), 6), "throughput_ratio": ratio,
        "thresholds": None if limits is None else {rule: float(limit) for rule, limit in limits.items()},
        "threshold_results": checks, "threshold_status": status,
    }


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding="utf-8-sig"), parse_float=Decimal,
                            object_pairs_hook=unique_keys)
        report = compare(record)
        print(json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
        parser.exit(2, f"invalid comparison: {error}\n")


if __name__ == "__main__":
    main()
