"""Summarize aligned FP, weight-only, activation-only and joint probe outputs."""

import argparse
import json
import math
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


REQUIRED = {"layer", "fp", "wq", "aq", "waq"}
OPTIONAL = {"runtime", "activation"}
OUTLIER_RMS_MULTIPLIER = 6


def numeric_vector(values, name):
    if not isinstance(values, list) or not values:
        raise ValueError(f"{name} must be a non-empty list of numbers")
    result = []
    for index, value in enumerate(values):
        try:
            if type(value) in (int, float) and math.isfinite(value):
                result.append(float(value))
                continue
        except OverflowError:
            pass
        raise ValueError(f"{name}[{index}] must be a finite number")
    return result


def probe_rows(stream):
    for line_number, line in enumerate(stream, 1):
        if not line.strip():
            continue
        try:
            probe = json.loads(line)
            if not isinstance(probe, dict):
                raise ValueError("each row must be a JSON object")
            missing = REQUIRED - probe.keys()
            unknown = probe.keys() - REQUIRED - OPTIONAL
            if missing:
                raise ValueError(f"missing fields: {', '.join(sorted(missing))}")
            if unknown:
                raise ValueError(f"unknown fields: {', '.join(sorted(unknown))}")
            layer = probe.pop("layer")
            if not isinstance(layer, str) or not layer.strip():
                raise ValueError("layer must be a non-empty string")
            vectors = {name: numeric_vector(value, name) for name, value in probe.items()}
            count = len(vectors["fp"])
            for name in ("wq", "aq", "waq", "runtime"):
                if name in vectors and len(vectors[name]) != count:
                    raise ValueError(f"{name} must have {count} entries to match fp")
        except ValueError as error:
            raise ValueError(f"line {line_number}: {error}") from error
        yield line_number, layer, vectors


def difference(candidate, reference):
    return [output - baseline for output, baseline in zip(candidate, reference)]


@dataclass
class Energy:
    squares: float = 0.0
    max_abs: float = 0.0

    def update(self, values):
        self.squares += math.fsum(value * value for value in values)
        self.max_abs = max(self.max_abs, max(map(abs, values)))

    def summary(self, count, reference_squares):
        return {
            "rms": math.sqrt(self.squares / count),
            "max_abs": self.max_abs,
            "relative_l2": (
                math.sqrt(self.squares) / math.sqrt(reference_squares)
                if reference_squares
                else None
            ),
            "nmse": self.squares / reference_squares if reference_squares else None,
        }


@dataclass
class ActivationStats:
    count: int = 0
    total: float = 0.0
    energy: Energy = field(default_factory=Energy)
    minimum: float = math.inf
    maximum: float = -math.inf
    second_moment: float = 0.0
    fourth_moment: float = 0.0
    outliers: int = 0

    @property
    def rms(self):
        return math.sqrt(self.energy.squares / self.count)

    def update(self, values):
        self.count += len(values)
        self.total += math.fsum(values)
        self.energy.update(values)
        self.minimum = min(self.minimum, min(values))
        self.maximum = max(self.maximum, max(values))

    def update_moments(self, values):
        threshold = OUTLIER_RMS_MULTIPLIER * self.rms
        self.outliers += sum(abs(value) > threshold for value in values)
        if self.minimum == self.maximum:
            return
        scale = self.energy.max_abs
        scaled_mean = self.total / self.count / scale
        squared_deviations = [(value / scale - scaled_mean) ** 2 for value in values]
        self.second_moment += math.fsum(squared_deviations)
        self.fourth_moment += math.fsum(value * value for value in squared_deviations)

    def summary(self):
        variance = self.second_moment / self.count
        return {
            "count": self.count,
            "rms": self.rms,
            "max_abs": self.energy.max_abs,
            "kurtosis": (
                self.fourth_moment / self.count / variance**2 if variance else None
            ),
            "outlier_fraction": self.outliers / self.count,
        }


@dataclass
class LayerStats:
    activation: ActivationStats | None
    kernel_gap: Energy | None
    chunks: int = 0
    output_count: int = 0
    reference: Energy = field(default_factory=Energy)
    joint_reference: Energy = field(default_factory=Energy)
    weight: Energy = field(default_factory=Energy)
    activation_quantization: Energy = field(default_factory=Energy)
    interaction: Energy = field(default_factory=Energy)
    total: Energy = field(default_factory=Energy)
    weight_activation_cross_sum: float = 0.0
    weight_interaction_cross_sum: float = 0.0
    activation_interaction_cross_sum: float = 0.0

    def update(self, vectors):
        fp = vectors["fp"]
        waq = vectors["waq"]
        weight = difference(vectors["wq"], fp)
        activation = difference(vectors["aq"], fp)
        total = difference(waq, fp)
        interaction = [
            math.fsum((combined, -w_err, -a_err))
            for combined, w_err, a_err in zip(total, weight, activation)
        ]

        self.chunks += 1
        self.output_count += len(fp)
        self.reference.update(fp)
        self.weight.update(weight)
        self.activation_quantization.update(activation)
        self.interaction.update(interaction)
        self.total.update(total)
        self.weight_activation_cross_sum += math.fsum(
            w_err * a_err for w_err, a_err in zip(weight, activation)
        )
        self.weight_interaction_cross_sum += math.fsum(
            w_err * i_err for w_err, i_err in zip(weight, interaction)
        )
        self.activation_interaction_cross_sum += math.fsum(
            a_err * i_err for a_err, i_err in zip(activation, interaction)
        )
        if self.activation is not None:
            self.activation.update(vectors["activation"])
        if self.kernel_gap is not None:
            self.joint_reference.update(waq)
            self.kernel_gap.update(difference(vectors["runtime"], waq))

    def summary(self, layer):
        count = self.output_count
        reference_squares = self.reference.squares
        result = {
            "layer": layer,
            "chunks": self.chunks,
            "output_count": count,
            "weight": self.weight.summary(count, reference_squares),
            "activation_quantization": self.activation_quantization.summary(
                count, reference_squares
            ),
            "interaction": self.interaction.summary(count, reference_squares),
            "total": self.total.summary(count, reference_squares),
            "cross_mse": {
                "weight_activation": 2 * (self.weight_activation_cross_sum / count),
                "weight_interaction": 2 * (self.weight_interaction_cross_sum / count),
                "activation_interaction": 2 * (
                    self.activation_interaction_cross_sum / count
                ),
            },
        }
        if self.activation is not None:
            result["activation"] = self.activation.summary()
        if self.kernel_gap is not None:
            result["kernel_gap"] = self.kernel_gap.summary(
                count, self.joint_reference.squares
            )
        return result


def rank_key(row):
    relative_error = row["total"]["relative_l2"]
    return relative_error is None, -(relative_error or 0), row["layer"]


def analyze(stream):
    layers = {}
    for line_number, layer, vectors in probe_rows(stream):
        has_activation = "activation" in vectors
        has_runtime = "runtime" in vectors
        if layer not in layers:
            layers[layer] = LayerStats(
                activation=ActivationStats() if has_activation else None,
                kernel_gap=Energy() if has_runtime else None,
            )
        stats = layers[layer]
        if has_activation != (stats.activation is not None) or has_runtime != (
            stats.kernel_gap is not None
        ):
            raise ValueError(
                f"line {line_number}: optional fields must be consistent for layer {layer!r}"
            )
        stats.update(vectors)
    if not layers:
        raise ValueError("input contains no probes")

    # The outlier threshold depends on the activation RMS across every chunk.
    if any(stats.activation is not None for stats in layers.values()):
        stream.seek(0)
        for _, layer, vectors in probe_rows(stream):
            if "activation" in vectors:
                layers[layer].activation.update_moments(vectors["activation"])

    return {
        "schema_version": 1,
        "outlier_rms_multiplier": OUTLIER_RMS_MULTIPLIER,
        "layers": sorted(
            (stats.summary(layer) for layer, stats in layers.items()), key=rank_key
        ),
    }


def write_output(path, content):
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(content)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSONL file of probe chunks")
    parser.add_argument("--output", type=Path, help="JSON output path (default: stdout)")
    args = parser.parse_args()
    try:
        if args.output is not None and (
            args.input.resolve() == args.output.resolve()
            or (args.output.exists() and args.input.samefile(args.output))
        ):
            raise ValueError("input and output must be different files")
        with args.input.open(encoding="utf-8-sig") as stream:
            result = analyze(stream)
        content = json.dumps(result, indent=2, allow_nan=False) + "\n"
        if args.output is None:
            print(content, end="")
        else:
            write_output(args.output, content)
    except (OSError, ArithmeticError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
