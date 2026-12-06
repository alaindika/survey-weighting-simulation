"""Evaluation-only error decompositions and Monte Carlo uncertainty.

Outcome information used here is never supplied to demographic weight fitting.
The decomposition is an exact descriptive identity, not a causal attribution.
"""

import numpy as np
import pandas as pd

from .weighting import WeightingError, positive_weights, validate_margin, weighted_mean


def rmse_and_mcse(errors):
    e = np.asarray(errors, dtype=float)
    if e.ndim != 1 or not e.size or not np.isfinite(e).all():
        raise ValueError("Errors must be a finite nonempty one-dimensional array.")
    rmse = float(np.sqrt(np.mean(e**2)))
    if len(e) < 2:
        return rmse, np.nan
    if rmse == 0:
        return rmse, 0.0
    # First-order delta approximation for sqrt(mean squared error).
    mcse = float(np.std(e**2, ddof=1) / (2 * rmse * np.sqrt(len(e))))
    return rmse, mcse


def paired_rmse_contrasts(results):
    records = []
    for (scenario, outcome), group in results.groupby(["scenario", "outcome"]):
        errors = group.pivot(index="replicate", columns="method", values="error")
        for method in ["post_stratified", "raked"]:
            paired = errors[["original_weight", method]].dropna()
            n = len(paired)
            row = {"scenario": scenario, "outcome": outcome, "method": method,
                   "reference": "original_weight", "attempted_pairs": len(errors),
                   "successful_pairs": n, "failed_pairs": len(errors) - n}
            if n:
                a, b = paired[method].to_numpy(), paired.original_weight.to_numpy()
                ra, _ = rmse_and_mcse(a)
                rb, _ = rmse_and_mcse(b)
                influence_a = (a**2 - ra**2) / (2 * ra) if ra else np.zeros(n)
                influence_b = (b**2 - rb**2) / (2 * rb) if rb else np.zeros(n)
                row.update(rmse_difference=ra - rb,
                    paired_mcse=float(np.std(influence_a - influence_b, ddof=1) / np.sqrt(n)) if n > 1 else np.nan)
            else:
                row.update(rmse_difference=np.nan, paired_mcse=np.nan)
            records.append(row)
    return pd.DataFrame(records)


def cell_error_decomposition(values, weights, codes, targets, benchmark_cell_means):
    w = positive_weights(weights)
    c, target = validate_margin(codes, targets, len(w))
    y = np.asarray(values, dtype=float)
    means_b = np.asarray(benchmark_cell_means, dtype=float)
    if y.shape != w.shape or means_b.shape != target.shape or not np.isfinite(y).all() or not np.isfinite(means_b).all():
        raise WeightingError("Decomposition values and benchmark cell means must be finite and match their inputs.")
    respondent_totals = np.bincount(c, weights=w, minlength=len(target))
    sums = np.bincount(c, weights=w * y, minlength=len(target))
    means_r = np.zeros(len(target))
    np.divide(sums, respondent_totals, out=means_r, where=respondent_totals > 0)
    target_mix = target / target.sum()
    response_mix = respondent_totals / respondent_totals.sum()
    within = float(np.dot(target_mix, means_r - means_b))
    composition = float(np.dot(response_mix - target_mix, means_r))
    original_error = weighted_mean(y, w) - float(np.dot(target_mix, means_b))
    return {"original_error": original_error, "post_stratified_error": within,
            "composition_contrast": composition,
            "identity_residual": original_error - within - composition}
