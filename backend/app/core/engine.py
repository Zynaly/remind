"""Deterministic recipe maths. No I/O and no AI in this module."""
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
