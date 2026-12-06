import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from survey_weighting.diagnostics import cell_error_decomposition, paired_rmse_contrasts, rmse_and_mcse
from survey_weighting.simulation import response_probabilities
from survey_weighting.weighting import WeightingError, oracle_weights, weighted_mean


def settings():
    root = Path(__file__).resolve().parents[1]
    return json.loads((root / "configs/main.json").read_text())["response"]


def test_logistic_probability_hand_calculation():
    frame = pd.DataFrame({"age_group": [3], "sex_group": [1], "weekend": [1], "tv_movie_minutes": [0]})
    # -0.2 + 0.8 + 0.2 + 0.35 = 1.15, calculated independently.
    assert response_probabilities(frame, "demographic", settings())[0] == pytest.approx(1 / (1 + math.exp(-1.15)))


@pytest.mark.parametrize("intercept,expected", [(-1000, 0.1), (1000, 0.9)])
def test_logistic_clipping_hand_calculation(intercept, expected):
    config = settings()
    config.update(intercept=intercept, age_effects=[0, 0, 0, 0], sex2_effect=0, weekend_effect=0)
    frame = pd.DataFrame({"age_group": [0], "sex_group": [0], "weekend": [0], "tv_movie_minutes": [0]})
    assert response_probabilities(frame, "demographic", config)[0] == expected


def test_outcome_only_probabilities_ignore_demographics():
    config = settings()
    config.update(age_effects=[0, 0, 0, 0], sex2_effect=0, weekend_effect=0)
    frame = pd.DataFrame({"age_group": [0, 3], "sex_group": [0, 1], "weekend": [0, 1], "tv_movie_minutes": [100, 100]})
    probabilities = response_probabilities(frame, "outcome_only", config)
    np.testing.assert_allclose(probabilities, [1 / (1 + math.exp(0.8))] * 2)
    with pytest.raises(ValueError, match="zero demographic"):
        response_probabilities(frame, "outcome_only", settings())


def test_oracle_uses_base_weight_divided_by_response_probability():
    w = oracle_weights([0.1, 0.2], [0.5, 0.25])
    np.testing.assert_allclose(w, [0.2, 0.8])
    assert weighted_mean([10, 40], w) == pytest.approx(34)


@pytest.mark.parametrize("probabilities", [[0, 0.5], [-0.1, 0.5], [1.1, 0.5], [np.nan, 0.5], [0.5]])
def test_invalid_oracle_probabilities_rejected(probabilities):
    with pytest.raises(WeightingError):
        oracle_weights([0.1, 0.2], probabilities)


def test_rmse_mcse_hand_calculation():
    rmse, mcse = rmse_and_mcse([-1, 1, 3])
    assert rmse == pytest.approx(math.sqrt(11 / 3))
    assert mcse == pytest.approx(4 / math.sqrt(33))
    assert rmse_and_mcse([0, 0, 0]) == (0, 0)


def test_paired_rmse_contrast_uses_covariance():
    rows = []
    for replicate, error in enumerate([-1, 1, 3]):
        for method, factor in [("original_weight", 1), ("post_stratified", 1), ("raked", 2)]:
            rows.append({"scenario": "fixture", "outcome": "fixture", "replicate": replicate, "method": method, "error": factor * error})
    result = paired_rmse_contrasts(pd.DataFrame(rows)).set_index("method")
    assert result.loc["post_stratified", "paired_mcse"] == pytest.approx(0)
    assert result.loc["raked", "rmse_difference"] == pytest.approx(math.sqrt(11 / 3))
    assert result.loc["raked", "paired_mcse"] == pytest.approx(4 / math.sqrt(33))
    assert result.successful_pairs.eq(3).all()


def test_descriptive_decomposition_hand_calculation():
    # Benchmark mean=20. Respondent mean=20, standardized mean=16.
    # Thus within-cell error=-4 and composition contrast=+4 cancel exactly.
    result = cell_error_decomposition([8, 24], [1, 3], np.array([0, 1]), [0.5, 0.5], [10, 30])
    assert result["original_error"] == pytest.approx(0)
    assert result["post_stratified_error"] == pytest.approx(-4)
    assert result["composition_contrast"] == pytest.approx(4)
    assert abs(result["identity_residual"]) < 1e-12
