RATE_TABLE = {
    "local": {
        "rate_per_kg": 4.00,
        "min_freight": 14.00,
        "cost_per_kg": 1.60,
        "fixed_cost": 4.00,
        "remote_surcharge": 0.00,
        "remote_cost": 0.00,
    },
    "regional": {
        "rate_per_kg": 5.50,
        "min_freight": 18.00,
        "cost_per_kg": 2.20,
        "fixed_cost": 5.00,
        "remote_surcharge": 0.00,
        "remote_cost": 0.00,
    },
    "remote": {
        "rate_per_kg": 6.50,
        "min_freight": 22.00,
        "cost_per_kg": 3.20,
        "fixed_cost": 7.00,
        "remote_surcharge": 10.00,
        "remote_cost": 8.00,
    },
}

RESIDENTIAL_SURCHARGE = 5.00
RESIDENTIAL_COST = 4.00
DIM_DIVISOR = 5000.0  


def calculate_parcel_quote(
    length_cm: float,
    width_cm: float,
    height_cm: float,
    actual_weight_kg: float,
    zone: str,
    is_residential: bool,
    requested_discount_pct: float,
) -> dict:

    zone = zone.lower().strip()
    if zone not in RATE_TABLE:
        return {"error": f"Invalid zone '{zone}'. Must be one of: local, regional, remote."}
    if min(length_cm, width_cm, height_cm, actual_weight_kg) <= 0:
        return {"error": "Invalid dimensions or weight: all measurements must be > 0."}
    if not (0 <= requested_discount_pct <= 100):
        return {"error": "Invalid discount: requested_discount_pct must be between 0 and 100."}

    rates = RATE_TABLE[zone]

    dim_weight_kg = round((length_cm * width_cm * height_cm) / DIM_DIVISOR, 2)
    billable_weight_kg = max(actual_weight_kg, dim_weight_kg)

    gross_base_freight = max(rates["min_freight"], billable_weight_kg * rates["rate_per_kg"])
    discounted_base_freight = gross_base_freight * (1 - requested_discount_pct / 100.0)

    surcharges = rates["remote_surcharge"] + (RESIDENTIAL_SURCHARGE if is_residential else 0.0)

    gross_total_price = gross_base_freight + surcharges
    final_price = discounted_base_freight + surcharges

    cost_to_serve = (
        rates["fixed_cost"]
        + billable_weight_kg * rates["cost_per_kg"]
        + rates["remote_cost"]
        + (RESIDENTIAL_COST if is_residential else 0.0)
    )

    gross_margin_dollars = final_price - cost_to_serve
    gross_margin_pct = (gross_margin_dollars / final_price) * 100.0
    net_effective_discount_pct = ((gross_total_price - final_price) / gross_total_price) * 100.0

    return {
        "zone": zone,
        "is_residential": is_residential,
        "actual_weight_kg": round(actual_weight_kg, 2),
        "dim_weight_kg": dim_weight_kg,
        "billable_weight_kg": round(billable_weight_kg, 2),
        "dim_weight_triggered": dim_weight_kg > actual_weight_kg,
        "gross_total_price_cad": round(gross_total_price, 2),
        "final_price_cad": round(final_price, 2),
        "cost_to_serve_cad": round(cost_to_serve, 2),
        "gross_margin_cad": round(gross_margin_dollars, 2),
        "gross_margin_pct": round(gross_margin_pct, 2),
        "requested_base_discount_pct": round(requested_discount_pct, 2),
        "net_effective_discount_pct": round(net_effective_discount_pct, 2),
    }


def check_pricing_policy(
    gross_margin_pct: float,
    requested_discount_pct: float,
    annual_volume: int = 0,
) -> dict:

    if gross_margin_pct < 15.0:
        return {
            "decision": "REJECT_OR_ESCALATE",
            "human_in_the_loop_required": True,
            "reason": f"Gross margin ({gross_margin_pct:.1f}%) is below the 15.0% corporate floor.",
        }

    if requested_discount_pct > 25.0 or annual_volume > 50000:
        return {
            "decision": "NEEDS_MANAGER_APPROVAL",
            "human_in_the_loop_required": True,
            "reason": (
                f"Discount ({requested_discount_pct:.1f}%) exceeds 25% analyst limit "
                f"or annual volume ({annual_volume}) requires Manager sign-off."
            ),
        }

    return {
        "decision": "AUTO_APPROVE",
        "human_in_the_loop_required": False,
        "reason": "Within pricing margin floor and analyst discount authority.",
    }
