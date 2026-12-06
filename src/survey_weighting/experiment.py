"""Paired estimator comparison, complete failure accounting, immutable run inputs."""

import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd

from . import __version__
from .data import targets_for, write_json
from .diagnostics import cell_error_decomposition, paired_rmse_contrasts, rmse_and_mcse
from .simulation import response_mask, response_probabilities
from .weighting import WeightingError, kish_diagnostics, margin_error, oracle_weights, post_stratify, rake, weighted_mean

METHODS = ["equal_weight", "original_weight", "post_stratified", "raked", "oracle"]
OUTCOMES = ["tv_movie_minutes", "any_viewing"]
SCENARIO_IDS = {"uniform": 0, "demographic": 1, "outcome_dependent": 2, "outcome_only": 3}


def summarize(results):
    rows = []
    for keys, group in results.groupby(["scenario", "method", "outcome"], sort=True):
        success = group[group.status == "ok"]
        errors = success.error.to_numpy(dtype=float)
        empirical_sd = float(errors.std(ddof=1)) if len(errors) > 1 else np.nan
        rmse, rmse_mcse = rmse_and_mcse(errors) if len(errors) else (np.nan, np.nan)
        row = dict(zip(["scenario", "method", "outcome"], keys))
        row.update(
            attempts=len(group), successes=len(success), failures=len(group) - len(success),
            benchmark=float(group.benchmark.iloc[0]),
            mean_estimate=float(success.estimate.mean()) if len(success) else np.nan,
            bias=float(errors.mean()) if len(errors) else np.nan,
            empirical_sd=empirical_sd,
            rmse=rmse, rmse_mcse=rmse_mcse,
            bias_mcse=empirical_sd / np.sqrt(len(errors)) if len(errors) > 1 else np.nan,
            mean_response_n=float(group.response_n.mean()),
        )
        for column in ["kish_effective_n", "kish_unequal_weight_approximation", "weight_cv", "max_to_min_weight", "max_normalized_weight", "adjustment_factor_cv", "marginal_error", "joint_error", "raking_iterations"]:
            row["mean_" + column] = float(success[column].mean())
        row["max_marginal_error"] = float(success.marginal_error.max())
        row["max_joint_error"] = float(success.joint_error.max())
        rows.append(row)
    return pd.DataFrame(rows)


def run_experiment(frame, config, output, source_file=None, audit=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    repetitions = config["repetitions"]
    if not isinstance(repetitions, int) or repetitions < 2:
        raise ValueError("At least two repetitions are required.")
    if len(config["scenarios"]) != len(set(config["scenarios"])):
        raise ValueError("Scenario names must be unique.")
    targets = targets_for(frame)
    benchmark = {name: weighted_mean(frame[name], frame.base_weight) for name in OUTCOMES}
    target_rows = []
    for name, totals in targets.items():
        target_rows.extend({"variable": name, "category_code": i, "benchmark_weight_total": float(t)} for i, t in enumerate(totals))
    pd.DataFrame(target_rows).to_csv(output / "benchmark_targets.csv", index=False)
    write_json(output / "config.json", config)
    records, snapshots, decomposition, probabilities_manifest = [], [], [], {}
    full_codes = frame.joint_cell.to_numpy()
    benchmark_cell_means = {}
    for name in OUTCOMES:
        sums = np.bincount(full_codes, weights=frame.base_weight.to_numpy() * frame[name].to_numpy(), minlength=16)
        means = np.zeros(16)
        np.divide(sums, targets["joint_cell"], out=means, where=targets["joint_cell"] > 0)
        benchmark_cell_means[name] = means
    for scenario in config["scenarios"]:
        probabilities = response_probabilities(frame, scenario, config["response"])
        probabilities_manifest[scenario] = {
            "min": float(probabilities.min()), "max": float(probabilities.max()),
            "mean": float(probabilities.mean()), "expected_respondents": float(probabilities.sum()),
        }
        print(f"Running {scenario}: {repetitions} repetitions", flush=True)
        for replicate in range(repetitions):
            mask = response_mask(probabilities, config["seed"], SCENARIO_IDS[scenario], replicate)
            response = frame.loc[mask]
            base = response.base_weight.to_numpy()
            margins = [(response[name].to_numpy(), targets[name]) for name in ["age_group", "sex_group", "weekend"]]
            cells = response.joint_cell.to_numpy()
            for outcome in OUTCOMES:
                try:
                    parts = cell_error_decomposition(response[outcome], base, cells, targets["joint_cell"], benchmark_cell_means[outcome])
                    decomposition.append({"scenario": scenario, "replicate": replicate, "outcome": outcome, "status": "ok", **parts})
                except WeightingError as exc:
                    decomposition.append({"scenario": scenario, "replicate": replicate, "outcome": outcome, "status": "failed", "failure_reason": str(exc)})
            # Every method receives exactly the same respondent set in a replicate.
            for method in METHODS:
                failure, estimates = "", {}
                diagnostics = {name: np.nan for name in [
                    "kish_effective_n", "kish_unequal_weight_approximation", "weight_cv",
                    "max_to_min_weight", "max_normalized_weight", "adjustment_factor_cv",
                    "marginal_error", "joint_error", "raking_iterations",
                ]}
                try:
                    iterations = 0
                    if method == "equal_weight":
                        w = np.ones(len(response))
                    elif method == "original_weight":
                        w = base.copy()
                    elif method == "post_stratified":
                        w = post_stratify(base, cells, targets["joint_cell"])
                    elif method == "raked":
                        result = rake(base, margins, config["raking_tolerance"], config["raking_max_iterations"])
                        w, iterations = result.weights, result.iterations
                    else:
                        # Known only in this artificial experiment, not a real-data fit.
                        w = oracle_weights(base, probabilities[mask])
                    diagnostics = kish_diagnostics(w)
                    normalized = w / w.sum()
                    base_normalized = base / base.sum()
                    factors = normalized / base_normalized
                    diagnostics["adjustment_factor_cv"] = float(factors.std() / factors.mean())
                    diagnostics["raking_iterations"] = iterations if method == "raked" else np.nan
                    # Diagnostic totals are evaluated at the benchmark total of one.
                    # Missing support is an estimator failure only when adjustment
                    # requires it; naive means can still be evaluated on that sample.
                    try:
                        diagnostics["marginal_error"] = max(margin_error(normalized, c, t) for c, t in margins)
                        diagnostics["joint_error"] = margin_error(normalized, cells, targets["joint_cell"])
                    except WeightingError:
                        diagnostics["marginal_error"] = np.nan
                        diagnostics["joint_error"] = np.nan
                    estimates = {name: weighted_mean(response[name], w) for name in OUTCOMES}
                    if replicate == 0:
                        snapshots.extend({"scenario": scenario, "method": method, "respondent_id": str(identifier), "weight_relative_to_mean": float(weight * len(w)), "adjustment_factor": float(factor)} for identifier, weight, factor in zip(response.TUCASEID, normalized, factors))
                except WeightingError as exc:
                    failure = str(exc)
                for outcome in OUTCOMES:
                    estimate = estimates.get(outcome, np.nan)
                    records.append({
                        "scenario": scenario, "replicate": replicate, "method": method,
                        "outcome": outcome, "response_n": len(response),
                        "status": "failed" if failure else "ok", "failure_reason": failure,
                        "benchmark": benchmark[outcome], "estimate": estimate,
                        "error": estimate - benchmark[outcome], **diagnostics,
                    })
    results = pd.DataFrame(records)
    results.to_csv(output / "replicates.csv", index=False, float_format="%.12g")
    summary = summarize(results)
    summary.to_csv(output / "summary.csv", index=False, float_format="%.12g")
    paired_rmse_contrasts(results).to_csv(output / "paired_rmse_contrasts.csv", index=False, float_format="%.12g")
    pd.DataFrame(decomposition).to_csv(output / "error_decomposition.csv", index=False, float_format="%.12g")
    results[results.status != "ok"].to_csv(output / "failures.csv", index=False)
    pd.DataFrame(snapshots).to_csv(output / "weight_snapshot.csv", index=False, float_format="%.12g")
    source_hashes = {}
    for path in sorted(Path(__file__).parent.glob("*.py")):
        source_hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {
        "project_version": __version__, "python": platform.python_version(),
        "numpy": np.__version__, "pandas": pd.__version__,
        "configuration_sha256": hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
        "source_sha256": source_hashes,
        "input_sha256": hashlib.sha256(Path(source_file).read_bytes()).hexdigest() if source_file else None,
        "audit": audit, "benchmark": benchmark, "response_probabilities": probabilities_manifest,
        "eligible_records": len(frame), "rows_in_results": len(results),
        "interpretation": "Conditional on a fixed weighted ATUS benchmark; no national design-based inference.",
    }
    write_json(output / "run_manifest.json", manifest)
    return results, summary

