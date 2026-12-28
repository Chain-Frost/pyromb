"""Bind explicit GIS hydraulic operands to the typed CATG authoring contract."""

from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from hashlib import file_digest
from pathlib import Path
from typing import Literal, TypedDict, cast

from pyromb.models.catg_transfers import (
    CatgDiversionPaths,
    CatgPrescribedAsset,
    CatgStoredHydrograph,
    CatgTransfer,
    CatgTransferFormula,
    CatgTransferTable,
)
from pyromb.models.storage import (
    CatgStorage,
    CombinedDischarge,
    ElevationStorageFormula,
    ElevationStorageTable,
    FreeWeirDischarge,
    InitialElevation,
    ParametricDischarge,
    PipeGroup,
    TabulatedDischarge,
    VolumeDrawdown,
    WeirOutlet,
)
from pyromb.models.transfer_graphics import CatgTransferDrawing

FIELDS: dict[str, dict[str, str]] = {
    "controls": {
        "method": "text", "hs_method": "text", "datum": "text", "outlet_id": "text",
        "init_kind": "text", "init_value": "real", "ks": "real", "ms": "real",
        "hs_a": "real", "hs_b": "real", "hs_h0": "real", "weir_coef": "real",
        "entr_loss": "real", "bend_loss": "real", "direction": "int",
        "reach_cnt": "int", "rejoin_id": "text", "a": "real", "b": "real",
        "c": "real", "d": "real", "stm_file": "text", "stm_sha": "text",
        "series_ord": "int", "start_inc": "int", "finish_inc": "int",
        "draw_ord": "int", "ext_x": "real", "ext_y": "real", "mid_x": "real", "mid_y": "real",
    },
    "structures": {
        "ref_id": "text", "role": "text", "child_seq": "int", "reach_id": "text",
        "crest_m": "real", "length_m": "real", "slope_pct": "real",
        "invert_m": "real", "pipe_count": "int", "diam_m": "real",
    },
    "curves": {
        "ref_id": "text", "role": "text", "child_seq": "int",
        "x": "real", "y": "real",
    },
}

_Row = dict[str, object]


_DRAW_FIELDS = ("draw_ord", "ext_x", "ext_y", "mid_x", "mid_y")


class HydraulicKwargs(TypedDict, total=False):
    """Hydraulic operation arguments, with common fields bound by the caller."""

    storage: CatgStorage
    storage_outlet_id: str | None
    transfer: CatgTransfer


def _text(row: _Row, key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{key} requires nonempty text without surrounding whitespace")
    return value


def _decimal(row: _Row, key: str) -> Decimal:
    value = row.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"{key} requires a finite number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"{key} requires a finite number") from exc
    if not number.is_finite():
        raise ValueError(f"{key} requires a finite number")
    return number


def _int(row: _Row, key: str, default: int | None = None) -> int:
    value = row.get(key)
    if value is None and default is not None:
        return default
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{key} requires an integer")
    return value


def _reject_unused(row: _Row, fields: dict[str, str], allowed: set[str]) -> None:
    unused = sorted(key for key in fields.keys() - allowed if row.get(key) is not None)
    if unused:
        raise ValueError(f"Unexpected populated fields: {', '.join(unused)}")


def _ordered(rows: Sequence[_Row], role: str) -> list[_Row]:
    ordered = sorted((row for row in rows if row.get("role") == role), key=lambda row: _int(row, "child_seq"))
    if any(_int(row, "child_seq") != index for index, row in enumerate(ordered, 1)):
        raise ValueError(f"{role} requires unique contiguous child_seq starting at 1")
    return ordered


def _pairs(rows: Sequence[_Row], role: str) -> tuple[tuple[Decimal, Decimal], ...]:
    return tuple((_decimal(row, "x"), _decimal(row, "y")) for row in _ordered(rows, role))


def _check_roles(rows: Sequence[_Row], roles: set[str]) -> None:
    for row in rows:
        role = _text(row, "role")
        if role not in roles:
            raise ValueError(f"Unexpected child role {role!r}")


def _storage(
    row: _Row, structures: Sequence[_Row], curves: Sequence[_Row], identifier: str
) -> HydraulicKwargs:
    method = _text(row, "method")
    hs_method = _text(row, "hs_method") if row.get("hs_method") is not None else None
    init_kind = _text(row, "init_kind") if row.get("init_kind") is not None else None
    allowed = {"method", "hs_method", "init_kind", "outlet_id"}
    _check_roles(structures, {"weir", "pipe"} if method == "combined" else {"weir"} if method == "weir" else set())
    curve_roles: set[str] = set()
    relation: ElevationStorageTable | ElevationStorageFormula | None = None
    datum = None
    if hs_method is not None:
        allowed.add("datum")
        datum = _text(row, "datum")
        match hs_method:
            case "table":
                curve_roles.add("hs")
                relation = ElevationStorageTable(_pairs(curves, "hs"))
            case "formula":
                allowed.update(("hs_a", "hs_b", "hs_h0"))
                relation = ElevationStorageFormula(*(_decimal(row, key) for key in ("hs_a", "hs_b", "hs_h0")))
            case _:
                raise ValueError(f"Unsupported elevation-storage method {hs_method!r}")

    initial: InitialElevation | VolumeDrawdown | None = None
    if init_kind is not None:
        allowed.add("init_value")
        match init_kind:
            case "elevation":
                initial = InitialElevation(_decimal(row, "init_value"))
            case "drawdown":
                initial = VolumeDrawdown(_decimal(row, "init_value"))
            case _:
                raise ValueError(f"Unsupported initial state {init_kind!r}")

    discharge: ParametricDischarge | TabulatedDischarge | FreeWeirDischarge | CombinedDischarge
    match method:
        case "parametric":
            allowed.update(("ks", "ms"))
            discharge = ParametricDischarge(_decimal(row, "ks"), _decimal(row, "ms"))
        case "table":
            curve_roles.add("sq")
            discharge = TabulatedDischarge(_pairs(curves, "sq"))
        case "weir" | "combined":
            allowed.add("weir_coef")
            weirs = tuple(_weir(child) for child in _ordered(structures, "weir"))
            discharge = FreeWeirDischarge(weirs, _decimal(row, "weir_coef"))
            if method == "combined":
                allowed.update(("entr_loss", "bend_loss"))
                discharge = CombinedDischarge(
                    discharge, tuple(_pipe(child) for child in _ordered(structures, "pipe")),
                    _decimal(row, "entr_loss"), _decimal(row, "bend_loss"),
                )
        case _:
            raise ValueError(f"Unsupported storage method {method!r}")

    _check_roles(curves, curve_roles)
    _reject_unused(row, FIELDS["controls"], allowed)
    storage = CatgStorage(identifier, _text(row, "station"), discharge, relation, initial, datum)
    outlet = _text(row, "outlet_id") if row.get("outlet_id") is not None else None
    return {"storage": storage, "storage_outlet_id": outlet}


def _weir(row: _Row) -> WeirOutlet:
    _reject_unused(row, FIELDS["structures"], {"ref_id", "role", "child_seq", "crest_m", "length_m"})
    return WeirOutlet(_decimal(row, "crest_m"), _decimal(row, "length_m"))


def _pipe(row: _Row) -> PipeGroup:
    _reject_unused(row, FIELDS["structures"], {
        "ref_id", "role", "child_seq", "length_m", "slope_pct", "invert_m", "pipe_count", "diam_m",
    })
    return PipeGroup(
        _decimal(row, "length_m"), _decimal(row, "slope_pct"), _decimal(row, "invert_m"),
        _int(row, "pipe_count"), _decimal(row, "diam_m"),
    )


def _reaches(rows: Sequence[_Row], role: str) -> tuple[str, ...]:
    reaches = []
    for row in _ordered(rows, role):
        _reject_unused(row, FIELDS["structures"], {"ref_id", "role", "child_seq", "reach_id"})
        reaches.append(_text(row, "reach_id"))
    return tuple(reaches)


def _prescribed(row: _Row, label: str, directory: Path | None) -> CatgPrescribedAsset:
    asset = CatgPrescribedAsset(
        _text(row, "stm_file"), _text(row, "stm_sha"), _int(row, "series_ord"), label,
        _int(row, "start_inc"), _int(row, "finish_inc"),
    )
    if directory is None:
        raise ValueError("Prescribed STM requires a directory containing the asset")
    root = directory.resolve()
    source = root / asset.filename
    if source.resolve().parent != root or not source.is_file():
        raise ValueError(f"Prescribed asset {asset.filename!r} must identify an existing sibling STM file")
    with source.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != asset.sha256:
            raise ValueError(f"Prescribed STM {asset.filename!r} SHA-256 mismatch")
    return asset


def _transfer(
    row: _Row, structures: Sequence[_Row], curves: Sequence[_Row], identifier: str, directory: Path | None
) -> HydraulicKwargs:
    method = _text(row, "method")
    label = _text(row, "station")
    direction_value = _int(row, "direction")
    if direction_value not in (-1, 0, 1):
        raise ValueError("Transfer direction must be -1, 0 or 1")
    direction = cast(Literal[-1, 0, 1], direction_value)
    store_id = _int(row, "store_id", 0)
    reach_count = _int(row, "reach_cnt", 0)
    allowed = {"method", "direction", "reach_cnt", "rejoin_id", *_DRAW_FIELDS}
    _check_roles(curves, {"qd"} if method == "table" else set())
    _check_roles(structures, {"main", "effluent"} if row.get("rejoin_id") is not None else {"distrib"})

    definition: CatgTransferFormula | CatgTransferTable | CatgPrescribedAsset | CatgStoredHydrograph
    match method:
        case "formula":
            allowed.update(("a", "b", "c", "d"))
            definition = CatgTransferFormula(*(_decimal(row, key) for key in ("a", "b", "c", "d")))
        case "table":
            definition = CatgTransferTable(_pairs(curves, "qd"))
        case "prescribed":
            allowed.update(("stm_file", "stm_sha", "series_ord", "start_inc", "finish_inc"))
            definition = _prescribed(row, label, directory)
        case "stored":
            definition = CatgStoredHydrograph(store_id)
            store_id = 0
        case _:
            raise ValueError(f"Unsupported transfer method {method!r}")

    _reject_unused(row, FIELDS["controls"], allowed)
    diversion = None
    if row.get("rejoin_id") is not None:
        diversion = CatgDiversionPaths(
            _reaches(structures, "main"), _reaches(structures, "effluent"), _text(row, "rejoin_id")
        )
    transfer = CatgTransfer(
        identifier, direction, label, definition, reach_count, _reaches(structures, "distrib"), store_id, diversion,
    )
    return {"transfer": transfer}


def validate_children(controls: Sequence[_Row], structures: Sequence[_Row], curves: Sequence[_Row]) -> None:
    """Reject orphan children, duplicate hydraulic IDs and misplaced hydraulic fields."""
    identifiers: set[str] = set()
    for row in controls:
        if row.get("kind") in ("storage", "transfer"):
            identifier = _text(row, "ref_id")
            if identifier in identifiers:
                raise ValueError(f"Duplicate hydraulic ref_id {identifier!r}")
            identifiers.add(identifier)
        else:
            _reject_unused(row, FIELDS["controls"], set())

    for child in (*structures, *curves):
        identifier = _text(child, "ref_id")
        if identifier not in identifiers:
            raise ValueError(f"Hydraulic child references unknown ref_id {identifier!r}")


def hydraulic_kwargs(
    row: _Row, structures: Sequence[_Row], curves: Sequence[_Row], directory: Path | None
) -> HydraulicKwargs:
    """Build storage or transfer arguments using only rows bound to the operation."""
    identifier = _text(row, "ref_id")
    selected_structures = [child for child in structures if child.get("ref_id") == identifier]
    selected_curves = [child for child in curves if child.get("ref_id") == identifier]
    try:
        match row.get("kind"):
            case "storage":
                return _storage(row, selected_structures, selected_curves, identifier)
            case "transfer":
                return _transfer(row, selected_structures, selected_curves, identifier, directory)
    except (ValueError, OSError) as exc:
        raise ValueError(f"Hydraulic ref_id {identifier!r}: {exc}") from exc
    raise ValueError(f"Unsupported hydraulic control kind {row.get('kind')!r}")


def transfer_drawing(row: _Row) -> CatgTransferDrawing | None:
    """Bind optional schematic transfer coordinates through the existing drawing type."""
    if not any(row.get(field) is not None for field in _DRAW_FIELDS):
        return None
    return CatgTransferDrawing(
        _text(row, "ref_id"), _int(row, "draw_ord"),
        (float(_decimal(row, "ext_x")), float(_decimal(row, "ext_y"))),
        (float(_decimal(row, "mid_x")), float(_decimal(row, "mid_y"))),
    )
