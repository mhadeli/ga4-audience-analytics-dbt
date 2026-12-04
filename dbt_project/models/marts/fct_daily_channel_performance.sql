{{
    config(
        materialized = "table",
        partition_by = {
            "field": "event_date",
            "data_type": "date",
            "granularity": "day"
        },
        cluster_by = ["channel_group", "device_category"]
    )
}}

WITH session_channels AS (
    SELECT
        s.session_key,
        s.session_date AS event_date,
        s.user_pseudo_id,
        s.is_new_user,
        s.device_category,
        c.channel_group,
        s.is_engaged_session,
        s.total_engagement_time_sec,
        s.page_views_count,
        s.has_conversion
    FROM {{ ref('int_ga4__sessions') }} AS s
    INNER JOIN {{ ref('int_ga4__channel_groupings') }} AS c
        ON s.session_key = c.session_key
),

daily_metrics AS (
    SELECT
        event_date,
        channel_group,
        device_category,
        COUNT(*) AS sessions,
        COUNT(DISTINCT user_pseudo_id) AS users,
        COUNT(DISTINCT IF(is_new_user, user_pseudo_id, NULL)) AS new_users,
        COUNTIF(is_engaged_session) AS engaged_sessions,
        ROUND(SUM(total_engagement_time_sec), 2) AS total_engagement_time_sec,
        SUM(page_views_count) AS page_views,
        COUNTIF(has_conversion) AS conversions
    FROM session_channels
    GROUP BY
        event_date,
        channel_group,
        device_category
),

with_benchmarks AS (
    SELECT
        event_date,
        channel_group,
        device_category,
        sessions,
        users,
        new_users,
        engaged_sessions,
        ROUND(SAFE_DIVIDE(engaged_sessions, sessions), 4) AS engagement_rate,
        total_engagement_time_sec,
        ROUND(SAFE_DIVIDE(total_engagement_time_sec, sessions), 2) AS avg_engagement_time_sec,
        page_views,
        ROUND(SAFE_DIVIDE(page_views, sessions), 2) AS pages_per_session,
        conversions,
        ROUND(SAFE_DIVIDE(conversions, sessions), 4) AS conversion_rate,
        -- True calendar rolling benchmarks using UNIX_DATE range windows
        ROUND(
            AVG(sessions) OVER (
                PARTITION BY channel_group, device_category
                ORDER BY UNIX_DATE(event_date)
                RANGE BETWEEN 6 PRECEDING AND CURRENT ROW
            ),
            2
        ) AS sessions_7d_ma,
        ROUND(
            AVG(sessions) OVER (
                PARTITION BY channel_group, device_category
                ORDER BY UNIX_DATE(event_date)
                RANGE BETWEEN 27 PRECEDING AND CURRENT ROW
            ),
            2
        ) AS sessions_28d_baseline,
        SUM(sessions) OVER (
            PARTITION BY channel_group, device_category
            ORDER BY UNIX_DATE(event_date)
            RANGE BETWEEN 7 PRECEDING AND 7 PRECEDING
        ) AS sessions_7d_prior
    FROM daily_metrics
)

SELECT
    event_date,
    channel_group,
    device_category,
    sessions,
    users,
    new_users,
    engaged_sessions,
    engagement_rate,
    total_engagement_time_sec,
    avg_engagement_time_sec,
    page_views,
    pages_per_session,
    conversions,
    conversion_rate,
    sessions_7d_ma,
    sessions_28d_baseline,
    sessions_7d_prior,
    ROUND(
        SAFE_DIVIDE(sessions - sessions_7d_prior, sessions_7d_prior),
        4
    ) AS wow_sessions_pct_change
FROM with_benchmarks
