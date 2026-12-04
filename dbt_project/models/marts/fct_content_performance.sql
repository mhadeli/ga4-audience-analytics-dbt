{{
    config(
        materialized = "table",
        partition_by = {
            "field": "event_date",
            "data_type": "date",
            "granularity": "day"
        },
        cluster_by = ["content_group", "page_path"]
    )
}}

WITH page_views AS (
    SELECT
        event_date,
        content_group,
        page_path,
        user_pseudo_id,
        session_key,
        engagement_time_sec,
        is_entrance,
        is_exit
    FROM {{ ref('int_ga4__page_views') }}
),

session_outcomes AS (
    -- Column-pruned session outcomes for scroll and assisted-conversion attribution
    SELECT
        session_key,
        scroll_events_count > 0 AS has_scroll,
        has_conversion
    FROM {{ ref('int_ga4__sessions') }}
),

joined AS (
    SELECT
        pv.event_date,
        pv.content_group,
        pv.page_path,
        pv.user_pseudo_id,
        pv.session_key,
        pv.engagement_time_sec,
        pv.is_entrance,
        pv.is_exit,
        COALESCE(so.has_scroll, FALSE) AS session_has_scroll,
        COALESCE(so.has_conversion, FALSE) AS session_has_conversion
    FROM page_views AS pv
    LEFT JOIN session_outcomes AS so
        ON pv.session_key = so.session_key
),

aggregated AS (
    SELECT
        event_date,
        content_group,
        page_path,
        COUNT(*) AS page_views,
        COUNT(DISTINCT user_pseudo_id) AS unique_users,
        COUNT(DISTINCT session_key) AS unique_sessions,
        COUNTIF(is_entrance) AS entrances,
        COUNTIF(is_exit) AS exits,
        ROUND(SUM(engagement_time_sec), 2) AS total_engagement_time_sec,
        COUNT(DISTINCT IF(session_has_scroll, session_key, NULL)) AS sessions_with_scroll,
        COUNT(DISTINCT IF(session_has_conversion, session_key, NULL)) AS assisted_conversions
    FROM joined
    GROUP BY
        event_date,
        content_group,
        page_path
)

SELECT
    event_date,
    content_group,
    page_path,
    page_views,
    unique_users,
    unique_sessions,
    entrances,
    exits,
    ROUND(SAFE_DIVIDE(exits, page_views), 4) AS exit_rate,
    total_engagement_time_sec,
    ROUND(SAFE_DIVIDE(total_engagement_time_sec, page_views), 2) AS avg_engagement_time_sec,
    sessions_with_scroll,
    ROUND(SAFE_DIVIDE(sessions_with_scroll, unique_sessions), 4) AS scroll_rate,
    assisted_conversions
FROM aggregated
