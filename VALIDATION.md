# Validation record

Recorded December 6, 2026.

## Completed

- Public source archive downloaded and verified against its declared SHA-256.
- Adult-cohort accounting checked: 7,669 source records = 160 under-18 exclusions + 7,509 eligible adults. Zero-minute records retained.
- Local automated suite: **60 passed**, without warnings, under Python 3.12.
- Full experiment: three scenarios x 1,000 response repetitions x five estimators x two outcomes = **30,000 outcome-result rows**, representing 15,000 fits.
- Separate outcome-only sensitivity: 1,000 repetitions, 5,000 fits and 10,000 outcome rows. Total recorded fits: 20,000; total outcome rows: 40,000.
- No fit failures in this recorded experiment. Failure paths are exercised in the tests.
- Configured calibration checks: maximum relative raking margin error <=1e-8; joint targets checked for post-stratification.
- Separate saved-artifact audits: 214 checks on the main run and 87 on the outcome-only sensitivity passed. These include the exact decomposition and RMSE uncertainty arithmetic. They are consistency checks, not independent human statistical review.
- A fresh official BLS archive was downloaded and verified again. Its extracted data matched the experiment input SHA-256: `c18d70eb91ed95d4f6afebfc3c2d4c7b18302eac1ff0e5aab0436bd5979fa26a`.
- Package built and installed into a separate virtual environment; command-line entry point checked outside the source directory.
- After publication, GitHub Actions ran the automated suite successfully: [60 tests passed on Python 3.12](https://github.com/alaindika/survey-weighting-simulation/actions/runs/47717180493). That hosted run did not rerun the full ATUS experiment or download the input data.

## Scope of checks

Tests cover hand-calculated means and weights, equal-weight effective size, scale and record-order invariance, missing support, incompatible margins, explicit nonconvergence, invalid inputs, reproducible random streams, input accounting, outcome-independent weighting, and end-to-end result reproducibility on synthetic fixtures.

Full numerical results are in `reports/summary.csv`. Every attempt is in `reports/replicates.csv`. Run metadata and source hashes are in `reports/run_manifest.json`.

## Not claimed

The suite is not a statistical proof of real-world population validity. The recorded hosted CI pass covers the automated suite, not a new execution of the full ATUS experiment. No independent human statistical review, production performance, original ATUS variance estimation, imputation validation or Numeris endorsement is claimed.

