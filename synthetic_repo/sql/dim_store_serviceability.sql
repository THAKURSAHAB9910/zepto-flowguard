-- SYNTHETIC SQL model for ZEPTO FLOWGUARD demonstration only.
-- @flowguard:source contract=store_availability
-- @flowguard:target table=dim_store_serviceability
SELECT
    dark_store_id,
    is_serviceable,
    active_pickers,
    eta_minutes,
    congestion_level
FROM raw_store_availability;
