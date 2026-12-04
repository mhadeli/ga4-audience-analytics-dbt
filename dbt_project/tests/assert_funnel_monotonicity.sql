-- Ensures funnel step counts are strictly non-increasing from step 1 to step 4
SELECT
    event_date,
    channel_group,
    device_category,
    step_1_visited_sessions,
    step_2_engaged_sessions,
    step_3_action_sessions,
    step_4_converted_sessions
FROM {{ ref('fct_funnel_conversion') }}
WHERE step_2_engaged_sessions > step_1_visited_sessions
    OR step_3_action_sessions > step_2_engaged_sessions
    OR step_4_converted_sessions > step_3_action_sessions
