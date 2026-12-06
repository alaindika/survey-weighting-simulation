"""Verified public ATUS input, explicit cohort filters, fixed weighted benchmark."""

import hashlib
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd

SOURCE_URL = "https://www.bls.gov/tus/datafiles/atussum-2024.zip"
ARCHIVE_SHA256 = "25e070308c103946b7e1f7368526ca494373e35034f75cbdfa8c21c82cafd4e2"
DATA_MEMBER = "atussum_2024.dat"
FIELDS = ["TUCASEID", "TEAGE", "TESEX", "TUDIARYDAY", "TUFINLWGT", "t120303", "t120304"]


def download_data(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    request = Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=60) as response:
        archive = response.read()
    digest = hashlib.sha256(archive).hexdigest()
    if digest != ARCHIVE_SHA256:
        raise ValueError(f"Source archive checksum changed: {digest}. Review before using.")
    with ZipFile(io.BytesIO(archive)) as source:
        content = source.read(DATA_MEMBER)
    path = destination / DATA_MEMBER
    path.write_bytes(content)
    return path


def prepare_data(raw):
    """Keep eligible adult records; report every exclusion by first failing rule."""
    if not set(FIELDS).issubset(raw.columns):
        raise ValueError(f"Missing columns: {sorted(set(FIELDS) - set(raw.columns))}")
    frame = raw[FIELDS].copy()
    if frame["TUCASEID"].isna().any() or frame["TUCASEID"].duplicated().any():
        raise ValueError("Respondent IDs must be present and unique.")
    for name in FIELDS[1:]:
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
    counts = {"raw_rows": len(frame)}
    rules = [
        ("age_missing_or_invalid", np.isfinite(frame.TEAGE) & frame.TEAGE.between(15, 85) & (frame.TEAGE % 1 == 0)),
        ("under_18", frame.TEAGE >= 18),
        ("sex_missing_or_invalid", frame.TESEX.isin([1, 2])),
        ("diary_day_missing_or_invalid", frame.TUDIARYDAY.isin(range(1, 8))),
        ("weight_missing_or_invalid", np.isfinite(frame.TUFINLWGT) & (frame.TUFINLWGT > 0)),
        ("tv_minutes_missing_or_invalid", np.isfinite(frame[["t120303", "t120304"]]).all(axis=1) & frame[["t120303", "t120304"]].ge(0).all(axis=1) & frame[["t120303", "t120304"]].le(1440).all(axis=1) & (frame.t120303 + frame.t120304 <= 1440)),
    ]
    retained = np.ones(len(frame), dtype=bool)
    for label, valid in rules:
        valid = np.asarray(valid, dtype=bool)
        counts[label] = int((retained & ~valid).sum())
        retained &= valid
    frame = frame.loc[retained].copy().reset_index(drop=True)
    if frame.empty:
        raise ValueError("No eligible adult records remain.")
    frame["age_group"] = np.searchsorted([35, 55, 65], frame.TEAGE, side="right")
    frame["sex_group"] = frame.TESEX.astype(int) - 1
    frame["weekend"] = frame.TUDIARYDAY.isin([1, 7]).astype(int)
    frame["joint_cell"] = frame.age_group * 4 + frame.sex_group * 2 + frame.weekend
    frame["tv_movie_minutes"] = frame.t120303 + frame.t120304
    frame["any_viewing"] = (frame.tv_movie_minutes > 0).astype(int)
    frame["base_weight"] = frame.TUFINLWGT / frame.TUFINLWGT.sum()
    counts["eligible_adult_rows"] = len(frame)
    counts["zero_viewing_rows_retained"] = int((frame.tv_movie_minutes == 0).sum())
    excluded = sum(counts[label] for label, _ in rules)
    if excluded + len(frame) != counts["raw_rows"]:
        raise AssertionError("Data accounting failed.")
    return frame, counts


def load_data(path):
    return prepare_data(pd.read_csv(path, dtype={"TUCASEID": str}))


def targets_for(frame):
    weights = frame.base_weight.to_numpy()
    return {
        "age_group": np.bincount(frame.age_group, weights=weights, minlength=4),
        "sex_group": np.bincount(frame.sex_group, weights=weights, minlength=2),
        "weekend": np.bincount(frame.weekend, weights=weights, minlength=2),
        "joint_cell": np.bincount(frame.joint_cell, weights=weights, minlength=16),
    }


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")

