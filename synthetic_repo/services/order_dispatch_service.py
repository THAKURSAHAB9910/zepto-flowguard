"""SYNTHETIC Order Lifecycle producer & Delivery Assignment consumer (ZEPTO FLOWGUARD demo)."""
from __future__ import annotations

from typing import Any, Dict


# @flowguard:producer contract=order_lifecycle
def emit_order_event(order_id: str, customer_id: str, total_paise: int) -> Dict[str, Any]:
    return {
        "order_id": order_id,
        "customer_id": customer_id,
        "dark_store_id": None,
        "status": "PLACED",
        "total_paise": total_paise,
        "substitution_policy": None,
        "items": [{"sku_id": "SKU-MILK-500", "qty": 1, "unit_price_paise": total_paise}],
        "created_at": "2026-12-14T10:00:00Z",
    }


# @flowguard:consumer contract=order_lifecycle criticality=critical
# @flowguard:producer contract=delivery_assignment
def dispatch_rider_assignment(order_event: Dict[str, Any], rider_id: str) -> Dict[str, Any]:
    """Assign rider from order lifecycle event; requires dark_store_id for dispatch routing."""
    dark_store_id = order_event.get("dark_store_id")
    if not dark_store_id:
        raise ValueError("Cannot dispatch rider without non-empty dark_store_id")
    return {
        "assignment_id": f"ASN-{order_event['order_id']}",
        "order_id": order_event["order_id"],
        "dark_store_id": dark_store_id,
        "rider_id": rider_id,
        "eta_seconds": 600,
        "batch_sequence": 1,
        "assigned_at": order_event["created_at"],
    }


# @flowguard:consumer contract=delivery_assignment criticality=medium
def summarize_rider_route(assignment_event: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "rider_id": assignment_event["rider_id"],
        "eta_minutes": round(assignment_event["eta_seconds"] / 60.0, 1),
        "sequence": assignment_event.get("batch_sequence") or assignment_event.get("drop_sequence_idx") or 1,
    }
