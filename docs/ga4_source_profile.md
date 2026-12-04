# Public GA4 Source Data Profile

- **Source:** `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
- **Generated:** 2026-12-04 04:29 UTC
- **Total Bytes Scanned:** 3968.32 MB

## 1. Date Coverage & Volume
| min_date | max_date | active_days | expected_calendar_days | total_events | distinct_users |
| --- | --- | --- | --- | --- | --- |
| 2020-11-01 | 2021-01-31 | 92 | 92 | 4295584 | 270154 |

## 2. Event Name Distribution
| event_name | event_count | pct_of_events | distinct_users |
| --- | --- | --- | --- |
| page_view | 1350428 | 31.44 | 269792 |
| user_engagement | 1058721 | 24.65 | 213004 |
| scroll | 493072 | 11.48 | 138098 |
| view_item | 386068 | 8.99 | 61252 |
| session_start | 354970 | 8.26 | 267116 |
| first_visit | 257462 | 5.99 | 257314 |
| view_promotion | 190104 | 4.43 | 102443 |
| add_to_cart | 58543 | 1.36 | 12545 |
| begin_checkout | 38757 | 0.90 | 9715 |
| select_item | 31007 | 0.72 | 13180 |
| view_search_results | 26172 | 0.61 | 14449 |
| add_shipping_info | 19722 | 0.46 | 9714 |
| add_payment_info | 13899 | 0.32 | 5751 |
| select_promotion | 9450 | 0.22 | 8164 |
| purchase | 5692 | 0.13 | 4419 |
| click | 1446 | 0.03 | 1010 |
| view_item_list | 71 | 0.00 | 44 |

## 3. Nested `event_params` Key Inventory (Top 25)
| param_key | occurrences | string_cnt | int_cnt | float_cnt | double_cnt |
| --- | --- | --- | --- | --- | --- |
| ga_session_number | 4295584 | 0 | 4295584 | 0 | 0 |
| ga_session_id | 4295584 | 0 | 4295584 | 0 | 0 |
| page_location | 4295584 | 4295584 | 0 | 0 | 0 |
| page_title | 4276104 | 4274636 | 0 | 0 | 0 |
| engaged_session_event | 4116237 | 0 | 4116237 | 0 | 0 |
| session_engaged | 3996312 | 3682921 | 313391 | 0 | 0 |
| debug_mode | 3682991 | 0 | 3682991 | 0 | 0 |
| page_referrer | 3206512 | 1127778 | 0 | 0 | 0 |
| all_data | 2828174 | 0 | 0 | 0 | 0 |
| clean_event | 2828040 | 2828040 | 0 | 0 | 0 |
| engagement_time_msec | 2431818 | 0 | 2431818 | 0 | 0 |
| medium | 1439214 | 1439214 | 0 | 0 | 0 |
| campaign | 1439167 | 1439167 | 0 | 0 | 0 |
| source | 1428080 | 1428080 | 0 | 0 | 0 |
| percent_scrolled | 493072 | 0 | 493072 | 0 | 0 |
| term | 338704 | 338704 | 0 | 0 | 0 |
| entrances | 332179 | 0 | 332179 | 0 | 0 |
| gclid | 118481 | 0 | 0 | 0 | 0 |
| gclsrc | 116846 | 0 | 0 | 0 | 0 |
| currency | 39313 | 39313 | 0 | 0 | 0 |
| search_term | 26172 | 26172 | 0 | 0 | 0 |
| unique_search_term | 20967 | 0 | 20967 | 0 | 0 |
| dclid | 15701 | 0 | 0 | 0 | 0 |
| transaction_id | 5242 | 4786 | 456 | 0 | 0 |
| payment_type | 5242 | 5242 | 0 | 0 | 0 |

## 4. Data Quality & Obfuscation Audit
| total_events | null_session_id_events | pct_null_session_id | null_user_id_events | obscured_or_null_source_events | pct_obscured_source |
| --- | --- | --- | --- | --- | --- |
| 4295584 | 0 | 0.00 | 0 | 1439708 | 33.52 |

## 5. Top 15 Traffic Sources & Mediums
| traffic_source | traffic_medium | event_count | distinct_users |
| --- | --- | --- | --- |
| google | organic | 1323449 | 103487 |
| (direct) | (none) | 989684 | 75951 |
| <Other> | <Other> | 597476 | 51037 |
| <Other> | referral | 412242 | 32880 |
| shop.googlemerchandisestore.com | referral | 365774 | 26065 |
| (data deleted) | (data deleted) | 308624 | 17948 |
| google | cpc | 176963 | 15527 |
| <Other> | organic | 115950 | 10095 |
| <Other> | (data deleted) | 5293 | 393 |
| (data deleted) | referral | 71 | 3 |
| <Other> | cpc | 52 | 1 |
| google | <Other> | 6 | 1 |

## 6. Top 15 Page Paths (`page_view`)
| page_path | page_views |
| --- | --- |
| / | 287586 |
| /Google+Redesign/Apparel | 81681 |
| /basket.html | 78882 |
| /store.html | 73590 |
| /Google+Redesign/Apparel/Mens | 46387 |
| /signin.html | 40887 |
| /Google+Redesign/Shop+by+Brand/YouTube | 40362 |
| /Google+Redesign/Clearance | 38334 |
| /Google+Redesign/New | 28506 |
| /Google+Redesign/Apparel/Google+Dino+Game+Tee | 27475 |
| /asearch.html | 27312 |
| /Google+Redesign/Lifestyle/Drinkware | 25617 |
| /Google+Redesign/Lifestyle/Bags | 22476 |
| /Google+Redesign/Campus+Collection | 20902 |
| /yourinfo.html | 19706 |
