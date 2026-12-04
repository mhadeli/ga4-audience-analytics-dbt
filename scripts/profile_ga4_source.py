"""Profile the public GA4 BigQuery export and write a Markdown summary report.

Usage:
    uv run python scripts/profile_ga4_source.py
    uv run python scripts/profile_ga4_source.py --project my-gcp-project-id --dry-run
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

PUBLIC_GA4_TABLE = "bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*"

QUERIES: dict[str, str] = {
    "overview": f"""
        SELECT
            MIN(PARSE_DATE('%Y%m%d', event_date)) AS min_date,
            MAX(PARSE_DATE('%Y%m%d', event_date)) AS max_date,
            COUNT(DISTINCT event_date) AS active_days,
            DATE_DIFF(
                MAX(PARSE_DATE('%Y%m%d', event_date)),
                MIN(PARSE_DATE('%Y%m%d', event_date)),
                DAY
            ) + 1 AS expected_calendar_days,
            COUNT(*) AS total_events,
            COUNT(DISTINCT user_pseudo_id) AS distinct_users
        FROM `{PUBLIC_GA4_TABLE}`
    """,
    "event_distribution": f"""
        SELECT
            event_name,
            COUNT(*) AS event_count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_events,
            COUNT(DISTINCT user_pseudo_id) AS distinct_users
        FROM `{PUBLIC_GA4_TABLE}`
        GROUP BY event_name
        ORDER BY event_count DESC
    """,
    "event_params_inventory": f"""
        SELECT
            ep.key AS param_key,
            COUNT(*) AS occurrences,
            COUNTIF(ep.value.string_value IS NOT NULL) AS string_cnt,
            COUNTIF(ep.value.int_value IS NOT NULL) AS int_cnt,
            COUNTIF(ep.value.float_value IS NOT NULL) AS float_cnt,
            COUNTIF(ep.value.double_value IS NOT NULL) AS double_cnt
        FROM `{PUBLIC_GA4_TABLE}`,
            UNNEST(event_params) AS ep
        GROUP BY param_key
        ORDER BY occurrences DESC
        LIMIT 25
    """,
    "data_quality": f"""
        WITH base AS (
            SELECT
                user_pseudo_id,
                (
                    SELECT value.int_value
                    FROM UNNEST(event_params)
                    WHERE key = 'ga_session_id'
                ) AS ga_session_id,
                traffic_source.source AS traffic_source
            FROM `{PUBLIC_GA4_TABLE}`
        )
        SELECT
            COUNT(*) AS total_events,
            COUNTIF(ga_session_id IS NULL) AS null_session_id_events,
            ROUND(100.0 * COUNTIF(ga_session_id IS NULL) / COUNT(*), 2) AS pct_null_session_id,
            COUNTIF(user_pseudo_id IS NULL) AS null_user_id_events,
            COUNTIF(
                traffic_source IS NULL
                OR traffic_source IN ('(data deleted)', '(not set)', '<Other>')
            ) AS obscured_or_null_source_events,
            ROUND(
                100.0 * COUNTIF(
                    traffic_source IS NULL
                    OR traffic_source IN ('(data deleted)', '(not set)', '<Other>')
                ) / COUNT(*),
                2
            ) AS pct_obscured_source
        FROM base
    """,
    "traffic_sources": f"""
        SELECT
            COALESCE(traffic_source.source, '(null)') AS traffic_source,
            COALESCE(traffic_source.medium, '(null)') AS traffic_medium,
            COUNT(*) AS event_count,
            COUNT(DISTINCT user_pseudo_id) AS distinct_users
        FROM `{PUBLIC_GA4_TABLE}`
        GROUP BY 1, 2
        ORDER BY event_count DESC
        LIMIT 15
    """,
    "top_page_paths": f"""
        SELECT
            COALESCE(
                REGEXP_EXTRACT(
                    (
                        SELECT value.string_value
                        FROM UNNEST(event_params)
                        WHERE key = 'page_location'
                    ),
                    r'^https?://[^/]+(/[^?#]*)'
                ),
                '(missing)'
            ) AS page_path,
            COUNT(*) AS page_views
        FROM `{PUBLIC_GA4_TABLE}`
        WHERE event_name = 'page_view'
        GROUP BY 1
        ORDER BY page_views DESC
        LIMIT 15
    """,
}


def load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def df_to_markdown(df: pd.DataFrame) -> str:
    """Render a DataFrame as a clean GitHub-flavored Markdown table without extra deps."""
    headers = [str(col) for col in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in df.itertuples(index=False):
        formatted = []
        for val in row:
            if isinstance(val, int):
                formatted.append(f"{val:,}")
            elif isinstance(val, float):
                formatted.append(f"{val:,.2f}")
            else:
                formatted.append(str(val).replace("|", "\\|"))
        lines.append("| " + " | ".join(formatted) + " |")
    return "\n".join(lines)


def run_query(
    client: bigquery.Client,
    sql: str,
    dry_run: bool = False,
) -> tuple[pd.DataFrame | None, int]:
    job_config = bigquery.QueryJobConfig(
        dry_run=dry_run,
        use_query_cache=not dry_run,
        labels={"datacloud": "antigravity"},
    )
    job = client.query(sql, location="US", job_config=job_config)
    if dry_run:
        return None, int(job.total_bytes_processed or 0)
    df = job.to_dataframe()
    return df, int(job.total_bytes_processed or 0)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Profile the public GA4 BigQuery export and write docs/ga4_source_profile.md."
    )
    parser.add_argument(
        "--project",
        help="GCP project ID (defaults to GCP_PROJECT_ID in .env or environment).",
    )
    parser.add_argument(
        "--output",
        default="docs/ga4_source_profile.md",
        help="Output Markdown file path relative to repo root.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Estimate total bytes scanned without executing queries.",
    )
    return parser.parse_args()


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    load_dotenv(repo_root / ".env")

    args = parse_args()
    project_id = args.project or os.environ.get("GCP_PROJECT_ID")

    if not project_id or project_id == "your-gcp-project-id":
        raise SystemExit(
            "Error: Set GCP_PROJECT_ID in .env or pass --project <YOUR_GCP_PROJECT_ID>."
        )

    client = bigquery.Client(project=project_id, location="US")

    total_bytes = 0
    results: dict[str, pd.DataFrame] = {}

    for name, sql in QUERIES.items():
        df, bytes_processed = run_query(client, sql, dry_run=args.dry_run)
        total_bytes += bytes_processed
        mb = bytes_processed / (1024 * 1024)
        mode = "DRY RUN" if args.dry_run else "DONE"
        print(f"[{mode}] {name}: {mb:.2f} MB")
        if df is not None:
            results[name] = df

    total_mb = total_bytes / (1024 * 1024)
    print(f"\nTotal estimated/scanned data: {total_mb:.2f} MB")

    if args.dry_run:
        return

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sections = [
        "# Public GA4 Source Data Profile",
        "",
        f"- **Source:** `{PUBLIC_GA4_TABLE}`",
        f"- **Generated:** {generated_at}",
        f"- **Total Bytes Scanned:** {total_mb:.2f} MB",
        "",
        "## 1. Date Coverage & Volume",
        df_to_markdown(results["overview"]),
        "",
        "## 2. Event Name Distribution",
        df_to_markdown(results["event_distribution"]),
        "",
        "## 3. Nested `event_params` Key Inventory (Top 25)",
        df_to_markdown(results["event_params_inventory"]),
        "",
        "## 4. Data Quality & Obfuscation Audit",
        df_to_markdown(results["data_quality"]),
        "",
        "## 5. Top 15 Traffic Sources & Mediums",
        df_to_markdown(results["traffic_sources"]),
        "",
        "## 6. Top 15 Page Paths (`page_view`)",
        df_to_markdown(results["top_page_paths"]),
        "",
    ]

    output_path = repo_root / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(sections), encoding="utf-8")
    print(f"[OK] Wrote profiling report to {output_path}")


if __name__ == "__main__":
    main()
