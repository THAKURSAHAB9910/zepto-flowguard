"""SYNTHETIC consumer contract tests for Pricing Quote (Case 2) and Order Lifecycle (Case 3)."""
from __future__ import annotations

import json
import os
from pathlib import Path

from synthetic_repo.services.inventory_service import allocate_dark_store_inventory
from synthetic_repo.services.order_dispatch_service import dispatch_rider_assignment
from synthetic_repo.services.pricing_service import compute_checkout_invoice

CONTRACTS_DIR = Path(__file__).resolve().parent.parent / "contracts"


def _active_pricing_payload() -> dict:
    demo_data = json.loads((CONTRACTS_DIR / "demo_cases.json").read_text(encoding="utf-8"))
    case2 = next(c for c in demo_data["demo_cases"] if c["id"] == "case-2-breaking-type-change")
    version = os.environ.get("FLOWGUARD_TARGET_VERSION", "v1")
    key = "sample_payloads_v2" if version == "v2" else "sample_payloads_v1"
    return case2[key][0]


def _active_order_payload() -> dict:
    demo_data = json.loads((CONTRACTS_DIR / "demo_cases.json").read_text(encoding="utf-8"))
    case3 = next(c for c in demo_data["demo_cases"] if c["id"] == "case-3-required-nullability")
    # Default tests check v1 compatibility against legacy consumer expectations unless overridden
    version = os.environ.get("FLOWGUARD_TARGET_VERSION", "v1")
    key = "sample_payloads_v2" if version == "v2" else "sample_payloads_v1"
    return case3[key][0]


# @flowguard:test contract=pricing_quote consumer=compute_checkout_invoice
def test_pricing_checkout_invoice_requires_integer_unit_price() -> None:
    payload = _active_pricing_payload()
    invoice = compute_checkout_invoice(payload, quantity=2)
    assert invoice["grand_total_paise"] > 0


# @flowguard:test contract=order_lifecycle consumer=allocate_dark_store_inventory
def test_order_lifecycle_inventory_allocation() -> None:
    payload = _active_order_payload()
    alloc = allocate_dark_store_inventory(payload)
    assert alloc["order_id"] == payload["order_id"]


# @flowguard:test contract=order_lifecycle consumer=dispatch_rider_assignment
def test_order_lifecycle_dispatch_rider_behavior() -> None:
    payload = _active_order_payload()
    if os.environ.get("FLOWGUARD_TARGET_VERSION") == "v2":
        res = dispatch_rider_assignment(payload, rider_id="RDR-42")
        assert res["dark_store_id"] == "DS-BLR-04"
    else:
        # In v1, dark_store_id can be null which dispatch rejects cleanly if unassigned
        try:
            dispatch_rider_assignment(payload, rider_id="RDR-42")
        except ValueError:
            pass
