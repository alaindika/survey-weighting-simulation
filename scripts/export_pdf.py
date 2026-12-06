"""Optional two-page portfolio brief. Requires: pip install '.[pdf]'."""

import json
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
# Embed actual font files; do not rely on a PDF viewer's standard-font substitute.
font_candidates = [Path("/usr/share/fonts/truetype/dejavu"),
                   Path("C:/Windows/Fonts"), Path("/Library/Fonts")]
normal = next((folder / name for folder in font_candidates for name in ["DejaVuSans.ttf", "arial.ttf", "Arial.ttf"] if (folder / name).exists()), None)
bold = next((folder / name for folder in font_candidates for name in ["DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"] if (folder / name).exists()), None)
if normal is None or bold is None:
    raise RuntimeError("Install DejaVu Sans or set font_candidates to a folder containing Arial regular and bold.")
pdfmetrics.registerFont(TTFont("Body", str(normal)))
pdfmetrics.registerFont(TTFont("BodyBold", str(bold)))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold", italic="Body", boldItalic="BodyBold")
manifest = json.loads((REPORTS / "run_manifest.json").read_text())
summary = pd.read_csv(REPORTS / "summary.csv")
parts = pd.read_csv(REPORTS / "error_decomposition.csv")
parts_c = parts[(parts.scenario == "outcome_dependent") & (parts.outcome == "tv_movie_minutes")]
sensitivity = pd.read_csv(REPORTS / "sensitivity_outcome_only/summary.csv")
contrasts = pd.read_csv(REPORTS / "paired_rmse_contrasts.csv")
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="MainTitle", fontName="BodyBold", fontSize=22, leading=27, textColor=colors.HexColor("#14324b"), spaceAfter=12))
styles.add(ParagraphStyle(name="Deck", fontName="Body", fontSize=10.5, leading=15, textColor=colors.HexColor("#506375"), spaceAfter=12))
styles.add(ParagraphStyle(name="Text", fontName="Body", fontSize=9, leading=13, spaceAfter=8))
styles.add(ParagraphStyle(name="SmallText", fontName="Body", fontSize=7.7, leading=10.5, textColor=colors.HexColor("#506375"), spaceAfter=6))
styles.add(ParagraphStyle(name="SectionTitle", fontName="BodyBold", fontSize=11.5, leading=15, textColor=colors.HexColor("#007e72"), spaceBefore=10, spaceAfter=8))
story = []
def para(text, style="Text"):
    story.append(Paragraph(text, styles[style]))

def styled_table(rows, widths):
    wrapped = [[Paragraph(str(cell), styles["SmallText"]) for cell in row] for row in rows]
    table = Table(wrapped, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e7eef4")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f6f8fa")]),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 8), ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LINEBELOW", (0,0), (-1,0), .6, colors.HexColor("#c4d3df")),
    ]))
    story.append(table)
    story.append(Spacer(1, 8))

para("Survey Weighting Simulation", "MainTitle")
para("When demographic adjustment can help media-use estimates, and when it can make them worse.", "Deck")
para("Alain Dika | Independent statistical project | December 2026", "SmallText")
styled_table([
    ["Public data", "Experiment", "Validation"],
    ["ATUS 2024<br/>7,509 eligible adults", "3 main + 1 sensitivity<br/>1,000 repetitions each", "60 local tests passed<br/>20,000 estimator fits"],
], [2.25*inch, 2.25*inch, 2.2*inch])
para("The question", "SectionTitle")
para("Can post-stratification and raking recover average daily TV/movie time when respondents are missing unevenly? The study compares five estimators against a fixed, original-weighted ATUS benchmark.")
para("The demographic scenario is a favourable constructed control: response depends only on available weighting variables. Its success does not establish how real nonresponse behaves.", "SmallText")
para("What the run found", "SectionTitle")
para("<b>Demographic nonresponse:</b> raking reduced mean bias from <b>+17.24 to -0.18 minutes</b>. <b>Outcome-dependent nonresponse:</b> adjustment increased absolute bias from <b>57.47 to 63.12 minutes</b>, despite matching the demographic margins.")
story.append(Image(str(REPORTS / "figures/viewing_bias.png"), width=6.7*inch, height=2.37*inch))
para("Matching demographic totals is a useful implementation check. It does not, by itself, validate an outcome estimate.", "Deck")
para("Why the estimate worsened", "SectionTitle")
para(f"An exact descriptive identity separates the original error into a <b>{parts_c.composition_contrast.mean():+.3f}-minute composition contrast</b> and <b>{parts_c.post_stratified_error.mean():+.3f} minutes of standardized within-cell error</b>. Adjustment removes the positive offset. This is a descriptive identity, not a causal attribution to age.")
para("Benchmark: 158.7284 minutes in a fixed weighted survey file, not true national population data. The response models are simulation assumptions. No Canadian audience estimate or original survey uncertainty is claimed.", "SmallText")
story.append(PageBreak())
para("Methods, checks and limits", "MainTitle")
para("Transparent assumptions and reproducible results", "Deck")
styled_table([
    ["Estimator", "Information supplied"],
    ["Equal-weight mean", "Ignores original ATUS weights; a naive comparator."],
    ["Original-weight mean", "Retains original final weights; no new response adjustment."],
    ["Post-stratification", "Original weights plus joint age x sex x weekday/weekend totals."],
    ["Raking", "Original weights plus separate age, sex and day-type margins."],
    ["Oracle", "Known simulated response probabilities; unavailable in ordinary survey work."],
], [1.6*inch, 5.1*inch])
para("Recorded results for mean duration", "SectionTitle")
rows = [["Response mechanism", "Original bias", "Raked bias", "Original RMSE", "Raked RMSE"]]
for scenario, label in [("uniform", "Uniform"), ("demographic", "Demographic"), ("outcome_dependent", "Outcome-dependent")]:
    a = summary[(summary.scenario == scenario) & (summary.method == "original_weight") & (summary.outcome == "tv_movie_minutes")].iloc[0]
    b = summary[(summary.scenario == scenario) & (summary.method == "raked") & (summary.outcome == "tv_movie_minutes")].iloc[0]
    rows.append([label, f"{a.bias:+.3f}", f"{b.bias:+.3f}", f"{a.rmse:.3f}", f"{b.rmse:.3f}"])
sa = sensitivity[(sensitivity.method == "original_weight") & (sensitivity.outcome == "tv_movie_minutes")].iloc[0]
sb = sensitivity[(sensitivity.method == "raked") & (sensitivity.outcome == "tv_movie_minutes")].iloc[0]
rows.append(["Outcome-only sensitivity", f"{sa.bias:+.3f}", f"{sb.bias:+.3f}", f"{sa.rmse:.3f}", f"{sb.rmse:.3f}"])
styled_table(rows, [2.0*inch, 1.175*inch, 1.175*inch, 1.175*inch, 1.175*inch])
paired = contrasts[(contrasts.scenario == "uniform") & (contrasts.outcome == "tv_movie_minutes") & (contrasts.method == "raked")].iloc[0]
para(f"Bias and RMSE are in minutes. Uniform-response raked-minus-original RMSE: {paired.rmse_difference:+.4f} minutes, paired Monte Carlo SE {paired.paired_mcse:.4f}. Delta-approximation RMSE MCSEs and all results are in the CSVs.", "SmallText")
para("The outcome-only sensitivity removes demographic response effects. It reduced absolute bias but left substantial residual bias. Only one viewing-time coefficient is tested. Equal weighting's smaller error in another scenario is configuration-specific cancellation, not evidence to discard survey weights.", "SmallText")
para("Validation", "SectionTitle")
para("60 tests cover hand-calculated weights, logistic probabilities, clipping, oracle adjustments, decomposition identities, RMSE uncertainty, failures and reproducibility. All 20,000 fits succeeded. Raking matched all margins within 1e-8 relative tolerance.")
para("Limits that matter", "SectionTitle")
para("Post-stratification uses richer joint information than raking. Kish effective sample size is a weight-only diagnostic, not a full design effect. No national variance estimation, imputation, trimming, panel modelling or production deployment is claimed.")
para("Reproduce and inspect", "SectionTitle")
para("Source, configuration, all results, provenance hashes and a CI workflow are supplied. Hosted CI success is not claimed until publication. Implementation used AI-assisted coding.")
para("Data source: U.S. Bureau of Labor Statistics, ATUS 2024 activity-summary file.<br/>https://www.bls.gov/tus/data/datafiles-2024.htm", "SmallText")

def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Body", 7.5)
    canvas.setFillColor(colors.HexColor("#506375"))
    canvas.drawString(0.65*inch, 0.35*inch, "Alain Dika | Survey Weighting Simulation | Fixed ATUS benchmark study")
    canvas.drawRightString(7.85*inch, 0.35*inch, str(doc.page))
    canvas.restoreState()

destination = REPORTS / "Survey_Weighting_Results_Brief.pdf"
document = SimpleDocTemplate(str(destination), pagesize=(8.5*inch, 11*inch),
    rightMargin=.65*inch, leftMargin=.65*inch, topMargin=.55*inch, bottomMargin=.6*inch,
    title="Survey Weighting Simulation: Results and Methods", author="Alain Dika")
document.build(story, onFirstPage=footer, onLaterPages=footer)
print(destination)

