"""BigQuery data loader and statistical helper functions for the GA4 Streamlit dashboard."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st
from google.cloud import bigquery
from google.oauth2 import service_account
from scipy import stats


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_bq_client() -> tuple[bigquery.Client, str, str]:
    """Initialize a BigQuery client using local .env/ADC or Streamlit Cloud secrets."""
    repo_root = Path(__file__).resolve().parent.parent
    _load_dotenv(repo_root / ".env")

    dataset = os.environ.get("BQ_PROD_DATASET", "ga4_prod")
    location = os.environ.get("BQ_LOCATION", "US")

    # Support Streamlit Community Cloud secrets (gcp_service_account block)
    try:
        if "gcp_service_account" in st.secrets:
            sa_info = dict(st.secrets["gcp_service_account"])
            creds = service_account.Credentials.from_service_account_info(sa_info)
            project_id = st.secrets.get("GCP_PROJECT_ID", sa_info.get("project_id"))
            dataset = st.secrets.get("BQ_PROD_DATASET", dataset)
            client = bigquery.Client(project=project_id, credentials=creds, location=location)
            return client, str(project_id), str(dataset)
    except Exception:
        pass

    project_id = os.environ.get("GCP_PROJECT_ID")
    if not project_id or project_id == "your-gcp-project-id":
        raise RuntimeError(
            "GCP_PROJECT_ID is not configured. Set GCP_PROJECT_ID in .env (or Streamlit secrets)."
        )

    client = bigquery.Client(project=project_id, location=location)
    return client, project_id, dataset


def _run_bq_query(sql: str) -> pd.DataFrame:
    client, _, location_or_ds = get_bq_client()
    job_config = bigquery.QueryJobConfig(
        labels={"project": "ga4-audience-analytics", "datacloud": "antigravity"}
    )
    return client.query(sql, location="US", job_config=job_config).to_dataframe()


@st.cache_data(ttl=600, show_spinner=False)
def load_channel_daily() -> pd.DataFrame:
    _, project_id, dataset = get_bq_client()
    sql = f"""
    SELECT
        event_date,
        channel_group,
        device_category,
        sessions,
        users,
        new_users,
        engaged_sessions,
        total_engagement_time_sec,
        page_views,
        conversions,
        sessions_7d_ma,
        sessions_28d_baseline
    FROM `{project_id}.{dataset}.fct_daily_channel_performance`
    ORDER BY event_date ASC
    """
    df = _run_bq_query(sql)
    df["event_date"] = pd.to_datetime(df["event_date"])
    return df


@st.cache_data(ttl=600, show_spinner=False)
def load_content_daily() -> pd.DataFrame:
    _, project_id, dataset = get_bq_client()
    sql = f"""
    SELECT
        event_date,
        content_group,
        page_path,
        page_views,
        unique_users,
        unique_sessions,
        entrances,
        exits,
        total_engagement_time_sec,
        sessions_with_scroll,
        assisted_conversions
    FROM `{project_id}.{dataset}.fct_content_performance`
    """
    df = _run_bq_query(sql)
    df["event_date"] = pd.to_datetime(df["event_date"])
    return df


@st.cache_data(ttl=600, show_spinner=False)
def load_funnel_daily() -> pd.DataFrame:
    _, project_id, dataset = get_bq_client()
    sql = f"""
    SELECT
        event_date,
        channel_group,
        device_category,
        step_1_visited_sessions,
        step_2_engaged_sessions,
        step_3_action_sessions,
        step_4_converted_sessions
    FROM `{project_id}.{dataset}.fct_funnel_conversion`
    ORDER BY event_date ASC
    """
    df = _run_bq_query(sql)
    df["event_date"] = pd.to_datetime(df["event_date"])
    return df


@st.cache_data(ttl=600, show_spinner=False)
def load_retention_cohorts() -> pd.DataFrame:
    _, project_id, dataset = get_bq_client()
    sql = f"""
    SELECT
        cohort_week,
        weeks_since_first_visit,
        cohort_size,
        returning_users,
        retention_rate
    FROM `{project_id}.{dataset}.fct_user_retention_cohorts`
    ORDER BY cohort_week ASC, weeks_since_first_visit ASC
    """
    df = _run_bq_query(sql)
    df["cohort_week"] = pd.to_datetime(df["cohort_week"])
    return df


def compute_daily_anomalies(df_channel: pd.DataFrame, window: int = 14) -> pd.DataFrame:
    """Compute trailing rolling baseline and ±2σ anomaly flags on aggregated daily sessions."""
    daily = (
        df_channel.groupby("event_date", as_index=False)
        .agg(
            sessions=("sessions", "sum"),
            engaged_sessions=("engaged_sessions", "sum"),
            conversions=("conversions", "sum"),
        )
        .sort_values("event_date")
    )
    daily["engagement_rate"] = np.where(
        daily["sessions"] > 0, daily["engaged_sessions"] / daily["sessions"], 0.0
    )
    daily["sessions_7d_ma"] = daily["sessions"].rolling(7, min_periods=1).mean()
    daily["sessions_28d_baseline"] = daily["sessions"].rolling(28, min_periods=1).mean()

    trailing = daily["sessions"].shift(1)
    daily["rolling_14d_mean"] = trailing.rolling(window, min_periods=5).mean()
    daily["rolling_14d_std"] = trailing.rolling(window, min_periods=5).std(ddof=1)
    daily["z_score"] = np.where(
        daily["rolling_14d_std"] > 0,
        (daily["sessions"] - daily["rolling_14d_mean"]) / daily["rolling_14d_std"],
        np.nan,
    )
    daily["is_anomaly"] = daily["z_score"].abs() > 2.0
    return daily


def two_proportion_z_test(
    x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05
) -> dict[str, Any] | None:
    """Two-sided Z-test for difference in proportions (p1 - p2) with 95% confidence interval."""
    if n1 <= 0 or n2 <= 0:
        return None
    p1 = x1 / n1
    p2 = x2 / n2
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = float(np.sqrt(max(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2), 1e-12)))
    z_stat = (p1 - p2) / se_pool
    p_value = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))

    se_unpooled = float(np.sqrt(max(p1 * (1.0 - p1) / n1 + p2 * (1.0 - p2) / n2, 0.0)))
    z_crit = float(stats.norm.ppf(1.0 - alpha / 2.0))
    diff = p1 - p2
    return {
        "p1": p1,
        "p2": p2,
        "diff_pp": diff * 100.0,
        "ci_low_pp": (diff - z_crit * se_unpooled) * 100.0,
        "ci_high_pp": (diff + z_crit * se_unpooled) * 100.0,
        "z_stat": float(z_stat),
        "p_value": p_value,
        "significant": p_value < alpha,
    }
