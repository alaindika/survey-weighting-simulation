import numpy as np
import pytest

from survey_weighting.weighting import (
    WeightingError, kish_diagnostics, margin_error, post_stratify, rake, weighted_mean,
)


def test_weighted_mean_hand_calculation():
    assert weighted_mean([10, 40], [1, 2]) == pytest.approx(30)


@pytest.mark.parametrize("weights", [[], [0, 1], [-1, 2], [np.nan, 1], [np.inf, 1], [[1, 2]]])
def test_invalid_weights_rejected(weights):
    with pytest.raises(WeightingError):
        kish_diagnostics(weights)


@pytest.mark.parametrize("values", [[1], [np.nan, 2], [np.inf, 2]])
def test_invalid_outcomes_rejected(values):
    with pytest.raises(WeightingError):
        weighted_mean(values, [1, 1])


def test_mean_and_kish_are_scale_invariant():
    y, w = np.array([0, 10, 80]), np.array([1, 2, 5])
    assert weighted_mean(y, w) == pytest.approx(weighted_mean(y, w * 1e8))
    assert kish_diagnostics(w)["kish_effective_n"] == pytest.approx(kish_diagnostics(w * 1e8)["kish_effective_n"])


def test_equal_weights_have_full_effective_size():
    result = kish_diagnostics([4, 4, 4, 4])
    assert result["kish_effective_n"] == pytest.approx(4)
    assert result["kish_unequal_weight_approximation"] == pytest.approx(1)


def test_unequal_weight_approximation_matches_cv_identity():
    result = kish_diagnostics([1, 1, 1, 10])
    assert result["kish_unequal_weight_approximation"] == pytest.approx(1 + result["weight_cv"] ** 2)
    assert 1 <= result["kish_effective_n"] <= 4


def test_post_stratification_hand_calculation():
    w = post_stratify([1, 3, 1, 1], np.array([0, 0, 1, 1]), [0.3, 0.7])
    np.testing.assert_allclose(w, [0.075, 0.225, 0.35, 0.35])
    assert margin_error(w, np.array([0, 0, 1, 1]), [0.3, 0.7]) < 1e-14


def test_empty_positive_target_cell_fails_instead_of_collapsing():
    with pytest.raises(WeightingError, match="no respondents"):
        post_stratify([1, 1], np.array([0, 0]), [0.4, 0.6])


def test_unobserved_zero_target_category_is_allowed():
    w = post_stratify([1, 1], np.array([0, 0]), [1, 0])
    np.testing.assert_allclose(w, [0.5, 0.5])


@pytest.mark.parametrize("codes,targets", [
    (np.array([0.0, 1.0]), [0.5, 0.5]),
    (np.array([-1, 1]), [0.5, 0.5]),
    (np.array([0, 2]), [0.5, 0.5]),
    (np.array([0, 1]), [-1, 2]),
    (np.array([0, 1]), [0, 1]),
    (np.array([0, 1]), [np.nan, 1]),
])
def test_invalid_category_inputs(codes, targets):
    with pytest.raises(WeightingError):
        post_stratify([1, 1], codes, targets)


def test_raking_hand_solved_independent_table():
    row = np.array([0, 0, 1, 1])
    col = np.array([0, 1, 0, 1])
    result = rake([1, 1, 1, 1], [(row, [0.4, 0.6]), (col, [0.5, 0.5])])
    np.testing.assert_allclose(result.weights, [0.2, 0.2, 0.3, 0.3])
    assert result.max_relative_margin_error < 1e-12


def test_raking_checks_earlier_margins_after_a_full_cycle():
    row = np.array([0, 0, 1, 1])
    col = np.array([0, 1, 0, 1])
    margins = [(row, [0.4, 0.6]), (col, [0.7, 0.3])]
    result = rake([10, 1, 1, 5], margins, tolerance=1e-10)
    assert result.iterations > 1
    for c, t in margins:
        assert margin_error(result.weights, c, t) <= 1e-10


def test_raking_nonconvergence_is_explicit():
    with pytest.raises(WeightingError, match="did not converge"):
        rake([10, 1, 1, 5], [(np.array([0, 0, 1, 1]), [0.4, 0.6]),
                              (np.array([0, 1, 0, 1]), [0.7, 0.3])], max_iterations=1)


def test_incompatible_margins_fail_even_with_individual_support():
    # Both categories occur, but the two identical partitions demand different totals.
    c = np.array([0, 1])
    with pytest.raises(WeightingError, match="did not converge"):
        rake([1, 1], [(c, [0.5, 0.5]), (c, [0.8, 0.2])], max_iterations=5)


@pytest.mark.parametrize("options", [
    {"tolerance": 0}, {"tolerance": np.nan}, {"max_iterations": 0}, {"max_iterations": 1.5},
])
def test_invalid_raking_controls(options):
    with pytest.raises(WeightingError):
        rake([1, 1], [(np.array([0, 1]), [0.5, 0.5])], **options)


def test_raking_rejects_different_target_totals():
    c = np.array([0, 1])
    with pytest.raises(WeightingError, match="same total"):
        rake([1, 1], [(c, [0.5, 0.5]), (c, [0.8, 0.4])])


def test_full_benchmark_weights_are_unchanged():
    w = np.array([0.1, 0.2, 0.3, 0.4])
    c = np.array([0, 0, 1, 1])
    np.testing.assert_allclose(post_stratify(w, c, [0.3, 0.7]), w)
    np.testing.assert_allclose(rake(w, [(c, [0.3, 0.7])]).weights, w)


def test_record_permutation_does_not_change_raked_weights():
    w = np.array([10, 1, 1, 5])
    c, d = np.array([0, 0, 1, 1]), np.array([0, 1, 0, 1])
    perm = np.array([2, 0, 3, 1])
    expected = rake(w, [(c, [0.4, 0.6]), (d, [0.7, 0.3])]).weights
    actual = rake(w[perm], [(c[perm], [0.4, 0.6]), (d[perm], [0.7, 0.3])]).weights
    np.testing.assert_allclose(actual, expected[perm])

