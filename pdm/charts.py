"""Plotly figures. Every chart takes real data frames; nothing is generated here."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from . import config as C

FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'


def _base(fig: go.Figure, height: int = 320, **kw) -> go.Figure:
    kw.setdefault("showlegend", False)
    fig.update_layout(
        height=height, margin=dict(l=8, r=16, t=12, b=8),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(family=FONT, size=12, color=C.INK_2),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=C.GRID, font=dict(family=FONT, color=C.INK)),
        **kw)
    fig.update_xaxes(showgrid=False, linecolor=C.AXIS, ticks="outside", tickcolor=C.AXIS, zeroline=False)
    fig.update_yaxes(gridcolor=C.GRID, gridwidth=1, linecolor=C.AXIS, zeroline=False)
    return fig


def level_bars(counts: dict) -> go.Figure:
    levels = C.RISK_LEVELS[::-1]       # Green at bottom, Red on top
    vals = [counts.get(l, 0) for l in levels]
    total = max(sum(vals), 1)
    fig = go.Figure(go.Bar(
        x=vals, y=[f"{C.RISK_ICONS[l]} {l}" for l in levels], orientation="h",
        marker=dict(color=[C.RISK_COLORS[l] for l in levels], cornerradius=4),
        text=[f"{v}  ({v / total:.0%})" for v in vals], textposition="outside",
        textfont=dict(color=C.INK), cliponaxis=False, width=0.56,
        hovertemplate="%{y}: %{x} machines<extra></extra>"))
    _base(fig, 190)
    fig.update_xaxes(visible=False, range=[0, max(vals + [1]) * 1.25])
    fig.update_yaxes(showgrid=False, tickfont=dict(color=C.INK, size=13), linecolor="rgba(0,0,0,0)")
    return fig


def fleet_history(hist: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for lvl in ("Red", "Amber"):
        if lvl not in hist:
            continue
        fig.add_trace(go.Scatter(
            x=hist["datetime"], y=hist[lvl], name=lvl,
            line=dict(color=C.RISK_COLORS[lvl], width=2), mode="lines+markers",
            marker=dict(size=5, color=C.RISK_COLORS[lvl]),
            hovertemplate=f"{lvl}: %{{y:.1f}} machines on average<extra></extra>"))
        if len(hist):
            fig.add_annotation(x=hist["datetime"].iloc[-1], y=hist[lvl].iloc[-1], text=f"{C.RISK_ICONS[lvl]} {lvl}",
                               showarrow=False, xanchor="left", xshift=6, font=dict(color=C.INK, size=11))
    _base(fig, 250, hovermode="x unified")
    fig.update_yaxes(title=dict(text="Machines", font=dict(size=12)), rangemode="tozero")
    fig.update_layout(margin=dict(l=8, r=64, t=12, b=8))
    return fig


def ranked_risk(df: pd.DataFrame, thresholds: dict) -> go.Figure:
    """Every machine's score, sorted, coloured by level."""
    d = df.sort_values("risk", ascending=False).reset_index(drop=True)
    fig = go.Figure(go.Bar(
        x=d.index + 1, y=d["risk"] * 100, marker=dict(color=[C.RISK_COLORS[l] for l in d["level"]], line=dict(width=0)),
        customdata=np.stack([d["machineID"], d["level"]], axis=1),
        hovertemplate="Machine %{customdata[0]}<br>%{customdata[1]} · %{y:.1f}%<extra></extra>"))
    for name in ("amber", "red"):
        lvl = name.capitalize()
        fig.add_hline(y=thresholds[name] * 100, line=dict(color=C.INK_2, width=1, dash="dot"),
                      annotation=dict(text=f"{lvl} {thresholds[name]:.1%}", font=dict(color=C.INK_2, size=11)),
                      annotation_position="top right")
    _base(fig, 230, bargap=0.15)
    fig.update_xaxes(title=dict(text="Machines, ranked by risk", font=dict(size=12)), showticklabels=False, ticks="")
    fig.update_yaxes(title=dict(text="Risk (%)", font=dict(size=12)), range=[0, 105])
    return fig


def segment_bars(df: pd.DataFrame, x: str, y: str, y_title: str, fmt: str = ".0%") -> go.Figure:
    fig = go.Figure(go.Bar(
        x=df[x].astype(str), y=df[y], marker=dict(color=C.SERIES_1, cornerradius=4), width=0.6,
        text=[format(v, fmt) for v in df[y]], textposition="outside", textfont=dict(color=C.INK),
        cliponaxis=False, hovertemplate="%{x}: %{text}<extra></extra>"))
    _base(fig, 240)
    fig.update_yaxes(title=dict(text=y_title, font=dict(size=12)), tickformat=fmt,
                     range=[0, max(float(df[y].max()) * 1.25, 1e-9)])
    return fig


def machine_risk_trend(series: pd.DataFrame, thresholds: dict, failures: pd.DataFrame,
                       maintenance: pd.DataFrame, as_of=None) -> go.Figure:
    fig = go.Figure()
    for name in ("amber", "red"):
        lvl = name.capitalize()
        fig.add_hline(y=thresholds[name] * 100, line=dict(color=C.RISK_COLORS[lvl], width=1.5, dash="dot"),
                      annotation=dict(text=lvl, font=dict(color=C.INK, size=11)), annotation_position="right")
    fig.add_trace(go.Scatter(
        x=series["datetime"], y=series["risk"] * 100, mode="lines", name="Risk",
        line=dict(color=C.SERIES_1, width=2), hovertemplate="%{x|%d %b %H:%M}<br>Risk %{y:.1f}%<extra></extra>"))
    fail_keys = set(zip(failures["machineID"], pd.to_datetime(failures["datetime"])))
    is_fail = [(m, d) in fail_keys for m, d in zip(maintenance["machineID"], maintenance["datetime"])]
    planned = maintenance[~pd.Series(is_fail, index=maintenance.index, dtype=bool)]
    if len(planned):
        fig.add_trace(go.Scatter(
            x=planned["datetime"], y=[103] * len(planned), mode="markers", name="Planned replacement",
            marker=dict(symbol="triangle-down", size=10, color=C.NEUTRAL, line=dict(color="#fff", width=2)),
            customdata=planned["comp"], hovertemplate="Planned replacement: %{customdata}<br>%{x|%d %b %H:%M}<extra></extra>"))
    if len(failures):
        fig.add_trace(go.Scatter(
            x=failures["datetime"], y=[103] * len(failures), mode="markers", name="Failure",
            marker=dict(symbol="x", size=11, color=C.RISK_COLORS["Red"], line=dict(color="#fff", width=1)),
            customdata=failures["failure"], hovertemplate="Failure: %{customdata}<br>%{x|%d %b %H:%M}<extra></extra>"))
    if as_of is not None:
        fig.add_vline(x=as_of, line=dict(color=C.INK_2, width=1))
    _base(fig, 280, hovermode="closest", showlegend=True,
          legend=dict(orientation="h", y=1.12, x=0, font=dict(size=11, color=C.INK_2)))
    fig.update_yaxes(title=dict(text="Risk (%)", font=dict(size=12)), range=[-3, 108])
    fig.update_layout(margin=dict(l=8, r=48, t=28, b=8))
    return fig


def sensor_panels(series: pd.DataFrame, normal_range: dict) -> go.Figure:
    titles = {"rotate": "Rotation", "volt": "Voltage", "pressure": "Pressure", "vibration": "Vibration"}
    order = ["rotate", "volt", "pressure", "vibration"]
    fig = make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                        subplot_titles=[titles[s] for s in order])
    for i, s in enumerate(order, start=1):
        lo, hi = normal_range[s]
        x = series["datetime"]
        fig.add_trace(go.Scatter(x=pd.concat([x, x[::-1]]), y=[hi] * len(x) + [lo] * len(x), fill="toself",
                                 fillcolor="rgba(0,0,0,0.045)", line=dict(width=0), hoverinfo="skip",
                                 name="Typical range"), row=i, col=1)
        fig.add_trace(go.Scatter(x=x, y=series[s], mode="lines", line=dict(color="#b9c7d8", width=1),
                                 name="3 h average", hovertemplate="3 h avg %{y:.1f}<extra></extra>"), row=i, col=1)
        fig.add_trace(go.Scatter(x=x, y=series[f"{s}_mean_24h"], mode="lines", line=dict(color=C.SERIES_1, width=2),
                                 name="24 h mean", hovertemplate="24 h mean %{y:.1f}<extra></extra>"), row=i, col=1)
    _base(fig, 620, hovermode="x unified")
    fig.update_annotations(font=dict(size=12, color=C.INK), x=0, xanchor="left")
    fig.update_layout(margin=dict(l=8, r=16, t=28, b=8))
    return fig


def contribution_bars(contrib: pd.DataFrame) -> go.Figure:
    df = contrib.iloc[::-1]
    vals = df["contribution"] * 100
    colors = [C.RISK_COLORS["Red"] if v > 0 else C.SERIES_1 for v in vals]
    fig = go.Figure(go.Bar(
        x=vals, y=df["group"], orientation="h", marker=dict(color=colors, cornerradius=3), width=0.6,
        text=[f"{v:+.1f} pts" for v in vals], textposition="outside", textfont=dict(color=C.INK), cliponaxis=False,
        customdata=df["risk_if_typical"] * 100,
        hovertemplate="%{y}<br>Score with typical values: %{customdata:.1f}%<br>Effect: %{x:+.1f} points<extra></extra>"))
    span = max(float(vals.abs().max()), 5) * 1.35
    _base(fig, 300)
    fig.update_xaxes(range=[-span, span], title=dict(text="Change in risk score (percentage points)", font=dict(size=12)),
                     zeroline=True, zerolinecolor=C.AXIS, zerolinewidth=1)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=C.INK))
    return fig


def importance_bars(df: pd.DataFrame, label_col: str = "name", top: int | None = None) -> go.Figure:
    d = df.head(top) if top else df
    d = d.iloc[::-1]
    fig = go.Figure(go.Bar(
        x=d["importance"], y=d[label_col], orientation="h", marker=dict(color=C.SERIES_1, cornerradius=3),
        error_x=dict(type="data", array=d["std"], color=C.INK_2, thickness=1, width=3), width=0.6,
        text=[f"{v:.3f}" for v in d["importance"]], textposition="outside", textfont=dict(color=C.INK),
        cliponaxis=False, hovertemplate="%{y}<br>PR-AUC drop when shuffled: %{x:.3f}<extra></extra>"))
    _base(fig, max(220, 30 * len(d) + 60))
    fig.update_xaxes(title=dict(text="Drop in PR-AUC when shuffled", font=dict(size=12)),
                     range=[0, float(d["importance"].max()) * 1.25], showgrid=True, gridcolor=C.GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=C.INK))
    return fig


def pr_curve(y: pd.Series, p: pd.Series, points: dict) -> go.Figure:
    from sklearn.metrics import precision_recall_curve
    prec, rec, _ = precision_recall_curve(y, p)
    step = max(1, len(rec) // 1500)
    fig = go.Figure(go.Scatter(x=rec[::step], y=prec[::step], mode="lines", line=dict(color=C.SERIES_1, width=2),
                               hovertemplate="Recall %{x:.1%}<br>Precision %{y:.1%}<extra></extra>"))
    for lvl, pt in points.items():
        fig.add_trace(go.Scatter(
            x=[pt["recall"]], y=[pt["precision"]], mode="markers+text", text=[f"{lvl}"], textposition="bottom left",
            textfont=dict(color=C.INK), marker=dict(size=11, color=C.RISK_COLORS[lvl], line=dict(color="#fff", width=2)),
            hovertemplate=f"{lvl} line<br>Recall %{{x:.1%}}<br>Precision %{{y:.1%}}<extra></extra>"))
    _base(fig, 300)
    fig.update_xaxes(title=dict(text="Recall (share of pre-failure periods flagged)", font=dict(size=12)),
                     tickformat=".0%", range=[0, 1.02], showgrid=True, gridcolor=C.GRID)
    fig.update_yaxes(title=dict(text="Precision (share of alerts genuine)", font=dict(size=12)),
                     tickformat=".0%", range=[0, 1.02])
    return fig
