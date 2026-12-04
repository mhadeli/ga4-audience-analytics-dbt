# Project Work Plan: Audience Analytics Pipeline (GA4 → dbt → Streamlit Dashboard)

**Objective:** Build an end-to-end digital audience and content analytics pipeline using a publicly available Google Analytics 4 (GA4) dataset, modular dbt transformations with automated testing and documentation, and an interactive 3-page Streamlit BI dashboard.

---

## Tech Stack & Data Source

- **Public Dataset:** `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  - Native GA4 BigQuery export schema (92 daily sharded tables, Nov 1, 2020 – Jan 31, 2021, ~4.3M events) with nested `event_params`, `device`, `geo`, and `traffic_source`.
- **Environment & Package Manager:** `uv` (Python 3.11+)
- **Data Warehouse:** Google BigQuery (Sandbox / free tier; 1 TB/month free queries, 10 GB free storage)
  - *Local alternative:* DuckDB (`dbt-duckdb`) using a Parquet extract from BigQuery.
- **Transformation & Testing:** `dbt-core` + `dbt-bigquery` + `dbt_utils`
- **Statistical Analysis (Optional):** Python (`pandas`, `scipy`, `google-cloud-bigquery`, `db-dtypes`)
- **BI Dashboard:** Streamlit (`streamlit` + `plotly`, connected directly to BigQuery `ga4_prod`) — *optional Looker Studio blueprint also included in `docs/looker_studio_dashboard_spec.md`*

---

## Target Architecture & Folder Structure

```text
bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│ Raw / Ingestion Layer (Direct BQ Source or Raw Snapshot) │
└──────────────────────────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│ dbt Staging (views)                                      │
│  • stg_ga4__events (unnest event_params via Jinja macro, │
│    cast timestamps, clean URLs, build session_key)       │
└──────────────────────────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│ dbt Intermediate (ephemeral / tables)                    │
│  • int_ga4__sessions                                     │
│  • int_ga4__channel_groupings                            │
│  • int_ga4__page_views                                   │
└──────────────────────────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────┐
│ dbt Marts (partitioned tables + automated tests)         │
│  • fct_daily_channel_performance (+ rolling benchmarks)  │
│  • fct_content_performance                               │
│  • fct_funnel_conversion                                 │
│  • fct_user_retention_cohorts                            │
└──────────────────────────────────────────────────────────┘
           │                                   │
           ▼                                   ▼
┌─────────────────────┐             ┌─────────────────────────┐
│ Streamlit + Plotly  │             │ Python Analysis (Bonus) │
│ 3-Page Dashboard    │             │ Hypothesis testing &    │
│ (`app/dashboard.py`)│             │ anomaly detection       │
└─────────────────────┘             └─────────────────────────┘
```

```text
audience-analytics/
├── pyproject.toml
├── uv.lock
├── .gitignore
├── README.md
├── .streamlit/
│   └── config.toml
├── app/
│   ├── dashboard.py                   # 3-page interactive Streamlit + Plotly dashboard
│   └── data.py                        # Cached BigQuery loaders & Z-test/anomaly helpers
├── scripts/
│   ├── setup_bigquery.py
│   └── profile_ga4_source.py          # Initial schema & data quality profiling
├── dbt_project/
│   ├── dbt_project.yml
│   ├── packages.yml
│   ├── macros/
│   │   └── get_event_param.sql
│   ├── models/
│   │   ├── staging/
│   │   │   ├── _ga4__sources.yml
│   │   │   ├── _ga4__models.yml
│   │   │   └── stg_ga4__events.sql
│   │   ├── intermediate/
│   │   │   ├── _int__models.yml
│   │   │   ├── int_ga4__sessions.sql
│   │   │   ├── int_ga4__channel_groupings.sql
│   │   │   └── int_ga4__page_views.sql
│   │   └── marts/
│   │       ├── _marts__models.yml
│   │       ├── fct_daily_channel_performance.sql
│   │       ├── fct_content_performance.sql
│   │       ├── fct_funnel_conversion.sql
│   │       └── fct_user_retention_cohorts.sql
│   └── tests/
│       ├── assert_engaged_sessions_lte_total.sql
│       ├── assert_non_negative_engagement_time.sql
│       └── assert_session_reconciliation.sql
├── analysis/
│   └── statistical_benchmarks.ipynb
└── docs/
    ├── lineage_dag.png
    └── dashboard_screenshots/
```

---

## Step-by-Step Execution Plan

### Step 1: Project & Python Environment Setup (`uv`)
1. Initialize the project and pin Python (3.11 or 3.12):
   ```bash
   uv init --python 3.12
   ```
2. Add core dbt dependencies (and optional analysis dependencies in a dev/analysis group):
   ```bash
   uv add dbt-core dbt-bigquery
   uv add --group analysis pandas scipy google-cloud-bigquery db-dtypes ipykernel matplotlib
   ```
3. Initialize Git and add a `.gitignore` excluding `.venv/`, `dbt_project/target/`, `dbt_project/dbt_packages/`, `dbt_project/logs/`, `.env`, and service account JSON keys.
4. Verify installation:
   ```bash
   uv run dbt --version
   ```

---

### Step 2: Warehouse Setup & Public GA4 Data Ingestion / Access
1. Create a Google Cloud project with **BigQuery Sandbox** enabled (no billing required).
2. Authenticate locally for CLI and dbt access:
   ```bash
   gcloud auth application-default login
   gcloud config set project <YOUR_GCP_PROJECT_ID>
   ```
3. Create BigQuery datasets in the `US` multi-region (must match the `US` location of `bigquery-public-data`):
   - `ga4_raw` *(optional—only needed if snapshotting a local raw copy)*
   - `ga4_dev` *(development dbt builds)*
   - `ga4_prod` *(production marts powering the dashboard)*
4. **Data Ingestion / Access Options (pick one):**
   - **Option A — Direct Warehouse Source (Recommended):** Point dbt `sources.yml` directly at `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` (zero storage duplication; filter `_TABLE_SUFFIX` in dev to keep query volume minimal).
   - **Option B — Controlled Raw Snapshot:** Run an ingestion script/SQL job to copy a clean date range into `<YOUR_PROJECT>.ga4_raw.events` (partitioned by `event_date`) so you control raw table partitioning, or export to Parquet if using DuckDB locally.
5. **Data Profiling (`scripts/profile_ga4_source.py` or BQ Console):**
   - Check date coverage, daily event counts, and missing days.
   - Inspect distinct `event_name` values (`page_view`, `session_start`, `scroll`, `user_engagement`, `view_item`, `begin_checkout`, `purchase`).
   - Verify available keys inside `event_params` (`ga_session_id`, `ga_session_number`, `page_location`, `page_title`, `page_referrer`, `engagement_time_msec`, `session_engaged`).
   - Document raw quirks: null `ga_session_id`, `(data deleted)` / `(not set)` traffic fields, and duplicate events.

---

### Step 3: dbt Project Initialization & Configuration
1. Scaffold the dbt project inside `dbt_project/`:
   ```bash
   uv run dbt init dbt_project
   ```
2. Configure `~/.dbt/profiles.yml` with two targets:
   - `dev` → dataset `ga4_dev`, `location: US`, `method: oauth`
   - `prod` → dataset `ga4_prod`, `location: US`, `method: oauth`
3. Add `dbt-labs/dbt_utils` in `dbt_project/packages.yml` and install:
   ```bash
   cd dbt_project
   uv run dbt deps
   uv run dbt debug
   ```
4. Configure materializations in `dbt_project.yml`:
   - `staging` → `view`
   - `intermediate` → `view` (or `ephemeral` / `table` for heavy aggregations)
   - `marts` → `table` (partitioned by `event_date`)

---

### Step 4: Staging Layer (`stg_ga4__events`)
1. Define the GA4 source table in `models/staging/_ga4__sources.yml` (`events_*`).
2. Create a reusable Jinja macro `macros/get_event_param.sql` to unnest `event_params` cleanly across `string_value`, `int_value`, `float_value`, and `double_value`.
3. Build `models/staging/stg_ga4__events.sql`:
   - Add a dev date filter via `var('start_date')` / `var('end_date')` (e.g., 14 days in `dev`, full 92 days in `prod`).
   - Parse `event_date` to `DATE` and `event_timestamp` (microseconds) to `TIMESTAMP`.
   - Create a surrogate `event_id` and composite `session_key` (`user_pseudo_id || '-' || ga_session_id`).
   - Clean `page_location` into a normalized `page_path` (strip protocol/domain/query strings) while retaining `page_referrer`.
   - Standardize `device_category`, `geo_country`, `traffic_source`, `traffic_medium`, and `traffic_campaign` (handling nulls and `(data deleted)`).
4. Document columns and basic tests in `models/staging/_ga4__models.yml`.
5. Run and validate:
   ```bash
   uv run dbt run --select staging
   ```

---

### Step 5: Intermediate Layer (Sessions, Channels & Content)
1. **`int_ga4__sessions.sql`** (1 row per `session_key`):
   - Session start/end timestamps and duration in seconds.
   - `landing_page_path` (first `page_view`) and `exit_page_path` (last `page_view`).
   - `page_views_count`, `scroll_events_count`, `total_engagement_time_sec`.
   - `is_engaged_session` flag (duration ≥ 10s, ≥ 2 page views, or conversion event).
   - `is_new_user` flag (`ga_session_number = 1`).
   - Funnel/action flags (`has_engaged_view`, `has_key_action`, `has_conversion`).
2. **`int_ga4__channel_groupings.sql`**:
   - Map `traffic_source`, `traffic_medium`, and `page_referrer` into standardized channels: `Organic Search`, `Paid Search`, `Email`, `Social`, `Referral`, `Direct`, `Unassigned`.
   - Include an extensible **`AI / Generative Search (GEO)`** rule (matching domains such as `chatgpt.com`, `perplexity.ai`, `claude.ai`, `copilot.microsoft.com`, `gemini.google.com`) so the taxonomy is ready for modern AI-assisted discovery traffic.
3. **`int_ga4__page_views.sql`**:
   - Filter to `page_view` events and assign each `page_path` to a clean `content_group` (e.g., Home, Category/Topic Hub, Detail Page, Search, Utility) using SQL regex/`CASE` rules.
4. Run and validate:
   ```bash
   uv run dbt run --select intermediate
   ```

---

### Step 6: Marts Layer (Analytics-Ready Tables)
Build four partitioned BigQuery tables optimized for BI queries:

1. **`fct_daily_channel_performance.sql`**
   - **Grain:** `event_date` × `channel_group` × `device_category`
   - **Metrics:** `sessions`, `users`, `new_users`, `engaged_sessions`, `engagement_rate`, `avg_engagement_time_sec`, `conversions`, `conversion_rate`
   - **Benchmarks:** SQL window functions for `sessions_7d_ma`, `sessions_28d_baseline`, and week-over-week `% change`
2. **`fct_content_performance.sql`**
   - **Grain:** `event_date` × `content_group` × `page_path`
   - **Metrics:** `page_views`, `unique_users`, `entrances`, `exits`, `exit_rate`, `avg_engagement_time_sec`, `scroll_rate`, `assisted_conversions`
3. **`fct_funnel_conversion.sql`**
   - **Grain:** `event_date` × `channel_group` × `device_category`
   - **Metrics:** Session counts and step-to-step conversion/drop-off rates (`Visited Site` → `Engaged / Viewed Content` → `Initiated Action` → `Completed Conversion`)
4. **`fct_user_retention_cohorts.sql`**
   - **Grain:** `cohort_week` × `weeks_since_first_visit` (0–12)
   - **Metrics:** `cohort_size`, `returning_users`, `retention_rate`

Run the full production build:
```bash
uv run dbt run --target prod
```

---

### Step 7: Testing, Data Quality & Documentation
1. **Schema Tests** (`_marts__models.yml` & `_int__models.yml`):
   - `unique` and `not_null` on primary/composite keys (`session_key`, `event_date`, grain keys via `dbt_utils.unique_combination_of_columns`).
   - `accepted_values` on `channel_group` and `device_category`.
2. **Custom Singular Tests** (`dbt_project/tests/`):
   - `assert_engaged_sessions_lte_total.sql`: fails if `engaged_sessions > sessions`.
   - `assert_non_negative_engagement_time.sql`: fails if any engagement duration < 0.
   - `assert_session_reconciliation.sql`: verifies `SUM(sessions)` in `fct_daily_channel_performance` matches `COUNT(DISTINCT session_key)` in `int_ga4__sessions` (prevents join fan-out).
3. **Run Full Build & Test Suite:**
   ```bash
   uv run dbt build --target prod
   ```
4. **Generate & Inspect Lineage Documentation:**
   ```bash
   uv run dbt docs generate --target prod
   uv run dbt docs serve
   ```
   - Export/screenshot the lineage DAG to `docs/lineage_dag.png`.

---

### Step 8: Statistical Analysis & Anomaly Detection (Optional Python Step)
Using the `analysis` dependency group in `uv` (`uv run jupyter lab`):
1. Query `ga4_prod.fct_daily_channel_performance` into a pandas DataFrame (`analysis/statistical_benchmarks.ipynb`).
2. **Segment Comparison (Two-Proportion Z-Test):** Compare engagement rate and conversion rate across `Desktop` vs. `Mobile` (or `Organic Search` vs. `Referral`), reporting p-values and 95% confidence intervals.
3. **Rolling Anomaly Detection:** Compute 14-day rolling mean/std and flag dates where daily sessions or engagement rate fall outside ±2σ (identifying traffic spikes or potential tracking issues).

---

### Step 9: Interactive BI Dashboard Build (Streamlit + Plotly)
Build a 3-page **Streamlit + Plotly** web dashboard (`app/dashboard.py` + `app/data.py`) connected directly to the 4 `ga4_prod` BigQuery marts with global interactive filters (`Date Range`, `Channel Group`, `Device Category`), a Light/Dark theme toggle, and dynamically recomputed weighted ratio metrics:

1. **Tab 1 — Executive Overview & Benchmarks**
   - 5 KPI cards with period deltas: Total Sessions, Daily Active Users, Weighted Engagement Rate, Avg Engagement Time, Weighted Conversion Rate.
   - Time-series chart: Daily Sessions vs. 7-Day Moving Average & 28-Day Baseline with ±2σ anomaly markers.
   - Weekly Channel Mix stacked area chart + styled channel performance summary table with status badges.
   - Automated data-driven "Key Takeaways & Recommended Actions" callout.
2. **Tab 2 — Acquisition, SEO & Discovery**
   - Full acquisition channel matrix (Sessions, New Users %, Engagement Rate, Pages/Session, Conversion Rate).
   - Dual-axis Device Mix chart + live Desktop vs. Mobile two-proportion Z-test significance card.
   - Top 15 Landing Pages ranked by Entrances, Page Views, Avg Time/View, Exit Rate, and Assisted Conversions.
   - AI / Generative Search (GEO) channel taxonomy readiness callout.
3. **Tab 3 — Content Engagement, Funnel & Retention**
   - Content Group opportunity quadrant bubble chart (Page Views vs. Avg Engagement Time, sized by Assisted Conversions).
   - 4-step monotonic Conversion Funnel chart with step-to-step percentages.
   - Monday-anchored Weekly User Retention Cohort heatmap.

Run locally via `uv run streamlit run app/dashboard.py` (or deploy to Streamlit Community Cloud via `st.secrets`). An optional Looker Studio blueprint is maintained in `docs/looker_studio_dashboard_spec.md`.

---

### Step 10: Documentation & Repository Wrap-Up
1. Write a clear `README.md` containing:
   - Project overview & key analytical questions answered.
   - Architecture diagram and dbt lineage DAG (`docs/lineage_dag.png`).
   - Modeling highlights (GA4 `event_params` macro, sessionization logic, channel taxonomy, reconciliation tests).
   - Setup & run instructions (`uv sync`, `uv run dbt build`, `uv run dbt docs serve`).
   - Live dashboard link + screenshots + 3–5 concise data-backed insights.
2. Commit and push the repository cleanly to GitHub (double-check no credentials or `.venv/` files are tracked).
