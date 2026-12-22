"""Risk levels, fleet snapshots and latched alerts.

Levels come from thresholds stored with the model. Alerts follow
``docs/escalation_workflow.md`` Rule 1: once raised, an alert stays open until
a maintenance record closes it, even if the score falls back.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def categorize(risk, thresholds: dict) -> pd.Series:
    r = pd.Series(np.asarray(risk, dtype=float))
    out = np.where(r >= thresholds["red"], "Red", np.where(r >= thresholds["amber"], "Amber", "Green"))
    return pd.Series(out, index=risk.index if isinstance(risk, pd.Series) else None)


def snapshot(scores: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Latest scored block per machine at or before ``as_of``."""
    past = scores[scores["datetime"] <= as_of]
    if past.empty:
        return past.copy()
    idx = past.groupby("machineID")["datetime"].idxmax()
    return past.loc[idx].sort_values("risk", ascending=False).reset_index(drop=True)


def level_counts(levels: pd.Series) -> dict:
    return {lvl: int((levels == lvl).sum()) for lvl in C.RISK_LEVELS}


def fleet_level_history(scores: pd.DataFrame, thresholds: dict,
                        start: pd.Timestamp, end: pd.Timestamp, daily: bool = True) -> pd.DataFrame:
    """Machines at each level per 3-hour block, or the daily average of those counts."""
    win = scores[(scores["datetime"] >= start) & (scores["datetime"] <= end)].copy()
    win["level"] = categorize(win["risk"], thresholds).to_numpy()
    out = (win.groupby(["datetime", "level"]).size().unstack(fill_value=0)
           .reindex(columns=C.RISK_LEVELS, fill_value=0))
    if daily:
        out = out.resample("1D").mean()
    return out.reset_index()


def alert_episodes(scores: pd.DataFrame, maintenance: pd.DataFrame, failures: pd.DataFrame,
                   thresholds: dict, as_of: pd.Timestamp) -> pd.DataFrame:
    """Build latched alert episodes up to ``as_of``.

    An episode opens at the first block scored Amber or Red. It closes at the
    first maintenance record on that machine after it opened. If that record
    coincides with a logged failure, the closure is marked as a failure.
    """
    past = scores[scores["datetime"] <= as_of]
    flagged = past[past["risk"] >= thresholds["amber"]]
    if flagged.empty:
        return pd.DataFrame(columns=["machineID", "opened", "closed", "status", "peak_level",
                                     "peak_risk", "current_risk", "closed_by"])
    fail_keys = set(zip(failures["machineID"], failures["datetime"]))
    current = past.loc[past.groupby("machineID")["datetime"].idxmax()].set_index("machineID")["risk"]
    rows = []
    for mid, f in flagged.groupby("machineID"):
        times = f["datetime"].to_numpy()
        risks = f["risk"].to_numpy()
        mt = np.sort(maintenance.loc[maintenance["machineID"] == mid, "datetime"].to_numpy())
        i = 0
        while i < len(times):
            opened = times[i]
            j = np.searchsorted(mt, opened, side="right")
            close = mt[j] if j < len(mt) and mt[j] <= np.datetime64(as_of) else None
            end_i = np.searchsorted(times, close, side="right") if close is not None else len(times)
            seg = risks[i:end_i]
            peak = float(seg.max())
            if close is None:
                status, closed_by = "Open", ""
            else:
                status = "Closed"
                closed_by = ("Failure (part replaced)" if (mid, pd.Timestamp(close)) in fail_keys
                             else "Planned replacement")
            rows.append({
                "machineID": int(mid), "opened": pd.Timestamp(opened),
                "closed": pd.Timestamp(close) if close is not None else pd.NaT,
                "status": status, "peak_risk": peak,
                "peak_level": "Red" if peak >= thresholds["red"] else "Amber",
                "current_risk": float(current.get(mid, np.nan)), "closed_by": closed_by,
            })
            if close is None:
                break
            i = end_i
    return pd.DataFrame(rows).sort_values(["status", "opened"], ascending=[False, False]).reset_index(drop=True)


def failures_within(failures: pd.DataFrame, machine_ids, start: pd.Timestamp, hours: int) -> pd.DataFrame:
    """Logged failures for the given machines in (start, start + hours]."""
    end = start + pd.Timedelta(hours=hours)
    f = failures[(failures["datetime"] > start) & (failures["datetime"] <= end)]
    return f[f["machineID"].isin(list(machine_ids))]
