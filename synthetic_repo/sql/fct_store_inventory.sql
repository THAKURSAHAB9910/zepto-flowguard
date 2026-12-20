-- SYNTHETIC SQL model for ZEPTO FLOWGUARD demonstration only.
-- @flowguard:source contract=inventory_snapshot
-- @flowguard:target table=fct_store_inventory
SELECT
    snapshot_id,
    dark_store_id,
    sku_id,
    available_qty,
    reserved_qty,
    available_qty - reserved_qty AS net_sellable_qty,
    captured_at
FROM raw_inventory_snapshots;
