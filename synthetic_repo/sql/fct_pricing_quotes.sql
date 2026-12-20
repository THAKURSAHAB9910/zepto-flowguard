-- SYNTHETIC SQL model for ZEPTO FLOWGUARD demonstration only.
-- @flowguard:source contract=pricing_quote
-- @flowguard:target table=fct_pricing_quotes
SELECT
    quote_id,
    CAST(unit_price_paise AS BIGINT) + CAST(delivery_fee_paise AS BIGINT) AS base_total_paise,
    unit_price_paise,
    delivery_fee_paise,
    surge_multiplier,
    currency
FROM raw_pricing_quote_responses;
