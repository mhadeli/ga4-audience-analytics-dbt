{{
    config(
        materialized = "table",
        partition_by = {
            "field": "session_date",
            "data_type": "date",
            "granularity": "day"
        },
        cluster_by = ["device_category", "geo_country"]
    )
}}

WITH session_events AS (
    -- Predicate pushdown & column pruning
    SELECT
        event_date,
        event_timestamp_utc,
        event_name,
        user_pseudo_id,
        ga_session_id,
        ga_session_number,
        session_key,
        page_path,
        referrer_host,
        engagement_time_msec,
        is_session_engaged_param,
        device_category,
        geo_country,
        traffic_source,
        traffic_medium,
        traffic_campaign
    FROM {{ ref('stg_ga4__events') }}
    WHERE session_key IS NOT NULL
),

aggregated AS (
    SELECT
        session_key,
        MIN(event_date) AS session_date,
        ANY_VALUE(user_pseudo_id) AS user_pseudo_id,
        ANY_VALUE(ga_session_id) AS ga_session_id,
        MIN(ga_session_number) AS ga_session_number,
        MIN(event_timestamp_utc) AS session_start_utc,
        MAX(event_timestamp_utc) AS session_end_utc,
        TIMESTAMP_DIFF(
            MAX(event_timestamp_utc),
            MIN(event_timestamp_utc),
            SECOND
        ) AS session_duration_sec,
        ROUND(SUM(engagement_time_msec) / 1000.0, 2) AS total_engagement_time_sec,
        ARRAY_AGG(page_path IGNORE NULLS ORDER BY event_timestamp_utc ASC LIMIT 1)[SAFE_OFFSET(0)] AS landing_page_path,
        ARRAY_AGG(page_path IGNORE NULLS ORDER BY event_timestamp_utc DESC LIMIT 1)[SAFE_OFFSET(0)] AS exit_page_path,
        ARRAY_AGG(referrer_host IGNORE NULLS ORDER BY event_timestamp_utc ASC LIMIT 1)[SAFE_OFFSET(0)] AS entry_referrer_host,
        ARRAY_AGG(device_category IGNORE NULLS ORDER BY event_timestamp_utc ASC LIMIT 1)[SAFE_OFFSET(0)] AS device_category,
        ARRAY_AGG(geo_country IGNORE NULLS ORDER BY event_timestamp_utc ASC LIMIT 1)[SAFE_OFFSET(0)] AS geo_country,
        ARRAY_AGG(traffic_source IGNORE NULLS ORDER BY event_timestamp_utc ASC LIMIT 1)[SAFE_OFFSET(0)] AS traffic_source,
        ARRAY_AGG(traffic_medium IGNORE NULLS ORDER BY event_timestamp_utc ASC LIMIT 1)[SAFE_OFFSET(0)] AS traffic_medium,
        ARRAY_AGG(traffic_campaign IGNORE NULLS ORDER BY event_timestamp_utc ASC LIMIT 1)[SAFE_OFFSET(0)] AS traffic_campaign,
        COUNT(*) AS total_events_count,
        COUNTIF(event_name = 'page_view') AS page_views_count,
        COUNTIF(event_name = 'scroll') AS scroll_events_count,
        COALESCE(LOGICAL_OR(is_session_engaged_param), FALSE) AS has_engaged_param,
        LOGICAL_OR(event_name IN ('scroll', 'view_item', 'select_item', 'view_promotion')) AS has_engaged_view,
        LOGICAL_OR(event_name IN ('add_to_cart', 'begin_checkout', 'add_shipping_info', 'add_payment_info')) AS has_key_action,
        LOGICAL_OR(event_name = 'purchase') AS has_conversion
    FROM session_events
    GROUP BY session_key
)

SELECT
    session_key,
    session_date,
    user_pseudo_id,
    ga_session_id,
    ga_session_number,
    COALESCE(ga_session_number = 1, FALSE) AS is_new_user,
    session_start_utc,
    session_end_utc,
    GREATEST(session_duration_sec, 0) AS session_duration_sec,
    total_engagement_time_sec,
    landing_page_path,
    exit_page_path,
    entry_referrer_host,
    COALESCE(device_category, 'unknown') AS device_category,
    COALESCE(geo_country, 'Unknown') AS geo_country,
    traffic_source,
    traffic_medium,
    traffic_campaign,
    total_events_count,
    page_views_count,
    scroll_events_count,
    has_engaged_view,
    has_key_action,
    has_conversion,
    (
        has_engaged_param
        OR session_duration_sec >= 10
        OR page_views_count >= 2
        OR has_conversion
    ) AS is_engaged_session
FROM aggregated
