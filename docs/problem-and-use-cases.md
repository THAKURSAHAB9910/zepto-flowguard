# Problem Statement and Use Cases

## The Problem

Data contracts (JSON Schema, OpenAPI, Avro) evolve continuously across microservices, analytical pipelines, and event buses. Two failure modes occur when schema changes are reviewed manually or with naive diff tools:

1. **Over-blocking safe changes:** Treating every schema change as breaking slows delivery when additive optional fields or widened bounds do not disrupt existing consumers.
2. **Silent downstream breakage:** Approving type changes, tightened required/nullability constraints, or unmapped renames breaks downstream parsers, SQL `CAST` expressions, and consumer assumptions. Worse, dynamic dictionary lookups (`event.get(key)`) and SQL `SELECT *` create blind spots where naive static checks assume safety when downstream impact is actually unknown.

## Demonstrated Use Cases

### 1. Real OSS Schema Evolution (`real_data/`)
- **Specification tightening verified against SDK consumer (`cloudevents-spec` commit `54774e6`):** Adding root `"not": {"required": ["data", "data_base64"]}` is flagged as `BREAKING` (`RULE_ROOT_EXCLUSION_ADDED`), linked to `cloudevents_json_format` and `cloudevents_v1_event` in `cloudevents/sdk-python`, and validated against the SDK's 59 Python tests plus dual-payload rejection checks.
- **Specification-only governance (`box-openapi`):** OpenAPI commits (`3c596af`, `ab1f6b9`, `1184dcc`) classify schema compatibility deterministically while explicitly warning that downstream consumer dependencies are `UNKNOWN` because the public repository contains no consumer code.
- **Cross-version TypeScript interface alignment (`mcp-spec`):** JSON Schema changes across `2024-11-05 → 2026-07-28` link directly to matching TypeScript definitions in `schema.ts`.

### 2. Controlled Synthetic Quick-Commerce Scenarios (`synthetic_repo/`)
Four quarantined demonstration cases simulate quick-commerce domains (`product_catalogue`, `pricing_quote`, `order_lifecycle`, `notifications_event`):
1. **Compatible optional addition:** `product_catalogue` adds optional nullable `shelf_life_hours` (`BACKWARD_COMPATIBLE`, validation passes).
2. **Breaking type change:** `pricing_quote` OpenAPI changes `unit_price_paise` from `integer` to `string` (`BREAKING`, breaks `compute_checkout_invoice` and `fct_pricing_quotes.sql`).
3. **Multi-consumer required/nullability tightening:** `order_lifecycle` tightens `dark_store_id` and `substitution_policy` (`BREAKING` across 3 Python consumers and `fct_orders.sql`).
4. **Incomplete/ambiguous lineage:** `notifications_event` swaps `promo_bucket_tag` for `campaign_segment_code` while consumers use `event.get(dynamic_attr)` and `SELECT *` (`UNKNOWN` verdict).
