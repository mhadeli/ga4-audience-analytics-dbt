# GA4 Audience & Content Analytics Pipeline (BigQuery + dbt + Looker Studio)

An end-to-end digital analytics pipeline built on the public **Google Analytics 4 (GA4)** BigQuery export (`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`). Raw nested event logs are transformed through a modular **dbt** warehouse architecture with automated reconciliation tests, unit tests, statistical benchmarking in Python, and a 3-page **Looker Studio** dashboard.

---

## Analytical Questions Answered

1. **Executive Health & Benchmarks:** How do daily sessions, engaged sessions, and conversions trend against 7-day and 28-day calendar rolling baselines?
2. **Acquisition, SEO & Discovery:** Which channels (`Organic Search`, `Paid Search`, `Email`, `Social`, `Referral`, `Direct`, and extensible `AI / Generative Search`) drive the highest quality traffic, and which landing pages have high exits vs. strong conversion assists?
3. **Content Engagement & UX:** Which content groups achieve high traffic with low engagement (optimization targets) vs. high engagement with low reach (promotion opportunities)?
4. **Funnel & Audience Retention:** Where do sessions drop off across the 4-step engagement funnel, and how well do weekly user cohorts return over time?
5. **Statistical Rigor:** Are Desktop vs. Mobile engagement differences statistically significant, and which dates trigger automated ±2σ traffic anomaly alerts?

---

## Architecture & Lineage

```mermaid
flowchart LR
    A["Public GA4 Export<br/>events_* (92 daily shards)"] --> B["Staging (View)<br/>stg_ga4__events"]
    B --> C1["Intermediate (Partitioned Table)<br/>int_ga4__sessions"]
    B --> C3["Intermediate (View)<br/>int_ga4__page_views"]
    C1 --> C2["Intermediate (View)<br/>int_ga4__channel_groupings"]
    C1 --> M1["Mart (Partitioned Table)<br/>fct_daily_channel_performance"]
    C2 --> M1
    C3 --> M2["Mart (Partitioned Table)<br/>fct_content_performance"]
    C1 --> M2
    C1 --> M3["Mart (Partitioned Table)<br/>fct_funnel_conversion"]
    C2 --> M3
    C1 --> M4["Mart (Partitioned Table)<br/>fct_user_retention_cohorts"]
    M1 --> BI["Looker Studio<br/>3-Page Dashboard"]
    M2 --> BI
    M3 --> BI
    M4 --> BI
    M1 --> PY["BigFrames + SciPy<br/>Z-Tests & ±2σ Anomalies"]
```

*(After running `dbt docs serve`, save a screenshot of the interactive dbt DAG to `docs/lineage_dag.png`.)*

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Environment & Dependencies** | `uv` (Python 3.12) |
| **Cloud Data Warehouse** | Google BigQuery (Sandbox / `US` multi-region) |
| **Transformation & Testing** | `dbt-core` (`1.12`), `dbt-bigquery`, `dbt_utils` |
| **Statistical Analysis** | Jupyter + `bigframes` (`%%bqsql`), `scipy`, `matplotlib` |
| **BI Visualization** | Looker Studio (native BigQuery connector) |

---

## Data Model Summary

| Layer | Model | Grain | Materialization & Partitioning |
| :--- | :--- | :--- | :--- |
| **Staging** | `stg_ga4__events` | 1 row per GA4 event | `view` (shard-filtered via `_TABLE_SUFFIX`) |
| **Intermediate** | `int_ga4__sessions` | 1 row per `session_key` | `table` (partitioned by `session_date`, clustered by `device_category`, `geo_country`) |
| **Intermediate** | `int_ga4__channel_groupings` | 1 row per `session_key` | `view` (deterministic attribution + GEO/AI referrer rules) |
| **Intermediate** | `int_ga4__page_views` | 1 row per `page_view` | `view` (URL content groups + entrance/exit flags) |
| **Marts** | `fct_daily_channel_performance` | `event_date` × `channel_group` × `device_category` | `table` (partitioned by `event_date`, clustered) |
| **Marts** | `fct_content_performance` | `event_date` × `content_group` × `page_path` | `table` (partitioned by `event_date`, clustered) |
| **Marts** | `fct_funnel_conversion` | `event_date` × `channel_group` × `device_category` | `table` (partitioned by `event_date`, clustered) |
| **Marts** | `fct_user_retention_cohorts` | `cohort_week` × `weeks_since_first_visit` | `table` (partitioned by `cohort_week`) |

### Engineering & Data Quality Highlights
- **Reusable GA4 Unnesting Macro:** `dbt_project/macros/get_event_param.sql` cleanly extracts typed values (`string`, `int`, `float`, `double`, or `coalesce` for mixed-type parameters such as `session_engaged`).
- **Cost & Query Optimization:** Dev builds filter `_TABLE_SUFFIX` to a 14-day window (`prod` covers all 92 days); unused nested fields (`items`, `user_properties`) are pruned at staging; reused `int_ga4__sessions` and all 4 marts are partitioned and clustered.
- **Calendar-Accurate Rolling Benchmarks:** Uses `UNIX_DATE(event_date)` with `RANGE BETWEEN` windows for 7-day moving averages, 28-day baselines, and week-over-week comparisons even on sparse days.
- **Automated Testing Suite (55 Data Tests + 3 dbt Unit Tests):**
  - Composite grain uniqueness (`dbt_utils.unique_combination_of_columns`), `not_null`, and `accepted_values` tests.
  - Custom singular tests verifying zero session fan-out (`assert_session_reconciliation`), monotonic funnel counts (`assert_funnel_monotonicity`), non-negative durations, and bounded engagement/conversion totals.
  - Mocked dbt unit tests covering staging extraction/cleaning, channel/GEO grouping rules, and rolling benchmark math.

---

## Quick Start

### 1. Install Dependencies (`uv`)
```bash
uv sync --group analysis
```
*(To run the BigFrames `%%bqsql` notebook in Step 5, ensure `bigframes>=2.38.0` is installed: `uv add --group analysis "bigframes>=2.38.0"`.)*

### 2. Configure Google Cloud & BigQuery Datasets
```bash
# Authenticate with BigQuery Sandbox (or set GOOGLE_APPLICATION_CREDENTIALS in .env)
gcloud auth application-default login

cp .env.example .env
# Edit .env and set GCP_PROJECT_ID=<your-gcp-project-id>

# Create ga4_dev & ga4_prod datasets in US and verify public GA4 access
uv run python scripts/setup_bigquery.py

# Profile raw GA4 source tables and generate docs/ga4_source_profile.md
uv run python scripts/profile_ga4_source.py --dry-run
uv run python scripts/profile_ga4_source.py
```

### 3. Build, Test & Document the dbt Pipeline
```bash
export GCP_PROJECT_ID=<your-gcp-project-id>

# Install dbt_utils and verify BigQuery connection
uv run dbt deps --project-dir dbt_project --profiles-dir dbt_project
uv run dbt debug --project-dir dbt_project --profiles-dir dbt_project

# Build dev (14-day window) or prod (full 92-day window) + run all unit & data tests
uv run dbt build --target dev --project-dir dbt_project --profiles-dir dbt_project
uv run dbt build --target prod --project-dir dbt_project --profiles-dir dbt_project

# Inspect interactive dbt documentation & lineage DAG
uv run dbt docs generate --target prod --project-dir dbt_project --profiles-dir dbt_project
uv run dbt docs serve --project-dir dbt_project --profiles-dir dbt_project
```

### 4. Run Statistical Benchmarking & Anomaly Detection
Open and execute [analysis/statistical_benchmarks.ipynb](analysis/statistical_benchmarks.ipynb) using the `.venv` Python kernel to run Desktop vs. Mobile two-proportion Z-tests and 14-day trailing ±2σ anomaly detection against `ga4_prod.fct_daily_channel_performance`.

### 5. Build the Looker Studio Dashboard
Follow [docs/looker_studio_dashboard_spec.md](docs/looker_studio_dashboard_spec.md) to connect the 4 `ga4_prod` mart tables, add weighted ratio calculated fields, and publish the 3-page interactive report.

---

## Dashboard & Artifacts

- **Live Looker Studio Report:** *(Add public Looker Studio URL here after publishing)*
- **Dashboard Build Specification:** [docs/looker_studio_dashboard_spec.md](docs/looker_studio_dashboard_spec.md)
- **Full Project Work Plan:** [ga4_dbt_dashboard_plan.md](ga4_dbt_dashboard_plan.md)
- **Screenshots Directory:** `docs/dashboard_screenshots/`

---

## Repository Structure

```text
audience-analytics/
├── README.md
├── ga4_dbt_dashboard_plan.md
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
├── scripts/
│   ├── setup_bigquery.py
│   └── profile_ga4_source.py
├── dbt_project/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── packages.yml
│   ├── package-lock.yml
│   ├── macros/
│   │   └── get_event_param.sql
│   ├── models/
│   │   ├── staging/
│   │   ├── intermediate/
│   │   └── marts/
│   └── tests/
│       ├── assert_engaged_sessions_lte_total.sql
│       ├── assert_funnel_monotonicity.sql
│       ├── assert_non_negative_engagement_time.sql
│       └── assert_session_reconciliation.sql
├── analysis/
│   └── statistical_benchmarks.ipynb
└── docs/
    ├── looker_studio_dashboard_spec.md
    └── dashboard_screenshots/
```
