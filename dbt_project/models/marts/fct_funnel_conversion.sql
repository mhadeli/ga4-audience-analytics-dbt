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

WITH session_funnel AS (
    SELECT
        s.session_date AS event_date,
        c.channel_group,
        s.device_category,
        s.has_engaged_view,
        s.has_key_action,
        s.has_conversion
    FROM {{ ref('int_ga4__sessions') }} AS s
    INNER JOIN {{ ref('int_ga4__channel_groupings') }} AS c
        ON s.session_key = c.session_key
),

aggregated AS (
    -- Cumulative monotonic funnel counts guarantee step_1 >= step_2 >= step_3 >= step_4
    SELECT
        event_date,
        channel_group,
        device_category,
        COUNT(*) AS step_1_visited_sessions,
        COUNTIF(has_engaged_view OR has_key_action OR has_conversion) AS step_2_engaged_sessions,
        COUNTIF(has_key_action OR has_conversion) AS step_3_action_sessions,
        COUNTIF(has_conversion) AS step_4_converted_sessions
    FROM session_funnel
    GROUP BY
        event_date,
        channel_group,
        device_category
)

SELECT
    event_date,
    channel_group,
    device_category,
    step_1_visited_sessions,
    step_2_engaged_sessions,
    step_3_action_sessions,
    step_4_converted_sessions,
    ROUND(SAFE_DIVIDE(step_2_engaged_sessions, step_1_visited_sessions), 4) AS visit_to_engaged_rate,
    ROUND(SAFE_DIVIDE(step_3_action_sessions, step_2_engaged_sessions), 4) AS engaged_to_action_rate,
    ROUND(SAFE_DIVIDE(step_4_converted_sessions, step_3_action_sessions), 4) AS action_to_conversion_rate,
    ROUND(SAFE_DIVIDE(step_4_converted_sessions, step_1_visited_sessions), 4) AS overall_conversion_rate
FROM aggregated
