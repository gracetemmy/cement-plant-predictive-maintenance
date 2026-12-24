"""Shared interface pieces: theme CSS, headers, KPI tiles, badges and notices."""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from pdm import config as C

CSS = """
<style>
.block-container { padding-top: 3.6rem; padding-bottom: 3rem; max-width: 1320px; }
#MainMenu, footer, [data-testid="stStatusWidget"] { visibility: hidden; }
h1, h2, h3 { color: #1F1B16; letter-spacing: -0.01em; }
[data-testid="stSidebar"] { border-right: 1px solid #E6DCC8; }
.pdm-header { display:flex; justify-content:space-between; align-items:flex-end; gap:16px;
  border-bottom:1px solid #E6DCC8; padding-bottom:14px; margin-bottom:18px; flex-wrap:wrap; }
.pdm-header h1 { font-size:1.6rem; font-weight:650; margin:0; padding:0; }
.pdm-header p { color:#6B6256; margin:4px 0 0; font-size:.92rem; }
.pdm-chip { font-size:.78rem; color:#4f4537; background:#F2EADB; border:1px solid #E4D9C4;
  border-radius:999px; padding:4px 10px; white-space:nowrap; font-variant-numeric:tabular-nums; }
.kpi { border:1px solid rgba(70,50,20,.12); border-radius:10px; padding:14px 16px 12px; background:#FFFDF8;
  min-height:112px; box-shadow:0 1px 2px rgba(70,50,20,.04); transition:box-shadow .15s ease, transform .15s ease; }
.kpi:hover { box-shadow:0 4px 14px rgba(70,50,20,.10); transform:translateY(-1px); }
.chart-card { border:1px solid rgba(70,50,20,.12); border-radius:10px; background:#FFFDF8; padding:14px 16px 6px;
  box-shadow:0 1px 2px rgba(70,50,20,.04); }
.kpi.lvl { border-left:4px solid var(--c); }
.kpi-label { font-size:.72rem; color:#6B6256; text-transform:uppercase; letter-spacing:.05em; font-weight:600; }
.kpi-value { font-size:1.8rem; font-weight:650; color:#1F1B16; line-height:1.15; margin-top:6px; }
.kpi-sub { font-size:.8rem; color:#6B6256; margin-top:2px; }
.section-title { font-size:1.08rem; font-weight:650; color:#1F1B16; margin:10px 0 0; }
.section-cap { font-size:.85rem; color:#6B6256; margin:2px 0 8px; }
.badge { display:inline-block; padding:2px 9px; border-radius:4px; font-weight:600; font-size:.8rem; }
.level-card { border:1px solid rgba(70,50,20,.12); border-top:4px solid var(--c); border-radius:10px;
  padding:12px 14px; background:#FFFDF8; height:100%; }
.level-card h4 { margin:0 0 4px; font-size:.95rem; color:#1F1B16; }
.level-card p { margin:0; font-size:.84rem; color:#444; }
.level-card .rule { color:#6B6256; font-size:.78rem; margin-top:6px; font-variant-numeric:tabular-nums; }
.side-label { font-size:.72rem; color:#6B6256; text-transform:uppercase; letter-spacing:.05em;
  font-weight:600; margin:14px 0 4px; }
.notice { border:1px solid #E4D9C4; background:#F5EEDF; border-radius:10px; padding:10px 14px;
  font-size:.85rem; color:#4f4537; }
.empty { border:1px dashed #D6C9B0; border-radius:10px; padding:28px; text-align:center; color:#6B6256;
  background:#FFFDF8; }
.empty b { color:#1F1B16; display:block; margin-bottom:4px; }
.hint { font-size:.8rem; color:#6B6256; margin:-2px 0 6px; }
.foot { color:#8a7f70; font-size:.76rem; border-top:1px solid #E6DCC8; margin-top:32px; padding-top:10px; }
[data-testid="stMetricValue"] { font-size:1.5rem; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str, chip: str | None = None) -> None:
    chip_html = f'<div class="pdm-chip">{html.escape(chip)}</div>' if chip else ""
    st.markdown(f'<div class="pdm-header"><div><h1>{html.escape(title)}</h1>'
                f'<p>{html.escape(subtitle)}</p></div>{chip_html}</div>', unsafe_allow_html=True)


def kpi(label: str, value, sub: str | None = None, level: str | None = None) -> None:
    style = f' lvl" style="--c:{C.RISK_COLORS[level]}' if level else ""
    icon = f"{C.RISK_ICONS[level]} " if level else ""
    sub_html = f'<div class="kpi-sub">{html.escape(sub)}</div>' if sub else ""
    st.markdown(f'<div class="kpi{style}"><div class="kpi-label">{icon}{html.escape(label)}</div>'
                f'<div class="kpi-value">{html.escape(str(value))}</div>{sub_html}</div>',
                unsafe_allow_html=True)


def section(title: str, caption: str | None = None) -> None:
    st.markdown(f'<div class="section-title">{html.escape(title)}</div>'
                + (f'<div class="section-cap">{caption}</div>' if caption else ""), unsafe_allow_html=True)


def badge(level: str) -> str:
    return (f'<span class="badge" style="background:{C.RISK_COLORS[level]};color:{C.RISK_TEXT_ON[level]}">'
            f'{C.RISK_ICONS[level]} {level}</span>')


def level_label(level: str) -> str:
    return f"{C.RISK_ICONS[level]} {level}"


def level_cards(thresholds: dict) -> None:
    rules = {"Red": f"Score ≥ {thresholds['red']:.1%}",
             "Amber": f"Score {thresholds['amber']:.1%} to {thresholds['red']:.1%}",
             "Green": f"Score < {thresholds['amber']:.1%}"}
    titles = {"Red": "Red: inspect within 24 h", "Amber": "Amber: inspect at next planned stop",
              "Green": "Green: normal operation"}
    cols = st.columns(3)
    for col, lvl in zip(cols, C.RISK_LEVELS):
        with col:
            st.markdown(f'<div class="level-card" style="--c:{C.RISK_COLORS[lvl]}"><h4>{C.RISK_ICONS[lvl]} '
                        f'{titles[lvl]}</h4><p>{html.escape(C.RISK_ACTIONS[lvl])}</p>'
                        f'<div class="rule">{rules[lvl]}</div></div>', unsafe_allow_html=True)


def hint(text: str) -> None:
    st.markdown(f'<div class="hint">{html.escape(text)}</div>', unsafe_allow_html=True)


def notice(text: str) -> None:
    st.markdown(f'<div class="notice">{text}</div>', unsafe_allow_html=True)


def empty_state(title: str, body: str) -> None:
    st.markdown(f'<div class="empty"><b>{html.escape(title)}</b>{html.escape(body)}</div>', unsafe_allow_html=True)


def style_levels(df: pd.DataFrame, col: str = "Level"):
    """Colour the level column; the text keeps an icon so colour is never the only cue."""
    def paint(v):
        for lvl in C.RISK_LEVELS:
            if isinstance(v, str) and v.endswith(lvl):
                return f"background-color:{C.RISK_COLORS[lvl]};color:{C.RISK_TEXT_ON[lvl]};font-weight:600"
        return ""
    return df.style.map(paint, subset=[col])


def footer() -> None:
    st.markdown('<div class="foot">Risk scores estimate the chance of failure within 48 hours from patterns in '
                'historical data. They are not a guarantee. The system recommends; the engineer decides. '
                'Trained on public analogue data, not Dangote Cement plant data. DCP Challenge entry; analysis, '
                'modelling and application by @gracetemmy.</div>', unsafe_allow_html=True)


def fmt_ts(ts) -> str:
    return pd.Timestamp(ts).strftime("%d %b %Y, %H:%M")
