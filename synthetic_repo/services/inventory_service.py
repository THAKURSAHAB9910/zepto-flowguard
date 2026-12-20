"""SYNTHETIC Inventory & Store Availability services (ZEPTO FLOWGUARD demo)."""
from __future__ import annotations

from typing import Any, Dict


# @flowguard:producer contract=inventory_snapshot
def emit_inventory_snapshot(
    snapshot_id: str,
    dark_store_id: str,
    sku_id: str,
    available_qty: int,
    reserved_qty: int,
    captured_at: str,
) -> Dict[str, Any]:
    return {
        "snapshot_id": snapshot_id,
        "dark_store_id": dark_store_id,
        "sku_id": sku_id,
        "available_qty": available_qty,
        "reserved_qty": reserved_qty,
        "bin_location": None,
        "captured_at": captured_at,
    }


# @flowguard:consumer contract=order_lifecycle criticality=high
def allocate_dark_store_inventory(order_event: Dict[str, Any]) -> Dict[str, Any]:
    """Reserve stock from dark store; v1 tolerated null dark_store_id by falling back."""
    store_id = order_event.get("dark_store_id") or "UNASSIGNED-HUB"
    line_allocations = []
    for item in order_event["items"]:
        line_allocations.append({
            "sku_id": item["sku_id"],
            "reserve_qty": int(item["qty"]),
            "store_id": store_id,
        })
    return {
        "order_id": order_event["order_id"],
        "dark_store_id": store_id,
        "substitution_policy": order_event.get("substitution_policy") or "BEST_MATCH",
        "allocations": line_allocations,
    }


# @flowguard:producer contract=store_availability
def build_store_availability(dark_store_id: str, active_pickers: int, eta_minutes: int) -> Dict[str, Any]:
    return {
        "dark_store_id": dark_store_id,
        "is_serviceable": active_pickers > 0,
        "active_pickers": active_pickers,
        "eta_minutes": eta_minutes,
        "congestion_level": "high" if eta_minutes > 20 else "low",
    }
