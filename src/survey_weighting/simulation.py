"""Prespecified response mechanisms and independent, reproducible replicates."""

import numpy as np


def response_probabilities(frame, scenario, settings):
    floor, ceiling = settings["probability_floor"], settings["probability_ceiling"]
    if not 0 < floor < ceiling < 1:
        raise ValueError("Response probability bounds must be strictly inside (0, 1).")
    if scenario == "uniform":
        p = np.full(len(frame), settings["uniform_probability"], dtype=float)
    elif scenario in ["demographic", "outcome_dependent", "outcome_only"]:
        age_effects = np.asarray(settings["age_effects"], dtype=float)
        if len(age_effects) != 4:
            raise ValueError("Exactly four age-group effects are required.")
        if scenario == "outcome_only" and (
            np.any(age_effects != 0) or settings["sex2_effect"] != 0 or settings["weekend_effect"] != 0
        ):
            raise ValueError("outcome_only requires zero demographic response effects.")
        logit = (
            settings["intercept"]
            + age_effects[frame.age_group.to_numpy()]
            + settings["sex2_effect"] * frame.sex_group.to_numpy()
            + settings["weekend_effect"] * frame.weekend.to_numpy()
        )
        if scenario in ["outcome_dependent", "outcome_only"]:
            logit += settings["outcome_minutes_effect"] * frame.tv_movie_minutes.to_numpy()
        p = np.clip(1 / (1 + np.exp(-np.clip(logit, -700, 700))), floor, ceiling)
    else:
        raise ValueError(f"Unknown scenario: {scenario}")
    if not np.isfinite(p).all() or (p <= 0).any() or (p >= 1).any():
        raise ValueError("Response probabilities must be finite and strictly inside (0, 1).")
    return p


def response_mask(probabilities, seed, scenario_index, replicate):
    # Explicit seed coordinates avoid dependence on loop order or worker scheduling.
    rng = np.random.default_rng(np.random.SeedSequence([seed, scenario_index, replicate]))
    return rng.random(len(probabilities)) < probabilities

