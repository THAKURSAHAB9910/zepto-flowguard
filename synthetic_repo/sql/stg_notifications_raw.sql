-- SYNTHETIC SQL model for ZEPTO FLOWGUARD demonstration only.
-- Uses SELECT * and raw JSON extraction to simulate incomplete/ambiguous SQL lineage.
-- @flowguard:source contract=notifications_event
-- @flowguard:target table=stg_notifications_raw
SELECT
    notification_id,
    order_id,
    customer_id,
    channel,
    *
FROM raw_notifications_events;
