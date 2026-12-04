{{
    config(
        materialized = "view"
    )
}}

WITH page_events AS (
    -- Predicate pushdown to page_view events with valid paths
    SELECT
        event_date,
        event_timestamp_utc,
        user_pseudo_id,
        session_key,
        page_path,
        page_title,
        engagement_time_msec,
        device_category,
        LOWER(page_path) AS page_path_lc
    FROM {{ ref('stg_ga4__events') }}
    WHERE event_name = 'page_view'
        AND page_path IS NOT NULL
),

ordered_views AS (
    SELECT
        event_date,
        event_timestamp_utc,
        user_pseudo_id,
        session_key,
        page_path,
        page_title,
        ROUND(engagement_time_msec / 1000.0, 2) AS engagement_time_sec,
        device_category,
        CASE
            WHEN page_path = '/' THEN 'Home'
            WHEN REGEXP_CONTAINS(page_path_lc, r'(search|asearch)') THEN 'Site Search'
            WHEN REGEXP_CONTAINS(
                page_path_lc,
                r'(basket|cart|checkout|signin|register|myaccount|ordercompleted|payment|shipping|yourinfo)'
            ) THEN 'Account & Conversion'
            WHEN REGEXP_CONTAINS(
                page_path_lc,
                r'^/google\+redesign/[^/]+$'
            ) THEN 'Category Hub'
            WHEN REGEXP_CONTAINS(
                page_path_lc,
                r'^/google\+redesign/[^/]+/.+'
            ) THEN 'Detail Page'
            ELSE 'Other Content'
        END AS content_group,
        CASE
            WHEN session_key IS NOT NULL
                AND ROW_NUMBER() OVER (
                    PARTITION BY session_key
                    ORDER BY event_timestamp_utc ASC
                ) = 1
                THEN TRUE
            ELSE FALSE
        END AS is_entrance,
        CASE
            WHEN session_key IS NOT NULL
                AND ROW_NUMBER() OVER (
                    PARTITION BY session_key
                    ORDER BY event_timestamp_utc DESC
                ) = 1
                THEN TRUE
            ELSE FALSE
        END AS is_exit
    FROM page_events
)

SELECT
    event_date,
    event_timestamp_utc,
    user_pseudo_id,
    session_key,
    page_path,
    page_title,
    content_group,
    engagement_time_sec,
    device_category,
    is_entrance,
    is_exit
FROM ordered_views
