# Results: Survey Weighting Simulation

## Question
Can demographic weight adjustment recover TV/movie estimates after additional nonresponse?

## Study snapshot
- Source: BLS ATUS 2024 activity summary, checksum-verified.
- Eligible adult records: 7,509.
- Fixed weighted benchmark: 158.7284 TV/movie minutes; 73.3009% reporting any viewing.
- 1,000 repetitions per scenario, five estimators, two outcomes.
- Failed estimator fits: 0. Failures are retained in the output ledger.

## Main finding
In the demographic-response scenario, original-weight bias was +17.24 minutes; raking bias was -0.18 minutes in this favourable constructed case. Under outcome-dependent response, original-weight bias was -57.47 minutes and raking bias was -63.12 minutes: adjustment increased absolute bias despite matching the demographic margins.

## Mean-duration results
| Scenario | Method | Bias, min | Bias MCSE | RMSE, min | RMSE MCSE | Failed runs |
| --- | --- | --- | --- | --- | --- | --- |
| A. Uniform response | Equal weights | +24.155 | 0.069 | 24.253 | 0.069 | 0 |
| A. Uniform response | Original weights | +0.036 | 0.088 | 2.792 | 0.062 | 0 |
| A. Uniform response | Post-stratified | +0.020 | 0.084 | 2.670 | 0.059 | 0 |
| A. Uniform response | Raked | +0.031 | 0.084 | 2.670 | 0.059 | 0 |
| A. Uniform response | Oracle | +0.036 | 0.088 | 2.792 | 0.062 | 0 |
| B. Demographic response | Equal weights | +40.598 | 0.061 | 40.643 | 0.061 | 0 |
| B. Demographic response | Original weights | +17.243 | 0.087 | 17.462 | 0.087 | 0 |
| B. Demographic response | Post-stratified | -0.285 | 0.104 | 3.292 | 0.074 | 0 |
| B. Demographic response | Raked | -0.181 | 0.103 | 3.273 | 0.074 | 0 |
| B. Demographic response | Oracle | -0.195 | 0.107 | 3.375 | 0.074 | 0 |
| C. Outcome-dependent response | Equal weights | -42.470 | 0.071 | 42.530 | 0.071 | 0 |
| C. Outcome-dependent response | Original weights | -57.469 | 0.099 | 57.553 | 0.099 | 0 |
| C. Outcome-dependent response | Post-stratified | -63.074 | 0.108 | 63.166 | 0.107 | 0 |
| C. Outcome-dependent response | Raked | -63.116 | 0.108 | 63.207 | 0.107 | 0 |
| C. Outcome-dependent response | Oracle | +0.097 | 0.225 | 7.125 | 0.160 | 0 |

## Why the outcome-dependent adjustment worsened the estimate
An exact descriptive post-stratification identity gives +5.605 minutes of respondent-composition contrast and -63.074 minutes of benchmark-standardized within-cell error, summing to -57.469 minutes of original-weight bias. Reweighting removes this positive offset while leaving the larger negative within-cell error. Raking differs from the post-stratified error by -0.042 minutes. This is a descriptive identity using respondent cell means, not a causal attribution to age or a proof that every demographic adjustment behaves this way.

## Positive-control interpretation
The demographic-response scenario is favourable by construction: response depends only on the available calibration controls. It is a positive check under a stated mechanism, not evidence that real nonresponse is explained by those controls. An additive logistic response model does not guarantee that marginal raking is exactly unbiased.

## Outcome-only sensitivity
With the same viewing-time coefficient and zero demographic response effects, original-weight bias was -69.235 and raked bias was -63.008 minutes: raking reduced absolute bias in this sensitivity run. The direction is measured, not assumed in advance. Only one outcome-dependence coefficient is tested; this is not a broad robustness study.

## Monte Carlo precision and naive comparisons
RMSE MCSE uses a first-order delta approximation. `paired_rmse_contrasts.csv` reports differences against the original-weight method and accounts for paired-replicate covariance. These quantities describe simulation precision, not national survey uncertainty.

Equal weighting's smaller error in the outcome-dependent case reflects fortuitous error cancellation in this configuration, not evidence that original survey weights should be ignored. A weekend-only attribution has not been established.

## Interpretation limits
This study conditions on one fixed, original-weighted ATUS file. Simulated response mechanisms are experiment assumptions. The benchmark is not true national population data. Post-stratification receives joint totals while raking receives separate margins. Kish diagnostics capture unequal weights only. Monte Carlo standard errors describe simulation precision, not national survey uncertainty. The oracle uses response probabilities unavailable in ordinary survey work. No imputation, trimming, panel modelling or production deployment is claimed.

## Files
`replicates.csv` contains every attempt. `summary.csv` includes both outcomes and weight diagnostics. `run_manifest.json` records input, configuration and source hashes. `benchmark_targets.csv` records all supplied calibration totals. `weight_snapshot.csv` contains the prespecified first replicate.

## Source
https://www.bls.gov/tus/data/datafiles-2024.htm
