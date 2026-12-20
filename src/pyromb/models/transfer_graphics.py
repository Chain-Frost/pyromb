"""Bounded semantic transfer fields for the shared GE 6.52 T/F formatter.

No graphical renderer or profile admission occurs here. The caller supplies
the normalized drawing coordinates and the assigned graphical node ordinal
from the existing authoring compiler. Graphical ordinals are independent of
native computation order. See ROMB1-I's exact native witnesses in #13/#16.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from .catg_transfers import CatgTransferBinding, CatgTransferFormula

Point = tuple[float, float]
Field = str | int | Decimal

# Conservative widths reproducing the three observed single-digit records.
# These are not native maximum lengths or proof of arbitrary numeric ranges.
# G's existing checked fixed_record/coordinate formatting owns serialization.
GRAPHICAL_TRANSFER_SCHEMA = (
    ("id", ">7d"), ("name", "<21"), ("upstream", ">6d"), ("downstream", ">6d"),
    ("print_flag", ">3d"), ("definition", ">3d"), ("reach_count", ">6d"),
    ("direction", ">3d"), ("reuse_id", ">9d"),
    ("a", ">15.3f"), ("b", ">15.3f"), ("c", ">15.3f"), ("d", ">15.3f"),
    ("reserved_1", ">6d"), ("reserved_2", ">3d"), ("reserved_3", ">3d"),
)
GRAPHICAL_TRANSFER_COORDINATE_SPEC = ">15.3f"


@dataclass(frozen=True, slots=True)
class CatgTransferDrawing:
    """Explicit schematic attachment, keyed by stable transfer identity.

    Supply both the external endpoint and the intervening drawing point;
    neither is a physical reach or a source of routing length. The internal
    endpoint is the bound node's normalized XY, not an independently editable
    coordinate. The ordinal is caller-assigned, never the control ordinal.
    """

    transfer_id: str
    graphical_ordinal: int
    external: Point
    midpoint: Point

    def __post_init__(self) -> None:
        if not isinstance(self.transfer_id, str) or not self.transfer_id or self.transfer_id != self.transfer_id.strip():
            raise ValueError("Drawing requires a stable transfer ID")
        if type(self.graphical_ordinal) is not int or self.graphical_ordinal not in (1, 2):
            raise ValueError("Only graphical transfer ordinals 1 and 2 are evidenced")
        _point(self.external)
        _point(self.midpoint)


@dataclass(frozen=True, slots=True)
class GraphicalTransferFields:
    """Exact semantic fields and drawing order before shared serialization.

    The two editor roles are declaration-level display identities, not
    computational diagnostic ordinals or evidence of the RORBwin solver's
    reporting behaviour. CMD distributed reach diagnostics remain unchanged.
    """

    transfer_id: str
    node_id: str
    control_ordinal: int
    graphical_ordinal: int
    header: tuple[tuple[str, Field], ...]
    points: tuple[Point, Point, Point]
    editor_diagnostic_roles: tuple[Literal["downstream", "transfer"], ...]


def _point(point: Point) -> None:
    if (not isinstance(point, tuple) or len(point) != 2
            or any(type(value) not in (int, float) or not math.isfinite(value) for value in point)):
        raise ValueError("Transfer drawing requires two finite schematic coordinates")


def transfer_graphic_fields(
    binding: CatgTransferBinding,
    drawing: CatgTransferDrawing,
    *,
    node_ordinal: int,
    node_xy: Point,
    code: Literal[9, 19],
) -> GraphicalTransferFields:
    """Construct the evidenced field payload, not a native record string.

    The shared compiler must verify the binding against the actual operation
    and assign a unique node ordinal. G normalizes all drawing points together
    before invoking this function; G also checks widths and precision with the
    shared formatter. Only exact observed flag/direction/count/code
    combinations are admitted. Nonzero IDs, reuse, table and diversion
    graphics are refused. The failed zeroed mixed save is not positive evidence.
    """

    if not isinstance(binding, CatgTransferBinding) or not isinstance(drawing, CatgTransferDrawing):
        raise ValueError("Expected typed transfer binding and drawing")
    if type(code) is not int or code not in (9, 19):
        raise ValueError("Graphical transfer must bind to code 9 or 19")
    if type(node_ordinal) is not int or node_ordinal < 1:
        raise ValueError("Graphical transfer requires a positive internal node ordinal")
    if type(binding.control_ordinal) is not int or binding.control_ordinal < 1 or not binding.node_id:
        raise ValueError("Graphical transfer requires an explicit physical control binding")
    _point(node_xy)
    transfer = binding.transfer
    if drawing.transfer_id != transfer.identifier:
        raise ValueError("Drawing transfer ID does not match its computational binding")
    if transfer.store_id or transfer.diversion is not None or (
        transfer.flag, transfer.direction, transfer.reach_count, code
    ) not in ((0, 1, 0, 19), (0, 0, 0, 19), (1, 0, 2, 19), (1, 1, 2, 9)):
        raise ValueError("Uncharacterised GE 6.52 T/F graphical transfer operands")
    if len(transfer.reach_ids) != transfer.reach_count:
        raise ValueError("Graphical transfer requires exact ordered reach membership")
    sites = transfer.reach_ids or (binding.node_id,)
    expected_sites = tuple((site, role) for site in sites for role in ("downstream", "transfer")) if code == 19 else ()
    if binding.diagnostic_sites != expected_sites:
        raise ValueError("Graphical print flag disagrees with the computational diagnostic binding")
    if transfer.direction == 1:
        upstream, downstream = 0, node_ordinal
        points = (drawing.external, drawing.midpoint, node_xy)
    else:
        upstream, downstream = node_ordinal, 0
        points = (node_xy, drawing.midpoint, drawing.external)
    definition = transfer.definition
    parameters = (definition.a, definition.b, definition.c, definition.d) if isinstance(
        definition, CatgTransferFormula
    ) else (Decimal(0),) * 4
    header: tuple[tuple[str, Field], ...] = (
        ("id", drawing.graphical_ordinal), ("name", transfer.location_label),
        ("upstream", upstream), ("downstream", downstream), ("print_flag", int(code == 19)),
        ("definition", transfer.flag), ("reach_count", transfer.reach_count),
        ("direction", transfer.direction), ("reuse_id", 0),
        ("a", parameters[0]), ("b", parameters[1]), ("c", parameters[2]), ("d", parameters[3]),
        ("reserved_1", 0), ("reserved_2", 0), ("reserved_3", 0),
    )
    roles: tuple[Literal["downstream", "transfer"], ...] = ("downstream", "transfer") if code == 19 else ()
    return GraphicalTransferFields(
        transfer.identifier, binding.node_id, binding.control_ordinal, drawing.graphical_ordinal,
        header, points, roles,
    )
