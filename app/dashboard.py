"""GA4 Audience & Content Analytics — Interactive 3-Page Streamlit Dashboard.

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
# 2. Unified Zinc Design System CSS
# ---------------------------------------------------------------------------
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {{
    --bg: {'#09090b' if IS_DARK else '#ffffff'};
    --bg-subtle: {'#0c0c0f' if IS_DARK else '#f9fafb'};
    --card: {'#0c0c0f' if IS_DARK else '#ffffff'};
    --card-hover: {'#131316' if IS_DARK else '#f4f4f5'};
    --border: {'#1e1e24' if IS_DARK else '#e4e4e7'};
    --border-subtle: {'#16161a' if IS_DARK else '#f0f0f2'};
    --text: {'#fafafa' if IS_DARK else '#09090b'};
    --text-muted: #71717a;
    --text-dim: {'#52525b' if IS_DARK else '#a1a1aa'};
    --accent: #2563eb;
    --accent-muted: #1d4ed8;
    --green: {'#22c55e' if IS_DARK else '#16a34a'};
    --green-muted: {'rgba(34,197,94,0.12)' if IS_DARK else 'rgba(22,163,74,0.08)'};
    --red: {'#ef4444' if IS_DARK else '#dc2626'};
    --red-muted: {'rgba(239,68,68,0.12)' if IS_DARK else 'rgba(220,38,38,0.08)'};
    --amber: {'#f59e0b' if IS_DARK else '#d97706'};
    --amber-muted: {'rgba(245,158,11,0.12)' if IS_DARK else 'rgba(217,119,6,0.08)'};
    --shadow: {'none' if IS_DARK else '0 1px 3px rgba(0,0,0,0.04), 0 1px 2px rgba(0,0,0,0.03)'};
    --radius: 10px;
}}

/* Minimal chrome */
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"], .stDeployButton,
div[data-testid="stSidebarCollapsedControl"] {{
    display: none !important;
}}

html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"],
.main, .block-container, section[data-testid="stMain"] {{
    background-color: var(--bg) !important;
    color: var(--text) !important;
    font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
}}

.block-container {{
    padding: 1.75rem 2.25rem 3rem !important;
    max-width: 1360px !important;
}}

/* Ensure filter dropdowns stack above tables and cards */
[data-baseweb="select"], [data-baseweb="popover"], [data-testid="stDateInput"] {{
    position: relative;
    z-index: 30;
}}

/* Filter controls theme alignment */
[data-baseweb="select"] > div, [data-testid="stDateInput"] input {{
    background-color: var(--card) !important;
    border-color: var(--border) !important;
    color: var(--text) !important;
    border-radius: 8px !important;
    transition: border-color 0.15s ease, background-color 0.15s ease;
}}

[data-baseweb="select"] > div:hover {{
    border-color: var(--accent) !important;
}}

label[data-testid="stWidgetLabel"] p {{
    color: var(--text-muted) !important;
    font-size: 0.76rem !important;
    font-weight: 500 !important;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}}

/* Buttons */
.stButton > button {{
    background-color: var(--card) !important;
    color: var(--text) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    transition: all 0.15s ease !important;
}}

.stButton > button:hover {{
    background-color: var(--card-hover) !important;
    border-color: var(--accent) !important;
}}

/* Pill-style tabs */
button[data-baseweb="tab"] {{
    background: transparent !important;
    color: var(--text-muted) !important;
    font-size: 0.84rem !important;
    font-weight: 500 !important;
    padding: 0.55rem 1.05rem !important;
    border: 1px solid transparent !important;
    border-radius: 7px !important;
    transition: all 0.15s ease !important;
}}

button[data-baseweb="tab"]:hover {{
    color: var(--text) !important;
}}

button[data-baseweb="tab"][aria-selected="true"] {{
    color: var(--text) !important;
    background: var(--card) !important;
    border-color: var(--border) !important;
    box-shadow: var(--shadow);
}}

[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {{
    display: none !important;
}}

[data-baseweb="tab-list"] {{
    gap: 4px !important;
    background: var(--bg-subtle) !important;
    border: 1px solid var(--border) !important;
    border-radius: 10px !important;
    padding: 4px !important;
    margin-bottom: 1rem !important;
}}

/* Brand Header */
.brand {{
    display: flex;
    align-items: center;
    gap: 0.7rem;
}}

.brand-mark {{
    width: 30px;
    height: 30px;
    border-radius: 8px;
    background: var(--accent);
    color: #ffffff;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 0.9rem;
}}

.brand-name {{
    font-size: 1.2rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: var(--text);
}}

.brand-sub {{
    font-size: 0.78rem;
    color: var(--text-muted);
    margin-top: 2px;
}}

/* KPI Cards */
.metric-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1.25rem 1.35rem;
    box-shadow: var(--shadow);
    transition: border-color 0.15s ease, transform 0.15s ease;
    height: 100%;
}}

.metric-card:hover {{
    border-color: var(--accent);
    transform: translateY(-1px);
}}

.metric-label {{
    font-size: 0.76rem;
    color: var(--text-muted);
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}}

.metric-value {{
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 1.65rem;
    font-weight: 600;
    color: var(--text);
    letter-spacing: -0.03em;
    margin-top: 0.3rem;
}}

.metric-delta {{
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.72rem;
    font-weight: 500;
    margin-top: 0.45rem;
    padding: 2px 8px;
    border-radius: 6px;
    display: inline-flex;
    align-items: center;
    gap: 3px;
}}

.delta-up {{ color: var(--green); background: var(--green-muted); }}
.delta-down {{ color: var(--red); background: var(--red-muted); }}
.delta-warn {{ color: var(--amber); background: var(--amber-muted); }}
.delta-neutral {{ color: var(--text-muted); background: var(--bg-subtle); }}

/* Chart & Section Cards */
.chart-wrap {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 1.25rem 1.35rem 0.75rem;
    box-shadow: var(--shadow);
    margin-bottom: 1rem;
}}

.chart-title {{
    font-size: 0.9rem;
    font-weight: 600;
    color: var(--text);
}}

.chart-subtitle {{
    font-size: 0.75rem;
    color: var(--text-muted);
    margin-bottom: 0.75rem;
}}

.callout-card {{
    background: var(--bg-subtle);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    border-radius: var(--radius);
    padding: 1.1rem 1.3rem;
    margin-top: 0.5rem;
    margin-bottom: 1rem;
    font-size: 0.83rem;
    line-height: 1.55;
    color: var(--text);
}}

.callout-title {{
    font-weight: 600;
    font-size: 0.85rem;
    margin-bottom: 0.4rem;
    color: var(--text);
}}

/* Styled HTML Tables */
.table-scroll {{
    overflow-x: auto;
}}

.data-table {{
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 0.8rem;
}}

.data-table th {{
    text-align: left;
    padding: 0.6rem 0.75rem;
    color: var(--text-muted);
    font-weight: 600;
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
}}

.data-table th.num, .data-table td.num {{
    text-align: right;
    font-family: 'JetBrains Mono', monospace !important;
}}

.data-table td {{
    padding: 0.62rem 0.75rem;
    color: var(--text);
    border-bottom: 1px solid var(--border-subtle);
    transition: background-color 0.12s ease;
}}

.data-table tbody tr:hover td {{
    background-color: var(--card-hover);
}}

.data-table tr:last-child td {{
    border-bottom: none;
}}

.mono {{
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.76rem;
}}

/* Status Badges */
.badge {{
    display: inline-block;
    padding: 2px 9px;
    border-radius: 6px;
    font-size: 0.71rem;
    font-weight: 500;
    white-space: nowrap;
}}

.badge-green {{ color: var(--green); background: var(--green-muted); }}
.badge-red {{ color: var(--red); background: var(--red-muted); }}
.badge-amber {{ color: var(--amber); background: var(--amber-muted); }}
.badge-blue {{ color: var(--accent); background: rgba(37,99,235,0.12); }}

/* Layout spacing */
[data-testid="stHorizontalBlock"] {{ gap: 1.1rem !important; }}
[data-testid="stVerticalBlock"] > div:has(> [data-testid="stHorizontalBlock"]) {{
    margin-bottom: 0.45rem !important;
}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 3. Component & Plotly Helpers
# ---------------------------------------------------------------------------
PLOT_PALETTE = [
    "#2563eb",  # Primary Blue
    "#0d9488",  # Teal
    "#d97706",  # Amber
    "#7c3aed",  # Violet
    "#e11d48",  # Rose
    "#059669",  # Emerald
    "#64748b",  # Slate
]


def get_plot_layout(height: int = 330) -> dict:
    grid_color = "rgba(255,255,255,0.06)" if IS_DARK else "rgba(0,0,0,0.05)"
    text_color = "#a1a1aa" if IS_DARK else "#71717a"
    return dict(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color=text_color, size=11),
        margin=dict(l=8, r=8, t=12, b=8),
        hovermode="x unified",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=10.5),
        ),
        xaxis=dict(
            gridcolor=grid_color,
            zerolinecolor=grid_color,
            tickfont=dict(size=10, color=text_color),
        ),
        yaxis=dict(
            gridcolor=grid_color,
            zerolinecolor=grid_color,
            tickfont=dict(size=10, color=text_color),
        ),
    )


def metric_card(label: str, value: str, delta: str | None = None, delta_type: str = "up") -> None:
    arrow = "↑" if delta_type == "up" else ("↓" if delta_type == "down" else "•")
    delta_html = (
        f'<div class="metric-delta delta-{delta_type}">{arrow} {html.escape(delta)}</div>'
        if delta
        else ""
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


def render_chart_card(title: str, subtitle: str, fig: go.Figure) -> None:
    with st.container():
        st.markdown(
            f"""
            <div class="chart-wrap">
                <div class="chart-title">{html.escape(title)}</div>
                <div class="chart-subtitle">{html.escape(subtitle)}</div>
            """,
            unsafe_allow_html=True,
        )
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)


def engagement_badge(rate: float) -> str:
    pct = f"{rate * 100:.1f}%"
    if rate >= 0.70:
        return f'<span class="badge badge-green">{pct}</span>'
    if rate >= 0.55:
        return f'<span class="badge badge-amber">{pct}</span>'
    return f'<span class="badge badge-red">{pct}</span>'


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

f_col1, f_col2, f_col3 = st.columns([2.4, 3.8, 2.8])
with f_col1:
    date_selection = st.date_input(
        "Date Range",
        value=(min_dt, max_dt),
        min_value=min_dt,
        max_value=max_dt,
    )
with f_col2:
    selected_channels = st.multiselect(
        "Acquisition Channel",
        options=all_channels,
        default=all_channels,
    )
with f_col3:
    selected_devices = st.multiselect(
        "Device Category",
        options=all_devices,
        default=all_devices,
    )

if isinstance(date_selection, tuple) and len(date_selection) == 2:
    start_dt, end_dt = date_selection
else:
    start_dt = end_dt = date_selection if not isinstance(date_selection, tuple) else date_selection[0]

if not selected_channels:
    selected_channels = all_channels
if not selected_devices:
    selected_devices = all_devices

# Apply filters
df_channel = df_channel_all[
    (df_channel_all["event_date"].dt.date >= start_dt)
    & (df_channel_all["event_date"].dt.date <= end_dt)
    & (df_channel_all["channel_group"].isin(selected_channels))
    & (df_channel_all["device_category"].isin(selected_devices))
].copy()

df_content = df_content_all[
    (df_content_all["event_date"].dt.date >= start_dt)
    & (df_content_all["event_date"].dt.date <= end_dt)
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
# 6. Navigation Tabs (3 Pages)
# ---------------------------------------------------------------------------
tab_exec, tab_acq, tab_content = st.tabs(
    [
        "Executive Overview & Benchmarks",
        "Acquisition, SEO & Discovery",
        "Content, Funnel & Retention",
    ]
)

# ===========================================================================
# TAB 1: Executive Overview & Benchmarks
# ===========================================================================
with tab_exec:
    total_sessions = int(df_channel["sessions"].sum())
    total_users = int(df_channel["users"].sum())
    total_engaged = int(df_channel["engaged_sessions"].sum())
    total_conversions = int(df_channel["conversions"].sum())
    total_eng_sec = float(df_channel["total_engagement_time_sec"].sum())

    eng_rate = total_engaged / total_sessions if total_sessions else 0.0
    avg_eng_sec = total_eng_sec / total_sessions if total_sessions else 0.0
    conv_rate = total_conversions / total_sessions if total_sessions else 0.0

    # Compare second half vs first half of selected window for intuitive trend deltas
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

    s_delta, s_type = _period_delta(
        float(second_half["sessions"].mean()) if not second_half.empty else 0.0,
        float(first_half["sessions"].mean()) if not first_half.empty else 0.0,
    )
    e1 = first_half["engaged_sessions"].sum() / max(first_half["sessions"].sum(), 1)
    e2 = second_half["engaged_sessions"].sum() / max(second_half["sessions"].sum(), 1)
    e_delta, e_type = _period_delta(float(e2), float(e1), is_pp=True)

    c1_r = first_half["conversions"].sum() / max(first_half["sessions"].sum(), 1)
    c2_r = second_half["conversions"].sum() / max(second_half["sessions"].sum(), 1)
    c_delta, c_type = _period_delta(float(c2_r), float(c1_r), is_pp=True)

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        metric_card("Total Sessions", f"{total_sessions:,}", delta=s_delta, delta_type=s_type)
    with k2:
        metric_card("Daily Active Users", f"{total_users:,}", delta=date_label, delta_type="neutral")
    with k3:
        metric_card("Engagement Rate", f"{eng_rate * 100:.1f}%", delta=e_delta, delta_type=e_type)
    with k4:
        metric_card(
            "Avg Engagement",
            f"{avg_eng_sec:.1f}s",
            delta=f"{total_engaged:,} engaged",
            delta_type="neutral",
        )
    with k5:
        metric_card(
            "Conversion Rate",
            f"{conv_rate * 100:.2f}%",
            delta=c_delta,
            delta_type=c_type,
        )

    # Daily Sessions vs Rolling Benchmarks + Anomaly Markers
    anomalies = daily_ts[daily_ts["is_anomaly"] == True]  # noqa: E712

    fig_ts = go.Figure()
    fig_ts.add_trace(
        go.Scatter(
            x=daily_ts["event_date"],
            y=daily_ts["sessions"],
            mode="lines",
            name="Daily Sessions",
            line=dict(color="#2563eb", width=2.2),
            fill="tozeroy",
            fillcolor="rgba(37,99,235,0.08)",
            hovertemplate="%{x|%b %d, %Y}<br>Sessions: %{y:,}<extra></extra>",
        )
    )
    fig_ts.add_trace(
        go.Scatter(
            x=daily_ts["event_date"],
            y=daily_ts["sessions_7d_ma"],
            mode="lines",
            name="7-Day Moving Avg",
            line=dict(color="#0d9488", width=2, dash="dash"),
            hovertemplate="7d MA: %{y:,.1f}<extra></extra>",
        )
    )
    fig_ts.add_trace(
        go.Scatter(
            x=daily_ts["event_date"],
            y=daily_ts["sessions_28d_baseline"],
            mode="lines",
            name="28-Day Baseline",
            line=dict(color="#d97706", width=1.6, dash="dot"),
            hovertemplate="28d Baseline: %{y:,.1f}<extra></extra>",
        )
    )
    if not anomalies.empty:
        fig_ts.add_trace(
            go.Scatter(
                x=anomalies["event_date"],
                y=anomalies["sessions"],
                mode="markers",
                name="Anomaly (|z| > 2σ)",
                marker=dict(color="#dc2626", size=9, line=dict(color="#ffffff", width=1.5)),
                customdata=anomalies["z_score"],
                hovertemplate="%{x|%b %d, %Y}<br>Anomaly Sessions: %{y:,}<br>z-score: %{customdata:+.2f}<extra></extra>",
            )
        )
    fig_ts.update_layout(**get_plot_layout(height=350))
    fig_ts.update_xaxes(tickformat="%b %d, %Y")
    fig_ts.update_yaxes(title_text="Sessions")

    render_chart_card(
        "Daily Sessions vs. Rolling Benchmarks & ±2σ Anomalies",
        f"Filtered window: {date_label} · {len(anomalies)} anomaly day(s) detected against 14-day trailing baseline",
        fig_ts,
    )

    # Bottom row: Weekly Channel Mix + Channel Summary Table
    col_mix, col_tbl = st.columns([1.25, 1.0])
    with col_mix:
        df_weekly = df_channel.copy()
        df_weekly["week_start"] = (
            df_weekly["event_date"] - pd.to_timedelta(df_weekly["event_date"].dt.day_of_week, unit="D")
        )
        weekly_mix = (
            df_weekly.groupby(["week_start", "channel_group"], as_index=False)["sessions"].sum()
        )
        fig_mix = px.area(
            weekly_mix,
            x="week_start",
            y="sessions",
            color="channel_group",
            color_discrete_sequence=PLOT_PALETTE,
        )
        fig_mix.update_layout(**get_plot_layout(height=320))
        fig_mix.update_xaxes(tickformat="%b %d, %Y", title_text=None)
        fig_mix.update_yaxes(title_text="Weekly Sessions")
        render_chart_card(
            "Weekly Acquisition Mix by Channel",
            "Volume distribution across standardized GA4 channel groupings",
            fig_mix,
        )

    with col_tbl:
        ch_summary = (
            df_channel.groupby("channel_group", as_index=False)
            .agg(
                sessions=("sessions", "sum"),
                engaged_sessions=("engaged_sessions", "sum"),
                total_eng_sec=("total_engagement_time_sec", "sum"),
                conversions=("conversions", "sum"),
            )
            .sort_values("sessions", ascending=False)
        )
        ch_summary["eng_rate"] = ch_summary["engaged_sessions"] / ch_summary["sessions"].clip(lower=1)
        ch_summary["avg_sec"] = ch_summary["total_eng_sec"] / ch_summary["sessions"].clip(lower=1)
        ch_summary["conv_rate"] = ch_summary["conversions"] / ch_summary["sessions"].clip(lower=1)

        rows_html = []
        for r in ch_summary.itertuples(index=False):
            rows_html.append(
                f"<tr>"
                f"<td><strong>{html.escape(str(r.channel_group))}</strong></td>"
                f'<td class="num">{int(r.sessions):,}</td>'
                f'<td class="num">{engagement_badge(float(r.eng_rate))}</td>'
                f'<td class="num">{float(r.avg_sec):.1f}s</td>'
                f'<td class="num">{float(r.conv_rate) * 100:.2f}%</td>'
                f"</tr>"
            )

        st.markdown(
            f"""
            <div class="chart-wrap">
                <div class="chart-title">Channel Performance Summary</div>
                <div class="chart-subtitle">Weighted rates recomputed dynamically across the selected filters</div>
                <div class="table-scroll">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Channel</th>
                                <th class="num">Sessions</th>
                                <th class="num">Engaged %</th>
                                <th class="num">Avg Time</th>
                                <th class="num">Conv %</th>
                            </tr>
                        </thead>
                        <tbody>{''.join(rows_html)}</tbody>
                    </table>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Automated Insights Callout
    top_channel = ch_summary.iloc[0]
    best_conv = ch_summary[ch_summary["sessions"] >= 500].sort_values(
        "conv_rate", ascending=False
    )
    best_conv_name = best_conv.iloc[0]["channel_group"] if not best_conv.empty else top_channel["channel_group"]
    best_conv_rate = float(best_conv.iloc[0]["conv_rate"]) if not best_conv.empty else float(top_channel["conv_rate"])
    peak_day = daily_ts.loc[daily_ts["sessions"].idxmax()]

    st.markdown(
        f"""
        <div class="callout-card">
            <div class="callout-title">Key Takeaways &amp; Recommended Actions</div>
            • <strong>Top Acquisition Driver:</strong> <strong>{html.escape(str(top_channel['channel_group']))}</strong> generated
              <span class="mono">{int(top_channel['sessions']):,}</span> sessions ({int(top_channel['sessions']) / max(total_sessions, 1) * 100:.1f}% share)
              at a <span class="mono">{float(top_channel['eng_rate']) * 100:.1f}%</span> engagement rate.<br/>
            • <strong>Highest-Converting Major Channel:</strong> <strong>{html.escape(str(best_conv_name))}</strong> leads conversion efficiency at
              <span class="mono">{best_conv_rate * 100:.2f}%</span>.<br/>
            • <strong>Traffic Peak &amp; Monitoring:</strong> Peak volume occurred on
              <strong>{peak_day['event_date'].strftime('%b %d, %Y')}</strong> (<span class="mono">{int(peak_day['sessions']):,}</span> sessions),
              with <strong>{len(anomalies)}</strong> day(s) exceeding the trailing ±2σ alert band.
        </div>
        """,
        unsafe_allow_html=True,
    )

# ===========================================================================
# TAB 2: Acquisition, SEO & Discovery
# ===========================================================================
with tab_acq:
    acq_left, acq_right = st.columns([1.35, 1.0])

    with acq_left:
        acq_tbl = (
            df_channel.groupby("channel_group", as_index=False)
            .agg(
                sessions=("sessions", "sum"),
                users=("users", "sum"),
                new_users=("new_users", "sum"),
                engaged_sessions=("engaged_sessions", "sum"),
                page_views=("page_views", "sum"),
                conversions=("conversions", "sum"),
            )
            .sort_values("sessions", ascending=False)
        )
        acq_tbl["new_share"] = acq_tbl["new_users"] / acq_tbl["users"].clip(lower=1)
        acq_tbl["eng_rate"] = acq_tbl["engaged_sessions"] / acq_tbl["sessions"].clip(lower=1)
        acq_tbl["pages_per_sess"] = acq_tbl["page_views"] / acq_tbl["sessions"].clip(lower=1)
        acq_tbl["conv_rate"] = acq_tbl["conversions"] / acq_tbl["sessions"].clip(lower=1)

        acq_rows = []
        for r in acq_tbl.itertuples(index=False):
            acq_rows.append(
                f"<tr>"
                f"<td><strong>{html.escape(str(r.channel_group))}</strong></td>"
                f'<td class="num">{int(r.sessions):,}</td>'
                f'<td class="num">{float(r.new_share) * 100:.1f}%</td>'
                f'<td class="num">{engagement_badge(float(r.eng_rate))}</td>'
                f'<td class="num">{float(r.pages_per_sess):.2f}</td>'
                f'<td class="num">{float(r.conv_rate) * 100:.2f}%</td>'
                f"</tr>"
            )

        st.markdown(
            f"""
            <div class="chart-wrap">
                <div class="chart-title">Acquisition Channel Matrix</div>
                <div class="chart-subtitle">Volume, new-audience share, depth, and conversion efficiency</div>
                <div class="table-scroll">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Channel Group</th>
                                <th class="num">Sessions</th>
                                <th class="num">New Users %</th>
                                <th class="num">Engaged %</th>
                                <th class="num">Pages / Sess</th>
                                <th class="num">Conv %</th>
                            </tr>
                        </thead>
                        <tbody>{''.join(acq_rows)}</tbody>
                    </table>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with acq_right:
        dev_summary = (
            df_channel.groupby("device_category", as_index=False)
            .agg(
                sessions=("sessions", "sum"),
                engaged_sessions=("engaged_sessions", "sum"),
                conversions=("conversions", "sum"),
            )
            .sort_values("sessions", ascending=False)
        )
        dev_summary["eng_rate"] = dev_summary["engaged_sessions"] / dev_summary["sessions"].clip(lower=1)

        fig_dev = go.Figure()
        fig_dev.add_trace(
            go.Bar(
                x=dev_summary["device_category"].str.title(),
                y=dev_summary["sessions"],
                name="Sessions",
                marker_color="#2563eb",
                hovertemplate="%{x}<br>Sessions: %{y:,}<extra></extra>",
            )
        )
        fig_dev.add_trace(
            go.Scatter(
                x=dev_summary["device_category"].str.title(),
                y=dev_summary["eng_rate"] * 100.0,
                name="Engagement Rate (%)",
                yaxis="y2",
                mode="lines+markers",
                line=dict(color="#0d9488", width=2.4),
                marker=dict(size=8),
                hovertemplate="%{x}<br>Engagement Rate: %{y:.1f}%<extra></extra>",
            )
        )
        dev_layout = get_plot_layout(height=300)
        dev_layout["yaxis"]["title"] = "Sessions"
        dev_layout["yaxis2"] = dict(
            title="Engagement Rate (%)",
            overlaying="y",
            side="right",
            range=[0, 100],
            showgrid=False,
            tickfont=dict(size=10, color="#0d9488"),
        )
        fig_dev.update_layout(**dev_layout)
        render_chart_card(
            "Device Mix & Engagement Split",
            "Sessions (bars) vs. weighted engagement rate (line)",
            fig_dev,
        )

        # Live Statistical Two-Proportion Z-Test (Desktop vs. Mobile)
        dev_idx = dev_summary.set_index("device_category")
        if "desktop" in dev_idx.index and "mobile" in dev_idx.index:
            z_eng = two_proportion_z_test(
                int(dev_idx.loc["desktop", "engaged_sessions"]),
                int(dev_idx.loc["desktop", "sessions"]),
                int(dev_idx.loc["mobile", "engaged_sessions"]),
                int(dev_idx.loc["mobile", "sessions"]),
            )
            z_conv = two_proportion_z_test(
                int(dev_idx.loc["desktop", "conversions"]),
                int(dev_idx.loc["desktop", "sessions"]),
                int(dev_idx.loc["mobile", "conversions"]),
                int(dev_idx.loc["mobile", "sessions"]),
            )
            if z_eng and z_conv:
                sig_eng = (
                    '<span class="badge badge-green">Statistically Significant</span>'
                    if z_eng["significant"]
                    else '<span class="badge badge-amber">Not Significant</span>'
                )
                sig_conv = (
                    '<span class="badge badge-green">Statistically Significant</span>'
                    if z_conv["significant"]
                    else '<span class="badge badge-amber">Not Significant</span>'
                )
                st.markdown(
                    f"""
                    <div class="callout-card">
                        <div class="callout-title">Desktop vs. Mobile Hypothesis Test (Two-Proportion Z-Test)</div>
                        • <strong>Engagement Rate:</strong> Desktop <span class="mono">{z_eng['p1']*100:.2f}%</span> vs. Mobile
                          <span class="mono">{z_eng['p2']*100:.2f}%</span> (<span class="mono">{z_eng['diff_pp']:+.2f} pp</span>,
                          p=<span class="mono">{z_eng['p_value']:.3g}</span>) {sig_eng}<br/>
                        • <strong>Conversion Rate:</strong> Desktop <span class="mono">{z_conv['p1']*100:.2f}%</span> vs. Mobile
                          <span class="mono">{z_conv['p2']*100:.2f}%</span> (<span class="mono">{z_conv['diff_pp']:+.2f} pp</span>,
                          p=<span class="mono">{z_conv['p_value']:.3g}</span>) {sig_conv}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # Top 15 Landing Pages Table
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

    lp_rows = []
    for r in landing_df.itertuples(index=False):
        lp_rows.append(
            f"<tr>"
            f'<td class="mono">{html.escape(str(r.page_path))}</td>'
            f'<td><span class="badge badge-blue">{html.escape(str(r.content_group))}</span></td>'
            f'<td class="num">{int(r.entrances):,}</td>'
            f'<td class="num">{int(r.page_views):,}</td>'
            f'<td class="num">{float(r.avg_sec):.1f}s</td>'
            f'<td class="num">{float(r.exit_rate) * 100:.1f}%</td>'
            f'<td class="num">{int(r.assisted_conversions):,}</td>'
            f"</tr>"
        )

    st.markdown(
        f"""
        <div class="chart-wrap">
            <div class="chart-title">Top 15 Landing Pages (SEO &amp; Entry Performance)</div>
            <div class="chart-subtitle">Ranked by session entrances across {date_label}</div>
            <div class="table-scroll">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Normalized Page Path</th>
                            <th>Content Group</th>
                            <th class="num">Entrances</th>
                            <th class="num">Page Views</th>
                            <th class="num">Avg Time / View</th>
                            <th class="num">Exit Rate</th>
                            <th class="num">Assisted Conv.</th>
                        </tr>
                    </thead>
                    <tbody>{''.join(lp_rows)}</tbody>
                </table>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="callout-card">
            <div class="callout-title">AI / Generative Search (GEO) Channel Taxonomy Readiness</div>
            <code>int_ga4__channel_groupings</code> includes an active, unit-tested <strong>AI / Generative Search</strong>
            rule matching referrers from <code>chatgpt.com</code>, <code>perplexity.ai</code>, <code>claude.ai</code>,
            <code>copilot.microsoft.com</code>, and <code>gemini.google.com</code>. Because this public sample spans
            Nov 2020 – Jan 2021, AI referral volume is 0 here—connecting a current GA4 export surfaces AI-assisted discovery automatically.
        </div>
        """,
        unsafe_allow_html=True,
    )

# ===========================================================================
# TAB 3: Content Engagement, Conversion Funnel & Retention Cohorts
# ===========================================================================
with tab_content:
    c_left, c_right = st.columns([1.2, 1.0])

    with c_left:
        cg_df = (
            df_content.groupby("content_group", as_index=False)
            .agg(
                page_views=("page_views", "sum"),
                unique_sessions=("unique_sessions", "sum"),
                entrances=("entrances", "sum"),
                exits=("exits", "sum"),
                total_eng_sec=("total_engagement_time_sec", "sum"),
                sessions_with_scroll=("sessions_with_scroll", "sum"),
                assisted_conversions=("assisted_conversions", "sum"),
            )
            .sort_values("page_views", ascending=False)
        )
        cg_df["avg_sec"] = cg_df["total_eng_sec"] / cg_df["page_views"].clip(lower=1)
        cg_df["scroll_rate"] = cg_df["sessions_with_scroll"] / cg_df["unique_sessions"].clip(lower=1)

        fig_quad = px.scatter(
            cg_df,
            x="page_views",
            y="avg_sec",
            size="assisted_conversions",
            color="content_group",
            text="content_group",
            size_max=44,
            color_discrete_sequence=PLOT_PALETTE,
            hover_data={
                "page_views": ":,",
                "avg_sec": ":.1f",
                "assisted_conversions": ":,",
                "content_group": False,
            },
        )
        fig_quad.update_traces(textposition="top center", textfont=dict(size=10))
        avg_x = float(cg_df["page_views"].mean())
        avg_y = float(cg_df["avg_sec"].mean())
        fig_quad.add_vline(x=avg_x, line_dash="dot", line_color="#71717a", opacity=0.6)
        fig_quad.add_hline(y=avg_y, line_dash="dot", line_color="#71717a", opacity=0.6)
        quad_layout = get_plot_layout(height=360)
        quad_layout["hovermode"] = "closest"
        quad_layout["showlegend"] = False
        quad_layout["xaxis"]["title"] = "Total Page Views"
        quad_layout["yaxis"]["title"] = "Avg Engagement Time / View (sec)"
        fig_quad.update_layout(**quad_layout)

        render_chart_card(
            "Content Group Opportunity Quadrant",
            "Bubble size = assisted conversions · Dotted lines mark group averages",
            fig_quad,
        )

    with c_right:
        s1 = int(df_funnel["step_1_visited_sessions"].sum())
        s2 = int(df_funnel["step_2_engaged_sessions"].sum())
        s3 = int(df_funnel["step_3_action_sessions"].sum())
        s4 = int(df_funnel["step_4_converted_sessions"].sum())

        fig_funnel = go.Figure(
            go.Funnel(
                y=[
                    "1. Visited Site",
                    "2. Engaged / Viewed Content",
                    "3. Initiated Key Action",
                    "4. Completed Conversion",
                ],
                x=[s1, s2, s3, s4],
                textinfo="value+percent previous+percent initial",
                marker=dict(color=["#2563eb", "#0d9488", "#d97706", "#16a34a"]),
                connector=dict(line=dict(color="#71717a", width=1, dash="dot")),
            )
        )
        funnel_layout = get_plot_layout(height=360)
        funnel_layout["hovermode"] = "closest"
        funnel_layout["margin"] = dict(l=8, r=16, t=12, b=8)
        fig_funnel.update_layout(**funnel_layout)

        render_chart_card(
            "4-Step Monotonic Session Conversion Funnel",
            f"Overall session conversion: {(s4 / max(s1, 1)) * 100:.2f}% · Tested by assert_funnel_monotonicity",
            fig_funnel,
        )

    # Weekly User Retention Cohort Heatmap
    cohort_pivot = (
        df_cohorts_all.pivot(
            index="cohort_week",
            columns="weeks_since_first_visit",
            values="retention_rate",
        )
        .sort_index(ascending=True)
    )
    cohort_sizes = (
        df_cohorts_all[df_cohorts_all["weeks_since_first_visit"] == 0]
        .set_index("cohort_week")["cohort_size"]
        .to_dict()
    )
    y_labels = [
        f"{dt.strftime('%b %d, %Y')}  (n={int(cohort_sizes.get(dt, 0)):,})"
        for dt in cohort_pivot.index
    ]
    x_labels = [f"Week {int(w)}" for w in cohort_pivot.columns]
    z_pct = (cohort_pivot.values * 100.0).astype(float)

    text_matrix = [
        ["" if np.isnan(val) else f"{val:.1f}%" for val in row]
        for row in z_pct
    ]

    fig_cohort = go.Figure(
        data=go.Heatmap(
            z=z_pct,
            x=x_labels,
            y=y_labels,
            text=text_matrix,
            texttemplate="%{text}",
            textfont=dict(size=10, family="JetBrains Mono, monospace"),
            colorscale=[
                [0.0, "#eff6ff" if not IS_DARK else "#111827"],
                [0.15, "#bfdbfe" if not IS_DARK else "#1e3a8a"],
                [0.5, "#3b82f6"],
                [1.0, "#1d4ed8"],
            ],
            zmin=0,
            zmax=25,
            colorbar=dict(title="Retention %", ticksuffix="%"),
            hovertemplate="Cohort: %{y}<br>Offset: %{x}<br>Retention: %{z:.2f}%<extra></extra>",
        )
    )
    cohort_layout = get_plot_layout(height=420)
    cohort_layout["hovermode"] = "closest"
    cohort_layout["yaxis"]["autorange"] = "reversed"
    cohort_layout["margin"] = dict(l=12, r=12, t=12, b=12)
    fig_cohort.update_layout(**cohort_layout)

    render_chart_card(
        "Weekly User Retention Cohorts (Monday-Anchored ISO Weeks)",
        "Share of first-visit cohort returning in subsequent weeks (color scale capped at 25% to highlight post-week-0 retention)",
        fig_cohort,
    )
