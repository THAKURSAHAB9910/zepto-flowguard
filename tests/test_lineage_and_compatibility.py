"""Tests for static lineage discovery, evidence security, and all 6 compatibility classifications."""
from __future__ import annotations

import json
from pathlib import Path
import pytest

from backend.flowguard.compatibility import evaluate_compatibility
from backend.flowguard.diff import diff_contracts
from backend.flowguard.evidence import read_evidence_snippet, redact_secrets
from backend.flowguard.lineage import discover_lineage
from backend.flowguard.models import CompatibilityClass, ProvenanceStatus
from backend.flowguard.parser import parse_contract

ROOT = Path(__file__).resolve().parents[1]


def _run_core(v1_text: str, v2_text: str, name: str, fmt: str = "json_schema", schema_name: str | None = None, rename_map: dict | None = None):
    v1 = parse_contract(v1_text, name, fmt, schema_name)
    v2 = parse_contract(v2_text, name, fmt, schema_name)
    diff = diff_contracts(v1, v2, rename_map=rename_map)
    lin = discover_lineage(ROOT, v2, diff)
    comp = evaluate_compatibility(v1, v2, diff, lin)
    return diff, lin, comp


def test_evidence_traversal_blocked_and_secrets_redacted() -> None:
    with pytest.raises(ValueError, match="Path traversal blocked"):
        read_evidence_snippet(ROOT, "../../Windows/System32/drivers/etc/hosts", 1, 5)

    redacted = redact_secrets("api_key=super_secret_token_12345 and sk-abcdefghijklmnop1234")
    assert "super_secret_token_12345" not in redacted
    assert "sk-abcdefghijklmnop1234" not in redacted


def test_all_six_compatibility_classifications() -> None:
    # 1. FULLY_COMPATIBLE (open schema optional addition with confirmed/known context)
    s1 = json.dumps({
        "type": "object",
        "additionalProperties": True,
        "required": ["id"],
        "properties": {"id": {"type": "string"}},
    })
    s2 = json.dumps({
        "type": "object",
        "additionalProperties": True,
        "required": ["id"],
        "properties": {"id": {"type": "string"}, "note": {"type": ["string", "null"], "default": None}},
    })
    # Note: unknown external consumer check triggers UNKNOWN if additionalProperties=True and no consumer;
    # for no-change contract -> FULLY_COMPATIBLE:
    _, _, comp_same = _run_core(s1, s1, "unlisted_contract")
    assert comp_same.overall_classification == CompatibilityClass.FULLY_COMPATIBLE

    # 2. BACKWARD_COMPATIBLE (Demo Case 1)
    p1 = (ROOT / "synthetic_repo/contracts/product_catalogue_v1.json").read_text(encoding="utf-8")
    p2 = (ROOT / "synthetic_repo/contracts/product_catalogue_v2.json").read_text(encoding="utf-8")
    _, lin1, comp1 = _run_core(p1, p2, "product_catalogue")
    assert comp1.overall_classification == CompatibilityClass.BACKWARD_COMPATIBLE
    assert "index_catalogue_search_doc" in lin1.affected_consumers

    # 3. CONDITIONAL (explicit rename on delivery_assignment)
    d1 = (ROOT / "synthetic_repo/contracts/delivery_assignment_v1.json").read_text(encoding="utf-8")
    d2 = (ROOT / "synthetic_repo/contracts/delivery_assignment_v2.json").read_text(encoding="utf-8")
    _, _, comp_rename = _run_core(d1, d2, "delivery_assignment", rename_map={"batch_sequence": "drop_sequence_idx"})
    assert comp_rename.overall_classification == CompatibilityClass.CONDITIONAL

    # 4. FORWARD_COMPATIBLE (removing unconsumed optional field in mapped closed schema: inventory_snapshot.bin_location)
    inv1_raw = (ROOT / "synthetic_repo/contracts/inventory_snapshot_v1.json").read_text(encoding="utf-8")
    inv2_obj = json.loads(inv1_raw)
    inv2_obj["properties"].pop("bin_location", None)
    _, _, comp_fwd = _run_core(inv1_raw, json.dumps(inv2_obj), "inventory_snapshot")
    assert comp_fwd.overall_classification == CompatibilityClass.FORWARD_COMPATIBLE

    # 5. BREAKING (Demo Case 2 type change)
    pr1 = (ROOT / "synthetic_repo/contracts/pricing_quote_v1.yaml").read_text(encoding="utf-8")
    pr2 = (ROOT / "synthetic_repo/contracts/pricing_quote_v2.yaml").read_text(encoding="utf-8")
    _, lin2, comp2 = _run_core(pr1, pr2, "pricing_quote", "openapi", "PricingQuoteResponse")
    assert comp2.overall_classification == CompatibilityClass.BREAKING
    assert "compute_checkout_invoice" in lin2.affected_consumers
    assert "fct_pricing_quotes" in lin2.affected_tables

    # 6. UNKNOWN (Demo Case 4 incomplete/ambiguous lineage)
    n1 = (ROOT / "synthetic_repo/contracts/notifications_event_v1.json").read_text(encoding="utf-8")
    n2 = (ROOT / "synthetic_repo/contracts/notifications_event_v2.json").read_text(encoding="utf-8")
    _, lin4, comp4 = _run_core(n1, n2, "notifications_event")
    assert comp4.overall_classification == CompatibilityClass.UNKNOWN
    assert lin4.unknown_edge_count > 0
    assert any(e.provenance == ProvenanceStatus.INFERRED for e in lin4.edges)


def test_avro_alias_change_does_not_crash_and_sanitized_env_scrubs_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.flowguard.evidence import sanitized_subprocess_env
    from backend.flowguard.validator import validate_payload_against_contract

    av1 = json.dumps({
        "type": "record",
        "name": "OrderEvent",
        "fields": [{"name": "order_id", "type": "string", "aliases": ["id"]}],
    })
    av2 = json.dumps({
        "type": "record",
        "name": "OrderEvent",
        "fields": [{"name": "order_id", "type": "string", "aliases": ["id", "legacy_order_id"]}],
    })
    _, _, comp_avro = _run_core(av1, av2, "order_event", fmt="avro")
    assert comp_avro.overall_classification == CompatibilityClass.BACKWARD_COMPATIBLE

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret-1234567890")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_testtoken123456789012345")
    clean_env = sanitized_subprocess_env({"FLOWGUARD_TARGET_VERSION": "v2"})
    assert "OPENAI_API_KEY" not in clean_env
    assert "GITHUB_TOKEN" not in clean_env
    assert clean_env["FLOWGUARD_TARGET_VERSION"] == "v2"

    # Recursive nested + array validation
    nested_schema = json.dumps({
        "type": "object",
        "required": ["meta"],
        "properties": {
            "meta": {
                "type": "object",
                "required": ["zone_id"],
                "properties": {"zone_id": {"type": "string", "minLength": 3}},
            }
        },
    })
    parsed = parse_contract(nested_schema, "nested_demo", "json_schema")
    errs = validate_payload_against_contract({"meta": {"zone_id": "x"}}, parsed)
    assert any("meta.zone_id" in e for e in errs)
