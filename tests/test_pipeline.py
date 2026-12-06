import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from survey_weighting.data import prepare_data, targets_for
from survey_weighting.experiment import METHODS, run_experiment, summarize
from survey_weighting.simulation import response_mask, response_probabilities
from survey_weighting.weighting import rake


@pytest.fixture
def raw_data():
    # Balanced, independently specified fixture, without network or real records.
    rows = []
    for age in [25, 45, 60, 70]:
        for sex in [1, 2]:
            for day in [2, 7]:
                for j in range(20):
                    rows.append({"TUCASEID": str(len(rows)), "TEAGE": age, "TESEX": sex,
                                 "TUDIARYDAY": day, "TUFINLWGT": j + 1,
                                 "t120303": (j * 13 + age) % 360, "t120304": 0})
    return pd.DataFrame(rows)


@pytest.fixture
def config():
    path = Path(__file__).resolve().parents[1] / "configs/main.json"
    settings = json.loads(path.read_text())
    settings["repetitions"] = 3
    return settings


def test_ingestion_preserves_zero_viewers_and_accounts_for_rows(raw_data):
    raw_data.loc[0, ["t120303", "t120304"]] = 0
    raw_data.loc[1, "TEAGE"] = 17
    raw_data.loc[2, "TESEX"] = -1
    raw_data.loc[3, "t120303"] = -1
    raw_data.loc[4, "TUFINLWGT"] = 0
    frame, audit = prepare_data(raw_data)
    assert len(frame) == len(raw_data) - 4
    assert audit["under_18"] == 1
    assert audit["sex_missing_or_invalid"] == 1
    assert audit["tv_minutes_missing_or_invalid"] == 1
    assert audit["weight_missing_or_invalid"] == 1
    assert audit["zero_viewing_rows_retained"] >= 1
    assert frame.base_weight.sum() == pytest.approx(1)


@pytest.mark.parametrize("field,value", [("TEAGE", np.nan), ("TUDIARYDAY", 8),
    ("TUFINLWGT", np.inf), ("t120303", 1500), ("TESEX", 1.5)])
def test_invalid_records_are_logged_not_imputed(raw_data, field, value):
    raw_data[field] = raw_data[field].astype(float)
    raw_data.loc[0, field] = value
    frame, audit = prepare_data(raw_data)
    assert len(frame) + 1 == audit["raw_rows"]


def test_duplicate_ids_rejected(raw_data):
    raw_data.loc[1, "TUCASEID"] = raw_data.loc[0, "TUCASEID"]
    with pytest.raises(ValueError, match="unique"):
        prepare_data(raw_data)


def test_missing_column_rejected(raw_data):
    with pytest.raises(ValueError, match="Missing columns"):
        prepare_data(raw_data.drop(columns="TEAGE"))


def test_reproducible_independent_seed_coordinates():
    probabilities = np.full(1000, 0.5)
    a = response_mask(probabilities, 10, 0, 0)
    np.testing.assert_array_equal(a, response_mask(probabilities, 10, 0, 0))
    assert not np.array_equal(a, response_mask(probabilities, 10, 0, 1))
    assert not np.array_equal(a, response_mask(probabilities, 10, 1, 0))


def test_response_mechanisms_and_outcome_separation(raw_data, config):
    frame, _ = prepare_data(raw_data)
    changed = frame.copy()
    changed["tv_movie_minutes"] += 100
    for name in ["uniform", "demographic"]:
        np.testing.assert_array_equal(response_probabilities(frame, name, config["response"]),
                                      response_probabilities(changed, name, config["response"]))
    p = response_probabilities(frame, "outcome_dependent", config["response"])
    q = response_probabilities(changed, "outcome_dependent", config["response"])
    assert (q <= p).all() and (q < p).any()
    with pytest.raises(ValueError, match="Unknown scenario"):
        response_probabilities(frame, "invented", config["response"])


def test_raking_is_independent_of_outcomes(raw_data):
    frame, _ = prepare_data(raw_data)
    targets = targets_for(frame)
    columns = ["age_group", "sex_group", "weekend"]
    def fit(f):
        return rake(f.base_weight, [(f[c].to_numpy(), targets[c]) for c in columns]).weights
    expected = fit(frame)
    frame["tv_movie_minutes"] = np.arange(len(frame)) * 200
    np.testing.assert_array_equal(expected, fit(frame))


def test_end_to_end_reproducibility_pairing_and_margin_checks(raw_data, config, tmp_path):
    frame, audit = prepare_data(raw_data)
    a, summary = run_experiment(frame, config, tmp_path / "a", audit=audit)
    b, _ = run_experiment(frame, config, tmp_path / "b", audit=audit)
    pd.testing.assert_frame_equal(a, b)
    assert len(a) == 3 * config["repetitions"] * len(METHODS) * 2
    assert len(summary) == 3 * len(METHODS) * 2
    assert (a.status == "ok").all()
    assert a.groupby(["scenario", "replicate"]).response_n.nunique().eq(1).all()
    assert (a.loc[a.method == "raked", "marginal_error"] <= config["raking_tolerance"]).all()
    assert (a.loc[a.method == "post_stratified", "joint_error"] < 1e-12).all()
    assert (tmp_path / "a/run_manifest.json").is_file()


def test_failed_runs_are_not_silently_dropped(raw_data, config, tmp_path):
    # Tiny response probability intentionally produces an empty sample.
    config["scenarios"] = ["uniform"]
    config["response"]["uniform_probability"] = 1e-12
    frame, _ = prepare_data(raw_data)
    results, summary = run_experiment(frame, config, tmp_path)
    assert results.status.eq("failed").all()
    assert (summary.failures == config["repetitions"]).all()
    assert summary.successes.eq(0).all()


def test_summary_statistics_against_hand_calculation():
    rows = []
    for estimate in [8, 10, 12]:
        rows.append({"scenario": "fixture", "method": "fixture", "outcome": "fixture",
                     "status": "ok", "benchmark": 9, "estimate": estimate,
                     "error": estimate - 9, "response_n": 4,
                     **{k: 0 for k in ["kish_effective_n", "kish_unequal_weight_approximation",
                        "weight_cv", "max_to_min_weight", "max_normalized_weight",
                        "adjustment_factor_cv", "marginal_error", "joint_error", "raking_iterations"]}})
    result = summarize(pd.DataFrame(rows)).iloc[0]
    assert result.bias == pytest.approx(1)
    assert result.empirical_sd == pytest.approx(2)
    assert result.rmse == pytest.approx(np.sqrt(11 / 3))
    assert result.bias_mcse == pytest.approx(2 / np.sqrt(3))

