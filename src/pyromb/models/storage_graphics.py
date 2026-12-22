"""GE 6.52 storage fields and annotated rows from the exact-seed editor captures."""
from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from .ge_format import checked_field
from .storage import (
    CatgStorage,
    CombinedDischarge,
    ElevationStorageFormula,
    ElevationStorageTable,
    FreeWeirDischarge,
    ParametricDischarge,
    TabulatedDischarge,
    UnsupportedStorageError,
)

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


def _field(value: StorageField, spec: str = ">15.3f") -> str:
    return checked_field(value, spec, "GE 6.52 storage")


def _count(value: int) -> str:
    return _field(value, ">6d")


def _flag(value: int) -> str:
    return _field(value, ">3d")


def _table_rows(pairs: tuple[tuple[Decimal, Decimal], ...]) -> tuple[str, ...]:
    # Only one physical record per axis is evidenced. Do not invent a wrap layout.
    if len(pairs) > 3:
        raise UnsupportedStorageError("Graphical storage tables are limited to three knots")
    return tuple("C " + "".join(_field(value, ">20.2f") for value in axis) for axis in zip(*pairs, strict=True))


def _name(storage: CatgStorage) -> str:
    if "  " in storage.name:
        raise ValueError("Graphical storage names must preserve single spacing")
    return _field(" " + storage.name, "<21")


def storage_graphic_rows(
    storage: CatgStorage, ordinal: int, upstream: int, downstream: int, *, x: float, y: float, code: int,
) -> tuple[str, ...]:
    """Render one GE 6.52 T F storage declaration in the supplied physical order.

    Return the fixed-width header and its continuations without line endings.
    Inactive fields are zero for newly authored records. The drawing position
    is schematic and independent of the hydraulic data and physical endpoints.
    """
    if type(ordinal) is not int or ordinal not in (1, 2):
        raise UnsupportedStorageError("Only storage ordinals 1 and 2 are evidenced")
    if type(code) is not int or code not in (6, 16):
        raise ValueError("Graphical storage must bind to code 6 or 16")
    if upstream == downstream or any(type(v) is not int or v < 1 for v in (upstream, downstream)):
        raise ValueError("Storage endpoints must be distinct positive node ordinals")
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in (x, y)):
        raise ValueError("Graphical storage XY must be finite schematic coordinates")

    discharge, relation = storage.discharge, storage.elevation_storage
    combined = discharge if isinstance(discharge, CombinedDischarge) else None
    spillways = combined.spillways if combined else discharge
    weirs = spillways.weirs if isinstance(spillways, FreeWeirDischarge) else ()
    coefficient = spillways.coefficient if isinstance(spillways, FreeWeirDischarge) else 0
    pipes = combined.pipes if combined else ()
    if len(weirs) > 2 or len(pipes) > 2:
        raise UnsupportedStorageError("Graphical storage supports at most two spillways and two pipe groups")
    header = (
        "C" + _field(ordinal, ">7d") + _name(storage) + _count(upstream) + _count(downstream)
        + _field(x) + _field(y) + _field(1) + _flag(storage.discharge_flag) + _field(storage.initial_operand)
        + _count(len(weirs)) + _flag(int(code == 16)) + _flag(0) * 4
    )
    rows = [header]
    rows.extend("C " + _field(w.crest_m) + _field(w.length_m) for w in weirs)
    rows.append("C " + _field(coefficient) + _field(combined.entrance_loss if combined else 0)
                + _field(combined.bend_loss if combined else 0) + _count(len(pipes)))
    for pipe in pipes:
        rows.append("C " + _field(pipe.length_m) + _field(pipe.slope_percent) + _field(pipe.invert_m)
                    + _field(Decimal(pipe.count)) + _field(pipe.diameter_m))

    parametric = discharge if isinstance(discharge, ParametricDischarge) else None
    formula = relation if isinstance(relation, ElevationStorageFormula) else None
    sq = discharge.pairs if isinstance(discharge, TabulatedDischarge) else ()
    hs = relation.pairs if isinstance(relation, ElevationStorageTable) else ()
    rows.append("C " + _field(parametric.ks if parametric else 0) + _field(parametric.ms if parametric else 0)
                + _flag(storage.elevation_flag) + _field(formula.a if formula else 0)
                + _field(formula.b if formula else 0) + _field(formula.zero_storage_elevation_m if formula else 0)
                + _count(len(sq)))
    rows.extend(_table_rows(sq))
    rows.append("C " + _count(len(hs)))
    rows.extend(_table_rows(hs))
    return tuple(rows)


def _operand(value: Decimal) -> str:
    return _field(value).strip().removeprefix("0")


def _annotated_table(prefix: str, label: str, pairs: tuple[tuple[Decimal, Decimal], ...]) -> list[str]:
    note = f"{label} table (2 values x {len(pairs)} lines)"
    return [
        f"{prefix}, {len(pairs)}, {note:<150}",
        *(_field(a, ">18.3f") + ", " + _field(b, ">18.3f") + ", " for a, b in pairs),
        " -99",
    ]


def storage_annotated_rows(storage: CatgStorage) -> tuple[str, ...]:
    """Emit the computational rows following a GE 6.52 code 6/16 control.

    GE uses separate spillway rows and a distinct pipe header. Preserve the
    existing compact GE 002 contract in CatgStorage.records().
    """
    _name(storage)
    discharge, relation = storage.discharge, storage.elevation_storage
    rows = [storage.name]
    prefix = f"{storage.discharge_flag}, {_operand(storage.initial_operand)}"
    if isinstance(discharge, ParametricDischarge):
        rows.append(f"{prefix}, {_operand(discharge.ks)}, {_operand(discharge.ms)},  -99")
    elif isinstance(discharge, TabulatedDischarge):
        rows.extend(_annotated_table(prefix, "Storage-discharge", discharge.pairs))
    else:
        spillways = discharge.spillways if isinstance(discharge, CombinedDischarge) else discharge
        count = len(spillways.weirs)
        note = f"Spillway data (2 values x {count} spillways)"
        rows.append(f"{prefix}, {count}, {note:<150}")
        rows.extend(_field(w.crest_m, ">8.3f") + ", " + _field(w.length_m, ">8.3f") + ", " for w in spillways.weirs)
        if isinstance(discharge, CombinedDischarge):
            groups = len(discharge.pipes)
            note = f"Pipe outlet data (5 values x {groups} pipe outlet systems)"
            rows.append(f"{_operand(spillways.coefficient)}, {_operand(discharge.entrance_loss)}, "
                        f"{_operand(discharge.bend_loss)}, {groups}, {note:<150}")
            for pipe in discharge.pipes:
                values = (pipe.length_m, pipe.slope_percent, pipe.invert_m, Decimal(pipe.count), pipe.diameter_m)
                rows.append("".join(_field(value, ">12.3f") + ", " for value in values))
            rows.append(" -99")
        else:
            rows.append(_field(spillways.coefficient, ">15.2f").strip() + ",  -99")
    rows.append("C Elevation-storage relationship")
    if isinstance(relation, ElevationStorageTable):
        rows.extend(_annotated_table("1", "Elevation-storage", relation.pairs))
    elif isinstance(relation, ElevationStorageFormula):
        note = "Elevation-storage formula parameters: a,b,Ho (S = a(H-Ho)**b)"
        rows.append(f"2, {_operand(relation.a)}, {_operand(relation.b)}, "
                    f"{_operand(relation.zero_storage_elevation_m)},  -99, {note:<150}")
    else:
        rows.append(f"0,  -99, {'No elevation-storage relationship':<150}")
    return tuple(rows)
