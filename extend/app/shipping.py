"""Feature 4: Shipping Cost Calculator — estimate weight & shipping cost."""

import logging
from typing import Optional, Dict, Any

from app.config import SHIPPING_RATE_PER_KG, VOLUME_DIVISOR
from app.models import ShippingEstimate, SessionLocal, init_db
from app.currency import cny_to_vnd

logger = logging.getLogger(__name__)

# Common product weight categories (g)
WEIGHT_CATEGORIES = {
    "clothing": 300,
    "shoes": 800,
    "electronics": 500,
    "accessories": 150,
    "bags": 600,
    "toys": 400,
    "home": 1000,
    "beauty": 200,
    "default": 500,
}

# Shipping tiers (CNY per kg, China → Vietnam)
SHIPPING_TIERS = {
    "standard": {"rate": 35, "days": "7-15", "name": "Tiêu chuẩn"},
    "express": {"rate": 55, "days": "3-7", "name": "Nhanh"},
    "economy": {"rate": 25, "days": "15-30", "name": "Tiết kiệm"},
}


def calculate_volumetric_weight(
    length_cm: float = 0,
    width_cm: float = 0,
    height_cm: float = 0,
) -> float:
    """
    Calculate volumetric weight in grams.
    Formula: (L × W × H) / VOLUME_DIVISOR (default 6000)
    """
    if length_cm <= 0 or width_cm <= 0 or height_cm <= 0:
        return 0.0
    return (length_cm * width_cm * height_cm) / VOLUME_DIVISOR * 1000  # kg to g


def estimate_shipping(
    weight_g: float = 0,
    length_cm: float = 0,
    width_cm: float = 0,
    height_cm: float = 0,
    category: str = "default",
    tier: str = "standard",
    quantity: int = 1,
) -> Dict[str, Any]:
    """
    Estimate shipping cost for a product.

    Args:
        weight_g: Actual weight in grams (0 = auto-estimate from category)
        length_cm, width_cm, height_cm: Dimensions for volumetric weight
        category: Product category for weight estimation
        tier: Shipping tier (standard/express/economy)
        quantity: Number of items

    Returns:
        Dict with weight breakdown, costs in CNY and VND.
    """
    # Estimate weight if not provided
    if weight_g <= 0:
        weight_g = WEIGHT_CATEGORIES.get(category, WEIGHT_CATEGORIES["default"])
        weight_source = f"estimated from '{category}'"
    else:
        weight_source = "provided"

    # Volumetric weight
    vol_weight = calculate_volumetric_weight(length_cm, width_cm, height_cm)

    # Chargeable = max(actual, volumetric)
    chargeable = max(weight_g, vol_weight) if vol_weight > 0 else weight_g

    # Total for quantity
    total_weight = chargeable * quantity

    # Shipping cost
    tier_info = SHIPPING_TIERS.get(tier, SHIPPING_TIERS["standard"])
    rate_per_kg = tier_info["rate"]
    cost_cny = (total_weight / 1000) * rate_per_kg
    cost_vnd = cny_to_vnd(cost_cny)

    result = {
        "weight_g": round(weight_g, 1),
        "weight_source": weight_source,
        "volumetric_weight_g": round(vol_weight, 1),
        "chargeable_weight_g": round(chargeable, 1),
        "total_weight_g": round(total_weight, 1),
        "quantity": quantity,
        "tier": tier,
        "tier_name": tier_info["name"],
        "delivery_days": tier_info["days"],
        "rate_per_kg_cny": rate_per_kg,
        "shipping_cny": round(cost_cny, 2),
        "shipping_vnd": round(cost_vnd, 0),
    }

    # Save to DB
    _save_estimate(result)

    return result


def _save_estimate(result: Dict[str, Any]):
    """Save shipping estimate to DB."""
    init_db()
    db = SessionLocal()
    try:
        est = ShippingEstimate(
            weight_g=result["weight_g"],
            length_cm=result.get("length_cm", 0),
            width_cm=result.get("width_cm", 0),
            height_cm=result.get("height_cm", 0),
            volumetric_weight_g=result["volumetric_weight_g"],
            chargeable_weight_g=result["chargeable_weight_g"],
            shipping_cny=result["shipping_cny"],
            shipping_vnd=result["shipping_vnd"],
            carrier=result["tier_name"],
        )
        db.add(est)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning("Failed to save shipping estimate: %s", e)
    finally:
        db.close()


def compare_tiers(
    weight_g: float = 0,
    category: str = "default",
    quantity: int = 1,
) -> list:
    """Compare all shipping tiers for a given weight."""
    results = []
    for tier in SHIPPING_TIERS:
        result = estimate_shipping(
            weight_g=weight_g,
            category=category,
            tier=tier,
            quantity=quantity,
        )
        results.append(result)
    return results


def format_estimate(result: Dict[str, Any]) -> str:
    """Format estimate as readable text."""
    lines = [
        f"📦 Shipping Estimate ({result['tier_name']})",
        f"  Weight: {result['weight_g']:.0f}g ({result['weight_source']})",
    ]
    if result["volumetric_weight_g"] > 0:
        lines.append(f"  Volumetric: {result['volumetric_weight_g']:.0f}g")
    lines.append(f"  Chargeable: {result['chargeable_weight_g']:.0f}g")
    if result["quantity"] > 1:
        lines.append(f"  Qty: {result['quantity']} × {result['chargeable_weight_g']:.0f}g = {result['total_weight_g']:.0f}g")
    lines.append(f"  Cost: ¥{result['shipping_cny']:.1f} (₫{result['shipping_vnd']:,.0f})")
    lines.append(f"  Delivery: {result['delivery_days']} days")
    return "\n".join(lines)
