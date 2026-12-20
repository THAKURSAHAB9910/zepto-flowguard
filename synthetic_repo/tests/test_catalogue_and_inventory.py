"""SYNTHETIC consumer contract tests for Product Catalogue & Inventory."""
from __future__ import annotations

import json
import os
from pathlib import Path

from synthetic_repo.services.catalogue_service import index_catalogue_search_doc
from synthetic_repo.services.inventory_service import allocate_dark_store_inventory

CONTRACTS_DIR = Path(__file__).resolve().parent.parent / "contracts"


# @flowguard:test contract=product_catalogue consumer=index_catalogue_search_doc
def test_catalogue_consumer_accepts_v2_optional_field() -> None:
    demo_data = json.loads((CONTRACTS_DIR / "demo_cases.json").read_text(encoding="utf-8"))
    case1 = next(c for c in demo_data["demo_cases"] if c["id"] == "case-1-optional-addition")
    payload = case1["sample_payloads_v2"][0]
    doc = index_catalogue_search_doc(payload)
    assert doc["id"] == payload["sku_id"]
    assert doc["mrp_inr"] == 29.0


# @flowguard:test contract=inventory_snapshot consumer=emit_inventory_snapshot
def test_inventory_snapshot_schema_contract_fields() -> None:
    v2 = json.loads((CONTRACTS_DIR / "inventory_snapshot_v2.json").read_text(encoding="utf-8"))
    assert "reorder_threshold" in v2["properties"]
    assert v2["properties"]["reorder_threshold"]["default"] == 5
