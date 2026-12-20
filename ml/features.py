"""Pre-validation feature engineering shared between offline ML training and online FlowGuard scoring."""
from __future__ import annotations

from typing import Dict, List

from backend.flowguard.compatibility import _is_constraint_tightened
from backend.flowguard.models import (
    ChangeKind,
    CompatibilityClass,
    CompatibilityReport,
    LineageGraph,
    SchemaDiffResult,
)

SCHEMA_ONLY_FEATURES: List[str] = [
    "changed_field_count",
    "added_field_count",
    "removed_field_count",
    "type_change_severity",
    "required_nullability_delta",
    "enum_narrowing_count",
    "constraint_tightening_count",
    "explicit_rename_count",
    "deterministic_breaking_signal",
    "deterministic_conditional_or_unknown",
]

LINEAGE_AND_HISTORY_FEATURES: List[str] = [
    "affected_consumer_count",
    "max_consumer_criticality",
    "mean_consumer_criticality",
    "lineage_depth",
    "transformation_complexity",
    "unknown_lineage_ratio",
    "historical_failure_rate",
    "contract_change_frequency",
]

FULL_FEATURES: List[str] = SCHEMA_ONLY_FEATURES + LINEAGE_AND_HISTORY_FEATURES

# Synthetic pre-validation historical priors per domain (strictly pre-change, zero leakage)
SYNTHETIC_CONTRACT_PRIORS: Dict[str, Dict[str, float]] = {
    "product_catalogue": {"historical_failure_rate": 0.08, "contract_change_frequency": 3.2},
    "inventory_snapshot": {"historical_failure_rate": 0.14, "contract_change_frequency": 4.5},
    "store_availability": {"historical_failure_rate": 0.12, "contract_change_frequency": 2.8},
    "order_lifecycle": {"historical_failure_rate": 0.34, "contract_change_frequency": 6.4},
    "pricing_quote": {"historical_failure_rate": 0.29, "contract_change_frequency": 5.1},
    "delivery_assignment": {"historical_failure_rate": 0.18, "contract_change_frequency": 3.9},
    "notifications_event": {"historical_failure_rate": 0.24, "contract_change_frequency": 4.8},
}


def extract_prevalidation_features(
    contract_name: str,
    diff_result: SchemaDiffResult,
    lineage: LineageGraph,
    compatibility: CompatibilityReport,
) -> Dict[str, float]:
    """Extract strictly pre-validation numerical features for ML risk prediction."""
    type_severity = 0.0
    req_null_delta = 0.0
    enum_narrowing = 0.0
    constraint_tightening = 0.0

    for fd in diff_result.field_diffs:
        if ChangeKind.TYPE_CHANGED in fd.change_kinds and fd.old_field and fd.new_field:
            if fd.old_field.types == ["integer"] and fd.new_field.types == ["number"]:
                type_severity = max(type_severity, 1.0)
            else:
                type_severity = max(type_severity, 3.0)

        if ChangeKind.REQUIRED_CHANGED in fd.change_kinds and fd.old_field and fd.new_field:
            if not fd.old_field.required and fd.new_field.required:
                req_null_delta += 1.0
            else:
                req_null_delta -= 0.5

        if ChangeKind.NULLABILITY_CHANGED in fd.change_kinds and fd.old_field and fd.new_field:
            if fd.old_field.nullable and not fd.new_field.nullable:
                req_null_delta += 1.0
            else:
                req_null_delta -= 0.5

        if ChangeKind.ENUM_CHANGED in fd.change_kinds and fd.old_field and fd.new_field:
            old_e = set(fd.old_field.enum_values or [])
            new_e = set(fd.new_field.enum_values or [])
            if old_e - new_e:
                enum_narrowing += 1.0

        if ChangeKind.CONSTRAINT_CHANGED in fd.change_kinds and fd.old_field and fd.new_field:
            tightened, _, _ = _is_constraint_tightened(fd.old_field.constraints, fd.new_field.constraints)
            if tightened:
                constraint_tightening += 1.0

    total_edges = max(1, lineage.confirmed_edge_count + lineage.inferred_edge_count + lineage.unknown_edge_count)
    unknown_ratio = (lineage.unknown_edge_count + 0.5 * lineage.inferred_edge_count) / total_edges

    prior = SYNTHETIC_CONTRACT_PRIORS.get(
        contract_name,
        {"historical_failure_rate": 0.18, "contract_change_frequency": 3.5},
    )

    overall = compatibility.overall_classification
    det_breaking = 1.0 if overall == CompatibilityClass.BREAKING else 0.0
    det_cond_unk = 1.0 if overall in (CompatibilityClass.CONDITIONAL, CompatibilityClass.UNKNOWN) else 0.0

    return {
        "changed_field_count": float(len(diff_result.field_diffs)),
        "added_field_count": float(diff_result.added_count),
        "removed_field_count": float(diff_result.removed_count),
        "type_change_severity": float(type_severity),
        "required_nullability_delta": float(req_null_delta),
        "enum_narrowing_count": float(enum_narrowing),
        "constraint_tightening_count": float(constraint_tightening),
        "explicit_rename_count": float(diff_result.renamed_count),
        "deterministic_breaking_signal": det_breaking,
        "deterministic_conditional_or_unknown": det_cond_unk,
        "affected_consumer_count": float(len(lineage.affected_consumers)),
        "max_consumer_criticality": float(lineage.max_consumer_criticality),
        "mean_consumer_criticality": float(lineage.mean_consumer_criticality),
        "lineage_depth": float(lineage.lineage_depth),
        "transformation_complexity": float(lineage.transformation_complexity),
        "unknown_lineage_ratio": round(float(unknown_ratio), 4),
        "historical_failure_rate": float(prior["historical_failure_rate"]),
        "contract_change_frequency": float(prior["contract_change_frequency"]),
    }
