"""Small weighting methods with explicit support and convergence failures.

These functions deliberately accept no outcomes. Targets and weights must use
the same scale. Project experiments normalize original weights to sum to one.
"""

from dataclasses import dataclass

import numpy as np


class WeightingError(ValueError):
    """A weighting problem has invalid inputs, missing support or no convergence."""


def positive_weights(weights):
    w = np.asarray(weights, dtype=float)
    if w.ndim != 1 or not w.size:
        raise WeightingError("Weights must be a nonempty one-dimensional array.")
    if not np.isfinite(w).all() or (w <= 0).any():
        raise WeightingError("Weights must be finite and strictly positive.")
    if not np.isfinite(w.sum()):
        raise WeightingError("The weight sum must be finite.")
    return w


def weighted_mean(values, weights):
    w = positive_weights(weights)
    y = np.asarray(values, dtype=float)
    if y.shape != w.shape or not np.isfinite(y).all():
        raise WeightingError("Outcomes must be finite and match the weights.")
    return float(np.dot(y, w) / w.sum())


def oracle_weights(base_weights, response_probabilities):
    """Simulation-only inverse-response adjustment of existing final weights."""
    w = positive_weights(base_weights)
    p = np.asarray(response_probabilities, dtype=float)
    if p.shape != w.shape or not np.isfinite(p).all() or (p <= 0).any() or (p > 1).any():
        raise WeightingError("Oracle response probabilities must match weights and lie in (0, 1].")
    return positive_weights(w / p)


def kish_diagnostics(weights):
    """Weight-only ESS and unequal-weight approximation, not full survey DEFF."""
    w = positive_weights(weights)
    normalized = w / w.sum()
    effective_n = float(1.0 / np.dot(normalized, normalized))
    return {
        "kish_effective_n": effective_n,
        "kish_unequal_weight_approximation": float(len(w) / effective_n),
        "weight_cv": float(w.std(ddof=0) / w.mean()),
        "max_to_min_weight": float(w.max() / w.min()),
        "max_normalized_weight": float(normalized.max()),
    }


def validate_margin(codes, targets, n):
    c = np.asarray(codes)
    t = np.asarray(targets, dtype=float)
    if c.ndim != 1 or len(c) != n or not np.issubdtype(c.dtype, np.integer):
        raise WeightingError("Category codes must be a matching integer array.")
    if t.ndim != 1 or not t.size or not np.isfinite(t).all() or (t < 0).any():
        raise WeightingError("Targets must be a finite, nonnegative array.")
    if t.sum() <= 0 or not np.isfinite(t.sum()):
        raise WeightingError("Target total must be finite and positive.")
    if (c < 0).any() or (c >= len(t)).any():
        raise WeightingError("Category code outside the target range.")
    counts = np.bincount(c, minlength=len(t))
    if ((t > 0) & (counts == 0)).any():
        raise WeightingError("A positive-target category has no respondents.")
    if ((t == 0) & (counts > 0)).any():
        raise WeightingError("Respondents occur in a zero-target category.")
    return c.astype(np.int64, copy=False), t


def margin_error(weights, codes, targets):
    w = positive_weights(weights)
    c, t = validate_margin(codes, targets, len(w))
    actual = np.bincount(c, weights=w, minlength=len(t))
    supported = t > 0
    return float(np.max(np.abs(actual[supported] - t[supported]) / t[supported]))


def post_stratify(base_weights, cell_codes, cell_targets):
    w = positive_weights(base_weights)
    c, t = validate_margin(cell_codes, cell_targets, len(w))
    current = np.bincount(c, weights=w, minlength=len(t))
    factors = np.ones(len(t))
    np.divide(t, current, out=factors, where=current > 0)
    result = w * factors[c]
    return positive_weights(result)


@dataclass(frozen=True)
class RakingResult:
    weights: np.ndarray
    iterations: int
    max_relative_margin_error: float


def rake(base_weights, margins, tolerance=1e-8, max_iterations=1000):
    """IPF: match separate margins, checking all margins after each full cycle."""
    w = positive_weights(base_weights).copy()
    if not np.isfinite(tolerance) or tolerance <= 0:
        raise WeightingError("Tolerance must be finite and positive.")
    if not isinstance(max_iterations, int) or max_iterations < 1:
        raise WeightingError("max_iterations must be a positive integer.")
    checked = [validate_margin(c, t, len(w)) for c, t in margins]
    if not checked:
        raise WeightingError("At least one calibration margin is required.")
    total = checked[0][1].sum()
    if any(not np.isclose(t.sum(), total, rtol=1e-12, atol=0) for _, t in checked):
        raise WeightingError("All calibration margins must have the same total.")
    w *= total / w.sum()
    for iteration in range(1, max_iterations + 1):
        for c, t in checked:
            current = np.bincount(c, weights=w, minlength=len(t))
            if ((t > 0) & (current <= 0)).any():
                raise WeightingError("A calibration margin lost numerical support.")
            factors = np.ones(len(t))
            np.divide(t, current, out=factors, where=current > 0)
            w *= factors[c]
            positive_weights(w)
        error = max(margin_error(w, c, t) for c, t in checked)
        if error <= tolerance:
            return RakingResult(w, iteration, error)
    raise WeightingError(
        f"Raking did not converge after {max_iterations} iterations; "
        f"max relative margin error={error:.6g}."
    )

