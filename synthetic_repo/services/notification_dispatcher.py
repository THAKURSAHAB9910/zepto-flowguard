"""SYNTHETIC Notification Dispatcher & Campaign Sink (ZEPTO FLOWGUARD demo - ambiguous lineage)."""
from __future__ import annotations

from typing import Any, Dict


# @flowguard:consumer contract=order_lifecycle criticality=medium
# @flowguard:producer contract=notifications_event
def trigger_order_notification(order_event: Dict[str, Any]) -> Dict[str, Any]:
    policy = order_event.get("substitution_policy")
    template = "order_placed_with_sub" if policy else "order_placed_default"
    return {
        "notification_id": f"NTF-{order_event['order_id']}",
        "order_id": order_event["order_id"],
        "customer_id": order_event["customer_id"],
        "channel": "push",
        "template_key": template,
        "promo_bucket_tag": None,
        "routing_zone_code": order_event.get("dark_store_id"),
        "sent_at": order_event["created_at"],
    }


# @flowguard:consumer contract=notifications_event criticality=medium
def render_notification_metadata(event: Dict[str, Any], dynamic_attr: str = "promo_bucket_tag") -> Dict[str, Any]:
    """Uses dynamic key lookup and string splitting on routing_zone_code (ambiguous lineage)."""
    zone = event.get("routing_zone_code")
    zone_prefix = zone.split("-")[0] if isinstance(zone, str) else "UNKNOWN"
    dynamic_val = event.get(dynamic_attr)
    return {
        "notification_id": event["notification_id"],
        "channel": event["channel"],
        "zone_prefix": zone_prefix,
        "dynamic_tag": dynamic_val,
    }
