import math
import random
from datetime import date, timedelta

# ---------------------------------------------------------------------------
# Carrier definitions
# ---------------------------------------------------------------------------

CARRIERS = [
    {"name": "Old Dominion Freight Line", "base_rate": 1.18, "min_charge": 145, "transit_factor": 1.0},
    {"name": "XPO Logistics",             "base_rate": 1.10, "min_charge": 130, "transit_factor": 1.1},
    {"name": "Estes Express Lines",       "base_rate": 1.05, "min_charge": 125, "transit_factor": 1.05},
    {"name": "ABF Freight",               "base_rate": 1.22, "min_charge": 155, "transit_factor": 0.95},
    {"name": "FedEx Freight Priority",    "base_rate": 1.35, "min_charge": 175, "transit_factor": 0.85},
    {"name": "FedEx Freight Economy",     "base_rate": 1.12, "min_charge": 140, "transit_factor": 1.15},
    {"name": "Saia LTL Freight",          "base_rate": 1.08, "min_charge": 120, "transit_factor": 1.2},
    {"name": "R+L Carriers",              "base_rate": 1.00, "min_charge": 115, "transit_factor": 1.25},
    {"name": "Southeastern Freight Lines","base_rate": 0.98, "min_charge": 110, "transit_factor": 1.3},
    {"name": "AAA Cooper",                "base_rate": 0.95, "min_charge": 105, "transit_factor": 1.35},
]

# Freight class multipliers (higher class = higher rate)
CLASS_MULTIPLIERS = {
    "50": 0.72, "55": 0.78, "60": 0.84, "65": 0.90, "70": 0.97,
    "77.5": 1.04, "85": 1.12, "92.5": 1.20, "100": 1.28, "110": 1.37,
    "125": 1.48, "150": 1.62, "175": 1.78, "200": 1.95, "250": 2.15,
    "300": 2.40, "400": 2.75, "500": 3.20,
}

# Accessorial charges
ACCESSORIAL_RATES = {
    "liftgate_pickup":        75.00,
    "liftgate_delivery":      75.00,
    "residential_delivery":   95.00,
}

SERVICE_TYPES = ["Economy", "Standard", "Guaranteed"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _zip_to_coords(zip_code: str) -> tuple[float, float]:
    """Approximate lat/lon from a 5-digit US ZIP using a simple hash."""
    z = int(zip_code[:5])
    lat = 25.0 + (z % 2500) / 100.0   # ~25–50 N
    lon = -65.0 - (z % 6000) / 100.0  # ~65–125 W
    return lat, lon


def _estimate_distance_miles(origin_zip: str, dest_zip: str) -> float:
    """Estimate driving distance in miles between two ZIP codes."""
    lat1, lon1 = _zip_to_coords(origin_zip)
    lat2, lon2 = _zip_to_coords(dest_zip)
    # Haversine formula
    R = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    dist = 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    # Apply a 1.3× road-vs-crow factor and enforce a minimum
    return max(50.0, dist * 1.3)


def _cubic_weight(length: int, width: int, height: int) -> float:
    """Return dimensional (cubic) weight: 1 lb per 194 cubic inches (standard LTL)."""
    return (length * width * height) / 194.0


def _estimate_transit_days(distance_miles: float, transit_factor: float) -> int:
    """Return business-day transit estimate based on distance band."""
    if distance_miles < 300:
        base = 1
    elif distance_miles < 700:
        base = 2
    elif distance_miles < 1200:
        base = 3
    elif distance_miles < 2000:
        base = 4
    else:
        base = 5
    return max(1, round(base * transit_factor))


def _add_business_days(start: date, days: int) -> date:
    current = start
    added = 0
    while added < days:
        current += timedelta(days=1)
        if current.weekday() < 5:  # Mon–Fri
            added += 1
    return current


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_quote_form(form) -> list[str]:
    errors = []

    for field, label in [("origin_zip", "Origin ZIP"), ("dest_zip", "Destination ZIP")]:
        val = form.get(field, "").strip()
        if not val:
            errors.append(f"{label} is required.")
        elif not val[:5].isdigit():
            errors.append(f"{label} must be a valid 5-digit ZIP code.")

    for field, label, mn, mx in [
        ("weight", "Weight", 1, 50000),
        ("length", "Length", 1, 636),
        ("width",  "Width",  1, 96),
        ("height", "Height", 1, 96),
    ]:
        val = form.get(field, "").strip()
        if not val:
            errors.append(f"{label} is required.")
        elif not val.isdigit() or not (mn <= int(val) <= mx):
            errors.append(f"{label} must be between {mn} and {mx}.")

    if not form.get("freight_class"):
        errors.append("Freight class is required.")

    if not form.get("pickup_date"):
        errors.append("Pickup date is required.")

    return errors


def get_quotes(
    origin_zip: str,
    dest_zip: str,
    weight: int,
    length: int,
    width: int,
    height: int,
    freight_class: str,
    pickup_date: str,
    liftgate_pickup: bool = False,
    liftgate_delivery: bool = False,
    residential_delivery: bool = False,
) -> list[dict]:
    distance = _estimate_distance_miles(origin_zip, dest_zip)
    dim_weight = _cubic_weight(length, width, height)
    billable_weight = max(weight, dim_weight)
    class_mult = CLASS_MULTIPLIERS.get(freight_class, 1.0)

    # Accessorial surcharges
    accessorial_total = 0.0
    accessorial_names = []
    if liftgate_pickup:
        accessorial_total += ACCESSORIAL_RATES["liftgate_pickup"]
        accessorial_names.append("Liftgate Pickup")
    if liftgate_delivery:
        accessorial_total += ACCESSORIAL_RATES["liftgate_delivery"]
        accessorial_names.append("Liftgate Delivery")
    if residential_delivery:
        accessorial_total += ACCESSORIAL_RATES["residential_delivery"]
        accessorial_names.append("Residential Delivery")

    # Distance zone factor
    if distance < 500:
        distance_factor = 0.80
    elif distance < 1000:
        distance_factor = 1.00
    elif distance < 1500:
        distance_factor = 1.20
    else:
        distance_factor = 1.45

    try:
        pickup_dt = date.fromisoformat(pickup_date)
    except ValueError:
        pickup_dt = date.today() + timedelta(days=1)

    quotes = []
    # Use a stable seed per shipment so repeated requests give the same results
    rng = random.Random(f"{origin_zip}{dest_zip}{weight}{freight_class}")

    for i, carrier in enumerate(CARRIERS):
        transit_days = _estimate_transit_days(distance, carrier["transit_factor"])

        # Base rate: cost-per-hundredweight × billable cwt
        cwt = billable_weight / 100.0
        base = cwt * 45.0 * carrier["base_rate"] * class_mult * distance_factor

        # Fuel surcharge (~28%)
        fuel = base * 0.28

        # Small random carrier-specific variance (±5 %)
        variance = rng.uniform(0.95, 1.05)

        subtotal = max(carrier["min_charge"], (base + fuel) * variance)
        total = subtotal + accessorial_total

        # Assign service type cycling through the list
        service_type = SERVICE_TYPES[i % len(SERVICE_TYPES)]
        guaranteed = service_type == "Guaranteed"

        est_delivery = _add_business_days(pickup_dt, transit_days)

        quotes.append({
            "carrier":       carrier["name"],
            "service_type":  service_type,
            "guaranteed":    guaranteed,
            "transit_days":  transit_days,
            "est_delivery":  est_delivery.strftime("%a, %b %d"),
            "price":         round(total, 2),
            "savings":       None,  # populated below
            "accessorials":  accessorial_names,
        })

    quotes.sort(key=lambda q: q["price"])

    # Mark savings vs the most expensive quote
    if quotes:
        max_price = quotes[-1]["price"]
        for q in quotes:
            diff = max_price - q["price"]
            q["savings"] = round(diff, 2) if diff >= 10 else None

    return quotes
