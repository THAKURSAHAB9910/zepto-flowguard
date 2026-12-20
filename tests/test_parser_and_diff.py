"""Unit tests for contract ingestion, parsing, and schema diffing."""
from __future__ import annotations

import json
from pathlib import Path
import pytest

from backend.flowguard.diff import diff_contracts
from backend.flowguard.models import ChangeKind, ContractFormat
from backend.flowguard.parser import ContractParseError, parse_contract

ROOT = Path(__file__).resolve().parents[1]


def test_parse_json_schema_nested_and_union_nullability() -> None:
    raw = (ROOT / "synthetic_repo/contracts/order_lifecycle_v1.json").read_text(encoding="utf-8")
    parsed = parse_contract(raw, "order_lifecycle", "json_schema")
    assert parsed.format == ContractFormat.JSON_SCHEMA
    assert parsed.fields["dark_store_id"].nullable is True
    assert parsed.fields["dark_store_id"].required is False
    assert parsed.fields["items[].sku_id"].required is True


def test_parse_openapi_yaml_schema_and_nested_object() -> None:
    raw = (ROOT / "synthetic_repo/contracts/pricing_quote_v1.yaml").read_text(encoding="utf-8")
    parsed = parse_contract(raw, "pricing_quote", "openapi", schema_name="PricingQuoteResponse")
    assert parsed.format == ContractFormat.OPENAPI
    assert parsed.fields["unit_price_paise"].types == ["integer"]
    assert parsed.fields["discount_breakdown"].nullable is True
    assert parsed.fields["discount_breakdown.coupon_code"].nullable is True


def test_parse_avro_and_reject_external_refs() -> None:
    avro_raw = (ROOT / "real_data/snapshots/real_cloudevents_avro_v1.avsc").read_text(encoding="utf-8")
    avro_parsed = parse_contract(avro_raw, "cloudevents_avro", explicit_format="avro")
    assert avro_parsed.format == ContractFormat.AVRO
    assert "attribute" in avro_parsed.fields
    assert "data" in avro_parsed.fields

    with pytest.raises(ContractParseError, match="Unsupported contract format"):
        parse_contract('{"type": "record"}', "x", explicit_format="protobuf")

    with pytest.raises(ContractParseError, match="External \\$ref"):
        parse_contract('{"type": "object", "properties": {"a": {"$ref": "https://evil.example/s.json"}}}', "x")


def test_diff_with_explicit_rename_map() -> None:
    v1_raw = (ROOT / "synthetic_repo/contracts/delivery_assignment_v1.json").read_text(encoding="utf-8")
    v2_raw = (ROOT / "synthetic_repo/contracts/delivery_assignment_v2.json").read_text(encoding="utf-8")
    v1 = parse_contract(v1_raw, "delivery_assignment", "json_schema")
    v2 = parse_contract(v2_raw, "delivery_assignment", "json_schema")

    diff = diff_contracts(v1, v2, rename_map={"batch_sequence": "drop_sequence_idx"})
    assert diff.renamed_count == 1
    assert diff.removed_count == 0
    assert diff.added_count == 0
    assert ChangeKind.RENAMED in diff.field_diffs[0].change_kinds


def test_diff_enum_and_constraint_changes() -> None:
    v1_raw = (ROOT / "synthetic_repo/contracts/store_availability_v1.yaml").read_text(encoding="utf-8")
    v2_raw = (ROOT / "synthetic_repo/contracts/store_availability_v2.yaml").read_text(encoding="utf-8")
    v1 = parse_contract(v1_raw, "store_availability", "openapi", "StoreAvailabilityResponse")
    v2 = parse_contract(v2_raw, "store_availability", "openapi", "StoreAvailabilityResponse")

    diff = diff_contracts(v1, v2)
    by_path = {d.field_path: d for d in diff.field_diffs}
    assert ChangeKind.ENUM_CHANGED in by_path["congestion_level"].change_kinds
    assert ChangeKind.ADDED in by_path["surge_eta_buffer_min"].change_kinds
