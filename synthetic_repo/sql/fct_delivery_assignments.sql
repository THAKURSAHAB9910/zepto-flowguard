-- SYNTHETIC SQL model for ZEPTO FLOWGUARD demonstration only.
-- @flowguard:source contract=delivery_assignment
-- @flowguard:target table=fct_delivery_assignments
SELECT
    assignment_id,
    order_id,
    dark_store_id,
    rider_id,
    eta_seconds,
    COALESCE(batch_sequence, 1) AS drop_order,
    assigned_at
FROM raw_delivery_assignments;
