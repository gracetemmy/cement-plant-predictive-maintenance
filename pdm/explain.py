"""Explanations the model can actually support.

* Global: permutation importance, computed on the hold-out months at build time.
* Per machine: "what if this group of readings were typical?" We replace one
  group of features with the median of healthy training periods and re-score.
  The change in risk is how much the model relies on that group for this
  machine right now. It shows what drives the score, not what causes failure.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from .model import ModelBundle, score


def group_contributions(bundle: ModelBundle, row: pd.Series, variant: str = "full") -> pd.DataFrame:
    cols = bundle.features_for(variant)
    typical = bundle.meta["typical_values"]
    base = pd.DataFrame([row[cols]])
    groups = {g: [c for c in fs if c in cols] for g, fs in C.FEATURE_GROUPS.items()}
    groups = {g: fs for g, fs in groups.items() if fs}
    variants = [base]
    for fs in groups.values():
        v = base.copy()
        for c in fs:
            v[c] = typical[c]
        variants.append(v)
    p = score(bundle, pd.concat(variants, ignore_index=True), variant)
    out = pd.DataFrame({"group": list(groups), "risk_if_typical": p[1:]})
    out["current_risk"] = p[0]
    out["contribution"] = p[0] - out["risk_if_typical"]
    return out.sort_values("contribution", ascending=False).reset_index(drop=True)


def evidence_table(bundle: ModelBundle, row: pd.Series) -> pd.DataFrame:
    """Current readings next to the healthy-period normal range (5th-95th percentile)."""
    rng = bundle.meta["normal_range"]
    recs = []
    for c, (lo, hi) in rng.items():
        v = float(row[c])
        state = "Below normal" if v < lo else ("Above normal" if v > hi else "Normal")
        group = next((g for g, fs in C.FEATURE_GROUPS.items() if c in fs), "")
        recs.append({"group": group, "feature": c, "reading": C.FEATURE_LABELS.get(c, c),
                     "value": v, "normal_low": lo, "normal_high": hi, "state": state})
    return pd.DataFrame(recs)


def _fmt(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}"


def plain_summary(contrib: pd.DataFrame, evidence: pd.DataFrame, level: str, risk: float) -> str:
    """One paragraph a maintenance engineer can read, built only from model outputs."""
    pct = f"{risk:.0%}" if risk >= 0.01 else "under 1%"
    if level == "Green":
        return (f"Risk score {pct}: below the Amber line. No reading group is pushing the score "
                "high enough to need action.")
    caveat = " This shows what the model is reacting to, not a confirmed cause. Inspection confirms it."
    drivers = contrib[contrib["contribution"] >= 0.05]
    if drivers.empty:
        floor = float(contrib["risk_if_typical"].min())
        ev = evidence[evidence["state"] != "Normal"]
        width = (ev["normal_high"] - ev["normal_low"]).replace(0, 1)
        outside = np.maximum(ev["normal_low"] - ev["value"], ev["value"] - ev["normal_high"]) / width
        off = ev.assign(o=outside).sort_values("o", ascending=False)["reading"].head(4).tolist()
        seen = (" Readings outside their normal range: " + ", ".join(off) + ".") if off else ""
        return (f"Risk score {pct} ({level}). Several groups of readings point to failure at the same time: "
                f"setting any single group to typical values would still leave the score at {floor:.0%} or more, "
                "so no one reading explains it on its own." + seen + caveat)
    parts = []
    for g in drivers["group"].head(3):
        ev = evidence[(evidence["group"] == g) & (evidence["state"] != "Normal")]
        drop = float(drivers.loc[drivers["group"] == g, "risk_if_typical"].iloc[0])
        detail = ""
        if not ev.empty:
            width = (ev["normal_high"] - ev["normal_low"]).replace(0, 1)
            outside = np.maximum(ev["normal_low"] - ev["value"], ev["value"] - ev["normal_high"]) / width
            e = ev.loc[outside.idxmax()]
            detail = (f" ({e['reading']} is {_fmt(e['value'])}, "
                      f"{'above' if e['state'] == 'Above normal' else 'below'} the usual "
                      f"{_fmt(e['normal_low'])} to {_fmt(e['normal_high'])})")
        parts.append(f"**{g}**{detail}: with typical values the score would be {drop:.0%}")
    return (f"Risk score {pct} ({level}). The model's score depends mainly on: "
            + "; ".join(parts) + "." + caveat)


def global_importance(bundle: ModelBundle, kind: str = "groups") -> pd.DataFrame:
    key = "importance_groups" if kind == "groups" else "importance_features"
    d = bundle.meta[key]
    df = pd.DataFrame([{"name": k, "importance": v["mean"], "std": v["std"]} for k, v in d.items()])
    if kind != "groups":
        df["label"] = df["name"].map(lambda n: C.FEATURE_LABELS.get(n, n))
    return df.sort_values("importance", ascending=False).reset_index(drop=True)
