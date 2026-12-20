-- SYNTHETIC SQL model for ZEPTO FLOWGUARD demonstration only.
-- @flowguard:source contract=order_lifecycle
-- @flowguard:target table=fct_orders
SELECT
    order_id,
    customer_id,
    COALESCE(dark_store_id, 'UNASSIGNED') AS dark_store_id,
    status,
    total_paise,
    COALESCE(substitution_policy, 'BEST_MATCH') AS substitution_policy,
    created_at
FROM raw_order_lifecycle_events;
