"""Native rules shared by the typed model and the standalone ordered writer."""

from decimal import Decimal
from typing import TypeGuard

# Tuples also allow preflight scans over unvalidated (possibly unhashable) codes.
ROUTING_CODES = (1, 2, 5, 11, 12, 15)
STORAGE_CODES = (6, 16)
TRANSFER_CODES = (9, 19)
TRANSLATION_CODES = (8, 18)
STATION_CODES = ("7.1", "7.2")
OUTPUT_CODES = (7, *STATION_CODES)
NAMED_PRINT_CODES = (7, "7.2")
IMPLICIT_ONLY_CODES = (11, 12, 14, 15, *STATION_CODES)
_INTEGER_CODES = (*ROUTING_CODES, 3, 4, 14, 7, *STORAGE_CODES, *TRANSFER_CODES, *TRANSLATION_CODES)


def supported_code(code: object) -> bool:
    """Reject bool, integral floats and numeric station codes before equality checks."""
    return (type(code) is int and code in _INTEGER_CODES) or (type(code) is str and code in STATION_CODES)


def control_restriction(code: int | str, *, natural_reaches: bool, first: bool) -> str | None:
    """Return the common reach or position restriction after profile checks."""
    if code == "7.1" and not natural_reaches:
        return ("Actual station code 7.1 requires natural reaches in GE 002; "
                "authoring with non-natural reaches lacks native evidence")
    if code == 11 and not first:
        return "Code 11 is characterised only as the first source"
    return None


def valid_quantity(value: object, *, positive: bool = False) -> TypeGuard[Decimal]:
    """Test nonnegative engineering inputs before field-specific precision checks."""
    return isinstance(value, Decimal) and value.is_finite() and (value > 0 if positive else value >= 0)


def reserved_print(value: str) -> bool:
    """Detect a native terminator or comment in place of a physical print label."""
    return value in ("0", "C") or value.startswith(("C ", "C\t"))
