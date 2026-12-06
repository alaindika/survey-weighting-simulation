"""Generate figures and a self-contained, readable brief from recorded results."""

import base64
from html import escape
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

LABELS = {
    "equal_weight": "Equal weights", "original_weight": "Original weights",
    "post_stratified": "Post-stratified", "raked": "Raked", "oracle": "Oracle",
}
COLORS = ["#b1bbc5", "#66778b", "#326eac", "#008577", "#a06b10"]
SCENARIOS = {"uniform": "A. Uniform response", "demographic": "B. Demographic response",
             "outcome_dependent": "C. Outcome-dependent response"}


def make_report(directory):
    directory = Path(directory)
    summary = pd.read_csv(directory / "summary.csv")
    manifest = json.loads((directory / "run_manifest.json").read_text())
    config = json.loads((directory / "config.json").read_text())
    snapshot = pd.read_csv(directory / "weight_snapshot.csv")
    figures = directory / "figures"
    figures.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "savefig.facecolor": "white"})
    names = config["scenarios"]
    for outcome, scale, unit, filename in [
        ("tv_movie_minutes", 1, "minutes", "viewing_bias"),
        ("any_viewing", 100, "percentage points", "participation_bias"),
    ]:
        fig, axes = plt.subplots(1, len(names), figsize=(13, 4.6), squeeze=False)
        all_values = summary.loc[summary.outcome == outcome, "bias"].to_numpy() * scale
        common_spread = max(np.ptp(all_values), 1)
        common_limits = (min(0, all_values.min()) - common_spread * 0.15,
                         max(0, all_values.max()) + common_spread * 0.15)
        for ax, scenario in zip(axes[0], names):
            subset = summary[(summary.scenario == scenario) & (summary.outcome == outcome)].set_index("method").loc[list(LABELS)]
            positions = np.arange(len(LABELS))
            bars = ax.barh(positions, subset.bias.to_numpy() * scale, color=COLORS, height=0.65)
            ax.set_yticks(positions, list(LABELS.values()))
            ax.invert_yaxis()
            ax.axvline(0, color="#132b42", linewidth=0.8)
            ax.grid(axis="x", alpha=0.15)
            ax.set_axisbelow(True)
            ax.set_title(SCENARIOS[scenario].rsplit(" ", 1)[0] + "\nresponse", loc="left", pad=14)
            ax.set_xlabel(f"Mean error ({unit})")
            values = subset.bias.to_numpy() * scale
            spread = common_spread
            ax.set_xlim(*common_limits)
            for bar, value in zip(bars, values):
                inside = abs(value) > spread * 0.2
                offset = spread * 0.025
                x = value - np.sign(value) * offset if inside else value + offset
                alignment = ("right" if value >= 0 else "left") if inside else "left"
                ax.text(x,
                        bar.get_y() + bar.get_height() / 2, f"{value:+.2f}",
                        va="center", ha=alignment, color="white" if inside else "#183047", fontsize=9)
        label = "TV/movie duration" if outcome == "tv_movie_minutes" else "Any TV/movie viewing"
        fig.suptitle(f"{label}: weighting helps under some response mechanisms", x=0.02, ha="left", fontsize=15, fontweight="bold")
        fig.text(0.02, 0.02, f"{config['repetitions']:,} repeated response samples per scenario. Errors are relative to a fixed weighted ATUS benchmark, not national population truth.", fontsize=8, color="#536171")
        fig.tight_layout(rect=[0, 0.06, 1, 0.9])
        fig.savefig(figures / f"{filename}.png", dpi=180)
        fig.savefig(figures / f"{filename}.pdf")
        plt.close(fig)
    fig, axes = plt.subplots(1, len(names), figsize=(13, 4.3), squeeze=False)
    for ax, scenario in zip(axes[0], names):
        group = snapshot[snapshot.scenario == scenario]
        bins = np.geomspace(max(group.weight_relative_to_mean.min() * 0.9, 1e-6), group.weight_relative_to_mean.max() * 1.1, 35)
        for method, color in [("original_weight", COLORS[1]), ("post_stratified", COLORS[2]), ("raked", COLORS[3])]:
            values = group.loc[group.method == method, "weight_relative_to_mean"]
            ax.hist(values, bins=bins, weights=np.ones(len(values)) / len(values), histtype="step", linewidth=1.8, label=LABELS[method], color=color)
        ax.set_xscale("log")
        ax.set_title(SCENARIOS[scenario].rsplit(" ", 1)[0] + "\nresponse", loc="left")
        ax.set_xlabel("Weight / mean weight (log scale)")
        ax.set_ylabel("Share of respondents in bin")
        ax.grid(alpha=0.15)
    axes[0, -1].legend(frameon=False, fontsize=8)
    fig.suptitle("Weight stability: first replicate, selected before results", x=0.02, ha="left", fontsize=15, fontweight="bold")
    fig.text(0.02, 0.02, "These illustrative distributions are not aggregate precision estimates. All-replicate diagnostics are in summary.csv.", fontsize=8, color="#536171")
    fig.tight_layout(rect=[0, 0.06, 1, 0.9])
    fig.savefig(figures / "weight_distributions.png", dpi=180)
    fig.savefig(figures / "weight_distributions.pdf")
    plt.close(fig)

    means = summary[summary.outcome == "tv_movie_minutes"].copy()
    def get(scenario, method):
        return means[(means.scenario == scenario) & (means.method == method)].iloc[0]
    original_b, raked_b, raked_c = get("demographic", "original_weight"), get("demographic", "raked"), get("outcome_dependent", "raked")
    decomposition = pd.read_csv(directory / "error_decomposition.csv")
    parts = decomposition[(decomposition.scenario == "outcome_dependent") &
                          (decomposition.outcome == "tv_movie_minutes") &
                          (decomposition.status == "ok")]
    within = parts.post_stratified_error.mean()
    composition = parts.composition_contrast.mean()
    decomposition_text = (
        f"An exact descriptive post-stratification identity gives {composition:+.3f} minutes of respondent-composition contrast "
        f"and {within:+.3f} minutes of benchmark-standardized within-cell error, summing to "
        f"{composition + within:+.3f} minutes of original-weight bias. Reweighting removes this positive offset while leaving "
        f"the larger negative within-cell error. Raking differs from the post-stratified error by {raked_c.bias - within:+.3f} minutes. "
        "This is a descriptive identity using respondent cell means, not a causal attribution to age or a proof that every demographic adjustment behaves this way."
    )
    favourable_text = (
        "The demographic-response scenario is favourable by construction: response depends only on the available calibration controls. "
        "It is a positive check under a stated mechanism, not evidence that real nonresponse is explained by those controls. "
        "An additive logistic response model does not guarantee that marginal raking is exactly unbiased."
    )
    sensitivity_path = directory / "sensitivity_outcome_only" / "summary.csv"
    sensitivity_text = "The optional outcome-only sensitivity run has not been generated."
    if sensitivity_path.exists():
        sensitivity = pd.read_csv(sensitivity_path)
        sensitivity = sensitivity[sensitivity.outcome == "tv_movie_minutes"].set_index("method")
        so, sr = sensitivity.loc["original_weight"], sensitivity.loc["raked"]
        direction = "reduced" if abs(sr.bias) < abs(so.bias) else "increased"
        sensitivity_text = (
            f"With the same viewing-time coefficient and zero demographic response effects, original-weight bias was {so.bias:+.3f} "
            f"and raked bias was {sr.bias:+.3f} minutes: raking {direction} absolute bias in this sensitivity run. "
            "The direction is measured, not assumed in advance. Only one outcome-dependence coefficient is tested; this is not a broad robustness study."
        )
    table_rows = []
    for scenario in names:
        for method in LABELS:
            row = get(scenario, method)
            table_rows.append({"Scenario": SCENARIOS[scenario], "Method": LABELS[method],
                "Bias, min": f"{row.bias:+.3f}", "Bias MCSE": f"{row.bias_mcse:.3f}",
                "RMSE, min": f"{row.rmse:.3f}", "RMSE MCSE": f"{row.rmse_mcse:.3f}", "Failed runs": int(row.failures)})
    table = pd.DataFrame(table_rows)
    header = " | ".join(table.columns)
    md_table = "| " + header + " |\n| " + " | ".join(["---"] * len(table.columns)) + " |\n"
    md_table += "\n".join("| " + " | ".join(map(str, row)) + " |" for row in table.itertuples(index=False, name=None))
    total_failures = int(summary.failures.sum() / len(manifest["benchmark"]))
    outcome_text = (
        f"In the demographic-response scenario, original-weight bias was {original_b.bias:+.2f} minutes; "
        f"raking bias was {raked_b.bias:+.2f} minutes in this favourable constructed case. "
        f"Under outcome-dependent response, original-weight bias was {get('outcome_dependent', 'original_weight').bias:+.2f} minutes "
        f"and raking bias was {raked_c.bias:+.2f} minutes: adjustment increased absolute bias despite matching the demographic margins."
    )
    scope = (
        "This study conditions on one fixed, original-weighted ATUS file. Simulated response mechanisms are experiment assumptions. "
        "The benchmark is not true national population data. Post-stratification receives joint totals while raking receives separate margins. "
        "Kish diagnostics capture unequal weights only. Monte Carlo standard errors describe simulation precision, not national survey uncertainty. "
        "The oracle uses response probabilities unavailable in ordinary survey work. No imputation, trimming, panel modelling or production deployment is claimed."
    )
    note = f"""# Results: Survey Weighting Simulation

## Question
Can demographic weight adjustment recover TV/movie estimates after additional nonresponse?

## Study snapshot
- Source: BLS ATUS 2024 activity summary, checksum-verified.
- Eligible adult records: {manifest['eligible_records']:,}.
- Fixed weighted benchmark: {manifest['benchmark']['tv_movie_minutes']:.4f} TV/movie minutes; {manifest['benchmark']['any_viewing'] * 100:.4f}% reporting any viewing.
- {config['repetitions']:,} repetitions per scenario, five estimators, two outcomes.
- Failed estimator fits: {total_failures:,}. Failures are retained in the output ledger.

## Main finding
{outcome_text}

## Mean-duration results
{md_table}

## Why the outcome-dependent adjustment worsened the estimate
{decomposition_text}

## Positive-control interpretation
{favourable_text}

## Outcome-only sensitivity
{sensitivity_text}

## Monte Carlo precision and naive comparisons
RMSE MCSE uses a first-order delta approximation. `paired_rmse_contrasts.csv` reports differences against the original-weight method and accounts for paired-replicate covariance. These quantities describe simulation precision, not national survey uncertainty.

Equal weighting's smaller error in the outcome-dependent case reflects fortuitous error cancellation in this configuration, not evidence that original survey weights should be ignored. A weekend-only attribution has not been established.

## Interpretation limits
{scope}

## Files
`replicates.csv` contains every attempt. `summary.csv` includes both outcomes and weight diagnostics. `run_manifest.json` records input, configuration and source hashes. `benchmark_targets.csv` records all supplied calibration totals. `weight_snapshot.csv` contains the prespecified first replicate.

## Source
https://www.bls.gov/tus/data/datafiles-2024.htm
"""
    (directory / "RESULTS.md").write_text(note, encoding="utf-8")
    def embedded(name):
        return "data:image/png;base64," + base64.b64encode((figures / name).read_bytes()).decode()
    cards = [
        (f"{manifest['eligible_records']:,}", "eligible adult records"),
        (f"{config['repetitions']:,}", "repetitions per scenario"),
        (f"{manifest['benchmark']['tv_movie_minutes']:.2f} min", "fixed benchmark mean"),
        (str(total_failures), "failed estimator fits"),
    ]
    card_html = "".join(f"<div class='card'><strong>{escape(value)}</strong><span>{escape(label)}</span></div>" for value, label in cards)
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Survey Weighting Simulation | Alain Dika</title>
<style>body{{margin:0;background:#f2f5f8;color:#183047;font:16px/1.65 system-ui,sans-serif}}main{{max-width:1120px;margin:auto;padding:42px 24px}}header{{background:#132e49;color:white;padding:36px;border-radius:12px}}h1{{font-size:35px;line-height:1.2;margin:12px 0}}h2{{margin-top:34px}}.eyebrow{{color:#88d9cf;letter-spacing:.09em;font-size:13px;text-transform:uppercase}}.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:22px 0}}.card{{background:white;padding:20px;border:1px solid #dce5ec;border-radius:10px}}.card strong{{display:block;font-size:27px;color:#007c70}}.card span{{font-size:13px;color:#536575}}section{{background:white;padding:24px 28px;margin:20px 0;border-radius:10px}}img{{width:100%;height:auto}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{padding:9px;text-align:left;border-bottom:1px solid #dce5ec}}th{{background:#eaf0f5}}.note{{border-left:4px solid #008577;padding-left:18px}}footer{{font-size:13px;color:#536575}}@media(max-width:720px){{.cards{{grid-template-columns:repeat(2,1fr)}}h1{{font-size:28px}}section{{padding:18px}}.scroll{{overflow:auto}}}}@media print{{body{{background:white}}main{{padding:0}}section{{break-inside:avoid}}}}</style>
<main><header><div class="eyebrow">Alain Dika | Independent statistical project</div><h1>When demographic weighting helps.<br>And what it cannot establish.</h1><p>A reproducible nonresponse experiment using public American Time Use Survey media-use data.</p></header>
<div class="cards">{card_html}</div>
<section><h2>Main finding</h2><p>{escape(outcome_text)}</p><p class="note">These are measured simulation results, not an estimate of Numeris performance or a claim about Canadian audiences.</p></section>
<section><h2>Daily TV/movie duration</h2><img alt="Bias of five estimators under three simulated response mechanisms" src="{embedded('viewing_bias.png')}"></section>
<section><h2>Participation: did the person report any viewing?</h2><img alt="Bias in the estimated share reporting any TV or movie viewing" src="{embedded('participation_bias.png')}"></section>
<section><h2>Weight stability</h2><img alt="Original and adjusted weight distributions in the prespecified first replicate" src="{embedded('weight_distributions.png')}"></section>
<section><h2>Mean-duration results</h2><div class="scroll">{table.to_html(index=False, border=0)}</div><p>MCSE is the Monte Carlo standard error of the estimated bias. It is not a confidence interval for the original population.</p></section>
<section><h2>Why the estimate worsened</h2><p>{escape(decomposition_text)}</p></section>
<section><h2>A favourable control and an additional sensitivity</h2><p>{escape(favourable_text)}</p><p>{escape(sensitivity_text)}</p></section>
<section><h2>What the experiment does and does not show</h2><p>{escape(scope)}</p><p>RMSE Monte Carlo standard errors use a delta approximation. Paired RMSE contrasts are supplied separately. Equal weighting's smaller error in one scenario is not a reason to discard original survey weights. Full methods, tests, source attribution and reproduction commands are supplied with the project.</p></section>
<footer>Data: U.S. Bureau of Labor Statistics, ATUS 2024. Fixed benchmark study of additional simulated nonresponse. Implementation used AI-assisted coding; source and results are inspectable. No affiliation with BLS or Numeris.</footer></main></html>"""
    (directory / "brief.html").write_text(html, encoding="utf-8")
    print(outcome_text)
    print(f"Wrote {directory / 'brief.html'} and {directory / 'RESULTS.md'}")

