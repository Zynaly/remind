"""Deterministic recipe maths. No I/O and no AI in this module."""
import re

from .errors import DomainError

# unit -> (base unit, multiplier)
UNITS = {
    "g": ("g", 1), "kg": ("g", 1000),
    "ml": ("ml", 1), "l": ("ml", 1000), "tsp": ("ml", 5), "tbsp": ("ml", 15), "cup": ("ml", 240),
    "pcs": ("pcs", 1), "dozen": ("pcs", 12),
}


def to_base(quantity: float, unit: str, base_unit: str) -> float:
    if unit not in UNITS:
        raise DomainError(f"Unknown unit '{unit}'")
    base, factor = UNITS[unit]
    if base != base_unit:
        raise DomainError(f"Unit '{unit}' cannot be used for an item measured in {base_unit}")
    return quantity * factor


# Only these are measured by volume; everything else is weighed.
LIQUID = re.compile(r"\b(oil|milk|water|vinegar|juice|sauce|cream|essence|syrup|stock|broth|squash|sharbat|lassi)\b", re.I)
# Approximate grams per ml, for quantities given by volume. First match wins; anything else is 1.
DENSITY = [(r"powder|masala|turmeric|cumin|pepper|spice|haldi|zeera", 0.5),
           (r"peas|lobia|chana|daal|dal\b|lentil|bean|rice|flour|sugar", 0.8)]


def grams_per_ml(name: str) -> float:
    return next((d for pattern, d in DENSITY if re.search(pattern, name, re.I)), 1.0)


def as_weight(name: str, quantity: float, unit: str) -> tuple[float, str]:
    """A dry ingredient given by volume (ml, spoons, cups) becomes grams. Others are unchanged."""
    base, factor = UNITS.get(unit, (None, 1))
    if base != "ml" or LIQUID.search(name):
        return quantity, unit
    return round(quantity * factor * grams_per_ml(name), 1), "g"


def scale(quantity: float, servings: int, household: int) -> float:
    """quantity is for `servings` people; returns the amount for `household` people."""
    return round(quantity * household / servings, 2)


def shortage(required: float, available: float) -> float:
    return round(max(0.0, required - available), 2)


def cost(quantity: float, price: float | None, per_quantity: float | None) -> float | None:
    if price is None or not per_quantity:
        return None
    return round(quantity * price / per_quantity, 2)


def fmt(quantity: float, unit: str) -> str:
    if unit in ("g", "ml") and quantity >= 1000:
        quantity, unit = quantity / 1000, "kg" if unit == "g" else "l"
    return f"{round(quantity, 2):g} {unit}"
