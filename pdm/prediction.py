"""Score validated uploads: raw logs -> features -> saved model -> risk levels."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import config as C
from .features import build_features
from .model import ModelBundle, score
from .risk import categorize
from .validation import Issue, UploadSet


@dataclass
class PredictionResult:
    rows: pd.DataFrame          # every scored 3-hour block
    latest: pd.DataFrame        # most recent block per machine
    variant: str
    thresholds: dict
    issues: list[Issue] = field(default_factory=list)


def predict_upload(upload: UploadSet, bundle: ModelBundle) -> PredictionResult:
    if not upload.ok:
        raise ValueError("Upload has errors; fix them before predicting.")
    issues: list[Issue] = []
    if upload.mode == "features":
        feats = upload.tables["features"].copy()
        if "datetime" not in feats.columns:
            feats["datetime"] = pd.NaT
            issues.append(Issue("info", "", "No datetime column: the last row of each machine is treated as latest."))
    else:
        t = upload.tables
        before = t["telemetry"]["machineID"].nunique()
        feats = build_features(t["telemetry"], t.get("errors"), t["maintenance"], t["machines"])
        lost = before - feats["machineID"].nunique()
        if lost:
            issues.append(Issue("warning", "", f"{lost} machine(s) produced no scorable periods "
                                               "(usually missing component replacement history)."))
    if feats.empty:
        raise ValueError("No 3-hour periods could be scored. Check the warnings above.")

    variant = upload.variant
    feats = feats.reset_index(drop=True)
    feats["risk"] = score(bundle, feats, variant)
    th = bundle.thresholds(variant)
    feats["level"] = categorize(feats["risk"], th).to_numpy()
    feats["model_used"] = "All features" if variant == "full" else "Without error log"

    if feats["datetime"].notna().all():
        latest = feats.loc[feats.groupby("machineID")["datetime"].idxmax()]
    else:
        latest = feats.groupby("machineID").tail(1)
    latest = latest.sort_values("risk", ascending=False).reset_index(drop=True)
    return PredictionResult(feats, latest, variant, th, issues)


OUTPUT_COLUMNS = ["machineID", "datetime", "risk", "level", "model_used", *C.FEATURE_COLUMNS]
