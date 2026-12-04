-- Reconciles total sessions between intermediate session table and daily channel mart (zero fan-out check)
WITH int_totals AS (
    SELECT COUNT(*) AS int_sessions
    FROM {{ ref('int_ga4__sessions') }}
),

mart_totals AS (
    SELECT COALESCE(SUM(sessions), 0) AS mart_sessions
    FROM {{ ref('fct_daily_channel_performance') }}
)

SELECT
    int_totals.int_sessions,
    mart_totals.mart_sessions
FROM int_totals
CROSS JOIN mart_totals
WHERE int_totals.int_sessions != mart_totals.mart_sessions
