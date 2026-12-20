# Schema Compatibility Engine

Deterministic compatibility evaluation lives in [compatibility.py](file:///d:/educate.ai2/backend/flowguard/compatibility.py) and relies on normalized schemas produced by [parser.py](file:///d:/educate.ai2/backend/flowguard/parser.py) and field diffs from [diff.py](file:///d:/educate.ai2/backend/flowguard/diff.py).

## 1. Supported Contract Formats

| Format | Key Features Parsed | Limits |
| --- | --- | --- |
| **JSON Schema** | `properties`, `required`, nested objects, `array.items`, union `["T", "null"]`, `anyOf`/`oneOf`, `allOf` merging, `default`, `enum`, constraints (`minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `minLength`, `maxLength`, `pattern`, `minItems`, `maxItems`, `format`), `$defs`/`definitions` target via `schema_name`, local `$ref` and bundled URI `$ref`, root `not`/`allOf`/`oneOf`/`anyOf` | External HTTP `$ref`s blocked; max recursion depth `12`; max payload `5 MB` |
| **OpenAPI 3.x** | YAML or JSON `components.schemas` selection via `schema_name`, `nullable: true`, `allOf`, local `#/components/schemas/...` `$ref`, `additionalProperties` | Inspects schema objects; does not diff HTTP route verbs/headers/query params |
| **Avro (`.avsc`)** | `record` root, `fields`, nested records, `map`, `array`, `enum`, union nullability, `default`, `aliases`, `doc` | Schema-registry wire-ID compatibility is outside current scope |

## 2. Compatibility Classifications & Precedence

Overall contract compatibility is aggregated from field-level verdicts using `VERDICT_PRECEDENCE`:

1. `BREAKING` (5) — Incompatible change that breaks existing producers or consumers.
2. `UNKNOWN` (4) — Insufficient lineage visibility (`SELECT *`, dynamic `dict.get(var)`, or unmapped consumer scope) prevents safe certification.
3. `CONDITIONAL` (3) — Safe only when consumers satisfy coordination conditions (e.g., dual-read for explicit renames, exhaustive enum handling, null-safe readers).
4. `FORWARD_COMPATIBLE` (2) — New payloads remain readable by older consumers (e.g., removing an optional field verified unused by mapped consumers/SQL).
5. `BACKWARD_COMPATIBLE` (1) — Old v1 payloads remain valid under v2 (e.g., adding optional field under `additionalProperties: false`, widening constraints).
6. `FULLY_COMPATIBLE` (0) — Zero diff, or optional additive change under `additionalProperties: true` without ambiguous lineage.

## 3. Deterministic Rule Summary

- **Field Added:** Required without default → `BREAKING` (`RULE_ADD_REQUIRED_FIELD`); optional under dynamic/wildcard `UNKNOWN` lineage → `UNKNOWN` (`RULE_ADD_FIELD_AMBIGUOUS_LINEAGE`); optional open schema → `FULLY_COMPATIBLE`; optional closed schema → `BACKWARD_COMPATIBLE`.
- **Field Removed:** Confirmed consumer or SQL table reference → `BREAKING` (`RULE_REMOVE_CONSUMED_FIELD`); unresolved/incomplete lineage scope → `UNKNOWN` (`RULE_REMOVE_FIELD_UNKNOWN_LINEAGE`); mapped contract with zero confirmed consumers/SQL refs → `FORWARD_COMPATIBLE` (`RULE_REMOVE_UNCONSUMED_OPTIONAL_FIELD`).
- **Explicit Rename (`rename_map`):** Same types → `CONDITIONAL` (`RULE_EXPLICIT_RENAME_CONDITIONAL`); type changed → `BREAKING` (`RULE_RENAME_WITH_TYPE_BREAK`).
- **Type Change:** `integer → number` → `CONDITIONAL` (`RULE_WIDEN_INT_TO_NUMBER`); all other type changes → `BREAKING` (`RULE_INCOMPATIBLE_TYPE_CHANGE`).
- **Required / Nullability:** Optional → required or nullable → non-nullable → `BREAKING`; relaxed with confirmed consumers → `CONDITIONAL`; relaxed without consumers → `BACKWARD_COMPATIBLE`.
- **Enum / Constraints / Root Rules:** Enum removal or constraint tightening (`minimum` raised, `maxLength` lowered, `pattern`/`format` changed) or root `not` exclusion addition → `BREAKING`; enum addition → `CONDITIONAL`; constraint widening → `BACKWARD_COMPATIBLE`.
