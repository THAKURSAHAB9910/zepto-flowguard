"""SYNTHETIC consumer contract tests for Delivery Assignment & Notifications."""
from __future__ import annotations

import json
import os
from pathlib import Path

from synthetic_repo.services.notification_dispatcher import render_notification_metadata
from synthetic_repo.services.order_dispatch_service import summarize_rider_route

CONTRACTS_DIR = Path(__file__).resolve().parent.parent / "contracts"


# @flowguard:test contract=delivery_assignment consumer=summarize_rider_route
def test_delivery_assignment_summary() -> None:
    summary = summarize_rider_route({
        "assignment_id": "ASN-1",
        "order_id": "ORD-1",
        "dark_store_id": "DS-1",
        "rider_id": "RDR-1",
        "eta_seconds": 540,
        "drop_sequence_idx": 2,
        "assigned_at": "2026-12-14T10:00:00Z",
    })
    assert summary["sequence"] == 2


# @flowguard:test contract=notifications_event consumer=render_notification_metadata
def test_notification_metadata_routing_zone_behavior() -> None:
    demo_data = json.loads((CONTRACTS_DIR / "demo_cases.json").read_text(encoding="utf-8"))
    case4 = next(c for c in demo_data["demo_cases"] if c["id"] == "case-4-ambiguous-lineage")
    version = os.environ.get("FLOWGUARD_TARGET_VERSION", "v1")
    payload = case4["sample_payloads_v2"][0] if version == "v2" else case4["sample_payloads_v1"][0]
    meta = render_notification_metadata(payload)
    assert meta["notification_id"] == payload["notification_id"]
    if version == "v2":
        # Demonstrate silent data drop in dynamic consumer when promo_bucket_tag is removed in v2
        assert meta["dynamic_tag"] is not None, (
            "Dynamic consumer lookup for 'promo_bucket_tag' returned None on v2 payload due to unmapped field change"
        )
