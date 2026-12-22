"""Native rules shared by the typed model and the standalone ordered writer."""

from decimal import Decimal
from typing import TypeGuard

# Tuples also allow preflight scans over unvalidated (possibly unhashable) codes.
ROUTING_CODES = (1, 2, 5)
_INTEGER_CODES = (*ROUTING_CODES, 3, 4, 7)


def supported_code(code: object) -> bool:
    """Reject bool and integral floats before equality checks."""
    return type(code) is int and code in _INTEGER_CODES


def valid_quantity(value: object, *, positive: bool = False) -> TypeGuard[Decimal]:
    """Test nonnegative engineering inputs before field-specific precision checks."""
    return isinstance(value, Decimal) and value.is_finite() and (value > 0 if positive else value >= 0)


def reserved_print(value: str) -> bool:
    """Detect a native terminator or comment in place of a physical print label."""
    return value in ("0", "C") or value.startswith(("C ", "C\t"))
