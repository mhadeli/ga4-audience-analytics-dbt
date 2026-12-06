# Project Work Plan: Audience Analytics Pipeline (GA4 → dbt → Streamlit Dashboard)

**Objective:** Build an end-to-end digital audience and content analytics pipeline using a publicly available Google Analytics 4 (GA4) dataset, modular dbt transformations with automated testing and documentation, and an interactive 3-tab Streamlit + Plotly BI dashboard.

---

## Tech Stack & Data Source

- **Public Dataset:** `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  - Native GA4 BigQuery export schema (92 daily sharded tables, Nov 1, 2020 – Jan 31, 2021, 4.3M events) with nested `event_params`, `device`, `geo`, and `traffic_source`.
- **Environment & Package Manager:** `uv` (Python 3.12)
- **Data Warehouse:** Google BigQuery (`US` multi-region; Sandbox free tier: 1 TB/month free queries, 10 GB free storage)
- **Transformation & Testing:** `dbt-core` (`1.12`) + `dbt-bigquery` + `dbt_utils`
- **Interactive BI Dashboard:** **Streamlit** (`1.68`) + **Plotly** (`7.2`), connected directly to BigQuery `ga4_prod` via cached loaders (`app/data.py` + `app/dashboard.py`)
- **Statistical Analysis (Optional Notebook):** Python (`pandas`, `scipy`, `matplotlib`) + Jupyter (`bigframes` SQL)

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

- **1. Provision & Profile** (`scripts/setup_bigquery.py`, `scripts/profile_ga4_source.py`)
  - Provisions the `ga4_dev` and `ga4_prod` datasets in BigQuery (`US`) and verifies read access to the public GA4 export.
  - Profiles 4.3M raw events across 92 days into `docs/ga4_source_profile.md`, surfacing mixed string/int `event_params` types (such as `session_engaged`) and 33.5% obfuscated traffic placeholders.
- **2. Stage & Clean** (`macros/get_event_param.sql`, `models/staging/stg_ga4__events.sql`)
  - Pushes down `_TABLE_SUFFIX` shard filters (14 days in `dev`, 92 days in `prod`) and prunes unused nested structs (`items`, `user_properties`) at read time.
  - Extracts nested `event_params` once via a reusable Jinja macro, normalizes query-free `page_path`, clamps negative engagement durations to `0`, and converts `(data deleted)` / `(not set)` / `<Other>` tokens to `NULL`.
- **3. Sessionize & Classify** (`int_ga4__sessions.sql`, `int_ga4__channel_groupings.sql`, `int_ga4__page_views.sql`)
  - Stitches `user_pseudo_id || '-' || ga_session_id` into 360.1k date-partitioned sessions with landing/exit pages, durations, funnel flags, and GA4 engaged-session logic.
  - Classifies every session into deterministic acquisition channels (including an extensible `AI / Generative Search` GEO rule) and maps page views into 6 content groups with entrance/exit flags.
- **4. Build Partitioned Marts** (`models/marts/fct_*.sql`)
  - Materializes 4 partitioned, clustered `ga4_prod` tables: daily channel performance (with calendar-accurate `UNIX_DATE` 7-day MA, 28-day baseline, and WoW deltas), content performance, a 4-step monotonic conversion funnel, and Monday-anchored weekly retention cohorts.
- **5. Automated Quality Gate** (`models/**/_*models.yml`, `models/**/*_test.yml`, `tests/assert_*.sql`)
  - Runs `dbt build --target prod` (66/66 checks passing): 55 data tests (composite grain uniqueness, `not_null`, `accepted_values`, zero-fan-out session reconciliation, funnel monotonicity, non-negative bounds) plus 3 mocked dbt unit tests.
- **6. Cached Serving & Streamlit BI** (`app/data.py`, `app/dashboard.py`, `analysis/statistical_benchmarks.ipynb`)
  - Loads the 4 `ga4_prod` marts via `@st.cache_data(ttl=600)`, dynamically recomputes weighted KPIs across user filters, runs live Desktop vs. Mobile two-proportion Z-tests and trailing ±2σ anomaly detection, and renders the 3-tab Plotly dashboard with Light/Dark theming.

---

## Repository Structure

```text
audience-analytics/
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
├── README.md
├── ga4_dbt_dashboard_plan.md
├── .streamlit/
│   └── config.toml
├── app/
│   ├── dashboard.py                   # 3-tab interactive Streamlit + Plotly dashboard
│   └── data.py                        # Cached BigQuery loaders & Z-test/anomaly helpers
├── scripts/
│   ├── setup_bigquery.py              # Dataset provisioning & public GA4 access check
│   └── profile_ga4_source.py          # Initial schema & data quality profiling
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

---

## Step-by-Step Execution Plan

### Step 1: Project & Python Environment Setup (`uv`)
1. Initialize the project and pin Python 3.12:
   ```bash
   uv init --python 3.12 --name ga4-audience-analytics-dbt
   ```
2. Add core dbt + dashboard dependencies and the analysis group:
   ```bash
   uv add dbt-core dbt-bigquery streamlit plotly
   uv add --group analysis pandas scipy google-cloud-bigquery db-dtypes ipykernel matplotlib
   ```
3. Initialize Git and add a `.gitignore` excluding `.venv/`, `dbt_project/target/`, `dbt_project/dbt_packages/`, `dbt_project/logs/`, `.user.yml`, `.env`, and GCP service account JSON keys.
4. Verify installation:
   ```bash
   uv run dbt --version
   ```

---

### Step 2: Warehouse Setup & Public GA4 Data Access / Profiling
1. Create a Google Cloud project with **BigQuery Sandbox** enabled (no billing required).
2. Configure authentication via either `gcloud auth application-default login` or a service account JSON key referenced by `GOOGLE_APPLICATION_CREDENTIALS` in `.env` (copied from `.env.example`).
3. Provision datasets (`ga4_dev` and `ga4_prod`) in the `US` multi-region (matching `bigquery-public-data`) and verify public GA4 read access:
   ```bash
   uv run python scripts/setup_bigquery.py
   ```
4. Profile `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` and write `docs/ga4_source_profile.md`:
   ```bash
   uv run python scripts/profile_ga4_source.py --dry-run
   uv run python scripts/profile_ga4_source.py
   ```
   - Audits date coverage (92 days, 4.3M events), distinct `event_name` values, nested `event_params` types (`session_engaged` mixed string/int), obfuscated traffic source rate (33.5%), and top `page_path` values.

---

### Step 3: dbt Project Initialization & Configuration
1. Create `dbt_project/dbt_project.yml` with layer materializations (`staging` → `view`, `intermediate` → `view` with `int_ga4__sessions` overridden to partitioned `table`, `marts` → partitioned `table`) and date-window vars (`dev_start_date`/`dev_end_date`, `prod_start_date`/`prod_end_date`).
2. Configure `dbt_project/profiles.yml` using `env_var('GCP_PROJECT_ID')` and `env_var('BQ_LOCATION', 'US')` with `dev` (`ga4_dev`) and `prod` (`ga4_prod`) targets.
3. Add `dbt-labs/dbt_utils` in `dbt_project/packages.yml`, install, and verify connectivity:
   ```bash
   uv run dbt deps --project-dir dbt_project --profiles-dir dbt_project
   uv run dbt debug --project-dir dbt_project --profiles-dir dbt_project
   ```

---

### Step 4: Staging Layer (`stg_ga4__events`)
1. Define the GA4 source table in `models/staging/_ga4__sources.yml` (`events_*`).
2. Create a reusable Jinja macro `macros/get_event_param.sql` supporting `string`, `int`, `float`, `double`, and `coalesce` extraction from nested `event_params`.
3. Build `models/staging/stg_ga4__events.sql` (`view`):
   - Push down `_TABLE_SUFFIX` using `dev_start_date`/`dev_end_date` (14 days in `dev`) or `prod_start_date`/`prod_end_date` (full 92 days in `prod`), bypassed cleanly during dbt unit tests via `var('is_unit_test', false)`.
   - Parse `event_date` with `SAFE.PARSE_DATE` and `event_timestamp` with `TIMESTAMP_MICROS`.
   - Build composite `session_key` (`user_pseudo_id || '-' || ga_session_id`).
   - Normalize `page_location` into query-free `page_path`, extract `referrer_host`, clamp negative `engagement_time_msec` to `0`, and convert `(data deleted)` / `(not set)` / `<Other>` traffic tokens to `NULL`.
4. Document columns and schema tests in `models/staging/_ga4__models.yml` and add a SQL-fixture unit test in `models/staging/stg_ga4__events_test.yml`.

---

### Step 5: Intermediate Layer (Sessions, Channels & Content)
1. **`int_ga4__sessions.sql`** (partitioned `table`, 1 row per `session_key`):
   - Computes `session_date`, duration, active engagement time, `landing_page_path`, `exit_page_path`, `entry_referrer_host`, page/scroll counts, funnel action flags, `is_new_user`, and GA4 `is_engaged_session`.
2. **`int_ga4__channel_groupings.sql`** (`view`) + **`int_ga4__channel_groupings_test.yml`**:
   - Maps sessions deterministically into `AI / Generative Search` (extensible GEO rules for `chatgpt.com`, `perplexity.ai`, `claude.ai`, `copilot.microsoft.com`, `gemini.google.com`), `Paid Search`, `Organic Search`, `Email`, `Social`, `Paid Display & Video`, `Referral`, `Direct`, and `Unassigned`.
3. **`int_ga4__page_views.sql`** (`view`):
   - Filters `page_view` events, classifies `page_path` into 6 content groups (`Home`, `Category Hub`, `Detail Page`, `Site Search`, `Account & Conversion`, `Other Content`), and flags session entrances and exits.

---

### Step 6: Marts Layer (Analytics-Ready Tables)
Build four partitioned, clustered BigQuery tables in `ga4_prod`:

1. **`fct_daily_channel_performance.sql`** (`event_date` × `channel_group` × `device_category`) + **`fct_daily_channel_performance_test.yml`**:
   - Daily sessions, users, new users, engaged sessions, engagement rate, engagement time, conversions, conversion rate, plus `UNIX_DATE` calendar rolling `sessions_7d_ma`, `sessions_28d_baseline`, and `wow_sessions_pct_change`.
2. **`fct_content_performance.sql`** (`event_date` × `content_group` × `page_path`):
   - Page views, unique users/sessions, entrances, exits, exit rate, engagement time, scroll rate, and assisted conversions.
3. **`fct_funnel_conversion.sql`** (`event_date` × `channel_group` × `device_category`):
   - 4-step monotonic session funnel (`Visited Site` → `Engaged / Viewed Content` → `Initiated Action` → `Completed Conversion`) and step conversion rates.
4. **`fct_user_retention_cohorts.sql`** (`cohort_week` × `weeks_since_first_visit`):
   - Monday-anchored ISO weekly retention cohorts (`cohort_size`, `returning_users`, `retention_rate`).

---

### Step 7: Testing, Data Quality & Documentation
1. **Schema Tests** (`_ga4__models.yml`, `_int__models.yml`, `_marts__models.yml`):
   - `unique`, `not_null`, `accepted_values`, and `dbt_utils.unique_combination_of_columns` on every mart's grain.
2. **Custom Singular Tests** (`dbt_project/tests/`):
   - `assert_engaged_sessions_lte_total.sql`
   - `assert_non_negative_engagement_time.sql`
   - `assert_session_reconciliation.sql` (verifies zero join fan-out between `int_ga4__sessions` and `fct_daily_channel_performance`)
   - `assert_funnel_monotonicity.sql` (verifies `step_1 >= step_2 >= step_3 >= step_4`)
3. **dbt Unit Tests (3 suites):** Staging extraction/cleaning, channel/GEO rules, and daily benchmark rolling math.
4. **Run Full Build, Test & Docs Suite:**
   ```bash
   uv run dbt build --target prod --project-dir dbt_project --profiles-dir dbt_project
   uv run dbt docs generate --target prod --project-dir dbt_project --profiles-dir dbt_project
   uv run dbt docs serve --project-dir dbt_project --profiles-dir dbt_project
   ```

---

### Step 8: Statistical Analysis & Anomaly Detection (Optional Notebook)
In `analysis/statistical_benchmarks.ipynb` (using `bigframes` SQL + `scipy` + `matplotlib`):
1. Query `ga4_prod.fct_daily_channel_performance` using BigFrames SQL magics.
2. **Segment Comparison (Two-Proportion Z-Test):** Compare Desktop vs. Mobile engagement rate and conversion rate with p-values and 95% confidence intervals.
3. **Rolling Anomaly Detection:** Compute 14-day trailing mean/std in BigQuery SQL and flag dates where daily sessions fall outside ±2σ.

---

### Step 9: Interactive BI Dashboard Build (Streamlit + Plotly)
Build a 3-tab **Streamlit + Plotly** web dashboard (`app/dashboard.py`, `app/data.py`, `.streamlit/config.toml`) connected directly to the 4 `ga4_prod` BigQuery marts with global interactive filters (`Date Range`, `Acquisition Channel`, `Device Category`), a Light/Dark theme toggle, and dynamically recomputed weighted ratio metrics:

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
3. **Tab 3 — Content, Funnel & Retention**
   - Content Group opportunity quadrant bubble chart (Page Views vs. Avg Engagement Time, sized by Assisted Conversions).
   - 4-step monotonic Conversion Funnel chart with step-to-step percentages.
   - Monday-anchored Weekly User Retention Cohort heatmap.

Run locally via `uv run streamlit run app/dashboard.py` (or deploy free to Streamlit Community Cloud via `st.secrets`).

---

### Step 10: Documentation & Repository Wrap-Up
1. Maintain a cohesive `README.md` with:
   - Project overview, analytical questions, Mermaid Architecture & Lineage diagram, and visual Step-by-Step Pipeline Walkthrough.
   - Data model summary, dbt test coverage (66/66 passed), and setup/run instructions (`uv sync`, `uv run dbt build`, `uv run streamlit run app/dashboard.py`).
2. Commit and push cleanly to GitHub (ensuring `.env`, `.venv/`, and GCP service account JSON keys remain gitignored).
