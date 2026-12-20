# Data Lineage and Provenance

Lineage discovery is implemented in [lineage.py](file:///d:/educate.ai2/backend/flowguard/lineage.py) using the canonical six-layer graph:

`Contract → Field → Producer / Consumer → Transformation → Downstream Table → Test`

## Provenance Classification Rules

Every node and edge carries an explicit `ProvenanceStatus`:

- **`CONFIRMED`**: Directly supported by parsed source code, TypeScript interfaces, SQL column projections, or explicit test bindings with exact `file:line` snippets.
- **`INFERRED`**: Supported by partial evidence, such as dynamic dictionary key expressions (`event.get(dynamic_attr)`), wildcard table regression links, or schema fixture test runners (`schemas.test.mjs`).
- **`UNKNOWN`**: Insufficient evidence — triggered when SQL uses `SELECT *`, Python uses dynamic lookups without static field matches, an open schema has untracked changed fields, or a public specification repository contains no application consumer code.

## Real OSS Repository Discovery (`discover_real_lineage`)

FLOWGUARD **never assumes two files sharing a field name establish a dependency**:
- **`cloudevents-spec` + `cloudevents-sdk-python`:** Connects attributes (`id`, `source`, `specversion`, `type`, `data`, `data_base64`) only where `cloudevents/core/formats/json.py` or `cloudevents/core/v1/event.py` explicitly references them, and links `test_json.py` / `test_v1_event.py`.
- **`mcp-spec`:** Links JSON Schema definitions (`schema/<version>/schema.json`) only to matching TypeScript `interface` / `type` declarations in sibling `schema/<version>/schema.ts` and matching field identifiers inside that interface block.
- **`asyncapi-schemas`:** Links to `test/schemas.test.mjs` (`INFERRED`) and explicitly flags runtime consumers as `UNKNOWN`.
- **`box-openapi` & `frictionless-specs`:** Schema-only repositories; creates an explicit `unknown_external_consumers` node (`UNKNOWN`) and populates `lineage_limitation` rather than inventing consumer services.

## Synthetic Quick-Commerce Discovery (`discover_lineage`)

In `synthetic_repo/`, Python AST inspection (`_FieldAccessVisitor`) parses `@flowguard:producer` / `@flowguard:consumer` annotations, literal subscript/get reads (`CONFIRMED`), and dynamic variable reads (`INFERRED` / `UNKNOWN`). SQL inspection parses `@flowguard:source` / `@flowguard:target`, explicit column references (`CONFIRMED`), and `SELECT *` (`UNKNOWN`).
