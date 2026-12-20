"""SYNTHETIC Product Catalogue producer & search index consumer (ZEPTO FLOWGUARD demo)."""
from __future__ import annotations

from typing import Any, Dict


# @flowguard:producer contract=product_catalogue
def publish_catalogue_sku(sku: Dict[str, Any]) -> Dict[str, Any]:
    """Emit a synthetic SKU catalogue event."""
    return {
        "sku_id": str(sku["sku_id"]),
        "title": str(sku["title"]),
        "category": sku["category"],
        "mrp_paise": int(sku["mrp_paise"]),
        "is_perishable": bool(sku["is_perishable"]),
        "brand_name": sku.get("brand_name"),
        "storage_zone": sku.get("storage_zone", "ambient"),
        "updated_at": sku["updated_at"],
    }


# @flowguard:consumer contract=product_catalogue criticality=medium
def index_catalogue_search_doc(event: Dict[str, Any]) -> Dict[str, Any]:
    """Build search document; safely ignores optional unmapped fields."""
    doc = {
        "id": event["sku_id"],
        "title": event["title"],
        "category": event["category"],
        "mrp_inr": round(event["mrp_paise"] / 100.0, 2),
        "perishable": event["is_perishable"],
        "storage_zone": event.get("storage_zone") or "ambient",
    }
    if event.get("brand_name"):
        doc["brand"] = event["brand_name"]
    return doc
