"""GA4 Audience & Content Analytics — Interactive 3-Chapter Streamlit Dashboard.

Story structure (every tab follows the same pattern):
    Chapter header (question + one-line computed answer)
    -> KPI evidence -> charts with insight headlines -> "So what" callout.

Run locally:
    uv run streamlit run app/dashboard.py
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Ensure sibling imports work regardless of current working directory
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from data import (  # noqa: E402
    compute_daily_anomalies,
    load_channel_daily,
    load_content_daily,
    load_funnel_daily,
    load_retention_cohorts,
    two_proportion_z_test,
)

# ---------------------------------------------------------------------------
# 1. Page Configuration & Theme State
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="GA4 Audience & Content Analytics",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "theme" not in st.session_state:
    st.session_state.theme = "light"


def toggle_theme() -> None:
    st.session_state.theme = "dark" if st.session_state.theme == "light" else "light"


IS_DARK = st.session_state.theme == "dark"

# ---------------------------------------------------------------------------
# 2. Design Tokens — single source of truth for CSS *and* Plotly
# ---------------------------------------------------------------------------
# Categorical palette validated with the dataviz CVD checker (adjacent ΔE ≥ 10 in both modes).
# Dark mode uses the same hues re-stepped for the dark surface, not an automatic flip.
TOKENS = {
    "light": dict(
        bg="#ffffff", bg_subtle="#f9fafb", card="#ffffff", card_hover="#f4f4f5",
        border="#e4e4e7", border_subtle="#f0f0f2", text="#09090b", text_muted="#71717a",
        text_dim="#a1a1aa", grid="rgba(0,0,0,0.06)", accent="#257de0",
        good="#16a34a", bad="#dc2626", warn="#d97706",
        good_bg="rgba(22,163,74,0.08)", bad_bg="rgba(220,38,38,0.08)", warn_bg="rgba(217,119,6,0.08)",
        accent_bg="rgba(37,125,224,0.10)",
        shadow="0 1px 3px rgba(0,0,0,0.04), 0 1px 2px rgba(0,0,0,0.03)",
        series=["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
        seq=["#f5f9ff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"],
    ),
    "dark": dict(
        bg="#09090b", bg_subtle="#0c0c0f", card="#0c0c0f", card_hover="#131316",
        border="#1e1e24", border_subtle="#16161a", text="#fafafa", text_muted="#a1a1aa",
        text_dim="#52525b", grid="rgba(255,255,255,0.07)", accent="#338ced",
        good="#22c55e", bad="#ef4444", warn="#f59e0b",
        good_bg="rgba(34,197,94,0.12)", bad_bg="rgba(239,68,68,0.12)", warn_bg="rgba(245,158,11,0.12)",
        accent_bg="rgba(51,140,237,0.14)",
        shadow="none",
        series=["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
        seq=["#111318", "#0e3d7e", "#1b64be", "#338ced", "#84b9f3", "#cce3fd"],
    ),
}
T = TOKENS[st.session_state.theme]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {{
    --bg: {T['bg']}; --bg-subtle: {T['bg_subtle']}; --card: {T['card']}; --card-hover: {T['card_hover']};
    --border: {T['border']}; --border-subtle: {T['border_subtle']};
    --text: {T['text']}; --text-muted: {T['text_muted']}; --text-dim: {T['text_dim']};
    --accent: {T['accent']}; --accent-bg: {T['accent_bg']};
    --green: {T['good']}; --green-muted: {T['good_bg']};
    --red: {T['bad']}; --red-muted: {T['bad_bg']};
    --amber: {T['warn']}; --amber-muted: {T['warn_bg']};
    --shadow: {T['shadow']};
    --radius: 10px;
}}

/* Minimal chrome */
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"], .stDeployButton,
div[data-testid="stSidebarCollapsedControl"] {{ display: none !important; }}

html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"],
.main, .block-container, section[data-testid="stMain"] {{
    background-color: var(--bg) !important;
    color: var(--text) !important;
    font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
}}

.block-container {{ padding: 1.75rem 2.25rem 3rem !important; max-width: 1360px !important; }}

/* Filters */
[data-baseweb="select"], [data-baseweb="popover"], [data-testid="stDateInput"] {{ position: relative; z-index: 30; }}
[data-baseweb="select"] > div, [data-testid="stDateInput"] input {{
    background-color: var(--card) !important; border-color: var(--border) !important;
    color: var(--text) !important; border-radius: 8px !important;
}}
[data-baseweb="select"] > div:hover {{ border-color: var(--accent) !important; }}
label[data-testid="stWidgetLabel"] p {{
    color: var(--text-muted) !important; font-size: 0.72rem !important; font-weight: 600 !important;
    text-transform: uppercase; letter-spacing: 0.05em;
}}

.stButton > button {{
    background-color: var(--card) !important; color: var(--text) !important;
    border: 1px solid var(--border) !important; border-radius: 8px !important;
    font-size: 0.8rem !important; font-weight: 500 !important;
}}
.stButton > button:hover {{ background-color: var(--card-hover) !important; border-color: var(--accent) !important; }}

/* Chapter tabs */
button[data-baseweb="tab"] {{
    background: transparent !important; color: var(--text-muted) !important;
    font-size: 0.84rem !important; font-weight: 500 !important; padding: 0.55rem 1.05rem !important;
    border: 1px solid transparent !important; border-radius: 7px !important;
}}
button[data-baseweb="tab"]:hover {{ color: var(--text) !important; }}
button[data-baseweb="tab"][aria-selected="true"] {{
    color: var(--text) !important; background: var(--card) !important;
    border-color: var(--border) !important; box-shadow: var(--shadow);
}}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {{ display: none !important; }}
[data-baseweb="tab-list"] {{
    gap: 4px !important; background: var(--bg-subtle) !important; border: 1px solid var(--border) !important;
    border-radius: 10px !important; padding: 4px !important; margin-bottom: 1.25rem !important;
}}

/* Brand header */
.brand {{ display: flex; align-items: center; gap: 0.7rem; }}
.brand-mark {{
    width: 30px; height: 30px; border-radius: 8px; background: var(--accent); color: #fff;
    display: inline-flex; align-items: center; justify-content: center; font-weight: 700; font-size: 0.9rem;
}}
.brand-name {{ font-size: 1.2rem; font-weight: 700; letter-spacing: -0.02em; color: var(--text); }}
.brand-sub {{ font-size: 0.78rem; color: var(--text-muted); margin-top: 2px; }}

/* Chapter header — the question this tab answers, and the answer */
.chapter {{ margin: 0.25rem 0 1.1rem; }}
.chapter-eyebrow {{
    font-size: 0.7rem; font-weight: 600; color: var(--accent);
    text-transform: uppercase; letter-spacing: 0.08em;
}}
.chapter-question {{ font-size: 1.45rem; font-weight: 700; letter-spacing: -0.02em; color: var(--text); margin-top: 0.2rem; }}
.chapter-answer {{ font-size: 0.92rem; color: var(--text-muted); margin-top: 0.3rem; max-width: 900px; line-height: 1.5; }}
.chapter-answer strong {{ color: var(--text); }}

/* KPI cards */
.metric-card {{
    background: var(--card); border: 1px solid var(--border); border-radius: var(--radius);
    padding: 1.15rem 1.3rem; box-shadow: var(--shadow); height: 100%;
}}
.metric-label {{ font-size: 0.72rem; color: var(--text-muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; }}
.metric-value {{
    font-family: 'JetBrains Mono', monospace !important; font-size: 1.6rem; font-weight: 600;
    color: var(--text); letter-spacing: -0.03em; margin-top: 0.3rem;
}}
.metric-delta {{
    font-family: 'JetBrains Mono', monospace !important; font-size: 0.72rem; font-weight: 500;
    margin-top: 0.45rem; padding: 2px 8px; border-radius: 6px; display: inline-flex; align-items: center; gap: 3px;
}}
.delta-up {{ color: var(--green); background: var(--green-muted); }}
.delta-down {{ color: var(--red); background: var(--red-muted); }}
.delta-neutral {{ color: var(--text-muted); background: var(--bg-subtle); }}

/* Chart cards: keyed st.container(key="card-...") so the border really wraps the chart */
div[class*="st-key-card-"] {{
    background: var(--card); border: 1px solid var(--border); border-radius: var(--radius);
    padding: 1.15rem 1.3rem 0.6rem; box-shadow: var(--shadow); gap: 0.25rem !important;
}}
.chart-title {{ font-size: 0.95rem; font-weight: 600; color: var(--text); line-height: 1.35; }}
.chart-subtitle {{ font-size: 0.75rem; color: var(--text-muted); margin: 0.15rem 0 0.4rem; }}

/* So-what callout */
.callout-card {{
    background: var(--bg-subtle); border: 1px solid var(--border); border-left: 3px solid var(--accent);
    border-radius: var(--radius); padding: 1.05rem 1.3rem; margin: 0.4rem 0 1rem;
    font-size: 0.85rem; line-height: 1.6; color: var(--text);
}}
.callout-title {{
    font-weight: 600; font-size: 0.7rem; margin-bottom: 0.45rem; color: var(--accent);
    text-transform: uppercase; letter-spacing: 0.08em;
}}
.callout-card ul {{ margin: 0; padding-left: 1.1rem; }}
.callout-card li {{ margin-bottom: 0.2rem; }}

/* Tables */
.table-scroll {{ overflow-x: auto; padding-bottom: 0.6rem; }}
.data-table {{ width: 100%; border-collapse: separate; border-spacing: 0; font-size: 0.8rem; }}
.data-table th {{
    text-align: left; padding: 0.6rem 0.75rem; color: var(--text-muted); font-weight: 600; font-size: 0.7rem;
    text-transform: uppercase; letter-spacing: 0.04em; border-bottom: 1px solid var(--border); white-space: nowrap;
}}
.data-table th.num, .data-table td.num {{ text-align: right; font-family: 'JetBrains Mono', monospace !important; }}
.data-table td {{ padding: 0.6rem 0.75rem; color: var(--text); border-bottom: 1px solid var(--border-subtle); }}
.data-table tbody tr:hover td {{ background-color: var(--card-hover); }}
.data-table tr:last-child td {{ border-bottom: none; }}
.mono {{ font-family: 'JetBrains Mono', monospace !important; font-size: 0.76rem; }}
.swatch {{ display: inline-block; width: 9px; height: 9px; border-radius: 3px; margin-right: 7px; vertical-align: baseline; }}

/* Status badges (reserved status colors, always paired with a text label) */
.badge {{ display: inline-block; padding: 2px 9px; border-radius: 6px; font-size: 0.71rem; font-weight: 500; white-space: nowrap; }}
.badge-green {{ color: var(--green); background: var(--green-muted); }}
.badge-red {{ color: var(--red); background: var(--red-muted); }}
.badge-amber {{ color: var(--amber); background: var(--amber-muted); }}
.badge-blue {{ color: var(--accent); background: var(--accent-bg); }}

[data-testid="stHorizontalBlock"] {{ gap: 1.1rem !important; }}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 3. Component & Plotly Helpers
# ---------------------------------------------------------------------------


def get_plot_layout(height: int = 330) -> dict:
    axis = dict(
        gridcolor=T["grid"], zerolinecolor=T["grid"], linecolor=T["border"],
        tickfont=dict(size=10, color=T["text_muted"]), title_font=dict(size=11, color=T["text_muted"]),
    )
    return dict(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color=T["text_muted"], size=11),
        margin=dict(l=8, r=8, t=12, b=8),
        hovermode="x unified",
        hoverlabel=dict(bgcolor=T["card"], bordercolor=T["border"], font=dict(color=T["text"], size=11)),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
            font=dict(size=10.5, color=T["text_muted"]), title_text="",
        ),
        xaxis=dict(axis),
        yaxis=dict(axis),
    )


def color_map(values: list[str]) -> dict[str, str]:
    """Fixed entity→color mapping (sorted, from the unfiltered data) so filters never repaint survivors."""
    # shortcut: >8 entities reuse hues; fold extras into "Other" if a 9th channel/content group appears.
    return {v: T["series"][i % len(T["series"])] for i, v in enumerate(sorted(values))}


def chapter_header(eyebrow: str, question: str, answer_html: str) -> None:
    st.markdown(
        f"""
        <div class="chapter">
            <div class="chapter-eyebrow">{html.escape(eyebrow)}</div>
            <div class="chapter-question">{html.escape(question)}</div>
            <div class="chapter-answer">{answer_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: str, delta: str | None = None, delta_type: str = "up") -> None:
    arrow = "↑" if delta_type == "up" else ("↓" if delta_type == "down" else "•")
    delta_html = (
        f'<div class="metric-delta delta-{delta_type}">{arrow} {html.escape(delta)}</div>' if delta else ""
    )
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{html.escape(label)}</div>
            <div class="metric-value">{html.escape(value)}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _card_header(key: str, title: str, subtitle: str, height: int | None = None):
    box = st.container(key=f"card-{key}", height=height or "content", border=False)
    box.markdown(
        f'<div class="chart-title">{html.escape(title)}</div>'
        f'<div class="chart-subtitle">{html.escape(subtitle)}</div>',
        unsafe_allow_html=True,
    )
    return box


def render_chart_card(key: str, title: str, subtitle: str, fig: go.Figure, height: int | None = None) -> None:
    """Title is the insight headline (what to conclude); subtitle says how to read the chart."""
    _card_header(key, title, subtitle, height).plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def render_table_card(
    key: str, title: str, subtitle: str, headers: list[tuple[str, bool]], rows: list[list[str]], height: int | None = None
) -> None:
    """headers: (label, is_numeric). Cells are pre-escaped HTML strings."""
    th = "".join(f'<th class="num">{h}</th>' if num else f"<th>{h}</th>" for h, num in headers)
    body = "".join(
        "<tr>" + "".join(
            f'<td class="num">{c}</td>' if headers[i][1] else f"<td>{c}</td>" for i, c in enumerate(r)
        ) + "</tr>"
        for r in rows
    )
    _card_header(key, title, subtitle, height).markdown(
        f'<div class="table-scroll"><table class="data-table"><thead><tr>{th}</tr></thead>'
        f"<tbody>{body}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def so_what(title: str, bullets: list[str]) -> None:
    items = "".join(f"<li>{b}</li>" for b in bullets)
    st.markdown(
        f'<div class="callout-card"><div class="callout-title">{html.escape(title)}</div><ul>{items}</ul></div>',
        unsafe_allow_html=True,
    )


def engagement_badge(rate: float) -> str:
    pct = f"{rate * 100:.1f}%"
    if rate >= 0.70:
        return f'<span class="badge badge-green">{pct}</span>'
    if rate >= 0.55:
        return f'<span class="badge badge-amber">{pct}</span>'
    return f'<span class="badge badge-red">{pct}</span>'


def swatch(name: str, cmap: dict[str, str]) -> str:
    return f'<span class="swatch" style="background:{cmap.get(name, T["text_dim"])}"></span><strong>{html.escape(name)}</strong>'


# ---------------------------------------------------------------------------
# 4. Header & Data Loading
# ---------------------------------------------------------------------------
head_left, head_right = st.columns([8.5, 1.5])
with head_left:
    st.markdown(
        """
        <div class="brand">
            <span class="brand-mark">◆</span>
            <div>
                <div class="brand-name">GA4 Audience &amp; Content Analytics</div>
                <div class="brand-sub">BigQuery Production Marts (<code>ga4_prod</code>) · dbt-verified Pipeline · Nov 01, 2020 – Jan 31, 2021</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with head_right:
    theme_label = "☀️ Light" if IS_DARK else "🌙 Dark"
    st.button(theme_label, on_click=toggle_theme, width="stretch")

try:
    with st.spinner("Loading production BigQuery marts..."):
        df_channel_all = load_channel_daily()
        df_content_all = load_content_daily()
        df_funnel_all = load_funnel_daily()
        df_cohorts_all = load_retention_cohorts()
except Exception as exc:
    st.error(
        f"**Unable to load BigQuery data:** {exc}\n\n"
        "Verify that `GCP_PROJECT_ID` and credentials are configured in `.env` (or Streamlit secrets) "
        "and that `dbt build --target prod` has materialized `ga4_prod`."
    )
    st.stop()

if df_channel_all.empty:
    st.warning("No rows returned from `ga4_prod.fct_daily_channel_performance`.")
    st.stop()

# ---------------------------------------------------------------------------
# 5. Global Interactive Filter Bar
# ---------------------------------------------------------------------------
min_dt = df_channel_all["event_date"].min().date()
max_dt = df_channel_all["event_date"].max().date()
all_channels = sorted(df_channel_all["channel_group"].dropna().unique().tolist())
all_devices = sorted(df_channel_all["device_category"].dropna().unique().tolist())

CHANNEL_COLORS = color_map(all_channels)
CONTENT_COLORS = color_map(df_content_all["content_group"].dropna().unique().tolist())

f_col1, f_col2, f_col3 = st.columns([2.4, 3.8, 2.8])
with f_col1:
    date_selection = st.date_input("Date Range", value=(min_dt, max_dt), min_value=min_dt, max_value=max_dt)
with f_col2:
    selected_channels = st.multiselect("Acquisition Channel", options=all_channels, default=all_channels)
with f_col3:
    selected_devices = st.multiselect("Device Category", options=all_devices, default=all_devices)

if isinstance(date_selection, tuple) and len(date_selection) == 2:
    start_dt, end_dt = date_selection
else:
    start_dt = end_dt = date_selection if not isinstance(date_selection, tuple) else date_selection[0]

if not selected_channels:
    selected_channels = all_channels
if not selected_devices:
    selected_devices = all_devices

df_channel = df_channel_all[
    (df_channel_all["event_date"].dt.date >= start_dt)
    & (df_channel_all["event_date"].dt.date <= end_dt)
    & (df_channel_all["channel_group"].isin(selected_channels))
    & (df_channel_all["device_category"].isin(selected_devices))
].copy()

df_content = df_content_all[
    (df_content_all["event_date"].dt.date >= start_dt) & (df_content_all["event_date"].dt.date <= end_dt)
].copy()

df_funnel = df_funnel_all[
    (df_funnel_all["event_date"].dt.date >= start_dt)
    & (df_funnel_all["event_date"].dt.date <= end_dt)
    & (df_funnel_all["channel_group"].isin(selected_channels))
    & (df_funnel_all["device_category"].isin(selected_devices))
].copy()

if df_channel.empty:
    st.info("No data matches the selected filter combination. Adjust your filters above.")
    st.stop()

date_label = f"{start_dt.strftime('%b %d, %Y')} – {end_dt.strftime('%b %d, %Y')}"

# ---------------------------------------------------------------------------
# 6. Shared aggregates (used across chapters so numbers always agree)
# ---------------------------------------------------------------------------
total_sessions = int(df_channel["sessions"].sum())
total_users = int(df_channel["users"].sum())
total_engaged = int(df_channel["engaged_sessions"].sum())
total_conversions = int(df_channel["conversions"].sum())
total_eng_sec = float(df_channel["total_engagement_time_sec"].sum())
eng_rate = total_engaged / total_sessions if total_sessions else 0.0
avg_eng_sec = total_eng_sec / total_sessions if total_sessions else 0.0
conv_rate = total_conversions / total_sessions if total_sessions else 0.0

ch_summary = (
    df_channel.groupby("channel_group", as_index=False)
    .agg(
        sessions=("sessions", "sum"),
        users=("users", "sum"),
        new_users=("new_users", "sum"),
        engaged_sessions=("engaged_sessions", "sum"),
        total_eng_sec=("total_engagement_time_sec", "sum"),
        page_views=("page_views", "sum"),
        conversions=("conversions", "sum"),
    )
    .sort_values("sessions", ascending=False)
)
_sess = ch_summary["sessions"].clip(lower=1)
ch_summary["share"] = ch_summary["sessions"] / max(total_sessions, 1)
ch_summary["eng_rate"] = ch_summary["engaged_sessions"] / _sess
ch_summary["avg_sec"] = ch_summary["total_eng_sec"] / _sess
ch_summary["conv_rate"] = ch_summary["conversions"] / _sess
ch_summary["new_share"] = ch_summary["new_users"] / ch_summary["users"].clip(lower=1)
ch_summary["pages_per_sess"] = ch_summary["page_views"] / _sess

top_channel = ch_summary.iloc[0]
best_conv = ch_summary[ch_summary["sessions"] >= 500].sort_values("conv_rate", ascending=False)
best_conv = best_conv.iloc[0] if not best_conv.empty else top_channel

# ---------------------------------------------------------------------------
# 7. Chapter Tabs
# ---------------------------------------------------------------------------
tab_exec, tab_acq, tab_content = st.tabs(
    ["1 · Reach", "2 · Acquisition", "3 · Engagement & Retention"]
)

# ===========================================================================
# CHAPTER 1: Reach — how big is the audience, and is it growing?
# ===========================================================================
with tab_exec:
    daily_ts = compute_daily_anomalies(df_channel)
    mid_idx = max(len(daily_ts) // 2, 1)
    first_half = daily_ts.iloc[:mid_idx]
    second_half = daily_ts.iloc[mid_idx:]

    def _period_delta(curr: float, prev: float, is_pp: bool = False) -> tuple[str, str]:
        if prev <= 0:
            return ("Selected window", "neutral")
        if is_pp:
            diff_pp = (curr - prev) * 100.0
            return (f"{diff_pp:+.1f} pp vs. prior half", "up" if diff_pp >= 0 else "down")
        pct = ((curr - prev) / prev) * 100.0
        return (f"{pct:+.1f}% vs. prior half", "up" if pct >= 0 else "down")

    s_curr = float(second_half["sessions"].mean()) if not second_half.empty else 0.0
    s_prev = float(first_half["sessions"].mean()) if not first_half.empty else 0.0
    s_delta, s_type = _period_delta(s_curr, s_prev)
    e1 = first_half["engaged_sessions"].sum() / max(first_half["sessions"].sum(), 1)
    e2 = second_half["engaged_sessions"].sum() / max(second_half["sessions"].sum(), 1)
    e_delta, e_type = _period_delta(float(e2), float(e1), is_pp=True)
    c1_r = first_half["conversions"].sum() / max(first_half["sessions"].sum(), 1)
    c2_r = second_half["conversions"].sum() / max(second_half["sessions"].sum(), 1)
    c_delta, c_type = _period_delta(float(c2_r), float(c1_r), is_pp=True)

    anomalies = daily_ts[daily_ts["is_anomaly"]]
    peak_day = daily_ts.loc[daily_ts["sessions"].idxmax()]
    trend_word = "grew" if s_curr >= s_prev else "declined"
    trend_pct = abs((s_curr - s_prev) / s_prev * 100) if s_prev else 0.0

    chapter_header(
        "Chapter 1 · Reach",
        "How big is our audience, and is it growing?",
        f"<strong>{total_sessions:,}</strong> sessions from <strong>{total_users:,}</strong> users in {date_label}. "
        f"Average daily traffic <strong>{trend_word} {trend_pct:.1f}%</strong> in the second half of the window, "
        f"with <strong>{eng_rate * 100:.1f}%</strong> of sessions engaged.",
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        metric_card("Sessions", f"{total_sessions:,}", delta=s_delta, delta_type=s_type)
    with k2:
        metric_card("Users", f"{total_users:,}", delta="Sum of daily users", delta_type="neutral")
    with k3:
        metric_card("Engagement Rate", f"{eng_rate * 100:.1f}%", delta=e_delta, delta_type=e_type)
    with k4:
        metric_card("Avg Engagement", f"{avg_eng_sec:.1f}s", delta=f"{total_engaged:,} engaged", delta_type="neutral")
    with k5:
        metric_card("Conversion Rate", f"{conv_rate * 100:.2f}%", delta=c_delta, delta_type=c_type)

    st.write("")

    # Sessions = the story (accent); benchmarks = context (neutral grays); anomalies = status red.
    fig_ts = go.Figure()
    fig_ts.add_trace(go.Scatter(
        x=daily_ts["event_date"], y=daily_ts["sessions"], mode="lines", name="Daily sessions",
        line=dict(color=T["accent"], width=2), fill="tozeroy", fillcolor=T["accent_bg"],
        hovertemplate="Sessions: %{y:,}<extra></extra>",
    ))
    fig_ts.add_trace(go.Scatter(
        x=daily_ts["event_date"], y=daily_ts["sessions_7d_ma"], mode="lines", name="7-day avg",
        line=dict(color=T["text_muted"], width=2), hovertemplate="7-day avg: %{y:,.0f}<extra></extra>",
    ))
    fig_ts.add_trace(go.Scatter(
        x=daily_ts["event_date"], y=daily_ts["sessions_28d_baseline"], mode="lines", name="28-day baseline",
        line=dict(color=T["text_dim"], width=1.5, dash="dot"), hovertemplate="28-day baseline: %{y:,.0f}<extra></extra>",
    ))
    if not anomalies.empty:
        fig_ts.add_trace(go.Scatter(
            x=anomalies["event_date"], y=anomalies["sessions"], mode="markers", name="Anomaly (|z| > 2σ)",
            marker=dict(color=T["bad"], size=9, line=dict(color=T["card"], width=2)),
            customdata=anomalies["z_score"],
            hovertemplate="Anomaly · z = %{customdata:+.2f}<extra></extra>",
        ))
    fig_ts.add_annotation(
        x=peak_day["event_date"], y=peak_day["sessions"], text=f"Peak · {int(peak_day['sessions']):,}",
        showarrow=True, arrowhead=0, arrowcolor=T["text_dim"], ax=0, ay=-28,
        font=dict(size=10, color=T["text"]), bgcolor=T["card"], bordercolor=T["border"], borderpad=3,
    )
    fig_ts.update_layout(**get_plot_layout(height=360))
    fig_ts.update_xaxes(tickformat="%b %d", hoverformat="%a, %b %d, %Y")
    fig_ts.update_yaxes(title_text=None, rangemode="tozero")
    render_chart_card(
        "ts",
        f"Daily traffic peaked on {peak_day['event_date'].strftime('%b %d')} — "
        f"{len(anomalies)} day(s) broke the ±2σ alert band",
        "Daily sessions vs. 7-day and 28-day benchmarks · red dots = days outside the trailing 14-day ±2σ band",
        fig_ts,
    )

    # Same fixed height for both cards: fits all scorecard rows (48px leaves slack for wrapped names),
    # floor of 330 keeps the chart readable when filtered to 1-2 channels.
    row_card_h = max(330, 120 + 48 * (len(ch_summary) + 1))
    col_mix, col_tbl = st.columns([1.25, 1.0])
    with col_mix:
        df_weekly = df_channel.copy()
        df_weekly["week_start"] = df_weekly["event_date"] - pd.to_timedelta(df_weekly["event_date"].dt.day_of_week, unit="D")
        weekly_mix = df_weekly.groupby(["week_start", "channel_group"], as_index=False)["sessions"].sum()
        fig_mix = px.area(
            weekly_mix, x="week_start", y="sessions", color="channel_group",
            color_discrete_map=CHANNEL_COLORS,
            category_orders={"channel_group": ch_summary["channel_group"].tolist()},
        )
        # Area fill defaults to the line color, so set fillcolor explicitly; the surface-colored line is the 1px gap.
        fig_mix.for_each_trace(lambda t: t.update(fillcolor=CHANNEL_COLORS[t.name], line=dict(width=1, color=T["card"])))
        fig_mix.update_traces(hovertemplate="%{y:,}")
        fig_mix.update_layout(**get_plot_layout(height=row_card_h - 95))
        fig_mix.update_xaxes(tickformat="%b %d", title_text=None, hoverformat="Week of %b %d")
        fig_mix.update_yaxes(title_text=None)
        render_chart_card(
            "mix",
            f"{top_channel['channel_group']} drives {top_channel['share'] * 100:.0f}% of all sessions",
            "Weekly sessions stacked by acquisition channel (largest at the bottom)",
            fig_mix,
            height=row_card_h,
        )

    with col_tbl:
        render_table_card(
            "ch-summary",
            "Channel scorecard",
            "Weighted rates recomputed across the selected filters",
            [("Channel", False), ("Sessions", True), ("Engaged", True), ("Avg time", True), ("Conv.", True)],
            [
                [
                    swatch(str(r.channel_group), CHANNEL_COLORS),
                    f"{int(r.sessions):,}",
                    engagement_badge(float(r.eng_rate)),
                    f"{float(r.avg_sec):.1f}s",
                    f"{float(r.conv_rate) * 100:.2f}%",
                ]
                for r in ch_summary.itertuples(index=False)
            ],
            height=row_card_h,
        )

    so_what(
        "So what",
        [
            f"<strong>{html.escape(str(top_channel['channel_group']))}</strong> is the volume engine "
            f"(<span class='mono'>{int(top_channel['sessions']):,}</span> sessions, "
            f"<span class='mono'>{top_channel['share'] * 100:.1f}%</span> share) — protect it.",
            f"<strong>{html.escape(str(best_conv['channel_group']))}</strong> converts best among major channels at "
            f"<span class='mono'>{float(best_conv['conv_rate']) * 100:.2f}%</span> — the strongest case for more investment.",
            f"Investigate the <strong>{len(anomalies)}</strong> anomaly day(s) for campaigns, outages, or tracking changes "
            "before reading trends into them.",
        ],
    )

# ===========================================================================
# CHAPTER 2: Acquisition — where do visitors come from, and on what device?
# ===========================================================================
with tab_acq:
    dev_summary = (
        df_channel.groupby("device_category", as_index=False)
        .agg(sessions=("sessions", "sum"), engaged_sessions=("engaged_sessions", "sum"), conversions=("conversions", "sum"))
        .sort_values("sessions", ascending=True)
    )
    dev_summary["eng_rate"] = dev_summary["engaged_sessions"] / dev_summary["sessions"].clip(lower=1)
    dev_summary["share"] = dev_summary["sessions"] / max(total_sessions, 1)
    top_dev = dev_summary.iloc[-1]
    newest = ch_summary[ch_summary["sessions"] >= 500].sort_values("new_share", ascending=False)
    newest = newest.iloc[0] if not newest.empty else top_channel

    chapter_header(
        "Chapter 2 · Acquisition",
        "Where do our visitors come from?",
        f"<strong>{html.escape(str(top_channel['channel_group']))}</strong> brings the most traffic, "
        f"<strong>{html.escape(str(newest['channel_group']))}</strong> brings the most new users "
        f"({newest['new_share'] * 100:.0f}% new), and <strong>{top_dev['share'] * 100:.0f}%</strong> of sessions "
        f"happen on <strong>{html.escape(str(top_dev['device_category']).lower())}</strong>.",
    )

    acq_left, acq_right = st.columns([1.35, 1.0])
    with acq_left:
        # Horizontal bars in channel color: one measure, one axis, ranked.
        ch_sorted = ch_summary.sort_values("sessions", ascending=True)
        fig_ch = go.Figure(go.Bar(
            y=ch_sorted["channel_group"], x=ch_sorted["sessions"], orientation="h",
            marker=dict(color=[CHANNEL_COLORS[c] for c in ch_sorted["channel_group"]], cornerradius=4),
            text=[f"{s:,} · {r * 100:.2f}% conv." for s, r in zip(ch_sorted["sessions"], ch_sorted["conv_rate"])],
            textposition="outside", textfont=dict(size=10, color=T["text_muted"]), cliponaxis=False,
            hovertemplate="%{y}<br>Sessions: %{x:,}<extra></extra>",
        ))
        ch_layout = get_plot_layout(height=330)
        ch_layout["hovermode"] = "closest"
        ch_layout["showlegend"] = False
        ch_layout["margin"] = dict(l=8, r=110, t=8, b=8)
        ch_layout["xaxis"]["showgrid"] = False
        ch_layout["xaxis"]["showticklabels"] = False
        fig_ch.update_layout(**ch_layout, bargap=0.35)
        render_chart_card(
            "ch-bars",
            "Sessions by channel",
            "Ranked by volume · label shows sessions and conversion rate",
            fig_ch,
        )

    with acq_right:
        # Replaces the old dual-axis chart: sessions as bars, engagement rate as the label.
        fig_dev = go.Figure(go.Bar(
            y=dev_summary["device_category"].str.title(), x=dev_summary["sessions"], orientation="h",
            marker=dict(color=T["accent"], cornerradius=4),
            text=[f"{s * 100:.0f}% of sessions · {e * 100:.0f}% engaged" for s, e in zip(dev_summary["share"], dev_summary["eng_rate"])],
            textposition="outside", textfont=dict(size=10, color=T["text_muted"]), cliponaxis=False,
            hovertemplate="%{y}<br>Sessions: %{x:,}<extra></extra>",
        ))
        dev_layout = get_plot_layout(height=330)
        dev_layout["hovermode"] = "closest"
        dev_layout["showlegend"] = False
        dev_layout["margin"] = dict(l=8, r=170, t=8, b=8)
        dev_layout["xaxis"]["showgrid"] = False
        dev_layout["xaxis"]["showticklabels"] = False
        fig_dev.update_layout(**dev_layout, bargap=0.45)
        render_chart_card(
            "dev",
            f"{str(top_dev['device_category']).title()} dominates traffic",
            "Sessions by device · label shows share of sessions and engagement rate",
            fig_dev,
        )

    render_table_card(
        "acq-matrix",
        "Acquisition channel matrix",
        "Volume, new-audience share, depth and conversion efficiency per channel",
        [("Channel", False), ("Sessions", True), ("New users", True), ("Engaged", True), ("Pages / sess", True), ("Conv.", True)],
        [
            [
                swatch(str(r.channel_group), CHANNEL_COLORS),
                f"{int(r.sessions):,}",
                f"{float(r.new_share) * 100:.1f}%",
                engagement_badge(float(r.eng_rate)),
                f"{float(r.pages_per_sess):.2f}",
                f"{float(r.conv_rate) * 100:.2f}%",
            ]
            for r in ch_summary.itertuples(index=False)
        ],
    )

    landing_df = (
        df_content[df_content["entrances"] > 0]
        .groupby(["page_path", "content_group"], as_index=False)
        .agg(
            entrances=("entrances", "sum"),
            page_views=("page_views", "sum"),
            exits=("exits", "sum"),
            total_eng_sec=("total_engagement_time_sec", "sum"),
            assisted_conversions=("assisted_conversions", "sum"),
        )
        .sort_values("entrances", ascending=False)
        .head(15)
    )
    landing_df["exit_rate"] = landing_df["exits"] / landing_df["page_views"].clip(lower=1)
    landing_df["avg_sec"] = landing_df["total_eng_sec"] / landing_df["page_views"].clip(lower=1)

    render_table_card(
        "landing",
        "Top 15 landing pages",
        f"Where sessions start · ranked by entrances across {date_label}",
        [("Page path", False), ("Content group", False), ("Entrances", True), ("Page views", True),
         ("Avg time / view", True), ("Exit rate", True), ("Assisted conv.", True)],
        [
            [
                f'<span class="mono">{html.escape(str(r.page_path))}</span>',
                swatch(str(r.content_group), CONTENT_COLORS),
                f"{int(r.entrances):,}",
                f"{int(r.page_views):,}",
                f"{float(r.avg_sec):.1f}s",
                f"{float(r.exit_rate) * 100:.1f}%",
                f"{int(r.assisted_conversions):,}",
            ]
            for r in landing_df.itertuples(index=False)
        ],
    )

    bullets = []
    dev_idx = dev_summary.set_index("device_category")
    if "desktop" in dev_idx.index and "mobile" in dev_idx.index:
        z_eng = two_proportion_z_test(
            int(dev_idx.loc["desktop", "engaged_sessions"]), int(dev_idx.loc["desktop", "sessions"]),
            int(dev_idx.loc["mobile", "engaged_sessions"]), int(dev_idx.loc["mobile", "sessions"]),
        )
        z_conv = two_proportion_z_test(
            int(dev_idx.loc["desktop", "conversions"]), int(dev_idx.loc["desktop", "sessions"]),
            int(dev_idx.loc["mobile", "conversions"]), int(dev_idx.loc["mobile", "sessions"]),
        )

        def _sig(z: dict) -> str:
            return (
                '<span class="badge badge-green">Significant</span>' if z["significant"]
                else '<span class="badge badge-amber">Not significant</span>'
            )

        if z_eng and z_conv:
            bullets += [
                f"<strong>Desktop vs. mobile engagement:</strong> <span class='mono'>{z_eng['p1']*100:.2f}%</span> vs. "
                f"<span class='mono'>{z_eng['p2']*100:.2f}%</span> (<span class='mono'>{z_eng['diff_pp']:+.2f} pp</span>, "
                f"p=<span class='mono'>{z_eng['p_value']:.3g}</span>) {_sig(z_eng)}",
                f"<strong>Desktop vs. mobile conversion:</strong> <span class='mono'>{z_conv['p1']*100:.2f}%</span> vs. "
                f"<span class='mono'>{z_conv['p2']*100:.2f}%</span> (<span class='mono'>{z_conv['diff_pp']:+.2f} pp</span>, "
                f"p=<span class='mono'>{z_conv['p_value']:.3g}</span>) {_sig(z_conv)}",
            ]
    bullets.append(
        "<strong>AI / generative search readiness:</strong> <code>int_ga4__channel_groupings</code> has a unit-tested "
        "<em>AI / Generative Search</em> rule (chatgpt.com, perplexity.ai, claude.ai, copilot, gemini). "
        "This Nov 2020 – Jan 2021 sample has zero AI referrals; a current GA4 export surfaces them automatically."
    )
    so_what("So what", bullets)

# ===========================================================================
# CHAPTER 3: Engagement & Retention — what do visitors do, and do they return?
# ===========================================================================
with tab_content:
    cg_df = (
        df_content.groupby("content_group", as_index=False)
        .agg(
            page_views=("page_views", "sum"),
            unique_sessions=("unique_sessions", "sum"),
            total_eng_sec=("total_engagement_time_sec", "sum"),
            assisted_conversions=("assisted_conversions", "sum"),
        )
        .sort_values("page_views", ascending=False)
    )
    cg_df["avg_sec"] = cg_df["total_eng_sec"] / cg_df["page_views"].clip(lower=1)

    s1 = int(df_funnel["step_1_visited_sessions"].sum())
    s2 = int(df_funnel["step_2_engaged_sessions"].sum())
    s3 = int(df_funnel["step_3_action_sessions"].sum())
    s4 = int(df_funnel["step_4_converted_sessions"].sum())
    steps = [s1, s2, s3, s4]
    step_names = ["Visited", "Engaged", "Key action", "Converted"]
    drops = [(steps[i] - steps[i + 1]) / max(steps[i], 1) for i in range(3)]
    worst = int(np.argmax(drops))

    week1 = df_cohorts_all[df_cohorts_all["weeks_since_first_visit"] == 1]
    w1_ret = (
        week1["returning_users"].sum() / max(week1["cohort_size"].sum(), 1) if not week1.empty else 0.0
    )

    chapter_header(
        "Chapter 3 · Engagement & Retention",
        "What do visitors do, and do they come back?",
        f"<strong>{(s4 / max(s1, 1)) * 100:.2f}%</strong> of sessions convert. The biggest leak is "
        f"<strong>{step_names[worst]} → {step_names[worst + 1]}</strong> ({drops[worst] * 100:.0f}% drop off), "
        f"and about <strong>{w1_ret * 100:.1f}%</strong> of new users return in their second week.",
    )

    c_left, c_right = st.columns([1.2, 1.0])
    with c_left:
        fig_quad = px.scatter(
            cg_df, x="page_views", y="avg_sec", size="assisted_conversions", color="content_group",
            text="content_group", size_max=44, color_discrete_map=CONTENT_COLORS,
            hover_data={"page_views": ":,", "avg_sec": ":.1f", "assisted_conversions": ":,", "content_group": False},
        )
        fig_quad.update_traces(
            textposition="top center", textfont=dict(size=10, color=T["text"]),
            marker=dict(line=dict(color=T["card"], width=2), opacity=0.9),
        )
        avg_x = float(cg_df["page_views"].mean())
        avg_y = float(cg_df["avg_sec"].mean())
        fig_quad.add_vline(x=avg_x, line_dash="dot", line_color=T["text_dim"])
        fig_quad.add_hline(y=avg_y, line_dash="dot", line_color=T["text_dim"])
        for xr, yr, label in [(0.02, 0.98, "Hidden gems ↑ depth, ↓ reach"), (0.98, 0.98, "Stars ↑ depth, ↑ reach"),
                              (0.02, 0.02, "Rethink ↓ depth, ↓ reach"), (0.98, 0.02, "Skimmed ↓ depth, ↑ reach")]:
            fig_quad.add_annotation(
                xref="paper", yref="paper", x=xr, y=yr, text=label, showarrow=False,
                xanchor="left" if xr < 0.5 else "right", yanchor="top" if yr > 0.5 else "bottom",
                font=dict(size=10, color=T["text_dim"]),
            )
        quad_layout = get_plot_layout(height=380)
        quad_layout["hovermode"] = "closest"
        quad_layout["showlegend"] = False
        quad_layout["xaxis"]["title"] = "Page views (reach)"
        quad_layout["yaxis"]["title"] = "Avg engagement / view, sec (depth)"
        fig_quad.update_layout(**quad_layout)
        render_chart_card(
            "quad",
            "Which content earns both reach and attention?",
            "Bubble size = assisted conversions · dotted lines = group averages",
            fig_quad,
        )

    with c_right:
        # Funnel: one hue (it is one measure), the leakiest step called out in status red.
        fig_funnel = go.Figure(go.Funnel(
            y=step_names, x=steps,
            texttemplate="%{value:,} · %{percentInitial:.1%}",
            # inside wide bars, outside narrow ones so no label is clipped or hidden
            textposition=["inside" if s >= 0.25 * max(s1, 1) else "outside" for s in steps],
            textfont=dict(color=["#ffffff" if s >= 0.25 * max(s1, 1) else T["text"] for s in steps], size=11),
            marker=dict(color=[T["accent"]] * 4),
            connector=dict(fillcolor=T["bg_subtle"], line=dict(color=T["border"], width=1)),
            hovertemplate="%{y}: %{x:,} sessions<br>%{percentPrevious:.1%} of previous step<extra></extra>",
        ))
        fig_funnel.add_annotation(
            xref="paper", yref="y", x=1, y=step_names[worst + 1], xanchor="right", yshift=-22, showarrow=False,
            text=f"▼ {drops[worst] * 100:.0f}% lost here", font=dict(size=10, color=T["bad"]),
        )
        funnel_layout = get_plot_layout(height=380)
        funnel_layout["hovermode"] = "closest"
        funnel_layout["margin"] = dict(l=8, r=16, t=12, b=8)
        fig_funnel.update_layout(**funnel_layout)
        render_chart_card(
            "funnel",
            f"Biggest leak: {step_names[worst]} → {step_names[worst + 1]}",
            f"Session funnel · overall conversion {(s4 / max(s1, 1)) * 100:.2f}% · monotonicity tested in dbt",
            fig_funnel,
        )

    cohort_pivot = df_cohorts_all.pivot(
        index="cohort_week", columns="weeks_since_first_visit", values="retention_rate"
    ).sort_index(ascending=True)
    cohort_sizes = (
        df_cohorts_all[df_cohorts_all["weeks_since_first_visit"] == 0].set_index("cohort_week")["cohort_size"].to_dict()
    )
    y_labels = [f"{dt.strftime('%b %d')}  (n={int(cohort_sizes.get(dt, 0)):,})" for dt in cohort_pivot.index]
    x_labels = [f"Week {int(w)}" for w in cohort_pivot.columns]
    z_pct = (cohort_pivot.values * 100.0).astype(float)
    text_matrix = [["" if np.isnan(v) else f"{v:.1f}%" for v in row] for row in z_pct]
    seq = T["seq"]

    fig_cohort = go.Figure(go.Heatmap(
        z=z_pct, x=x_labels, y=y_labels, text=text_matrix, texttemplate="%{text}",
        textfont=dict(size=10, family="JetBrains Mono, monospace"),
        colorscale=[[i / (len(seq) - 1), c] for i, c in enumerate(seq)],
        zmin=0, zmax=25, xgap=2, ygap=2,
        colorbar=dict(
            title=dict(text="Retention", font=dict(color=T["text_muted"], size=10)), ticksuffix="%",
            tickfont=dict(color=T["text_muted"], size=10), outlinewidth=0, thickness=10,
        ),
        hovertemplate="Cohort %{y}<br>%{x}: %{z:.2f}% returned<extra></extra>",
    ))
    cohort_layout = get_plot_layout(height=440)
    cohort_layout["hovermode"] = "closest"
    cohort_layout["yaxis"]["autorange"] = "reversed"
    cohort_layout["xaxis"]["showgrid"] = False
    cohort_layout["yaxis"]["showgrid"] = False
    cohort_layout["xaxis"]["side"] = "top"
    fig_cohort.update_layout(**cohort_layout)
    render_chart_card(
        "cohort",
        f"About {w1_ret * 100:.1f}% of new users come back the following week",
        "Weekly first-visit cohorts (Monday-anchored) · share returning N weeks later · color capped at 25%",
        fig_cohort,
    )

    best_cg = cg_df.sort_values("avg_sec", ascending=False).iloc[0] if not cg_df.empty else None
    bullets = [
        f"Fix the <strong>{step_names[worst]} → {step_names[worst + 1]}</strong> step first: it loses "
        f"<span class='mono'>{steps[worst] - steps[worst + 1]:,}</span> sessions, more than any other step.",
        f"Week-1 retention of <span class='mono'>{w1_ret * 100:.1f}%</span> sets the baseline for re-engagement tests "
        "(newsletters, related-content modules).",
    ]
    if best_cg is not None:
        bullets.insert(
            1,
            f"<strong>{html.escape(str(best_cg['content_group']))}</strong> holds attention longest per view "
            "— surface it more on high-reach pages.",
        )
    so_what("So what", bullets)
