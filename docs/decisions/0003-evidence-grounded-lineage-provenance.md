# ADR-0003: Evidence-Grounded Lineage with Explicit UNKNOWN Boundaries

- **Status:** Accepted
- **Date:** 2026-12-14

## Context
Many public schema repositories (`box-openapi`, `frictionless-specs`) and dynamic pipelines (`SELECT *`, `dict.get(var)`) lack statically resolvable field-to-consumer bindings. Assuming dependencies from shared field names produces false confidence or false alarms.

## Decision
`backend/flowguard/lineage.py` classifies every node and edge as `CONFIRMED`, `INFERRED`, or `UNKNOWN`:
- `CONFIRMED` requires an explicit AST/interface/SQL/test reference with `file:line` snippet.
- Ambiguous dynamic lookups and `SELECT *` yield `INFERRED` / `UNKNOWN` edges, causing `compatibility.py` to surface `UNKNOWN` when safety cannot be certified.
- Specification-only real repositories attach an explicit `unknown_external_consumers` node and `lineage_limitation` message instead of inventing consumer services.

## Consequences
- Zero fabricated lineage edges.
- Reviewers receive explicit uncertainty notes alongside verified evidence snippets.
