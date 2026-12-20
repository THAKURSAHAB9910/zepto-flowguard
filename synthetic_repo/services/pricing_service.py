"""SYNTHETIC Pricing Quote producer & Checkout Billing consumer (ZEPTO FLOWGUARD demo)."""
from __future__ import annotations

from typing import Any, Dict


# @flowguard:producer contract=pricing_quote
def calculate_cart_quote(quote_id: str, unit_price_paise: int, delivery_fee_paise: int) -> Dict[str, Any]:
    return {
        "quote_id": quote_id,
        "unit_price_paise": unit_price_paise,
        "delivery_fee_paise": delivery_fee_paise,
        "surge_multiplier": 1.0,
        "currency": "INR",
        "discount_breakdown": None,
    }


# @flowguard:consumer contract=pricing_quote criticality=critical
def compute_checkout_invoice(quote_payload: Dict[str, Any], quantity: int) -> Dict[str, Any]:
    """Downstream billing calculation that strictly expects integer unit_price_paise."""
    unit_price = quote_payload["unit_price_paise"]
    if not isinstance(unit_price, int) or isinstance(unit_price, bool):
        raise TypeError(f"Expected integer unit_price_paise, got {type(unit_price).__name__}")
    delivery_fee = int(quote_payload["delivery_fee_paise"])
    surge = float(quote_payload["surge_multiplier"])
    discount_obj = quote_payload.get("discount_breakdown") or {}
    discount = int(discount_obj.get("discount_paise", 0))
    subtotal = int(round(unit_price * quantity * surge))
    grand_total = max(0, subtotal + delivery_fee - discount)
    return {
        "quote_id": quote_payload["quote_id"],
        "subtotal_paise": subtotal,
        "grand_total_paise": grand_total,
        "currency": quote_payload["currency"],
    }
