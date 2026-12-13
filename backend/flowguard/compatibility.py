"""Deterministic schema compatibility rule engine (authoritative, never overridden by LLM)."""
from __future__ import annotations

from typing import Dict, List, Tuple

from backend.flowguard.models import (
    ChangeKind,
    CompatibilityClass,
    CompatibilityReport,
    EvidenceSnippet,
    FieldCompatibility,
    FieldDiff,
    LineageGraph,
    NormalizedContract,
    ProvenanceStatus,
    SchemaDiffResult,
)

# Severity precedence when aggregating field verdicts to overall contract compatibility
VERDICT_PRECEDENCE = {
    CompatibilityClass.BREAKING: 5,
    CompatibilityClass.UNKNOWN: 4,
    CompatibilityClass.CONDITIONAL: 3,
    CompatibilityClass.FORWARD_COMPATIBLE: 2,
    CompatibilityClass.BACKWARD_COMPATIBLE: 1,
    CompatibilityClass.FULLY_COMPATIBLE: 0,
}


def _field_lineage_context(
    field_path: str,
    lineage: LineageGraph,
) -> Tuple[List[str], List[str], List[str], ProvenanceStatus, List[EvidenceSnippet]]:
    top_name = field_path.split(" -> ")[0].split(".")[0].replace("[]", "")
    field_node_id = f"field:{top_name}"

    confirmed_consumers: List[str] = []
    suspected_consumers: List[str] = []
    tables: List[str] = []
    provenances: List[ProvenanceStatus] = []
    evidence: List[EvidenceSnippet] = []

    for edge in lineage.edges:
        if edge.source == field_node_id:
            provenances.append(edge.provenance)
            evidence.extend(edge.evidence)
            if edge.target.startswith("consumer:"):
                cname = edge.target.split(":", 1)[1]
                if edge.provenance == ProvenanceStatus.CONFIRMED:
                    confirmed_consumers.append(cname)
                else:
                    suspected_consumers.append(cname)
            elif edge.target.startswith("transform:"):
                for e2 in lineage.edges:
                    if e2.source == edge.target and e2.target.startswith("table:"):
                        tname = e2.target.split(":", 1)[1]
                        if edge.provenance == ProvenanceStatus.CONFIRMED:
                            tables.append(tname)

    if ProvenanceStatus.UNKNOWN in provenances:
        prov = ProvenanceStatus.UNKNOWN
    elif ProvenanceStatus.INFERRED in provenances:
        prov = ProvenanceStatus.INFERRED
    elif ProvenanceStatus.CONFIRMED in provenances:
        prov = ProvenanceStatus.CONFIRMED
    else:
        prov = ProvenanceStatus.UNKNOWN

    all_consumers = sorted(set(confirmed_consumers) | set(suspected_consumers))
    return sorted(set(confirmed_consumers)), all_consumers, sorted(set(tables)), prov, evidence


def _is_constraint_tightened(old_c: Dict, new_c: Dict) -> Tuple[bool, bool, str]:
    """Return (tightened, widened, detail)."""
    tightened = False
    widened = False
    reasons: List[str] = []

    lower_bounds = ("minimum", "exclusiveMinimum", "minLength", "minItems")
    upper_bounds = ("maximum", "exclusiveMaximum", "maxLength", "maxItems")

    for k in lower_bounds:
        ov, nv = old_c.get(k), new_c.get(k)
        if ov is None and nv is not None:
            tightened = True
            reasons.append(f"added {k}={nv}")
        elif ov is not None and nv is None:
            widened = True
            reasons.append(f"removed {k}={ov}")
        elif ov is not None and nv is not None and nv != ov:
            if nv > ov:
                tightened = True
                reasons.append(f"raised {k}: {ov} -> {nv}")
            else:
                widened = True
                reasons.append(f"lowered {k}: {ov} -> {nv}")

    for k in upper_bounds:
        ov, nv = old_c.get(k), new_c.get(k)
        if ov is None and nv is not None:
            tightened = True
            reasons.append(f"added {k}={nv}")
        elif ov is not None and nv is None:
            widened = True
            reasons.append(f"removed {k}={ov}")
        elif ov is not None and nv is not None and nv != ov:
            if nv < ov:
                tightened = True
                reasons.append(f"lowered {k}: {ov} -> {nv}")
            else:
                widened = True
                reasons.append(f"raised {k}: {ov} -> {nv}")

    for k in ("pattern", "format"):
        if old_c.get(k) != new_c.get(k):
            tightened = True
            reasons.append(f"changed {k}: {old_c.get(k)} -> {new_c.get(k)}")

    if old_c.get("aliases") != new_c.get("aliases"):
        old_a = set(old_c.get("aliases") or [])
        new_a = set(new_c.get("aliases") or [])
        if old_a - new_a:
            tightened = True
            reasons.append(f"removed Avro aliases {sorted(old_a - new_a)}")
        else:
            widened = True
            reasons.append(f"added Avro aliases {sorted(new_a - old_a)}")

    return tightened, widened, "; ".join(reasons) or "constraint modified"


def evaluate_compatibility(
    v1: NormalizedContract,
    v2: NormalizedContract,
    diff_result: SchemaDiffResult,
    lineage: LineageGraph,
) -> CompatibilityReport:
    """Apply deterministic compatibility rules to every field diff and aggregate contract verdict."""
    field_results: List[FieldCompatibility] = []
    rule_trace: List[str] = []

    if not diff_result.field_diffs:
        return CompatibilityReport(
            contract_name=v2.contract_name,
            overall_classification=CompatibilityClass.FULLY_COMPATIBLE,
            backward_compatible=True,
            forward_compatible=True,
            summary="No schema differences detected between v1 and v2.",
            field_results=[],
            rule_trace=["RULE_NO_DIFF -> FULLY_COMPATIBLE"],
        )

    for fd in diff_result.field_diffs:
        confirmed_consumers, consumers, tables, prov, ev = _field_lineage_context(fd.field_path, lineage)

        if ChangeKind.ROOT_RULE_CHANGED in fd.change_kinds:
            added_not = "not" in v2.root_constraints and "not" not in v1.root_constraints
            if added_not:
                cls = CompatibilityClass.BREAKING
                rule_id = "RULE_ROOT_EXCLUSION_ADDED"
                rationale = (
                    f"Root 'not' exclusion rule added ({v2.root_constraints.get('not')}); previously accepted "
                    f"payload combinations now fail validation."
                )
            else:
                cls = CompatibilityClass.CONDITIONAL
                rule_id = "RULE_ROOT_COMPOSITION_MODIFIED"
                rationale = "Root composition constraints (allOf/oneOf/anyOf/not) changed; verify payload conformance."
            field_results.append(
                FieldCompatibility(
                    field_path=fd.field_path,
                    classification=cls,
                    rule_id=rule_id,
                    rationale=rationale,
                    impacted_consumers=consumers,
                    impacted_tables=tables,
                    lineage_provenance=prov,
                    evidence=ev,
                )
            )
            rule_trace.append(f"{fd.field_path}: {rule_id} -> {cls.value}")
            continue

        if ChangeKind.ADDITIONAL_PROPERTIES_CHANGED in fd.change_kinds:
            if v1.additional_properties and not v2.additional_properties:
                cls = CompatibilityClass.BREAKING
                rule_id = "RULE_ADDL_PROPS_TIGHTENED"
                rationale = "additionalProperties tightened from true to false; existing extra attributes now fail validation."
            else:
                cls = CompatibilityClass.BACKWARD_COMPATIBLE
                rule_id = "RULE_ADDL_PROPS_WIDENED"
                rationale = "additionalProperties relaxed from false to true; existing v1 payloads remain valid."
            field_results.append(
                FieldCompatibility(
                    field_path=fd.field_path,
                    classification=cls,
                    rule_id=rule_id,
                    rationale=rationale,
                    impacted_consumers=consumers,
                    impacted_tables=tables,
                    lineage_provenance=prov,
                    evidence=ev,
                )
            )
            rule_trace.append(f"{fd.field_path}: {rule_id} -> {cls.value}")
            continue

        # Evaluate explicit rename
        if ChangeKind.RENAMED in fd.change_kinds:
            old_f = fd.old_field
            new_f = fd.new_field
            if old_f and new_f and old_f.types != new_f.types:
                cls = CompatibilityClass.BREAKING
                rule_id = "RULE_RENAME_WITH_TYPE_BREAK"
                rationale = f"Field renamed '{old_f.path}' -> '{new_f.path}' AND type changed {old_f.types} -> {new_f.types}."
            else:
                cls = CompatibilityClass.CONDITIONAL
                rule_id = "RULE_EXPLICIT_RENAME_CONDITIONAL"
                rationale = (
                    f"Explicit rename mapping '{old_f.path}' -> '{new_f.path}'; compatible only if consumers "
                    f"read both aliases or dual-emit is active during rollout."
                )
            field_results.append(
                FieldCompatibility(
                    field_path=fd.field_path,
                    classification=cls,
                    rule_id=rule_id,
                    rationale=rationale,
                    impacted_consumers=consumers,
                    impacted_tables=tables,
                    lineage_provenance=prov,
                    evidence=ev,
                )
            )
            rule_trace.append(f"{fd.field_path}: {rule_id} -> {cls.value}")
            continue

        # Evaluate additions
        if ChangeKind.ADDED in fd.change_kinds and fd.new_field:
            nf = fd.new_field
            has_ambiguous_field_edge = any(
                e.provenance == ProvenanceStatus.UNKNOWN and e.relation in ("SELECT_STAR_WILDCARD", "POSSIBLE_DYNAMIC_READ", "UNVERIFIED_EXTERNAL_USAGE")
                for e in lineage.edges
            )
            if nf.required and not nf.has_default:
                cls = CompatibilityClass.BREAKING
                rule_id = "RULE_ADD_REQUIRED_FIELD"
                rationale = f"Added required field '{nf.path}' without default; v1 payloads will fail v2 validation."
            elif prov == ProvenanceStatus.UNKNOWN and v2.additional_properties and has_ambiguous_field_edge:
                cls = CompatibilityClass.UNKNOWN
                rule_id = "RULE_ADD_FIELD_AMBIGUOUS_LINEAGE"
                rationale = (
                    f"Added optional field '{nf.path}' in open schema with dynamic/wildcard downstream lineage "
                    f"(UNKNOWN provenance); cannot certify downstream transformation behavior."
                )
            elif v1.additional_properties:
                cls = CompatibilityClass.FULLY_COMPATIBLE
                rule_id = "RULE_ADD_OPTIONAL_OPEN_SCHEMA"
                rationale = f"Added optional field '{nf.path}' with additionalProperties=true; v1 and v2 remain mutually valid."
            else:
                cls = CompatibilityClass.BACKWARD_COMPATIBLE
                rule_id = "RULE_ADD_OPTIONAL_FIELD"
                rationale = (
                    f"Added optional field '{nf.path}' (nullable={nf.nullable}, default={nf.default_value}); "
                    f"v1 payloads remain valid under v2."
                )
            field_results.append(
                FieldCompatibility(
                    field_path=fd.field_path,
                    classification=cls,
                    rule_id=rule_id,
                    rationale=rationale,
                    impacted_consumers=consumers,
                    impacted_tables=tables,
                    lineage_provenance=prov,
                    evidence=ev,
                )
            )
            rule_trace.append(f"{fd.field_path}: {rule_id} -> {cls.value}")
            continue

        # Evaluate removals
        if ChangeKind.REMOVED in fd.change_kinds and fd.old_field:
            of = fd.old_field
            has_known_lineage_scope = bool(lineage.affected_consumers or lineage.affected_tables) and lineage.unknown_edge_count == 0
            if confirmed_consumers or tables:
                cls = CompatibilityClass.BREAKING
                rule_id = "RULE_REMOVE_CONSUMED_FIELD"
                rationale = (
                    f"Removed field '{of.path}' which is actively referenced by confirmed downstream consumers/tables: "
                    f"{confirmed_consumers + tables}."
                )
            elif prov in (ProvenanceStatus.INFERRED,) or consumers or not has_known_lineage_scope:
                cls = CompatibilityClass.UNKNOWN
                rule_id = "RULE_REMOVE_FIELD_UNKNOWN_LINEAGE"
                rationale = (
                    f"Removed optional field '{of.path}', while downstream lineage has unresolved/incomplete visibility "
                    f"({consumers or ['SELECT * / unmapped consumers']}); cannot certify whether consumers depend on it."
                )
            else:
                cls = CompatibilityClass.FORWARD_COMPATIBLE
                rule_id = "RULE_REMOVE_UNCONSUMED_OPTIONAL_FIELD"
                rationale = f"Removed optional field '{of.path}' with zero confirmed downstream consumers or SQL references."
            field_results.append(
                FieldCompatibility(
                    field_path=fd.field_path,
                    classification=cls,
                    rule_id=rule_id,
                    rationale=rationale,
                    impacted_consumers=consumers,
                    impacted_tables=tables,
                    lineage_provenance=prov,
                    evidence=ev,
                )
            )
            rule_trace.append(f"{fd.field_path}: {rule_id} -> {cls.value}")
            continue

        # Evaluate modifications on existing fields (most severe rule wins per field)
        old_f = fd.old_field
        new_f = fd.new_field
        assert old_f is not None and new_f is not None
        candidate_verdicts: List[Tuple[CompatibilityClass, str, str]] = []

        if ChangeKind.TYPE_CHANGED in fd.change_kinds:
            if old_f.types == ["integer"] and new_f.types == ["number"]:
                candidate_verdicts.append((
                    CompatibilityClass.CONDITIONAL,
                    "RULE_WIDEN_INT_TO_NUMBER",
                    "Numeric widening integer -> number; backward compatible for JSON Schema but may affect strict integer consumers.",
                ))
            else:
                candidate_verdicts.append((
                    CompatibilityClass.BREAKING,
                    "RULE_INCOMPATIBLE_TYPE_CHANGE",
                    f"Incompatible type change {old_f.types} -> {new_f.types} breaks downstream deserialization and casts.",
                ))

        if ChangeKind.REQUIRED_CHANGED in fd.change_kinds:
            if not old_f.required and new_f.required:
                candidate_verdicts.append((
                    CompatibilityClass.BREAKING,
                    "RULE_OPTIONAL_TO_REQUIRED",
                    f"Field '{new_f.path}' tightened from optional to required; legacy v1 producers omitting it will fail.",
                ))
            else:
                if consumers:
                    candidate_verdicts.append((
                        CompatibilityClass.CONDITIONAL,
                        "RULE_REQUIRED_TO_OPTIONAL_WITH_CONSUMERS",
                        f"Field '{new_f.path}' relaxed from required to optional; consumers {consumers} must guard against missing key.",
                    ))
                else:
                    candidate_verdicts.append((
                        CompatibilityClass.BACKWARD_COMPATIBLE,
                        "RULE_REQUIRED_TO_OPTIONAL",
                        f"Field '{new_f.path}' relaxed from required to optional.",
                    ))

        if ChangeKind.NULLABILITY_CHANGED in fd.change_kinds:
            if old_f.nullable and not new_f.nullable:
                candidate_verdicts.append((
                    CompatibilityClass.BREAKING,
                    "RULE_NULLABLE_TO_NON_NULL",
                    f"Field '{new_f.path}' changed from nullable to non-nullable; null values from v1 payloads fail v2.",
                ))
            else:
                if consumers:
                    candidate_verdicts.append((
                        CompatibilityClass.CONDITIONAL,
                        "RULE_NON_NULL_TO_NULLABLE_WITH_CONSUMERS",
                        f"Field '{new_f.path}' became nullable; consumers {consumers} must handle null safely.",
                    ))
                else:
                    candidate_verdicts.append((
                        CompatibilityClass.BACKWARD_COMPATIBLE,
                        "RULE_NON_NULL_TO_NULLABLE",
                        f"Field '{new_f.path}' became nullable.",
                    ))

        if ChangeKind.ENUM_CHANGED in fd.change_kinds:
            old_e = set(old_f.enum_values or [])
            new_e = set(new_f.enum_values or [])
            removed_e = old_e - new_e
            added_e = new_e - old_e
            if removed_e:
                candidate_verdicts.append((
                    CompatibilityClass.BREAKING,
                    "RULE_ENUM_VALUES_REMOVED",
                    f"Enum values removed: {sorted(str(x) for x in removed_e)}; breaks v1 payloads.",
                ))
            elif added_e:
                candidate_verdicts.append((
                    CompatibilityClass.CONDITIONAL,
                    "RULE_ENUM_VALUES_ADDED",
                    f"Enum values added: {sorted(str(x) for x in added_e)}; backward compatible for v1 payloads, conditional on consumer switch coverage.",
                ))

        if ChangeKind.CONSTRAINT_CHANGED in fd.change_kinds:
            tightened, widened, detail = _is_constraint_tightened(old_f.constraints, new_f.constraints)
            if tightened:
                candidate_verdicts.append((
                    CompatibilityClass.BREAKING,
                    "RULE_CONSTRAINT_TIGHTENED",
                    f"Constraint tightened ({detail}); previously valid payloads may now fail.",
                ))
            elif widened:
                candidate_verdicts.append((
                    CompatibilityClass.BACKWARD_COMPATIBLE,
                    "RULE_CONSTRAINT_WIDENED",
                    f"Constraint widened ({detail}); existing payloads remain valid.",
                ))

        if ChangeKind.DEFAULT_CHANGED in fd.change_kinds and not candidate_verdicts:
            candidate_verdicts.append((
                CompatibilityClass.BACKWARD_COMPATIBLE,
                "RULE_DEFAULT_CHANGED",
                f"Default value updated on '{new_f.path}'; verify consumer fallback expectations.",
            ))

        if not candidate_verdicts:
            candidate_verdicts.append((
                CompatibilityClass.CONDITIONAL,
                "RULE_METADATA_OR_CONSTRAINT_MODIFIED",
                f"Non-structural constraint or metadata changed on '{new_f.path}'; review consumer expectations.",
            ))

        # Pick highest-precedence verdict for this field
        chosen_cls, chosen_rule, chosen_rat = max(
            candidate_verdicts, key=lambda item: VERDICT_PRECEDENCE[item[0]]
        )
        # If explicit dynamic/wildcard UNKNOWN lineage exists in repo, surface UNKNOWN unless already BREAKING
        has_dynamic_unknown = any(
            e.source == f"field:{fd.field_path.split('.')[0]}" and e.provenance == ProvenanceStatus.UNKNOWN
            for e in lineage.edges
        )
        if has_dynamic_unknown and chosen_cls != CompatibilityClass.BREAKING:
            chosen_cls = CompatibilityClass.UNKNOWN
            chosen_rule = f"{chosen_rule}+UNKNOWN_LINEAGE"
            chosen_rat = f"{chosen_rat} Lineage provenance is UNKNOWN, preventing full certification."

        field_results.append(
            FieldCompatibility(
                field_path=fd.field_path,
                classification=chosen_cls,
                rule_id=chosen_rule,
                rationale=chosen_rat,
                impacted_consumers=consumers,
                impacted_tables=tables,
                lineage_provenance=prov,
                evidence=ev,
            )
        )
        rule_trace.append(f"{fd.field_path}: {chosen_rule} -> {chosen_cls.value}")

    # Overall contract verdict = highest-precedence field verdict
    overall = max(
        (fr.classification for fr in field_results),
        key=lambda c: VERDICT_PRECEDENCE[c],
    )

    if overall == CompatibilityClass.FULLY_COMPATIBLE:
        backward, forward = True, True
    elif overall == CompatibilityClass.BACKWARD_COMPATIBLE:
        backward, forward = True, False
    elif overall == CompatibilityClass.FORWARD_COMPATIBLE:
        backward, forward = False, True
    elif overall == CompatibilityClass.BREAKING:
        backward, forward = False, False
    else:
        backward, forward = None, None

    counts: Dict[str, int] = {}
    for fr in field_results:
        counts[fr.classification.value] = counts.get(fr.classification.value, 0) + 1

    summary = (
        f"Overall deterministic verdict: {overall.value}. "
        f"Evaluated {len(field_results)} changed field(s): "
        + ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
        + "."
    )

    return CompatibilityReport(
        contract_name=v2.contract_name,
        overall_classification=overall,
        backward_compatible=backward,
        forward_compatible=forward,
        summary=summary,
        field_results=field_results,
        rule_trace=rule_trace,
    )
