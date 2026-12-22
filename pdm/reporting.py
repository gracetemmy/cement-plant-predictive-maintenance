"""Downloadable reports: CSV exports and a printable HTML fleet report."""
from __future__ import annotations

import html

import pandas as pd

from . import config as C

DISCLAIMER = ("Risk scores estimate the chance of failure within 48 hours based on patterns in "
              "historical data. They are not a guarantee that a machine will or will not fail. "
              "The system recommends; the engineer decides.")


def risk_table(df: pd.DataFrame, extra: list[str] | None = None) -> pd.DataFrame:
    """Tidy machine-level table with readable column names."""
    cols = ["machineID", "datetime", "risk", "level"] + (extra or [])
    out = df[[c for c in cols if c in df.columns]].copy()
    out["risk_pct"] = (out["risk"] * 100).round(2)
    out["recommended_action"] = out["level"].map(C.RISK_ACTIONS)
    out = out.drop(columns=["risk"]).rename(columns={
        "machineID": "machine_id", "datetime": "as_of", "level": "risk_level",
        "risk_pct": "failure_risk_48h_pct"})
    order = ["machine_id", "as_of", "risk_level", "failure_risk_48h_pct", "recommended_action"]
    return out[order + [c for c in out.columns if c not in order]]


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, date_format="%Y-%m-%d %H:%M").encode("utf-8")


def attention_list(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["level"].isin(["Red", "Amber"])].sort_values("risk", ascending=False)


def summary_counts(df: pd.DataFrame) -> pd.DataFrame:
    counts = df["level"].value_counts().reindex(C.RISK_LEVELS, fill_value=0)
    total = int(counts.sum())
    return pd.DataFrame({
        "risk_level": counts.index, "machines": counts.to_numpy(),
        "share_pct": (counts.to_numpy() / max(total, 1) * 100).round(1),
        "meaning": [C.RISK_ACTIONS[l] for l in counts.index],
    })


def fleet_html_report(snap: pd.DataFrame, as_of, meta: dict, source: str, variant: str = "full",
                      machines: pd.DataFrame | None = None, alerts: pd.DataFrame | None = None) -> bytes:
    """Self-contained HTML report that prints cleanly."""
    e = html.escape
    counts = summary_counts(snap)
    att = attention_list(snap)
    if machines is not None:
        cols = ["machineID", "model"] + (["age"] if "age" not in att.columns else [])
        att = att.merge(machines[cols], on="machineID", how="left")
    m = meta["metrics"][variant]
    th = meta["thresholds"][variant]
    model_name = "all features" if variant == "full" else "model without error log"

    def badge(level):
        return (f'<span class="b" style="background:{C.RISK_COLORS[level]};color:{C.RISK_TEXT_ON[level]}">'
                f'{C.RISK_ICONS[level]} {e(level)}</span>')

    count_rows = "".join(
        f"<tr><td>{badge(r.risk_level)}</td><td class=n>{r.machines}</td><td class=n>{r.share_pct}%</td>"
        f"<td>{e(r.meaning)}</td></tr>" for r in counts.itertuples())
    if att.empty:
        att_rows = '<tr><td colspan=5>No machines are at Amber or Red.</td></tr>'
    else:
        att_rows = "".join(
            f"<tr><td class=n>{int(r.machineID)}</td><td>{badge(r.level)}</td><td class=n>{r.risk:.1%}</td>"
            f"<td>{e(str(getattr(r, 'model', '')))} {'' if pd.isna(getattr(r, 'age', None)) else f'/ {int(r.age)} yrs'}</td>"
            f"<td>{e(C.RISK_ACTIONS[r.level])}</td></tr>" for r in att.itertuples())
    alert_html = ""
    if alerts is not None and not alerts.empty:
        open_a = alerts[alerts["status"] == "Open"]
        alert_html = (f"<h2>Open alerts ({len(open_a)})</h2><p class=s>Alerts stay open until a maintenance "
                      "record closes them, even if the score drops.</p><table><tr><th>Machine</th><th>Opened</th>"
                      "<th>Peak level</th><th>Peak risk</th><th>Current risk</th></tr>" + "".join(
                          f"<tr><td class=n>{r.machineID}</td><td>{r.opened:%d %b %Y %H:%M}</td><td>{badge(r.peak_level)}</td>"
                          f"<td class=n>{r.peak_risk:.1%}</td><td class=n>{r.current_risk:.1%}</td></tr>"
                          for r in open_a.itertuples()) + "</table>")
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Fleet risk report</title><style>
body{{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#191919;max-width:960px;margin:32px auto;padding:0 24px}}
h1{{font-size:22px;margin:0}} h2{{font-size:16px;margin:28px 0 8px}} .s{{color:#666;font-size:13px;margin:4px 0}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{text-align:left;padding:7px 8px;border-bottom:1px solid #e7e7e7}}
th{{color:#666;font-weight:600}} .n{{font-variant-numeric:tabular-nums}}
.b{{display:inline-block;padding:2px 8px;border-radius:4px;font-weight:600;font-size:12px}}
.note{{margin-top:28px;padding:12px;border:1px solid #e7e7e7;border-radius:6px;font-size:12px;color:#666}}
</style></head><body>
<h1>Fleet risk report</h1>
<p class=s>As of {e(str(as_of))} · Source: {e(source)} · {len(snap)} machines · 48-hour failure risk</p>
<h2>Summary</h2><table><tr><th>Level</th><th>Machines</th><th>Share</th><th>What it means</th></tr>{count_rows}</table>
<h2>Machines needing attention ({len(att)})</h2>
<table><tr><th>Machine</th><th>Level</th><th>Risk</th><th>Model / age</th><th>Action</th></tr>{att_rows}</table>
{alert_html}
<div class=note><b>How to read this.</b> {e(DISCLAIMER)} Model: {e(meta['model_type'])} ({model_name}), hold-out PR-AUC
{m['pr_auc']:.3f} (Oct to Dec 2015, public analogue data, not plant data). Amber means a score of at least
{th['amber']:.1%}; Red at least {th['red']:.1%}.</div>
</body></html>"""
    return doc.encode("utf-8")
