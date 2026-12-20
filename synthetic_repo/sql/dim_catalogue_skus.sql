-- SYNTHETIC SQL model for ZEPTO FLOWGUARD demonstration only.
-- @flowguard:source contract=product_catalogue
-- @flowguard:target table=dim_catalogue_skus
SELECT
    sku_id,
    title,
    category,
    CAST(mrp_paise AS BIGINT) AS mrp_paise,
    ROUND(mrp_paise / 100.0, 2) AS mrp_inr,
    is_perishable,
    COALESCE(brand_name, 'UNBRANDED') AS brand_name,
    storage_zone,
    updated_at
FROM raw_product_catalogue_events;
