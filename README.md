# Survey Weighting Simulation

[![Tests](https://github.com/alaindika/survey-weighting-simulation/actions/workflows/tests.yml/badge.svg)](https://github.com/alaindika/survey-weighting-simulation/actions/workflows/tests.yml)

**Start here:** [Two-page results brief](reports/Survey_Weighting_Results_Brief.pdf) | [Full results](reports/RESULTS.md) | [Methods](docs/METHODOLOGY.md)

**When demographic weighting can help media-use estimates, and when it can make them worse.**

An independent statistical project by Alain Dika using public **American Time Use Survey (ATUS) 2024** data. It compares post-stratification and raking under controlled additional nonresponse. It is relevant to survey estimation and audience research, without claiming Canadian audience-measurement experience or reproducing any employer's methods.

## The result in one minute

Across 1,000 repetitions per scenario:

| Simulated response mechanism | Original-weight bias, minutes | Raked bias, minutes | Original-weight RMSE | Raked RMSE |
|---|---:|---:|---:|---:|
| Uniform | +0.036 | +0.031 | 2.792 | 2.670 |
| Demographic | +17.243 | -0.181 | 17.462 | 3.273 |
| Outcome-dependent | -57.469 | -63.116 | 57.553 | 63.207 |

**Finding:** demographic adjustment worked well in the demographic-response scenario. When response also depended on viewing time, matching demographic margins did not recover the benchmark and increased absolute bias. This negative result is retained.

The demographic scenario is favourable by construction: its response mechanism uses the same demographic controls available for weighting. This checks performance under a stated mechanism, not whether real nonresponse follows it. An additive logistic response model does not guarantee that marginal raking is exactly unbiased. Monte Carlo standard errors and post-stratification results are in [the full results](reports/RESULTS.md).

### Why adjustment worsened one estimate

An exact descriptive identity separates the original-weight error into a **+5.605-minute respondent-composition contrast** and **-63.074 minutes of benchmark-standardized within-cell error**, adding to -57.469 minutes. Post-stratification removes the positive offset; raking gives a very similar result. This is a descriptive identity, not a causal allocation of bias to age or any single variable. See [the decomposition](reports/error_decomposition.csv).

### Outcome-only sensitivity

A separate configuration sets age, sex and weekend response effects to zero while retaining the same viewing-time coefficient and probability bounds. In 1,000 repetitions, original-weight bias was **-69.235 minutes** and raked bias was **-63.008 minutes**. Adjustment reduced absolute bias here, but substantial residual bias remained. The effect direction was measured, not assumed. This tests one coefficient strength, not a broad range of nonresponse models.

Equal weighting's smaller error in the combined outcome-dependent case is fortuitous error cancellation, not evidence that survey weights should be discarded. The uniform-response control demonstrates that ignoring the original weights can itself introduce error. A weekend-only causal explanation has not been established.

![Mean-duration bias under three response mechanisms](reports/figures/viewing_bias.png)

## What was actually run

- 7,669 source records; 160 respondents under 18 excluded; **7,509 adult records** retained.
- Zero-minute respondents retained: 1,697.
- Three response scenarios, five estimators and two outcomes.
- **1,000 repetitions per scenario**, producing 30,000 outcome-result rows.
- 15,000 estimator fits; no fit failures in the recorded main run. Explicit failure behaviour is covered by the tests.
- Additional outcome-only sensitivity: 5,000 fits and 10,000 outcome rows. Combined total: **20,000 fits and 40,000 outcome rows**, with no failures in the recorded runs.
- Fixed original-weighted benchmark: **158.7284 minutes** and **73.3009%** reporting any TV/movie viewing.
- All raked margins met the configured relative-error tolerance of 1e-8. Post-stratified joint totals also matched their targets.

The full adult file is a **fixed weighted benchmark**, not a census or true U.S. population. Uncertainty from original ATUS sampling is not estimated. The experiment conditions on this file and studies additional simulated nonresponse.

## Reproduce

Python 3.12 was used for the recorded run. From the repository root:

```bash
python -m venv .venv
```

Activate the environment using the command for your platform, then:

```bash
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
python -m survey_weighting download
python -m pytest -q
python -m survey_weighting run --config configs/main.json --output reports
python scripts/check_results.py
python -m survey_weighting run --config configs/outcome_only.json --output reports/sensitivity_outcome_only
python scripts/check_results.py --input reports/sensitivity_outcome_only
python -m survey_weighting report --input reports
```

The downloader checks the frozen archive's SHA-256 before extracting it. If BLS changes that archive, review the change instead of bypassing the check. A blocked government download can be obtained manually from the [official page](https://www.bls.gov/tus/data/datafiles-2024.htm); the required member is `atussum_2024.dat` in `data/raw/`.

Direct dependency versions are pinned in `requirements-lock.txt`; transitive dependencies are not hash-locked. Small floating-point differences across platforms are possible.

Optional PDF export, with DejaVu Sans or Arial installed:

```bash
python -m pip install '.[pdf]'
python scripts/export_pdf.py
```

## Design

### Outcomes

1. Mean daily TV/movie minutes, including religious television: `t120303 + t120304`.
2. Share reporting any of those activities on their diary day.

ATUS records primary diary activities. This is not passive device measurement, a longitudinal panel, a count of unique audience reach over a longer period, or all simultaneous/background viewing.

### Response scenarios

- **Uniform:** every record has response probability 0.5.
- **Demographic:** response probability depends on age group, source-defined sex and weekday/weekend, with settings declared in `configs/main.json`.
- **Outcome-dependent:** the same model additionally reduces response probability as viewing minutes increase, clipped to the declared bounds.

These mechanisms are experimental assumptions. They are not estimated actual ATUS response propensities. Outcome values are available to the simulator and evaluator, but not to post-stratification or raking.

### Estimators

| Estimator | Information used |
|---|---|
| Equal-weight mean | Respondents' outcomes only; ignores original ATUS weights |
| Original-weight mean | Retained respondents' original final ATUS weights; no new response adjustment |
| Post-stratified | Original weights and benchmark age x sex x weekday/weekend joint totals |
| Raked | Original weights and separate benchmark age, sex and weekday/weekend margins |
| Oracle | Original weight divided by the known simulated response probability |

Original ATUS final weights already incorporate the original survey's weighting process. They are not treated as raw inverse-inclusion-probability weights. The equal-weight method is a naive comparator: its error can arise from ignoring original weights as well as from additional nonresponse.

Post-stratification uses richer joint information than marginal raking. The oracle receives information unavailable in normal survey work. Neither comparison is presented as a competition with identical information.

## Validation

The local suite has **60 passing tests**, including independently specified fixtures, exact logistic probabilities and clipping, oracle weights, the decomposition identity, paired RMSE uncertainty, data-exclusion accounting, empty-cell failures, incompatible calibration margins, nonconvergence, scale invariance, permutation invariance, outcome separation and complete failure accounting. Test cases are parameterized where useful; this count does not represent 60 independent statistical claims.

RMSE Monte Carlo standard errors use a first-order delta approximation. [Paired RMSE contrasts](reports/paired_rmse_contrasts.csv) account for covariance between methods on the same response samples. For the uniform control, the raked-minus-original RMSE difference is **-0.1225 minutes**, with paired MCSE **0.0280 minutes**. This quantifies simulation precision, not original survey uncertainty.

GitHub Actions ran successfully after publication: [60 tests passed on Python 3.12](https://github.com/alaindika/survey-weighting-simulation/actions/runs/47717180493). This hosted run checks the automated test suite; it does not rerun the full ATUS experiment or download the source data.

See [VALIDATION.md](VALIDATION.md) for the recorded validation scope and [reports/run_manifest.json](reports/run_manifest.json) for input, configuration and source hashes.

## Results and deliverables

- [Two-page results brief (PDF)](reports/Survey_Weighting_Results_Brief.pdf)

- [Results and Monte Carlo standard errors](reports/RESULTS.md)
- [Methodology and assumptions](docs/METHODOLOGY.md)
- [Self-contained HTML brief](reports/brief.html), downloadable for offline viewing
- [Every outcome result](reports/replicates.csv)
- [Aggregate results and diagnostics](reports/summary.csv)
- [Calibration targets](reports/benchmark_targets.csv)

![Participation-estimate bias](reports/figures/participation_bias.png)

## Boundaries

- No national population truth or Canadian viewing estimate is claimed.
- Demographic margins cannot identify all unmeasured response mechanisms.
- Kish effective sample size and its unequal-weight approximation are weight-only diagnostics, not a full complex-survey design effect.
- The study reports empirical errors across repeated response samples. It does not report design-based confidence intervals or their coverage.
- Weight trimming, imputation, sample allocation, original ATUS nonresponse modelling and production deployment are outside this release.
- A future imputation study would need separate item-missingness scenarios and a justified treatment of imputation uncertainty.

## Provenance

Data: U.S. Bureau of Labor Statistics, ATUS 2024. [Source and licensing details](data/README.md).

Code and documentation: MIT license. Implementation used AI-assisted coding. All reported results were generated by the included scripts; source, assumptions and tests are available for inspection. No affiliation with BLS or Numeris is implied.

