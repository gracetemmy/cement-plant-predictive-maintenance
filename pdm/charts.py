"""Plotly figures. Every chart takes real data frames; nothing is generated here."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from . import config as C

FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
CLEAR = "rgba(0,0,0,0)"

# Toolbar shown on every chart: zoom, pan, reset, download.
PLOT_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines",
                               "hoverClosestCartesian", "hoverCompareCartesian"],
    "toImageButtonOptions": {"format": "png", "scale": 2, "filename": "reliability_chart"},
}


def _base(fig: go.Figure, height: int = 360, **kw) -> go.Figure:
    kw.setdefault("showlegend", False)
    fig.update_layout(
        height=height, margin=dict(l=8, r=16, t=16, b=8),
        paper_bgcolor=CLEAR, plot_bgcolor=CLEAR,
        font=dict(family=FONT, size=12.5, color=C.INK_2),
        hoverlabel=dict(bgcolor=C.CARD, bordercolor=C.AXIS, font=dict(family=FONT, size=13, color=C.INK)),
        modebar=dict(bgcolor=CLEAR, color=C.INK_2, activecolor=C.SERIES_1),
        dragmode="zoom", **kw)
    fig.update_xaxes(showgrid=False, linecolor=C.AXIS, ticks="outside", tickcolor=C.AXIS, zeroline=False)
    fig.update_yaxes(gridcolor=C.GRID, gridwidth=1, linecolor=C.AXIS, zeroline=False)
    return fig


def _time_controls(fig: go.Figure, initial_days: int | None, end=None, slider: bool = True) -> None:
    """Range buttons (1w / 2w / 1m / all) and an optional mini range slider."""
    fig.update_xaxes(
        rangeselector=dict(
            buttons=[dict(count=7, label="1w", step="day", stepmode="backward"),
                     dict(count=14, label="2w", step="day", stepmode="backward"),
                     dict(count=1, label="1m", step="month", stepmode="backward"),
                     dict(step="all", label="All")],
            bgcolor=C.CARD, activecolor="#E9DFCB", bordercolor=C.AXIS, borderwidth=1,
            font=dict(color=C.INK, size=11), x=0, y=1.02, yanchor="bottom"),
        rangeslider=dict(visible=slider, thickness=0.07, bgcolor="#F3ECDE", bordercolor=C.GRID),
        type="date")
    if initial_days and end is not None:
        end = pd.Timestamp(end)
        fig.update_xaxes(range=[end - pd.Timedelta(days=initial_days), end + pd.Timedelta(hours=6)])


def level_bars(counts: dict) -> go.Figure:
    levels = C.RISK_LEVELS[::-1]       # Green at bottom, Red on top
    vals = [counts.get(l, 0) for l in levels]
    total = max(sum(vals), 1)
    fig = go.Figure(go.Bar(
        x=vals, y=[f"{C.RISK_ICONS[l]} {l}" for l in levels], orientation="h",
        marker=dict(color=[C.RISK_COLORS[l] for l in levels], cornerradius=5),
        text=[f"{v}  ({v / total:.0%})" for v in vals], textposition="outside",
        textfont=dict(color=C.INK, size=13), cliponaxis=False, width=0.6,
        hovertemplate="%{y}: %{x} machines<extra></extra>"))
    _base(fig, 220)
    fig.update_xaxes(visible=False, range=[0, max(vals + [1]) * 1.3])
    fig.update_yaxes(showgrid=False, tickfont=dict(color=C.INK, size=14), linecolor=CLEAR)
    return fig


def fleet_history(hist: pd.DataFrame, initial_days: int = 30) -> go.Figure:
    """Daily average number of machines at Red and Amber, with range controls."""
    fig = go.Figure()
    for lvl in ("Red", "Amber"):
        if lvl not in hist:
            continue
        fig.add_trace(go.Scatter(
            x=hist["datetime"], y=hist[lvl], name=f"{C.RISK_ICONS[lvl]} {lvl}",
            line=dict(color=C.RISK_COLORS[lvl], width=2.5), mode="lines+markers",
            marker=dict(size=6, color=C.RISK_COLORS[lvl], line=dict(color=C.SURFACE, width=1.5)),
            hovertemplate=f"{lvl}: %{{y:.1f}} machines<extra></extra>"))
    _base(fig, 400, hovermode="x unified", showlegend=True,
          legend=dict(orientation="h", x=1, xanchor="right", y=1.02, yanchor="bottom",
                      font=dict(size=12, color=C.INK)))
    fig.update_yaxes(title=dict(text="Machines (daily average)", font=dict(size=12)), rangemode="tozero")
    fig.update_layout(margin=dict(l=8, r=16, t=40, b=8))
    if len(hist):
        _time_controls(fig, initial_days, hist["datetime"].max())
    return fig


def ranked_risk(df: pd.DataFrame, thresholds: dict, height: int = 320, clickable: bool = True) -> go.Figure:
    """Every machine's score, sorted, coloured by level."""
    d = df.sort_values("risk", ascending=False).reset_index(drop=True)
    hint = "<br><i>Click to open</i>" if clickable else ""
    fig = go.Figure(go.Bar(
        x=[f"M{m}" for m in d["machineID"]], y=d["risk"] * 100,
        marker=dict(color=[C.RISK_COLORS[l] for l in d["level"]], line=dict(width=0)),
        customdata=np.stack([d["machineID"], d["level"]], axis=1),
        hovertemplate="Machine %{customdata[0]}<br>%{customdata[1]} · %{y:.1f}%" + hint + "<extra></extra>"))
    for name in ("amber", "red"):
        lvl = name.capitalize()
        fig.add_hline(y=thresholds[name] * 100, line=dict(color=C.INK_2, width=1, dash="dot"),
                      annotation=dict(text=f"{lvl} {thresholds[name]:.1%}", font=dict(color=C.INK_2, size=11)),
                      annotation_position="top right")
    _base(fig, height, bargap=0.18, clickmode="event+select" if clickable else "event")
    fig.update_xaxes(title=dict(text="Machines, ranked by risk", font=dict(size=12)),
                     showticklabels=len(d) <= 40, tickfont=dict(size=10), ticks="")
    fig.update_yaxes(title=dict(text="Risk (%)", font=dict(size=12)), range=[0, 105])
    return fig


def risk_explorer(df: pd.DataFrame, thresholds: dict) -> go.Figure:
    """Each machine: risk (log scale) against days since its oldest part was replaced.
    Dot size = errors in the last 48 h. Click a dot to open the machine."""
    d = df.copy()
    d["oldest_days"] = d[[f"age_{c}" for c in C.COMPONENTS]].max(axis=1) / 24
    d["risk_plot"] = (d["risk"] * 100).clip(lower=0.01)
    fig = go.Figure()
    for lvl in ("Green", "Amber", "Red"):
        s = d[d["level"] == lvl]
        if s.empty:
            continue
        fig.add_trace(go.Scatter(
            x=s["oldest_days"], y=s["risk_plot"], mode="markers", name=f"{C.RISK_ICONS[lvl]} {lvl}",
            marker=dict(size=10 + 5 * s["errors_48h"].clip(upper=4), color=C.RISK_COLORS[lvl], opacity=0.9,
                        line=dict(color=C.SURFACE, width=2)),
            customdata=np.stack([s["machineID"], s["model"], s["errors_48h"].astype(int), s["risk"] * 100], axis=1),
            hovertemplate=("<b>Machine %{customdata[0]}</b> (%{customdata[1]})<br>Risk %{customdata[3]:.1f}%<br>"
                           "Oldest part: %{x:.0f} days<br>Errors, 48 h: %{customdata[2]}<br><i>Click to open</i>"
                           "<extra></extra>")))
    for name in ("amber", "red"):
        lvl = name.capitalize()
        fig.add_hline(y=max(thresholds[name] * 100, 0.01), line=dict(color=C.RISK_COLORS[lvl], width=1.5, dash="dot"),
                      annotation=dict(text=f"{lvl} line", font=dict(color=C.INK, size=11)),
                      annotation_position="bottom right")
    _base(fig, 460, showlegend=True, hovermode="closest", clickmode="event+select",
          legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(size=12, color=C.INK),
                      itemclick="toggle", itemdoubleclick="toggleothers"))
    fig.update_yaxes(type="log", range=[-2.1, 2.08], title=dict(text="48-hour failure risk (%, log scale)", font=dict(size=12)),
                     tickvals=[0.01, 0.1, 1, 10, 100], ticktext=["≤0.01%", "0.1%", "1%", "10%", "100%"])
    fig.update_xaxes(title=dict(text="Days since the machine's oldest part was replaced", font=dict(size=12)),
                     showgrid=True, gridcolor=C.GRID)
    fig.update_layout(margin=dict(l=8, r=16, t=36, b=8))
    return fig


def risk_heatmap(scores: pd.DataFrame, failures: pd.DataFrame, machine_order: list[int],
                 start: pd.Timestamp, end: pd.Timestamp) -> go.Figure:
    """Daily highest risk per machine (rows) over time (columns), with failures marked."""
    win = scores[(scores["datetime"] > start) & (scores["datetime"] <= end)
                 & (scores["machineID"].isin(machine_order))]
    day = win.assign(day=win["datetime"].dt.floor("D"))
    piv = (day.groupby(["machineID", "day"])["risk"].max().unstack()
           .reindex(machine_order) * 100)
    labels = [f"M{m}" for m in piv.index]
    scale = [[i / (len(C.SEQ_BLUE) - 1), c] for i, c in enumerate(C.SEQ_BLUE)]
    fig = go.Figure(go.Heatmap(
        z=piv.to_numpy(), x=piv.columns, y=labels, zmin=0, zmax=100, colorscale=scale, xgap=1.5, ygap=1.5,
        colorbar=dict(title=dict(text="Highest risk<br>that day (%)", font=dict(size=11, color=C.INK_2)),
                      thickness=12, len=0.8, tickfont=dict(color=C.INK_2), outlinewidth=0),
        hovertemplate="<b>%{y}</b> · %{x|%d %b}<br>Highest risk %{z:.1f}%<extra></extra>"))
    f = failures[(failures["datetime"] > start) & (failures["datetime"] <= end)
                 & (failures["machineID"].isin(machine_order))]
    if len(f):
        fig.add_trace(go.Scatter(
            x=f["datetime"].dt.floor("D"), y=[f"M{m}" for m in f["machineID"]], mode="markers", name="Failure",
            marker=dict(symbol="x-thin", size=11, color=C.RISK_COLORS["Red"], line=dict(width=2.5, color=C.RISK_COLORS["Red"])),
            customdata=f["failure"], hovertemplate="<b>%{y}</b> failed %{x|%d %b}<br>Component: %{customdata}<extra></extra>"))
    _base(fig, max(300, 22 * len(labels) + 80), hovermode="closest")
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(size=11, color=C.INK), linecolor=CLEAR)
    fig.update_xaxes(showgrid=False, tickformat="%d %b", linecolor=CLEAR)
    return fig


def segment_bars(df: pd.DataFrame, x: str, y: str, y_title: str, fmt: str = ".0%") -> go.Figure:
    fig = go.Figure(go.Bar(
        x=df[x].astype(str), y=df[y], marker=dict(color=C.SERIES_1, cornerradius=5), width=0.6,
        text=[format(v, fmt) for v in df[y]], textposition="outside", textfont=dict(color=C.INK, size=13),
        cliponaxis=False, hovertemplate="%{x}: %{text}<extra></extra>"))
    _base(fig, 300)
    fig.update_yaxes(title=dict(text=y_title, font=dict(size=12)), tickformat=fmt,
                     range=[0, max(float(df[y].max()) * 1.25, 1e-9)])
    return fig


def machine_risk_trend(series: pd.DataFrame, thresholds: dict, failures: pd.DataFrame,
                       maintenance: pd.DataFrame, as_of=None, initial_days: int | None = 14) -> go.Figure:
    fig = go.Figure()
    for name in ("amber", "red"):
        lvl = name.capitalize()
        fig.add_hline(y=thresholds[name] * 100, line=dict(color=C.RISK_COLORS[lvl], width=1.5, dash="dot"),
                      annotation=dict(text=lvl, font=dict(color=C.INK, size=11)), annotation_position="right")
    fig.add_trace(go.Scatter(
        x=series["datetime"], y=series["risk"] * 100, mode="lines", name="Risk", fill="tozeroy",
        fillcolor="rgba(37,125,224,0.08)", line=dict(color=C.SERIES_1, width=2.2),
        hovertemplate="%{x|%d %b %H:%M}<br>Risk %{y:.1f}%<extra></extra>"))
    fail_keys = set(zip(failures["machineID"], pd.to_datetime(failures["datetime"])))
    is_fail = [(m, d) in fail_keys for m, d in zip(maintenance["machineID"], maintenance["datetime"])]
    planned = maintenance[~pd.Series(is_fail, index=maintenance.index, dtype=bool)]
    if len(planned):
        fig.add_trace(go.Scatter(
            x=planned["datetime"], y=[103] * len(planned), mode="markers", name="Planned replacement",
            marker=dict(symbol="triangle-down", size=11, color=C.NEUTRAL, line=dict(color=C.SURFACE, width=2)),
            customdata=planned["comp"], hovertemplate="Planned replacement: %{customdata}<br>%{x|%d %b %H:%M}<extra></extra>"))
    if len(failures):
        fig.add_trace(go.Scatter(
            x=failures["datetime"], y=[103] * len(failures), mode="markers", name="Failure",
            marker=dict(symbol="x", size=12, color=C.RISK_COLORS["Red"], line=dict(color=C.SURFACE, width=1)),
            customdata=failures["failure"], hovertemplate="Failure: %{customdata}<br>%{x|%d %b %H:%M}<extra></extra>"))
    if as_of is not None:
        fig.add_vline(x=as_of, line=dict(color=C.INK_2, width=1))
    _base(fig, 420, hovermode="closest", showlegend=True,
          legend=dict(orientation="h", x=1, xanchor="right", y=1.02, yanchor="bottom", font=dict(size=11, color=C.INK)))
    fig.update_yaxes(title=dict(text="Risk (%)", font=dict(size=12)), range=[-3, 108])
    fig.update_layout(margin=dict(l=8, r=48, t=40, b=8))
    if len(series):
        _time_controls(fig, initial_days, series["datetime"].max())
    return fig


SENSOR_TITLES = {"rotate": "Rotation", "volt": "Voltage", "pressure": "Pressure", "vibration": "Vibration"}


def sensor_panels(series: pd.DataFrame, normal_range: dict, sensors: list[str] | None = None) -> go.Figure:
    order = sensors or ["rotate", "volt", "pressure", "vibration"]
    fig = make_subplots(rows=len(order), cols=1, shared_xaxes=True, vertical_spacing=0.07,
                        subplot_titles=[SENSOR_TITLES[s] for s in order])
    for i, s in enumerate(order, start=1):
        lo, hi = normal_range[s]
        x = series["datetime"]
        fig.add_trace(go.Scatter(x=pd.concat([x, x[::-1]]), y=[hi] * len(x) + [lo] * len(x), fill="toself",
                                 fillcolor="rgba(120,95,50,0.08)", line=dict(width=0), hoverinfo="skip",
                                 name="Typical range"), row=i, col=1)
        fig.add_trace(go.Scatter(x=x, y=series[s], mode="lines", line=dict(color="#b5c6da", width=1.2),
                                 name="3 h average", hovertemplate="3 h avg %{y:.1f}<extra></extra>"), row=i, col=1)
        fig.add_trace(go.Scatter(x=x, y=series[f"{s}_mean_24h"], mode="lines", line=dict(color=C.SERIES_1, width=2.4),
                                 name="24 h mean", hovertemplate="24 h mean %{y:.1f}<extra></extra>"), row=i, col=1)
    _base(fig, 60 + 210 * len(order), hovermode="x unified")
    fig.update_annotations(font=dict(size=13, color=C.INK), x=0, xanchor="left")
    fig.update_layout(margin=dict(l=8, r=16, t=30, b=8))
    return fig


def contribution_bars(contrib: pd.DataFrame) -> go.Figure:
    df = contrib.iloc[::-1]
    vals = df["contribution"] * 100
    colors = [C.RISK_COLORS["Red"] if v > 0 else C.SERIES_1 for v in vals]
    fig = go.Figure(go.Bar(
        x=vals, y=df["group"], orientation="h", marker=dict(color=colors, cornerradius=4), width=0.62,
        text=[f"{v:+.1f} pts" for v in vals], textposition="outside", textfont=dict(color=C.INK, size=12.5),
        cliponaxis=False, customdata=df["risk_if_typical"] * 100,
        hovertemplate="%{y}<br>Score with typical values: %{customdata:.1f}%<br>Effect: %{x:+.1f} points<extra></extra>"))
    span = max(float(vals.abs().max()), 5) * 1.35
    _base(fig, 340)
    fig.update_xaxes(range=[-span, span], title=dict(text="Change in risk score (percentage points)", font=dict(size=12)),
                     zeroline=True, zerolinecolor=C.AXIS, zerolinewidth=1)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=C.INK, size=13))
    return fig


def importance_bars(df: pd.DataFrame, label_col: str = "name", top: int | None = None) -> go.Figure:
    d = df.head(top) if top else df
    d = d.iloc[::-1]
    fig = go.Figure(go.Bar(
        x=d["importance"], y=d[label_col], orientation="h", marker=dict(color=C.SERIES_1, cornerradius=4),
        error_x=dict(type="data", array=d["std"], color=C.INK_2, thickness=1, width=3), width=0.62,
        text=[f"{v:.3f}" for v in d["importance"]], textposition="outside", textfont=dict(color=C.INK, size=12.5),
        cliponaxis=False, hovertemplate="%{y}<br>PR-AUC drop when shuffled: %{x:.3f}<extra></extra>"))
    _base(fig, max(300, 34 * len(d) + 70))
    fig.update_xaxes(title=dict(text="Drop in PR-AUC when shuffled", font=dict(size=12)),
                     range=[0, float(d["importance"].max()) * 1.25], showgrid=True, gridcolor=C.GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(color=C.INK, size=13))
    return fig


def pr_curve(y: pd.Series, p: pd.Series, points: dict) -> go.Figure:
    from sklearn.metrics import precision_recall_curve
    prec, rec, thr = precision_recall_curve(y, p)
    step = max(1, len(rec) // 1500)
    thr_full = np.append(thr, 1.0)
    fig = go.Figure(go.Scatter(
        x=rec[::step], y=prec[::step], mode="lines", line=dict(color=C.SERIES_1, width=2.5),
        customdata=thr_full[::step] * 100,
        hovertemplate="Alert line at %{customdata:.1f}%<br>Recall %{x:.1%}<br>Precision %{y:.1%}<extra></extra>"))
    for lvl, pt in points.items():
        fig.add_trace(go.Scatter(
            x=[pt["recall"]], y=[pt["precision"]], mode="markers+text", text=[f"{lvl}"], textposition="bottom left",
            textfont=dict(color=C.INK, size=13), marker=dict(size=13, color=C.RISK_COLORS[lvl], line=dict(color=C.SURFACE, width=2)),
            hovertemplate=f"{lvl} line<br>Recall %{{x:.1%}}<br>Precision %{{y:.1%}}<extra></extra>"))
    _base(fig, 380)
    fig.update_xaxes(title=dict(text="Recall (share of pre-failure periods flagged)", font=dict(size=12)),
                     tickformat=".0%", range=[0, 1.02], showgrid=True, gridcolor=C.GRID)
    fig.update_yaxes(title=dict(text="Precision (share of alerts genuine)", font=dict(size=12)),
                     tickformat=".0%", range=[0, 1.02])
    return fig
