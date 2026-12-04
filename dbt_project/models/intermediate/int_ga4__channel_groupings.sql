{{
    config(
        materialized = "view"
    )
}}

WITH sessions AS (
    SELECT
        session_key,
        session_date,
        user_pseudo_id,
        is_new_user,
        device_category,
        geo_country,
        traffic_source,
        traffic_medium,
        traffic_campaign,
        entry_referrer_host,
        LOWER(COALESCE(traffic_source, '')) AS source_lc,
        LOWER(COALESCE(traffic_medium, '')) AS medium_lc,
        LOWER(COALESCE(entry_referrer_host, '')) AS referrer_host_lc
    FROM {{ ref('int_ga4__sessions') }}
)

SELECT
    session_key,
    session_date,
    user_pseudo_id,
    is_new_user,
    device_category,
    geo_country,
    traffic_source,
    traffic_medium,
    traffic_campaign,
    entry_referrer_host,
    CASE
        -- Extensible AI / Generative Engine Optimization (GEO) referral classification
        WHEN REGEXP_CONTAINS(
            referrer_host_lc,
            r'(chatgpt\.com|chat\.openai\.com|perplexity\.ai|claude\.ai|copilot\.microsoft\.com|gemini\.google\.com|poe\.com)'
        ) THEN 'AI / Generative Search'

        -- Paid search
        WHEN medium_lc IN ('cpc', 'ppc', 'paidsearch', 'paid_search')
            THEN 'Paid Search'

        -- Organic search
        WHEN medium_lc = 'organic'
            OR (
                source_lc IN ('google', 'bing', 'yahoo', 'duckduckgo', 'baidu', 'yandex')
                AND medium_lc IN ('', 'organic')
            )
            THEN 'Organic Search'

        -- Email campaigns
        WHEN medium_lc IN ('email', 'e-mail', 'newsletter')
            OR REGEXP_CONTAINS(source_lc, r'(mail|newsletter)')
            THEN 'Email'

        -- Social (organic & social referrers)
        WHEN medium_lc IN ('social', 'social-network', 'social-media', 'sm')
            OR REGEXP_CONTAINS(
                CONCAT(source_lc, ' ', referrer_host_lc),
                r'(facebook|instagram|linkedin|twitter|t\.co|x\.com|youtube|reddit|tiktok|pinterest)'
            )
            THEN 'Social'

        -- Paid display / video / paid social
        WHEN medium_lc IN ('cpm', 'display', 'banner', 'paid_social', 'video')
            THEN 'Paid Display & Video'

        -- Referral
        WHEN medium_lc = 'referral'
            OR (source_lc != '' AND source_lc != '(direct)')
            THEN 'Referral'

        -- Direct
        WHEN source_lc = '(direct)'
            OR medium_lc IN ('(none)', 'none')
            OR (source_lc = '' AND medium_lc = '' AND referrer_host_lc = '')
            THEN 'Direct'

        ELSE 'Unassigned'
    END AS channel_group
FROM sessions
