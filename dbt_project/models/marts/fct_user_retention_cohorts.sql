{{
    config(
        materialized = "table",
        partition_by = {
            "field": "cohort_week",
            "data_type": "date",
            "granularity": "month"
        }
    )
}}

WITH user_weekly_activity AS (
    -- Deduplicate to distinct active user-weeks before cohort join
    SELECT DISTINCT
        user_pseudo_id,
        DATE_TRUNC(session_date, WEEK(MONDAY)) AS activity_week
    FROM {{ ref('int_ga4__sessions') }}
),

user_cohorts AS (
    SELECT
        user_pseudo_id,
        MIN(activity_week) AS cohort_week
    FROM user_weekly_activity
    GROUP BY user_pseudo_id
),

cohort_retention AS (
    SELECT
        uc.cohort_week,
        DATE_DIFF(uwa.activity_week, uc.cohort_week, WEEK) AS weeks_since_first_visit,
        COUNT(DISTINCT uwa.user_pseudo_id) AS returning_users
    FROM user_cohorts AS uc
    INNER JOIN user_weekly_activity AS uwa
        ON uc.user_pseudo_id = uwa.user_pseudo_id
    GROUP BY
        uc.cohort_week,
        weeks_since_first_visit
),

with_cohort_size AS (
    SELECT
        cohort_week,
        weeks_since_first_visit,
        MAX(IF(weeks_since_first_visit = 0, returning_users, NULL)) OVER (
            PARTITION BY cohort_week
        ) AS cohort_size,
        returning_users
    FROM cohort_retention
    WHERE weeks_since_first_visit >= 0
)

SELECT
    cohort_week,
    weeks_since_first_visit,
    cohort_size,
    returning_users,
    ROUND(SAFE_DIVIDE(returning_users, cohort_size), 4) AS retention_rate
FROM with_cohort_size
