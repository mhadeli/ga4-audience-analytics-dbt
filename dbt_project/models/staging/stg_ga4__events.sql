{{
    config(
        materialized = "view"
    )
}}

{% set start_date = var('prod_start_date') if target.name == 'prod' else var('dev_start_date') %}
{% set end_date = var('prod_end_date') if target.name == 'prod' else var('dev_end_date') %}

WITH source_events AS (
    -- Column pruning + shard-level predicate pushdown via _TABLE_SUFFIX
    SELECT
        event_date,
        event_timestamp,
        event_name,
        user_pseudo_id,
        event_params,
        device.category AS raw_device_category,
        geo.country AS raw_geo_country,
        traffic_source.source AS raw_traffic_source,
        traffic_source.medium AS raw_traffic_medium,
        traffic_source.name AS raw_traffic_campaign
    FROM {{ source('ga4_public', 'events') }}
    {% if not var('is_unit_test', false) %}
    WHERE _TABLE_SUFFIX BETWEEN '{{ start_date }}' AND '{{ end_date }}'
    {% endif %}
),

extracted AS (
    -- Extract nested event_params once for downstream reuse
    SELECT
        SAFE.PARSE_DATE('%Y%m%d', event_date) AS event_date,
        TIMESTAMP_MICROS(event_timestamp) AS event_timestamp_utc,
        TRIM(event_name) AS event_name,
        TRIM(user_pseudo_id) AS user_pseudo_id,
        {{ get_event_param('ga_session_id', 'int') }} AS ga_session_id,
        {{ get_event_param('ga_session_number', 'int') }} AS ga_session_number,
        TRIM({{ get_event_param('page_location', 'string') }}) AS page_location,
        TRIM({{ get_event_param('page_title', 'string') }}) AS page_title,
        TRIM({{ get_event_param('page_referrer', 'string') }}) AS page_referrer,
        {{ get_event_param('engagement_time_msec', 'int') }} AS raw_engagement_time_msec,
        {{ get_event_param('session_engaged', 'coalesce') }} AS raw_session_engaged,
        {{ get_event_param('percent_scrolled', 'int') }} AS percent_scrolled,
        TRIM(raw_device_category) AS raw_device_category,
        TRIM(raw_geo_country) AS raw_geo_country,
        TRIM(raw_traffic_source) AS raw_traffic_source,
        TRIM(raw_traffic_medium) AS raw_traffic_medium,
        TRIM(raw_traffic_campaign) AS raw_traffic_campaign
    FROM source_events
),

cleaned AS (
    SELECT
        event_date,
        event_timestamp_utc,
        event_name,
        user_pseudo_id,
        ga_session_id,
        ga_session_number,
        CASE
            WHEN user_pseudo_id IS NOT NULL AND ga_session_id IS NOT NULL
                THEN CONCAT(user_pseudo_id, '-', CAST(ga_session_id AS STRING))
            ELSE NULL
        END AS session_key,
        page_location,
        -- Normalize URL path: strip protocol, domain, query params, and non-root trailing slash
        CASE
            WHEN page_location IS NULL OR page_location = '' THEN NULL
            WHEN REGEXP_EXTRACT(page_location, r'^https?://[^/]+(/[^?#]*)') IS NULL THEN '/'
            WHEN REGEXP_EXTRACT(page_location, r'^https?://[^/]+(/[^?#]*)') = '/' THEN '/'
            ELSE REGEXP_REPLACE(
                REGEXP_EXTRACT(page_location, r'^https?://[^/]+(/[^?#]*)'),
                r'/+$',
                ''
            )
        END AS page_path,
        NULLIF(page_title, '') AS page_title,
        NULLIF(page_referrer, '') AS page_referrer,
        REGEXP_EXTRACT(page_referrer, r'^https?://([^/?#]+)') AS referrer_host,
        -- Guard against negative engagement durations
        GREATEST(COALESCE(raw_engagement_time_msec, 0), 0) AS engagement_time_msec,
        CASE
            WHEN SAFE_CAST(raw_session_engaged AS INT64) = 1 THEN TRUE
            WHEN SAFE_CAST(raw_session_engaged AS INT64) = 0 THEN FALSE
            ELSE NULL
        END AS is_session_engaged_param,
        percent_scrolled,
        COALESCE(NULLIF(raw_device_category, ''), 'unknown') AS device_category,
        COALESCE(NULLIF(raw_geo_country, ''), 'Unknown') AS geo_country,
        -- Convert GA4 obfuscated / garbage placeholder tokens to NULL
        CASE
            WHEN raw_traffic_source IS NULL
                OR raw_traffic_source IN ('', '(data deleted)', '(not set)', '<Other>')
                THEN NULL
            ELSE raw_traffic_source
        END AS traffic_source,
        CASE
            WHEN raw_traffic_medium IS NULL
                OR raw_traffic_medium IN ('', '(data deleted)', '(not set)', '<Other>')
                THEN NULL
            ELSE raw_traffic_medium
        END AS traffic_medium,
        CASE
            WHEN raw_traffic_campaign IS NULL
                OR raw_traffic_campaign IN ('', '(data deleted)', '(not set)', '<Other>')
                THEN NULL
            ELSE raw_traffic_campaign
        END AS traffic_campaign
    FROM extracted
    WHERE event_date IS NOT NULL
)

SELECT * FROM cleaned
