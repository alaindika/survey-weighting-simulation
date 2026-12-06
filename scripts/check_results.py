"""Arithmetic consistency audit of saved results; does not call the estimators."""

import hashlib
import json
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input", default=str(ROOT / "reports"))
reports = Path(parser.parse_args().input)
config = json.loads((reports / "config.json").read_text())
manifest = json.loads((reports / "run_manifest.json").read_text())
results = pd.read_csv(reports / "replicates.csv")
summary = pd.read_csv(reports / "summary.csv")
checks = []

def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append(name)

expected = len(config["scenarios"]) * config["repetitions"] * 5 * 2
check("complete outcome ledger", len(results) == expected)
check("unique result keys", not results.duplicated(["scenario", "replicate", "method", "outcome"]).any())
check("paired response counts", results.groupby(["scenario", "replicate"]).response_n.nunique().eq(1).all())
check("status has no unknown values", results.status.isin(["ok", "failed"]).all())
check("recorded run has no failures", results.status.eq("ok").all())
check("error arithmetic", np.allclose(results.error, results.estimate - results.benchmark, rtol=1e-10, atol=1e-8))

for keys, group in results.groupby(["scenario", "method", "outcome"]):
    row = summary[(summary.scenario == keys[0]) & (summary.method == keys[1]) & (summary.outcome == keys[2])].iloc[0]
    errors = group.error.to_numpy()
    check(f"repetition count {keys}", len(group) == config["repetitions"])
    check(f"bias arithmetic {keys}", np.isclose(row.bias, np.mean(errors), rtol=1e-10, atol=1e-8))
    check(f"RMSE arithmetic {keys}", np.isclose(row.rmse, np.sqrt(np.mean(errors**2)), rtol=1e-10, atol=1e-8))
    check(f"MCSE arithmetic {keys}", np.isclose(row.bias_mcse, np.std(errors, ddof=1) / np.sqrt(len(errors)), rtol=1e-10, atol=1e-8))
    rmse = np.sqrt(np.mean(errors**2))
    expected_mcse = np.std(errors**2, ddof=1) / (2 * rmse * np.sqrt(len(errors))) if rmse else 0
    check(f"RMSE MCSE arithmetic {keys}", np.isclose(row.rmse_mcse, expected_mcse, rtol=1e-10, atol=1e-8))

check("raking tolerance", (results.loc[results.method == "raked", "marginal_error"] <= config["raking_tolerance"] * (1 + 1e-10)).all())
check("post-stratification target totals", (results.loc[results.method == "post_stratified", "joint_error"] < 1e-12).all())

if "uniform" in config["scenarios"]:
    uniform = results[results.scenario == "uniform"]
    left = uniform[uniform.method == "original_weight"].sort_values(["replicate", "outcome"])
    right = uniform[uniform.method == "oracle"].sort_values(["replicate", "outcome"])
    check("uniform oracle equals original-weight ratio", np.allclose(left.estimate, right.estimate, rtol=1e-11, atol=1e-9))

parts = pd.read_csv(reports / "error_decomposition.csv")
check("complete decomposition ledger", len(parts) == len(config["scenarios"]) * config["repetitions"] * 2)
check("successful decomposition", parts.status.eq("ok").all())
check("descriptive decomposition identity", np.allclose(parts.original_error, parts.post_stratified_error + parts.composition_contrast, atol=1e-8))
check("decomposition numerical residual", np.max(np.abs(parts.identity_residual)) < 1e-9)
for method, column in [("original_weight", "original_error"), ("post_stratified", "post_stratified_error")]:
    merged = parts.merge(results[results.method == method], on=["scenario", "replicate", "outcome"], validate="one_to_one")
    check(f"decomposition agrees with {method} error", np.allclose(merged[column], merged.error, atol=1e-8))

contrasts = pd.read_csv(reports / "paired_rmse_contrasts.csv")
for row in contrasts.itertuples():
    group = results[(results.scenario == row.scenario) & (results.outcome == row.outcome)]
    pivot = group.pivot(index="replicate", columns="method", values="error")
    a, b = pivot[row.method].to_numpy(), pivot.original_weight.to_numpy()
    ra, rb = np.sqrt(np.mean(a**2)), np.sqrt(np.mean(b**2))
    influence = (a**2 - ra**2) / (2 * ra) - (b**2 - rb**2) / (2 * rb)
    key = f"{row.scenario}/{row.outcome}/{row.method}"
    check(f"paired RMSE contrast {key}", np.isclose(row.rmse_difference, ra - rb, atol=1e-8))
    check(f"paired RMSE MCSE {key}", np.isclose(row.paired_mcse, np.std(influence, ddof=1) / np.sqrt(len(a)), atol=1e-8))

snapshot = pd.read_csv(reports / "weight_snapshot.csv")
for (scenario, method), group in snapshot.groupby(["scenario", "method"]):
    weights = group.weight_relative_to_mean.to_numpy()
    independent_ess = weights.sum() ** 2 / np.dot(weights, weights)
    row = results[(results.scenario == scenario) & (results.method == method) & (results.replicate == 0)].iloc[0]
    check(f"snapshot Kish identity {scenario}/{method}", np.isclose(independent_ess, row.kish_effective_n, rtol=1e-10))

for name, expected_hash in manifest["source_sha256"].items():
    actual = hashlib.sha256((ROOT / "src/survey_weighting" / name).read_bytes()).hexdigest()
    check(f"source hash {name}", actual == expected_hash)
actual_config_hash = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
check("configuration hash", actual_config_hash == manifest["configuration_sha256"])
raw = ROOT / "data/raw/atussum_2024.dat"
not_checked = []
if raw.exists():
    check("raw input hash", hashlib.sha256(raw.read_bytes()).hexdigest() == manifest["input_sha256"])
else:
    not_checked.append("Raw input hash: download the source file before checking this item.")

receipt = {"status": "passed", "checks": len(checks), "scope": "Saved-result arithmetic, completeness, decomposition, Monte Carlo uncertainty and provenance checks; not independent human review.", "not_checked": not_checked, "check_names": checks}
(reports / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(f"{len(checks)} saved-artifact consistency checks passed.")

