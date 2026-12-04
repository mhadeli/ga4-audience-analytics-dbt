# GA4 Audience & Content Analytics Pipeline (dbt + BigQuery)

End-to-end digital audience and content analytics pipeline built on the public Google Analytics 4 (GA4) BigQuery export (`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`), transformed with **dbt** and visualized in **Looker Studio**.

## Stack
- **Python Environment:** `uv` (Python 3.12)
- **Warehouse:** Google BigQuery
- **Transformation & Testing:** `dbt-core` + `dbt-bigquery`
- **Statistical Analysis:** Python (`pandas`, `scipy`)
- **BI Dashboard:** Looker Studio

## Quick Start
```bash
uv sync --group analysis
uv run dbt --version
```

See [ga4_dbt_dashboard_plan.md](ga4_dbt_dashboard_plan.md) for the full step-by-step work plan.
