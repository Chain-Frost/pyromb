"""Typed field payload for G's eventual GE 6.52 graphical storage formatter.

Only the single table-based free-weir record established by PyRORB #412
is described here. There is deliberately no text serializer, field-width
guess, graphical profile admission or numerical implementation.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from .storage import CatgStorage, ElevationStorageTable, FreeWeirDischarge, UnsupportedStorageError

StorageField = str | int | float | Decimal


@dataclass(frozen=True, slots=True)
class FreeWeirGraphicFields:
    """Observed field order and continuations, before shared GE formatting."""

    header: tuple[tuple[str, StorageField], ...]
    continuations: tuple[tuple[StorageField, ...], ...]


def free_weir_graphic_fields(
    storage: CatgStorage,
    *,
    ordinal: int,
    inlet_node_ordinal: int,
    outlet_node_ordinal: int,
    x: float,
    y: float,
    code: Literal[6, 16],
) -> FreeWeirGraphicFields:
    """Return fields for one evidenced GE 6.52 table-based free-weir storage.

    The caller supplies actual assigned node ordinals and the normalized
    schematic position. The common graph/formatter must check that those
    ordinals refer to the operation's real endpoints, and establish exact
    native field widths before writing any graphical CATG record.
    """
    discharge, relation = storage.discharge, storage.elevation_storage
    if not isinstance(discharge, FreeWeirDischarge) or not isinstance(relation, ElevationStorageTable):
        raise UnsupportedStorageError("Only the GE 6.52 tabulated free-weir graphical payload is evidenced")
    if type(ordinal) is not int or ordinal != 1:
        raise UnsupportedStorageError("Only a single graphical storage ordinal is evidenced")
    if (type(inlet_node_ordinal) is not int or type(outlet_node_ordinal) is not int
            or min(inlet_node_ordinal, outlet_node_ordinal) < 1 or inlet_node_ordinal == outlet_node_ordinal):
        raise ValueError("Graphical storage requires distinct positive physical endpoint ordinals")
    if type(code) is not int or code not in (6, 16):
        raise ValueError("Graphical storage must bind to code 6 or 16")
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in (x, y)):
        raise ValueError("Graphical storage XY must be finite schematic coordinates")
    # Keep the reserved columns at the exact observed zero values. Their
    # uncharacterised meanings are intentionally not exposed as settings.
    header: tuple[tuple[str, StorageField], ...] = (
        ("id", ordinal), ("name", storage.name),
        ("inlet", inlet_node_ordinal), ("outlet", outlet_node_ordinal),
        ("x", x), ("y", y), ("icon", 1),
        ("discharge_flag", storage.discharge_flag), ("initial", storage.initial_operand),
        ("weir_count", len(discharge.weirs)), ("print_flag", int(code == 16)),
        ("reserved_1", 0), ("reserved_2", 0), ("reserved_3", 0), ("reserved_4", 0),
    )
    continuations: tuple[tuple[StorageField, ...], ...] = (
        *((w.crest_m, w.length_m) for w in discharge.weirs),
        (discharge.coefficient, 0, 0, 0),
        (0, 0, 1, 0, 0, 0, 0),
        (len(relation.pairs),),
        tuple(h for h, _ in relation.pairs),
        tuple(s for _, s in relation.pairs),
    )
    return FreeWeirGraphicFields(header, continuations)
