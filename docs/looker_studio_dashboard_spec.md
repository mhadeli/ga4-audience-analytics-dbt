# Looker Studio Dashboard Specification (GA4 Audience & Content Analytics)

This guide defines the exact BigQuery connections, calculated fields, filters, and 3-page layout for building the interactive **Looker Studio** report on top of the `ga4_prod` dbt marts.

---

## 1. BigQuery Data Sources to Connect

In Looker Studio (`Create → Report → BigQuery → My Projects → <GCP_PROJECT_ID> → ga4_prod`), add these 4 partitioned tables:

| Alias in Report | BigQuery Table | Primary Usage |
| :--- | :--- | :--- |
| **DS1: Channel Daily** | `ga4_prod.fct_daily_channel_performance` | Page 1 (Executive), Page 2 (Acquisition) |
| **DS2: Content Daily** | `ga4_prod.fct_content_performance` | Page 2 (Top Landing Pages), Page 3 (Content Matrix) |
| **DS3: Funnel Daily** | `ga4_prod.fct_funnel_conversion` | Page 3 (Conversion Funnel) |
| **DS4: Retention Cohorts** | `ga4_prod.fct_user_retention_cohorts` | Page 3 (Weekly Cohort Heatmap) |

---

## 2. Weighted Calculated Fields (Avoid Averaging Pre-Aggregated Rates)

Add these calculated fields at the **data source level** so rates remain mathematically accurate across any date range or filter slice:

### On `DS1: Channel Daily` (`fct_daily_channel_performance`)
| Field Name | Formula | Display Format |
| :--- | :--- | :--- |
| `Engagement Rate (Weighted)` | `SUM(engaged_sessions) / SUM(sessions)` | Percent (`0.0%`) |
| `Conversion Rate (Weighted)` | `SUM(conversions) / SUM(sessions)` | Percent (`0.00%`) |
| `Avg Engagement Time (sec)` | `SUM(total_engagement_time_sec) / SUM(sessions)` | Number (`0.0`) |
| `Pages per Session (Weighted)` | `SUM(page_views) / SUM(sessions)` | Number (`0.00`) |
| `New User Share` | `SUM(new_users) / SUM(users)` | Percent (`0.0%`) |

### On `DS2: Content Daily` (`fct_content_performance`)
| Field Name | Formula | Display Format |
| :--- | :--- | :--- |
| `Exit Rate (Weighted)` | `SUM(exits) / SUM(page_views)` | Percent (`0.0%`) |
| `Scroll Rate (Weighted)` | `SUM(sessions_with_scroll) / SUM(unique_sessions)` | Percent (`0.0%`) |
| `Avg Engagement Time / View (sec)` | `SUM(total_engagement_time_sec) / SUM(page_views)` | Number (`0.0`) |

### On `DS3: Funnel Daily` (`fct_funnel_conversion`)
| Field Name | Formula | Display Format |
| :--- | :--- | :--- |
| `Visit → Engaged %` | `SUM(step_2_engaged_sessions) / SUM(step_1_visited_sessions)` | Percent (`0.0%`) |
| `Engaged → Action %` | `SUM(step_3_action_sessions) / SUM(step_2_engaged_sessions)` | Percent (`0.0%`) |
| `Action → Converted %` | `SUM(step_4_converted_sessions) / SUM(step_3_action_sessions)` | Percent (`0.0%`) |
| `Overall Funnel Conversion %` | `SUM(step_4_converted_sessions) / SUM(step_1_visited_sessions)` | Percent (`0.00%`) |

### On `DS4: Retention Cohorts` (`fct_user_retention_cohorts`)
| Field Name | Formula | Display Format |
| :--- | :--- | :--- |
| `Retention Rate (Weighted)` | `SUM(returning_users) / SUM(cohort_size)` | Percent (`0.0%`) |

---

## 3. Global Layout, Theme & Report-Level Controls

- **Canvas:** 16:9 (`1400 × 900` px) with light gray canvas (`#F8F9FA`) and crisp white cards (`#FFFFFF`, subtle border `#E2E8F0`).
- **Color Palette:**
  - Primary Blue: `#1D4ED8` (Sessions / Desktop)
  - Accent Teal: `#0D9488` (Benchmarks / Engaged)
  - Accent Amber: `#D97706` (Mobile / Secondary)
  - Alert Coral: `#DC2626` (Drop-offs / Anomalies)
  - Neutral Slate: `#334155` (Headers / Body)
- **Header Bar (Report-Level on Pages 1–3):**
  1. **Date Range Control:** Default fixed range `Nov 1, 2020 – Jan 31, 2021` (matches full public GA4 window).
  2. **Drop-down Filter:** `channel_group` (from DS1).
  3. **Drop-down Filter:** `device_category` (from DS1).

---

## 4. Page-by-Page Blueprint

### Page 1 — Executive Overview & Benchmarks
*Audience: Leadership and cross-functional project leads needing a quick health check.*

1. **Top KPI Scorecard Row (5 cards — DS1, comparison: Previous Period):**
   - `SUM(sessions)` — **Total Sessions**
   - `SUM(users)` — **Active Users** *(note: daily sum or filtered unique note)*
   - `Engagement Rate (Weighted)` — **Engagement Rate**
   - `Avg Engagement Time (sec)` — **Avg Engagement Time**
   - `Conversion Rate (Weighted)` — **Conversion Rate**
2. **Main Time Series (Combo Chart — DS1):**
   - **Dimension:** `event_date`
   - **Series 1 (Bars or Solid Line):** `SUM(sessions)` (Primary Blue `#1D4ED8`)
   - **Series 2 (Dashed Line):** `SUM(sessions_7d_ma)` (Accent Teal `#0D9488`) — *7-Day Rolling Benchmark*
   - *Tip:* Add a thin callout line for `SUM(sessions_28d_baseline)` or place it on a secondary toggle view.
3. **Bottom Left — Channel Mix Over Time (100% Stacked Area or Bar — DS1):**
   - **Dimension:** `event_date` (grouped by ISO Year-Week for readability)
   - **Breakdown:** `channel_group`
   - **Metric:** `SUM(sessions)`
4. **Bottom Right — Channel Summary Table + Insights Callout (DS1):**
   - **Dimension:** `channel_group`
   - **Metrics:** `SUM(sessions)`, `Engagement Rate (Weighted)` *(green heatmap)*, `Avg Engagement Time (sec)`, `Conversion Rate (Weighted)` *(blue heatmap)*
   - **Text Box below/beside table:** *"Key Takeaways & Recommended Actions"* — 3 concise bullet insights populated from live numbers.

---

### Page 2 — Acquisition, SEO & Content Discovery
*Audience: SEO, paid media, email, and social strategists.*

1. **Top Left — Channel Performance Matrix (Table with Bars — DS1):**
   - **Dimension:** `channel_group`
   - **Metrics:** `SUM(sessions)`, `New User Share`, `Engagement Rate (Weighted)`, `Pages per Session (Weighted)`, `Conversion Rate (Weighted)`
   - **Sort:** `SUM(sessions)` descending.
2. **Top Right — Device Performance Split (Grouped Bar Chart — DS1):**
   - **Dimension:** `device_category`
   - **Metrics:** `SUM(sessions)` and `Engagement Rate (Weighted)` (dual axis)
   - *Companion callout:* Reference the Desktop vs. Mobile Z-test result from `analysis/statistical_benchmarks.ipynb`.
3. **Middle — Top 15 Landing Pages (Table — DS2):**
   - **Dimension:** `page_path` (add `content_group` as secondary column)
   - **Metrics:** `SUM(entrances)`, `SUM(page_views)`, `Avg Engagement Time / View (sec)`, `Exit Rate (Weighted)`, `SUM(assisted_conversions)`
   - **Filter:** `entrances > 0` | **Sort:** `SUM(entrances)` descending | **Rows per page:** `15`.
4. **Bottom Callout — AI / Generative Search (GEO) Readiness Note:**
   - Short styled card explaining that `int_ga4__channel_groupings` includes an active `AI / Generative Search` referrer classification rule (`chatgpt.com`, `perplexity.ai`, `claude.ai`, `copilot.microsoft.com`, `gemini.google.com`) ready to surface AI-assisted discovery automatically on live GA4 exports.

---

### Page 3 — Content Engagement, Conversion Funnel & Retention Cohorts
*Audience: Digital producers, content strategists, and UX teams.*

1. **Top Left — Content Group Opportunity Quadrant (Scatter / Bubble Chart — DS2):**
   - **Dimension:** `content_group` (or top 25 `page_path` values)
   - **X-Axis:** `SUM(page_views)`
   - **Y-Axis:** `Avg Engagement Time / View (sec)`
   - **Bubble Size:** `SUM(assisted_conversions)`
   - **Reference Lines:** Average X and Average Y to divide into 4 quadrants (*High Traffic / Low Engagement = Optimize UX*, *Low Traffic / High Engagement = Promote via Email/Social*).
2. **Top Right — 4-Step Session Conversion Funnel (Horizontal Bar Chart + Scorecards — DS3):**
   - Show the 4 step totals (`step_1_visited_sessions` → `step_2_engaged_sessions` → `step_3_action_sessions` → `step_4_converted_sessions`) alongside step-to-step conversion rate scorecards (`Visit → Engaged %`, `Engaged → Action %`, `Action → Converted %`).
3. **Bottom — Weekly User Retention Cohort Heatmap (Pivot Table — DS4):**
   - **Row Dimension:** `cohort_week` (sorted ascending)
   - **Column Dimension:** `weeks_since_first_visit` (sorted ascending, `0` through `12`)
   - **Metric:** `Retention Rate (Weighted)` formatted as `0.0%` with sequential blue heatmap shading (`#EFF6FF` → `#1D4ED8`).
   - *Tip:* Add `MAX(cohort_size)` next to `cohort_week` (or in a companion table) so readers see sample size alongside retention %.

---

## 5. Screenshot Export Checklist

After publishing the Looker Studio report (set sharing to *"Anyone with the link can view"*), save clean full-width PNG exports to `docs/dashboard_screenshots/`:

- [ ] `docs/dashboard_screenshots/page1_executive_overview.png`
- [ ] `docs/dashboard_screenshots/page2_acquisition_discovery.png`
- [ ] `docs/dashboard_screenshots/page3_content_funnel_cohorts.png`

Then paste your live Looker Studio URL into `README.md`.
