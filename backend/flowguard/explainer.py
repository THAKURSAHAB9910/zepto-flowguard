"""Evidence-grounded explanation and migration/test recommendation generator."""
from __future__ import annotations

from typing import List

from backend.flowguard.models import (
    CompatibilityClass,
    CompatibilityReport,
    ExplanationResult,
    LineageGraph,
    ProvenanceStatus,
    RecommendationItem,
    RiskPrediction,
)


def generate_grounded_explanation(
    compatibility: CompatibilityReport,
    lineage: LineageGraph,
    risk: RiskPrediction,
) -> ExplanationResult:
    """Produce strictly evidence-grounded explanation without inventing lineage or overriding rules."""
    citations: List[str] = []
    seen_cites = set()
    for fr in compatibility.field_results:
        for ev in fr.evidence:
            cite = f"{ev.file_path}:L{ev.line_start}-L{ev.line_end} ({ev.rule})"
            if cite not in seen_cites:
                seen_cites.add(cite)
                citations.append(cite)

    for edge in lineage.edges:
        for ev in edge.evidence:
            cite = f"{ev.file_path}:L{ev.line_start}-L{ev.line_end} ({ev.rule})"
            if cite not in seen_cites:
                seen_cites.add(cite)
                citations.append(cite)

    recommendations: List[RecommendationItem] = []
    uncertainty_notes: List[str] = []

    if lineage.unknown_edge_count > 0 or lineage.inferred_edge_count > 0:
        uncertainty_notes.append(
            f"Lineage graph contains {lineage.unknown_edge_count} UNKNOWN and {lineage.inferred_edge_count} "
            f"INFERRED edge(s). Do not assume untracked dynamic lookups or SELECT * models are safe."
        )

    for fr in compatibility.field_results:
        first_ev = f"{fr.evidence[0].file_path}:L{fr.evidence[0].line_start}" if fr.evidence else None
        if fr.classification == CompatibilityClass.BREAKING:
            if fr.impacted_consumers:
                recommendations.append(
                    RecommendationItem(
                        category="MIGRATION",
                        priority="P0",
                        title=f"Update impacted consumers for '{fr.field_path}'",
                        action=(
                            f"Use expand-and-contract rollout: keep v1 field shape alongside new attribute, "
                            f"update consumers ({', '.join(fr.impacted_consumers)}) before enforcing v2."
                        ),
                        target_path=fr.evidence[0].file_path if fr.evidence else None,
                        evidence_ref=first_ev,
                    )
                )
            if fr.impacted_tables:
                recommendations.append(
                    RecommendationItem(
                        category="MIGRATION",
                        priority="P0",
                        title=f"Patch downstream SQL models ({', '.join(fr.impacted_tables)})",
                        action=(
                            f"Audit SQL casts and COALESCE guards in tables {', '.join(fr.impacted_tables)} "
                            f"to match '{fr.field_path}' ({fr.rule_id})."
                        ),
                        evidence_ref=first_ev,
                    )
                )
            if not fr.impacted_consumers and not fr.impacted_tables:
                recommendations.append(
                    RecommendationItem(
                        category="MIGRATION",
                        priority="P0",
                        title=f"Resolve breaking schema constraint on '{fr.field_path}'",
                        action=f"Introduce versioned topic/endpoint or supply backwards-compatible default ({fr.rule_id}).",
                        evidence_ref=first_ev,
                    )
                )

        elif fr.classification == CompatibilityClass.UNKNOWN:
            recommendations.append(
                RecommendationItem(
                    category="GOVERNANCE",
                    priority="P0",
                    title=f"Eliminate ambiguous lineage on '{fr.field_path}'",
                    action=(
                        "Replace SQL SELECT * and dynamic dict.get(var) lookups with explicit column projections "
                        "and typed consumer contracts before approving promotion."
                    ),
                    target_path=fr.evidence[0].file_path if fr.evidence else None,
                    evidence_ref=first_ev,
                )
            )
            uncertainty_notes.append(
                f"Field '{fr.field_path}' has {fr.lineage_provenance.value} provenance ({fr.rule_id}); "
                f"manual verification of dynamic consumers is required."
            )

        elif fr.classification == CompatibilityClass.CONDITIONAL:
            recommendations.append(
                RecommendationItem(
                    category="MIGRATION",
                    priority="P1",
                    title=f"Coordinate conditional rollout for '{fr.field_path}'",
                    action=(
                        "Verify consumers handle added enum values / alias renames / nullable defaults gracefully "
                        "and deploy consumer readers ahead of producer emission."
                    ),
                    evidence_ref=first_ev,
                )
            )

    if lineage.affected_tests:
        recommendations.append(
            RecommendationItem(
                category="TEST",
                priority="P1",
                title="Execute targeted consumer contract tests",
                action=f"Run pytest validation suite covering: {', '.join(lineage.affected_tests)}.",
                target_path="synthetic_repo/tests",
            )
        )
    else:
        recommendations.append(
            RecommendationItem(
                category="TEST",
                priority="P1",
                title="Add consumer contract regression test",
                action=f"No @flowguard:test annotation discovered for '{compatibility.contract_name}'; add pytest coverage.",
            )
        )

    overall = compatibility.overall_classification
    ml_clause = (
        "Supervised ML prediction is GATED under Phase 9 (insufficient real consumer failure labels)."
        if risk.gated or risk.risk_band == "GATED"
        else f"Pre-validation ML prior ({risk.model_name}) estimates {risk.failure_probability * 100:.1f}% consumer failure risk ({risk.risk_band})."
    )
    summary = (
        f"Deterministic compatibility verdict is {overall.value} across {len(compatibility.field_results)} changed field(s). "
        f"Static lineage discovered {len(lineage.affected_consumers)} consumer(s), {len(lineage.affected_tables)} downstream table(s), "
        f"and {len(lineage.affected_tests)} test(s) (edges: {lineage.confirmed_edge_count} CONFIRMED, "
        f"{lineage.inferred_edge_count} INFERRED, {lineage.unknown_edge_count} UNKNOWN). "
        f"{ml_clause}"
    )

    return ExplanationResult(
        summary=summary,
        evidence_citations=citations[:20],
        recommendations=recommendations,
        uncertainty_notes=uncertainty_notes,
        grounded_only=True,
    )
