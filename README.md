# GA4 Audience & Content Analytics Pipeline (BigQuery + dbt + Streamlit)

An end-to-end digital analytics pipeline built on the public **Google Analytics 4 (GA4)** BigQuery export (`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`). Raw nested event logs (4.3M events across 92 days) are profiled, transformed through a modular **dbt** warehouse architecture with automated reconciliation and unit tests, and served through an interactive 3-tab **Streamlit + Plotly** dashboard with live statistical benchmarking.

---

## Analytical Questions Answered

1. **Executive Health & Benchmarks:** How do daily sessions, engaged sessions, and conversions trend against 7-day and 28-day calendar rolling baselines, and which dates trigger automated ±2σ traffic anomaly alerts?
2. **Acquisition, SEO & Discovery:** Which channels (`Organic Search`, `Paid Search`, `Email`, `Social`, `Referral`, `Direct`, and extensible `AI / Generative Search`) drive the highest quality traffic, and which landing pages drive entrances vs. conversion assists?
3. **Statistical Device Comparison:** Are Desktop vs. Mobile differences in engagement rate and conversion rate statistically significant (two-proportion Z-test with 95% confidence intervals)?
4. **Content Engagement & UX:** Which content groups achieve high traffic with low engagement (optimization targets) vs. high engagement with low reach (promotion opportunities)?
5. **Funnel & Audience Retention:** Where do sessions drop off across the 4-step monotonic engagement funnel, and how well do weekly user cohorts return over time?

---

## Architecture & Lineage

```mermaid
flowchart LR
    subgraph SRC["1. Raw Source (BigQuery Public Data)"]
        A["ga4_obfuscated_sample_ecommerce.events_* (92 daily shards, 4.3M events)"]
    end

    subgraph STG["2. dbt Staging (View)"]
        B["stg_ga4__events (shard filter, macro unnest, cleaning)"]
    end

    subgraph INT["3. dbt Intermediate"]
        C1["int_ga4__sessions (Partitioned Table, 360.1k rows)"]
        C2["int_ga4__channel_groupings (View, incl. AI/GEO rules)"]
        C3["int_ga4__page_views (View, content groups + entry/exit)"]
    end

    subgraph MART["4. dbt Marts (Partitioned Tables + 58 Tests)"]
        M1["fct_daily_channel_performance"]
        M2["fct_content_performance"]
        M3["fct_funnel_conversion"]
        M4["fct_user_retention_cohorts"]
    end

    subgraph SERVE["5. Serving & Analytics Layer"]
        D["app/data.py (Cached BQ Loaders + SciPy Stats)"]
        UI["app/dashboard.py (3-Tab Streamlit + Plotly UI)"]
        NB["analysis/statistical_benchmarks.ipynb (BigFrames SQL)"]
    end

    A --> B
    B --> C1
    B --> C3
    C1 --> C2
    C1 --> M1
    C2 --> M1
    C3 --> M2
    C1 --> M2
    C1 --> M3
    C2 --> M3
    C1 --> M4
    M1 --> D
    M2 --> D
    M3 --> D
    M4 --> D
    D --> UI
    M1 --> NB
```

---

## What Happens at Each Step

```mermaid
flowchart TD
    S1["Step 1: Provision & Profile — Create ga4_dev/ga4_prod datasets and audit 4.3M raw GA4 events"] --> S2["Step 2: Stage & Clean — Push down _TABLE_SUFFIX shards, unnest event_params macro, strip URLs, nullify obfuscated tokens"]
    S2 --> S3["Step 3: Sessionize & Classify — Stitch 360.1k sessions, apply deterministic + AI/GEO channel rules, group page paths"]
    S3 --> S4["Step 4: Build Partitioned Marts — Materialize 4 clustered BI tables with 7d/28d rolling benchmarks, funnels, and cohorts"]
    S4 --> S5["Step 5: Automated Quality Gate — Run dbt build (66/66 checks: 8 models, 55 data tests, 3 unit tests)"]
    S5 --> S6["Step 6: Cached Serving & Streamlit UI — Load marts via st.cache_data, run live Z-tests & ±2σ anomaly detection, render 3-tab Plotly dashboard"]
```

| Stage | Key Artifacts | Input → Output | What Happens Under the Hood |
| :--- | :--- | :--- | :--- |
| **1. Provision & Profile** | `scripts/setup_bigquery.py`, `scripts/profile_ga4_source.py` | Public GA4 export → `ga4_dev`, `ga4_prod`, `docs/ga4_source_profile.md` | Provisions `US` BigQuery datasets, verifies read access, and audits date coverage (92 days), `event_params` types (e.g., mixed string/int `session_engaged`), and 33.5% obfuscated traffic placeholders. |
| **2. Stage & Clean** | `macros/get_event_param.sql`, `models/staging/stg_ga4__events.sql` | 92 daily `events_*` shards → `stg_ga4__events` (`view`) | Applies `_TABLE_SUFFIX` shard pruning (14 days in `dev`, 92 days in `prod`), prunes unused structs, extracts nested `event_params` once via Jinja macro, normalizes `page_path`, clamps negative durations, and converts `(data deleted)` / `(not set)` / `<Other>` to `NULL`. |
| **3. Sessionize & Classify** | `int_ga4__sessions.sql`, `int_ga4__channel_groupings.sql`, `int_ga4__page_views.sql` | Cleaned events → 360.1k sessions (`table`) + channels & page views (`views`) | Stitches `user_pseudo_id || '-' || ga_session_id`, computes landing/exit pages and GA4 engaged-session flags, maps deterministic channels (including an extensible `AI / Generative Search` GEO rule), and classifies URL paths into 6 content groups. |
| **4. Build Marts** | `models/marts/fct_*.sql` | Intermediate models → 4 partitioned, clustered `ga4_prod` tables | Materializes daily channel performance (with calendar-accurate `UNIX_DATE` 7-day MA, 28-day baseline, and WoW deltas), content performance, a 4-step monotonic conversion funnel, and Monday-anchored weekly retention cohorts. |
| **5. Quality Gate** | `models/**/_*models.yml`, `models/**/*_test.yml`, `tests/assert_*.sql` | Built models → 66/66 passing `dbt build --target prod` | Enforces composite grain uniqueness, `not_null`, `accepted_values`, zero-fan-out session reconciliation, funnel monotonicity, non-negative bounds, and 3 mocked dbt unit tests. |
| **6. Streamlit BI & Stats** | `app/data.py`, `app/dashboard.py`, `analysis/statistical_benchmarks.ipynb` | 4 `ga4_prod` tables → Interactive 3-tab web app (`localhost:8501`) | Loads marts with `@st.cache_data(ttl=600)`, recomputes weighted KPIs dynamically across filters, computes live Desktop vs. Mobile two-proportion Z-tests and trailing ±2σ traffic anomalies, and renders 6 interactive Plotly charts with Light/Dark theming. |

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Environment & Dependencies** | `uv` (Python 3.12) |
| **Cloud Data Warehouse** | Google BigQuery (`US` multi-region) |
| **Transformation & Testing** | `dbt-core` (`1.12`), `dbt-bigquery`, `dbt_utils` |
| **Interactive BI Dashboard** | **Streamlit** (`1.68`) + **Plotly** (`7.2`) with Light/Dark theme toggle |
| **Statistical Analysis** | Python (`scipy`, `pandas`, `numpy`) + Jupyter (`bigframes` SQL) |

---

## Data Model Summary

| Layer | Model | Grain | Materialization & Partitioning |
| :--- | :--- | :--- | :--- |
| **Staging** | `stg_ga4__events` | 1 row per GA4 event | `view` (shard-filtered via `_TABLE_SUFFIX`) |
| **Intermediate** | `int_ga4__sessions` | 1 row per `session_key` (360.1k rows) | `table` (partitioned by `session_date`, clustered by `device_category`, `geo_country`) |
| **Intermediate** | `int_ga4__channel_groupings` | 1 row per `session_key` | `view` (deterministic attribution + AI/GEO referrer rules) |
| **Intermediate** | `int_ga4__page_views` | 1 row per `page_view` | `view` (URL content groups + entrance/exit flags) |
| **Marts** | `fct_daily_channel_performance` | `event_date` × `channel_group` × `device_category` | `table` (partitioned by `event_date`, clustered) |
| **Marts** | `fct_content_performance` | `event_date` × `content_group` × `page_path` | `table` (partitioned by `event_date`, clustered) |
| **Marts** | `fct_funnel_conversion` | `event_date` × `channel_group` × `device_category` | `table` (partitioned by `event_date`, clustered) |
| **Marts** | `fct_user_retention_cohorts` | `cohort_week` × `weeks_since_first_visit` | `table` (partitioned by `cohort_week`) |

### Engineering & Data Quality Highlights
- **Reusable GA4 Unnesting Macro:** `dbt_project/macros/get_event_param.sql` cleanly extracts typed values (`string`, `int`, `float`, `double`, or `coalesce` for mixed-type parameters such as `session_engaged`, which appears as both string and integer in GA4 exports).
- **Cost & Query Optimization:** Dev builds filter `_TABLE_SUFFIX` to a 14-day window (`prod` covers all 92 days); unused nested fields (`items`, `user_properties`) are pruned at staging; reused `int_ga4__sessions` and all 4 marts are partitioned and clustered.
- **Calendar-Accurate Rolling Benchmarks:** Uses `UNIX_DATE(event_date)` with `RANGE BETWEEN` windows for 7-day moving averages, 28-day baselines, and week-over-week comparisons even on sparse days.
- **Verified Testing Suite (66/66 Passed in `dbt build --target prod`):**
  - **55 data tests:** Composite grain uniqueness (`dbt_utils.unique_combination_of_columns`), `not_null`, `accepted_values`, plus 4 custom singular tests (`assert_session_reconciliation`, `assert_funnel_monotonicity`, `assert_engaged_sessions_lte_total`, `assert_non_negative_engagement_time`).
  - **3 dbt unit tests:** Mocked SQL/YAML unit tests validating staging extraction/cleaning, channel/GEO grouping rules, and rolling benchmark math.
- **Weighted BI Metrics:** The Streamlit app dynamically recomputes weighted ratios (`SUM(engaged_sessions) / SUM(sessions)`, `SUM(conversions) / SUM(sessions)`, `SUM(exits) / SUM(page_views)`) across any filter slice rather than averaging pre-aggregated daily percentages.

---

## Quick Start

### 1. Install Dependencies (`uv`)
```bash
uv sync --group analysis
```

### 2. Configure Google Cloud & BigQuery Datasets
```bash
cp .env.example .env
# Edit .env with your GCP_PROJECT_ID (and GOOGLE_APPLICATION_CREDENTIALS or use `gcloud auth application-default login`)

# Create ga4_dev & ga4_prod datasets in US and verify public GA4 access
uv run python scripts/setup_bigquery.py

# Profile raw GA4 source tables and generate docs/ga4_source_profile.md
uv run python scripts/profile_ga4_source.py
```

### 3. Build, Test & Document the dbt Pipeline
```bash
export GCP_PROJECT_ID=<your-gcp-project-id>

uv run dbt deps --project-dir dbt_project --profiles-dir dbt_project
uv run dbt build --target prod --project-dir dbt_project --profiles-dir dbt_project

# View interactive dbt documentation & lineage DAG
uv run dbt docs generate --target prod --project-dir dbt_project --profiles-dir dbt_project
uv run dbt docs serve --project-dir dbt_project --profiles-dir dbt_project
```

### 4. Launch the Interactive Streamlit Dashboard
```bash
uv run streamlit run app/dashboard.py
```
Then open `http://localhost:8501` in your browser. The dashboard features:
- **Global Filters:** Date Range, Acquisition Channel, Device Category, plus a **Light / Dark theme toggle**.
- **Tab 1 — Executive Overview & Benchmarks:** 5 KPI scorecards with period deltas, daily sessions vs. 7-day & 28-day rolling benchmarks with ±2σ anomaly markers, weekly channel mix area chart, weighted channel summary table, and automated insights callout.
- **Tab 2 — Acquisition, SEO & Discovery:** Full channel matrix, dual-axis Device Mix chart, live Desktop vs. Mobile two-proportion Z-test significance readout, Top 15 Landing Pages table, and AI/GEO taxonomy readiness card.
- **Tab 3 — Content, Funnel & Retention:** Content Group opportunity quadrant bubble chart, 4-step monotonic session conversion funnel, and Monday-anchored weekly retention cohort heatmap.

#### Deploying to Streamlit Community Cloud (Optional)
1. Push this repo to GitHub and select `app/dashboard.py` as the main file path on https://share.streamlit.io.
2. Add your GCP service account JSON under **App Settings → Secrets** in TOML format (`GCP_PROJECT_ID = "..."` and `[gcp_service_account]`); `app/data.py` automatically detects `st.secrets`.

### 5. Run Standalone Statistical Notebook (Optional)
Open [analysis/statistical_benchmarks.ipynb](analysis/statistical_benchmarks.ipynb) (`uv add --group analysis "bigframes>=2.38.0"`) for BigFrames SQL hypothesis tests and anomaly plots.

---

## Documentation & Artifacts

- **Source Data Profile:** [docs/ga4_source_profile.md](docs/ga4_source_profile.md)
- **Project Work Plan:** [ga4_dbt_dashboard_plan.md](ga4_dbt_dashboard_plan.md)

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
├── .streamlit/
│   └── config.toml
├── app/
│   ├── dashboard.py                   # 3-tab Streamlit + Plotly interactive dashboard
│   └── data.py                        # Cached BigQuery loaders & statistical helpers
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
│   │   │   ├── _ga4__sources.yml
│   │   │   ├── _ga4__models.yml
│   │   │   ├── stg_ga4__events.sql
│   │   │   └── stg_ga4__events_test.yml
│   │   ├── intermediate/
│   │   │   ├── _int__models.yml
│   │   │   ├── int_ga4__sessions.sql
│   │   │   ├── int_ga4__channel_groupings.sql
│   │   │   ├── int_ga4__channel_groupings_test.yml
│   │   │   └── int_ga4__page_views.sql
│   │   └── marts/
│   │       ├── _marts__models.yml
│   │       ├── fct_daily_channel_performance.sql
│   │       ├── fct_daily_channel_performance_test.yml
│   │       ├── fct_content_performance.sql
│   │       ├── fct_funnel_conversion.sql
│   │       └── fct_user_retention_cohorts.sql
│   └── tests/
│       ├── assert_engaged_sessions_lte_total.sql
│       ├── assert_funnel_monotonicity.sql
│       ├── assert_non_negative_engagement_time.sql
│       └── assert_session_reconciliation.sql
├── analysis/
│   └── statistical_benchmarks.ipynb
└── docs/
    ├── ga4_source_profile.md
    └── dashboard_screenshots/
```
