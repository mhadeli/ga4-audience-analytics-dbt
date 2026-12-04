"""Create BigQuery datasets (ga4_dev, ga4_prod) and verify public GA4 dataset access.

Usage:
    uv run python scripts/setup_bigquery.py
    uv run python scripts/setup_bigquery.py --project my-gcp-project-id
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from google.cloud import bigquery

PUBLIC_GA4_TABLE = "bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*"
DEFAULT_DATASETS = {
    "ga4_dev": "Development dbt models for GA4 audience and content analytics.",
    "ga4_prod": "Production dbt marts powering GA4 audience and content dashboards.",
}


def load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a local .env file without overriding existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def ensure_datasets(
    client: bigquery.Client,
    project_id: str,
    location: str,
    include_raw: bool = False,
) -> None:
    datasets = dict(DEFAULT_DATASETS)
    if include_raw:
        datasets["ga4_raw"] = "Optional controlled raw snapshot of public GA4 events."

    for dataset_name, description in datasets.items():
        dataset_id = f"{project_id}.{dataset_name}"
        dataset = bigquery.Dataset(dataset_id)
        dataset.location = location
        dataset.description = description
        dataset.labels = {"project": "ga4-audience-analytics", "datacloud": "antigravity"}
        created = client.create_dataset(dataset, exists_ok=True)
        print(f"[OK] Dataset ready: {created.full_dataset_id} (location={created.location})")


def verify_public_ga4_access(client: bigquery.Client) -> None:
    query = f"""
    SELECT
        COUNT(DISTINCT event_date) AS active_days,
        COUNT(*) AS sample_events
    FROM `{PUBLIC_GA4_TABLE}`
    WHERE _TABLE_SUFFIX = '20210131'
    """
    job_config = bigquery.QueryJobConfig(labels={"datacloud": "antigravity"})
    job = client.query(query, location="US", job_config=job_config)
    row = next(iter(job.result()))
    mb_billed = (job.total_bytes_processed or 0) / (1024 * 1024)
    print(
        f"[OK] Verified public GA4 access (2021-01-31): "
        f"{row.sample_events:,} events ({mb_billed:.2f} MB scanned)"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Provision BigQuery datasets and verify access to the public GA4 export."
    )
    parser.add_argument(
        "--project",
        help="GCP project ID (defaults to GCP_PROJECT_ID in .env or environment).",
    )
    parser.add_argument(
        "--location",
        default=None,
        help="BigQuery dataset location (default: US, matching bigquery-public-data).",
    )
    parser.add_argument(
        "--include-raw",
        action="store_true",
        help="Also create an optional ga4_raw dataset for local raw snapshots.",
    )
    return parser.parse_args()


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    load_dotenv(repo_root / ".env")

    args = parse_args()
    project_id = args.project or os.environ.get("GCP_PROJECT_ID")
    location = args.location or os.environ.get("BQ_LOCATION", "US")

    if not project_id or project_id == "your-gcp-project-id":
        raise SystemExit(
            "Error: Set GCP_PROJECT_ID in .env or pass --project <YOUR_GCP_PROJECT_ID>."
        )

    client = bigquery.Client(project=project_id, location=location)
    ensure_datasets(client, project_id, location, include_raw=args.include_raw)
    verify_public_ga4_access(client)


if __name__ == "__main__":
    main()
