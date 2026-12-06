# Methodology

## Estimand and conditioning

Let B be the eligible adult ATUS file, d_i its original final survey weights normalized to sum to one, and y_i a measured outcome. The benchmark is mu_B = sum_B(d_i y_i). Outcomes are TV/movie minutes and the indicator of any such viewing.

All results condition on this fixed file. Calibration targets are weighted proportions calculated from B, not exact external population totals. Their uncertainty from the original ATUS design is not modelled. No original national confidence interval, panel attrition model or official audience statistic is estimated.

## Response process

For each scenario and repetition, independently retain each record with its configured response probability. Every estimator uses the same retained sample in that repetition. Randomness is generated with NumPy SeedSequence coordinates [master_seed, scenario_id, replicate]. Scenario IDs are fixed, so reordering scenarios does not change their samples.

Demographic response uses a logistic linear predictor:

`-0.2 + age_effect + 0.2 * I(sex_code=2) + 0.35 * I(weekend)`

Age effects for the four groups are [-0.8, -0.3, 0.3, 0.8]. In the outcome-dependent scenario, add `-0.006 * tv_movie_minutes`. Probabilities are clipped to [0.1, 0.9]. The uniform control uses probability 0.5. These are prespecified simulation choices, not fitted survey response behaviour.

The outcome-dependent scenario is a controlled example of response depending on the outcome after accounting for available calibration variables. Outcomes of omitted records are visible only to the simulator/evaluator and the simulation-only oracle through its known propensity. Actual weighting functions accept no outcomes.

The demographic scenario is favourable by construction because response depends only on the supplied controls. Post-stratification conditions on the exact joint cells within which response is constant. Marginal raking uses less information and is not guaranteed to be exactly unbiased: inverse logistic response probabilities have form `1 + exp(-eta)`, while ordinary raking adjustments are exponential tilts. An additive response logit alone is not a proof of correct marginal-raking specification.

An additional, separate outcome-only sensitivity uses `configs/outcome_only.json`: the same intercept, viewing-time coefficient and probability bounds, with all demographic coefficients set to zero. Its scenario ID is 3. This is an interpretation check at one coefficient strength, not a comprehensive robustness analysis. Results are stored separately to preserve the original three-scenario main study.

## Estimators

All reported means are ratios `sum(w_i y_i) / sum(w_i)` over retained records.

- Equal weights: w_i=1.
- Original weights: w_i=d_i. This is the main no-new-adjustment baseline.
- Post-stratification: for age x sex x weekday/weekend cell h, multiply d_i by T_h / sum_respondents_in_h(d_i), where T_h is its benchmark weighted total.
- Raking: start from d_i, normalize to the benchmark total, then cycle through separate age, sex and day-type margins. For each category, multiply weights by target/current total. After each complete cycle, test every margin. The tolerance is maximum relative target error <=1e-8, with a 1,000-cycle limit.
- Oracle: w_i=d_i/p_i, with the exact simulated response probability. This is a reference unavailable to real-world analysts. Its ratio estimate need not equal the benchmark in each finite sample.

Post-stratification has 16 joint cells. Raking has separate margins containing 4, 2 and 2 categories. The different information supplied is part of the comparison. Matching marginal totals does not imply matching the joint distribution.

No silent cell collapsing or pseudocount is used. Positive targets lacking response support cause explicit adjustment failures. Incompatible margins or failure to converge also produce a recorded failure. Failed fits are not resampled or dropped from the attempt ledger.

## Evaluation

For R successful repetitions, bias is the mean of errors (estimate - mu_B), RMSE is the square root of their mean square, and empirical SD uses denominator R-1. Bias MCSE is empirical SD / sqrt(R). Outcome fractions remain fractions in CSVs; participation plots express errors in percentage points.

Summaries include attempt and failure counts. If failures occur, error statistics are conditional on successful fits and must be read with those counts. Both outcomes share each estimator fit, so the number of outcome rows is twice the number of fits.

We also record calibrated margin errors, joint-cell errors, raking iterations, weight variation, extreme-weight diagnostics and adjustment-factor variation. Diagnostics that require unsupported categories are missing rather than fabricated; this does not prevent evaluation of an otherwise defined naive mean.

RMSE MCSE uses the delta approximation `SD(e^2) / (2 * RMSE * sqrt(R))`. For a paired RMSE difference A-B, its Monte Carlo influence values are `(e_A^2 - MSE_A)/(2*RMSE_A) - (e_B^2 - MSE_B)/(2*RMSE_B)`. The sample SD of those values divided by sqrt(R) accounts for paired covariance. The implementation records available and failed pairs and has hand-calculated tests. These are first-order approximations, not population confidence intervals.

## Exact descriptive error decomposition

For each joint cell h, let T_h be the normalized benchmark total, Q_h the original-weight respondent share, m_Rh the respondent original-weight cell mean, and m_Bh the full-benchmark cell mean. Then:

`original error = sum_h[(Q_h - T_h) * m_Rh] + sum_h[T_h * (m_Rh - m_Bh)]`.

The first term is a respondent-composition contrast; the second is the post-stratified estimator's error, or benchmark-standardized within-cell error. Their sum exactly recovers original-weight error in every supported replicate. The evaluator checks the identity against saved estimator errors.

In the combined outcome-dependent main scenario, the averaged terms are +5.605 and -63.074 minutes, summing to -57.469. The raked error differs from the post-stratified error by about -0.042 minutes. Removing the positive composition offset exposes the larger negative standardized error. This is a descriptive decomposition, not a causal attribution to age or an assertion that calibration always worsens outcome-dependent selection.

The equal-weight estimator's smaller absolute error in this scenario is configuration-specific cancellation. We do not attribute it solely to weekend diaries without a separate decomposition. The added outcome-only scenario shows adjustment can instead reduce absolute bias while leaving considerable residual bias.

Kish effective n = (sum w)^2 / sum(w^2). The unequal-weight approximation is n / effective_n = 1 + CV(w)^2, using population-denominator weight variance. These are weight-only proxies. They are not actual variance ratios for every outcome and do not account for all original survey-design features.

The first replicate is selected in advance for illustrative weight-distribution plots. Aggregate diagnostics and every replicate are also supplied. No confidence-interval coverage, weighting cap or imputation claim is made.

## What was improved over a minimal demonstration

- Keeps original survey weights instead of treating all ATUS rows as equally representative.
- Includes a uniform-response control and a simulation-only oracle.
- Uses paired respondent samples across methods and two media-use outcomes.
- Reports Monte Carlo precision and complete failure accounting.
- Retains an outcome-dependent scenario in which adjustment worsens bias.
- Links results to source, input and configuration hashes.

## Statistical references

- BLS ATUS user guide: https://www.bls.gov/tus/atususersguide.pdf
- Statistics Canada, calibration weighting: https://www150.statcan.gc.ca/n1/pub/12-001-x/2021002/article/00003/02-eng.htm
- Statistics Canada, distinction between raking and logistic-response calibration: https://www150.statcan.gc.ca/n1/pub/12-001-x/2015001/article/14172/02-eng.htm
- Statistics Canada, unequal-weight design-effect discussion: https://www150.statcan.gc.ca/n1/pub/12-001-x/2015002/article/14236/02-eng.htm
- Statistics Canada, imputation and its uncertainty: https://www150.statcan.gc.ca/n1/pub/12-539-x/2009001/imputation-eng.htm

