"""Typed, geometry-independent authoring for the existing ordered CATG writer.

Stable application identities and explicit computational order are authoritative.
The schematic is display-only; this module does not infer hydraulics from XY.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from decimal import MAX_EMAX, MIN_EMIN, Context, Decimal, DecimalException, Inexact, localcontext
from enum import StrEnum
from pathlib import Path
from types import EllipsisType
from typing import Literal, NoReturn, TypeVar, cast

from ..core.attributes.reach import ReachType
from .catg_transfers import (
    CatgPrescribedAsset, CatgStoredHydrograph, CatgTransfer, CatgTransferBinding,
)
from ._catg_rules import (
    IMPLICIT_ONLY_CODES, NAMED_PRINT_CODES, OUTPUT_CODES, ROUTING_CODES, STORAGE_CODES,
    TRANSFER_CODES, TRANSLATION_CODES, control_restriction, reserved_print, supported_code, valid_quantity,
)
from .ge_format import CatgProfile, Point, background_record
from .output_selection import graphical_print_flag, validate_station_name
from .rorb import (
    ImperviousTableMode, OrderedCode, OrderedControl, OrderedNode, OrderedReach,
    _ConnectedLayout, native_slope_percent, render_ordered_catg, validate_translation_increments,
)
from .storage import CatgStorage
from .transfer_graphics import CatgTransferDrawing, GraphicalTransferFields, transfer_graphic_fields


@dataclass(frozen=True, slots=True)
class CatgUnits:
    """Explicit input-unit contract; there is no implicit conversion."""

    length: Literal["km"] = "km"
    area: Literal["km2"] = "km2"
    slope: Literal["m/m"] = "m/m"
    impervious: Literal["fraction"] = "fraction"
    translation: Literal["increments"] = "increments"


@dataclass(frozen=True, slots=True)
class CatgNode:
    """Physical node identity and independent schematic coordinates."""

    identifier: str
    display_name: str
    x: float | None = None
    y: float | None = None
    outlet: bool = False
    terminal_excess: Literal[0, 7] = 0


@dataclass(frozen=True, slots=True)
class CatgReach:
    """Directed physical reach with explicit length, slope and display point."""

    identifier: str
    display_name: str
    upstream: str
    downstream: str
    length_km: Decimal
    slope_m_per_m: Decimal
    x: float | None = None
    y: float | None = None
    reach_type: ReachType = ReachType.NATURAL
    additional_midpoints: tuple[Point, ...] = ()


class CatgImperviousTable(StrEnum):
    """Explicit native FI table choice; default retains legacy profile bytes."""

    PROFILE_DEFAULT = "profile-default"
    NONE = "none"
    PER_SOURCE = "per-source"


@dataclass(frozen=True, slots=True)
class CatgAreaProvenance:
    """Authoring metadata, not a new CATG record or hydrological calculation."""

    origin: Literal["caller-supplied", "geometry-derived"]
    reference: str = ""


@dataclass(frozen=True, slots=True)
class CatgSubarea:
    """Stable source identity and membership at a physical node."""

    identifier: str
    node_id: str
    area_km2: Decimal
    impervious_fraction: Decimal
    area_provenance: CatgAreaProvenance | None = None
    raw_excess: bool = False


@dataclass(frozen=True, slots=True)
class CatgOperation:
    """One ordered native operation at a physical node, not a drawing position.

    Codes 1/2 introduce a source and route, 3/4 store/join, 5 routes;
    11/12/14/15 perform the paired operation and request diagnostic taps.
    Codes 7, "7.1" and "7.2" observe the running branch without consuming it.
    Only 7/7.2 have a following CATG location record. Actual station names
    and observed hydrographs belong to STM, not the CATG.
    Codes 8/18 translate; a headless shift references a node, while a graphical
    shift references the link it replaces. Codes 6/16 route typed storage;
    9/19 transfer flow.
    """

    code: OrderedCode
    node_id: str
    reach_id: str | None = None
    subarea_id: str | None = None
    label: str = ""
    physical_print: str = ""
    translation_increments: int | None = None
    output_id: str | None = None
    storage: CatgStorage | None = None
    storage_outlet_id: str | None = None
    transfer: CatgTransfer | None = None
    graphical_station_label: str | None = None

    @classmethod
    def start(cls, node_id: str, reach_id: str, subarea_id: str) -> CatgOperation:
        """Start a branch with runoff from a subarea (1)."""
        return cls(1, node_id, reach_id, subarea_id)

    @classmethod
    def add_source(cls, node_id: str, reach_id: str, subarea_id: str) -> CatgOperation:
        """Add runoff to the running hydrograph and route it (2)."""
        return cls(2, node_id, reach_id, subarea_id)

    @classmethod
    def store(cls, node_id: str) -> CatgOperation:
        """Save the running branch on the hydrograph stack (3)."""
        return cls(3, node_id)

    @classmethod
    def join(cls, node_id: str) -> CatgOperation:
        """Combine the running branch with the last saved branch (4)."""
        return cls(4, node_id)

    @classmethod
    def route(cls, node_id: str, reach_id: str) -> CatgOperation:
        """Route without introducing another subarea (5)."""
        return cls(5, node_id, reach_id)

    @classmethod
    def route_storage(cls, node_id: str, storage: CatgStorage, *, outlet_id: str | None = None) -> CatgOperation:
        """Route through a physical storage (6), optionally along a directed edge."""
        return cls(6, node_id, storage=storage, storage_outlet_id=outlet_id)

    @classmethod
    def print_at(cls, node_id: str, physical_print: str, *, output_id: str | None = None) -> CatgOperation:
        """Request an ordinary named print (7)."""
        return cls(7, node_id, physical_print=physical_print, output_id=output_id)

    @classmethod
    def actual_gauge(cls, node_id: str, *, output_id: str | None = None,
                     graphical_station_label: str | None = None) -> CatgOperation:
        """Observe a station named in the STM (7.1)."""
        return cls("7.1", node_id, output_id=output_id, graphical_station_label=graphical_station_label)

    @classmethod
    def dummy_gauge(cls, node_id: str, physical_print: str, *, output_id: str | None = None) -> CatgOperation:
        """Observe a station named in the CATG (7.2)."""
        return cls("7.2", node_id, physical_print=physical_print, output_id=output_id)

    @classmethod
    def translate(cls, node_id: str, increments: int, *, reach_id: str | None = None) -> CatgOperation:
        """Shift by signed increments, identifying the replaced link for a drawing (8)."""
        return cls(8, node_id, reach_id, translation_increments=increments)

    @classmethod
    def apply_transfer(cls, node_id: str, transfer: CatgTransfer) -> CatgOperation:
        """Apply a typed inflow or outflow (9)."""
        return cls(9, node_id, transfer=transfer)


@dataclass(frozen=True, slots=True)
class CatgDiagnostic:
    """Actionable validation failure associated with a model location."""

    kind: Literal["invalid", "unsupported"]
    location: str
    message: str


class CatgValidationError(ValueError):
    """A model that cannot be rendered without losing or inventing data."""

    def __init__(self, diagnostic: CatgDiagnostic) -> None:
        """Retain the structured failure as well as a readable message."""
        self.diagnostic = diagnostic
        super().__init__(f"{diagnostic.kind}: {diagnostic.location}: {diagnostic.message}")


@dataclass(frozen=True, slots=True)
class CatgOutput:
    """One-based print-control and logical control ordinals, not HydNNN columns.

    The running branch membership includes all upstream sources/reaches,
    including those already bounded by upstream stations. Stable output_id
    is independent of the print ordinal and native label.
    """

    ordinal: int
    control_ordinal: int
    node_id: str
    physical_label: str
    graphical_flag: int | None
    output_id: str = ""
    code: OrderedCode = 7
    source_ids: tuple[str, ...] = ()
    reach_ids: tuple[str, ...] = ()
    graphical_station_label: str | None = None


@dataclass(frozen=True, slots=True)
class CatgTranslationOutput:
    """One code-18 tap; native order is after, then before."""

    control_ordinal: int
    translation_ordinal: int
    node_id: str
    phase: Literal["after", "before"]
    reach_id: str | None = None

    @property
    def series_id(self) -> str:
        """Canonical PyRORB diagnostic identifier, not an ordinary print ID."""
        return f"code18:{self.control_ordinal}:translation_{self.phase}_flow"


@dataclass(frozen=True, slots=True)
class CatgInterstationArea:
    """Local source/reach partition ending at a physical station or outlet.

    An unprinted physical terminal has no invented boundary output ID.
    """

    ordinal: int
    boundary_output_id: str | None
    boundary_node_id: str
    source_ids: tuple[str, ...]
    reach_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CatgDiagnosticTap:
    """Diagnostic quantity requested by a paired control, not an ordinary print."""

    control_ordinal: int
    code: int
    role: Literal["source_upstream", "source_excess", "reach_downstream", "reach_upstream",
                  "confluence_running", "confluence_stored"]
    node_id: str
    source_ids: tuple[str, ...]
    reach_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CatgStorageBinding:
    """One-based native storage/control identity, separate from physical prints."""

    storage_id: str
    node_id: str
    ordinal: int
    control_ordinal: int
    code: int
    outlet_node_id: str | None = None


@dataclass(frozen=True, slots=True)
class CatgPreview:
    """Validated effective ordered records and stable-ID/native mappings.

    Ordinals are one-based. Graphical node IDs are absent for headless 002.
    Reach ordinals refer to routed reaches; graphical reach ordinals include
    translated links. Source ordinals refer to the area table.
    """

    profile: CatgProfile
    controls: tuple[OrderedControl, ...]
    sources: tuple[CatgSubarea, ...]
    source_ordinals: tuple[tuple[str, int], ...]
    reach_ordinals: tuple[tuple[str, int], ...]
    node_ordinals: tuple[tuple[str, int], ...]
    outputs: tuple[CatgOutput, ...]
    nodes: tuple[OrderedNode, ...]
    reaches: tuple[OrderedReach, ...]
    reach_header: int = 1
    translation_outputs: tuple[CatgTranslationOutput, ...] = ()
    interstation_areas: tuple[CatgInterstationArea, ...] = ()
    diagnostic_taps: tuple[CatgDiagnosticTap, ...] = ()
    impervious_table: ImperviousTableMode = "none"
    storages: tuple[CatgStorageBinding, ...] = ()
    transfers: tuple[CatgTransferBinding, ...] = ()
    unprinted_outlet_node_id: str | None = None
    graphical_reach_ordinals: tuple[tuple[str, int], ...] = ()


CatgElement = CatgNode | CatgReach | CatgSubarea
ElementKind = Literal["nodes", "reaches", "subareas"]


def _fail(location: str, message: str, *, unsupported: bool = False) -> NoReturn:
    raise CatgValidationError(CatgDiagnostic("unsupported" if unsupported else "invalid", location, message))


def _identifier(value: str, location: str) -> None:
    if not isinstance(value, str) or not value or value != value.strip() or any(ord(c) < 32 for c in value):
        _fail(location, "Expected a nonempty stable string identifier without control characters")


def _label(value: str, location: str, *, required: bool = False) -> None:
    if (
        not isinstance(value, str)
        or (required and not value)
        or value != value.strip()
        or any(ord(c) < 32 or ord(c) > 126 or c == "," for c in value)
    ):
        _fail(location, "Expected an ASCII single-line label without commas or surrounding whitespace")


def _number(value: Decimal, location: str, *, positive: bool = False) -> None:
    if not valid_quantity(value, positive=positive):
        _fail(location, "Expected a finite positive Decimal" if positive else "Expected a finite nonnegative Decimal")


def _xy(x: float | None, y: float | None, location: str, *, required: bool) -> None:
    if x is None or y is None:
        if x is None and y is None and not required:
            return
        _fail(location, "Supply both schematic coordinates for graphical export")
    try:
        valid = all(type(v) in (int, float) and math.isfinite(v) for v in (x, y))
    except OverflowError:
        valid = False
    if not valid:
        _fail(location, "Schematic coordinates must be finite real numbers")


T = TypeVar("T", CatgNode, CatgReach, CatgSubarea)


def _index(items: tuple[T, ...], kind: type[T], location: str) -> dict[str, T]:
    result: dict[str, T] = {}
    for item in items:
        if not isinstance(item, kind):
            _fail(location, f"Expected {kind.__name__}")
        _identifier(item.identifier, location)
        if item.identifier in result:
            _fail(location, f"Duplicate identifier {item.identifier!r}")
        result[item.identifier] = item
    return result


def _add(items: tuple[T, ...], element: T, location: str) -> tuple[T, ...]:
    _identifier(element.identifier, location)
    if any(item.identifier == element.identifier for item in items):
        _fail(location, f"Duplicate identifier {element.identifier!r}")
    return (*items, element)


def _require_one(items: tuple[T, ...], identifier: str, location: str) -> None:
    _identifier(identifier, location)
    if sum(item.identifier == identifier for item in items) != 1:
        _fail(location, f"Expected one existing element {identifier!r}")


def _replace_element(items: tuple[T, ...], element: T, location: str) -> tuple[T, ...]:
    _require_one(items, element.identifier, location)
    return tuple(element if item.identifier == element.identifier else item for item in items)


def _remove(items: tuple[T, ...], identifier: str, location: str) -> tuple[T, ...]:
    _require_one(items, identifier, location)
    return tuple(item for item in items if item.identifier != identifier)


@dataclass(frozen=True, slots=True)
class CatgModel:
    """Immutable authoring draft; only validated drafts can preview or export."""

    title: str
    profile: CatgProfile
    nodes: tuple[CatgNode, ...] = ()
    reaches: tuple[CatgReach, ...] = ()
    subareas: tuple[CatgSubarea, ...] = ()
    operations: tuple[CatgOperation, ...] = ()
    units: CatgUnits = CatgUnits()
    # None preserves the historical defaults: 002 -> 1, 6.45 -> 0.
    reach_header: int | None = None
    impervious_table: CatgImperviousTable = CatgImperviousTable.PROFILE_DEFAULT
    background_reference: str | None = None
    unprinted_outlet: bool = False
    transfer_drawings: tuple[CatgTransferDrawing, ...] = ()
    authoring_assumptions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Snapshot element sequences so derived drafts do not share mutable lists."""
        object.__setattr__(self, "nodes", tuple(self.nodes))
        object.__setattr__(self, "reaches", tuple(self.reaches))
        object.__setattr__(self, "subareas", tuple(self.subareas))
        object.__setattr__(self, "operations", tuple(self.operations))
        object.__setattr__(self, "transfer_drawings", tuple(self.transfer_drawings))
        object.__setattr__(self, "authoring_assumptions", tuple(self.authoring_assumptions))

    def derive(
        self,
        *,
        title: str | None = None,
        profile: CatgProfile | None = None,
        nodes: tuple[CatgNode, ...] | None = None,
        reaches: tuple[CatgReach, ...] | None = None,
        subareas: tuple[CatgSubarea, ...] | None = None,
        operations: tuple[CatgOperation, ...] | None = None,
        units: CatgUnits | None = None,
        reach_header: int | None = None,
        impervious_table: CatgImperviousTable | None = None,
        background_reference: str | None | EllipsisType = ...,
        unprinted_outlet: bool | None = None,
        transfer_drawings: tuple[CatgTransferDrawing, ...] | None = None,
    ) -> CatgModel:
        """Preserve omitted fields. Pass background_reference=None to remove the WMF."""
        return replace(
            self,
            title=self.title if title is None else title,
            profile=self.profile if profile is None else profile,
            nodes=self.nodes if nodes is None else nodes,
            reaches=self.reaches if reaches is None else reaches,
            subareas=self.subareas if subareas is None else subareas,
            operations=self.operations if operations is None else operations,
            units=self.units if units is None else units,
            reach_header=self.reach_header if reach_header is None else reach_header,
            impervious_table=self.impervious_table if impervious_table is None else impervious_table,
            background_reference=self.background_reference if background_reference is ... else background_reference,
            unprinted_outlet=self.unprinted_outlet if unprinted_outlet is None else unprinted_outlet,
            transfer_drawings=self.transfer_drawings if transfer_drawings is None else transfer_drawings,
        )

    def add_element(self, element: CatgElement) -> CatgModel:
        """Append a uniquely identified element to an editable draft."""
        if isinstance(element, CatgNode):
            return replace(self, nodes=_add(self.nodes, element, "nodes"))
        if isinstance(element, CatgReach):
            return replace(self, reaches=_add(self.reaches, element, "reaches"))
        if isinstance(element, CatgSubarea):
            return replace(self, subareas=_add(self.subareas, element, "subareas"))
        _fail("element", "Expected CatgNode, CatgReach or CatgSubarea")

    def replace_element(self, element: CatgElement) -> CatgModel:
        """Replace an existing element by its stable ID, retaining its position."""
        if isinstance(element, CatgNode):
            return replace(self, nodes=_replace_element(self.nodes, element, "nodes"))
        if isinstance(element, CatgReach):
            return replace(self, reaches=_replace_element(self.reaches, element, "reaches"))
        if isinstance(element, CatgSubarea):
            return replace(self, subareas=_replace_element(self.subareas, element, "subareas"))
        _fail("element", "Expected CatgNode, CatgReach or CatgSubarea")

    def remove_element(self, kind: ElementKind, identifier: str) -> CatgModel:
        """Remove one element; dangling references must be repaired before export."""
        if kind == "nodes":
            return replace(self, nodes=_remove(self.nodes, identifier, kind))
        if kind == "reaches":
            return replace(self, reaches=_remove(self.reaches, identifier, kind))
        if kind == "subareas":
            return replace(self, subareas=_remove(self.subareas, identifier, kind))
        _fail("element", f"Unknown element kind {kind!r}")

    def insert_on_reach(
        self, reach_id: str, node: CatgNode, upstream: CatgReach, downstream: CatgReach
    ) -> CatgModel:
        """Split a routed reach at a new non-source, non-outlet node.

        Both segment endpoints, lengths, slopes and schematic points must be
        supplied explicitly. Preserve total length and unaffected operation order.
        One segment may retain the original reach ID; other IDs must be new.
        Use derive() to rebind diagnostics, transfers, diversions or translated
        links explicitly when the split would change their physical extent.
        """
        self.preview()
        _identifier(reach_id, "insert.reach_id")
        # Check the original bindings. If the upstream segment keeps the ID,
        # a valid post-edit population can cover only part of the original reach.
        for operation in self.operations:
            if operation.reach_id == reach_id:
                if operation.code in TRANSLATION_CODES:
                    _fail("insert", "A translated link must be edited explicitly, not split as a routed reach",
                          unsupported=True)
                if operation.code in (11, 12, 15):
                    _fail("insert", f"Rebind code {operation.code} diagnostics on reach {reach_id!r} explicitly",
                          unsupported=True)
            transfer = operation.transfer
            if transfer is None:
                continue
            if reach_id in transfer.reach_ids:
                _fail("insert", f"Rebind distributed transfer {transfer.identifier!r} on reach {reach_id!r} explicitly",
                      unsupported=True)
            paths = transfer.diversion
            if paths and (reach_id in paths.main_reach_ids or reach_id in paths.effluent_reach_ids):
                _fail("insert", f"Rebind diversion {transfer.identifier!r} on reach {reach_id!r} explicitly",
                      unsupported=True)
        if (not isinstance(node, CatgNode) or not isinstance(upstream, CatgReach)
                or not isinstance(downstream, CatgReach)):
            _fail("insert", "Expected a CatgNode and two CatgReach segment records")
        _identifier(node.identifier, "insert.node_id")
        original = next((reach for reach in self.reaches if reach.identifier == reach_id), None)
        if original is None:
            _fail("insert", f"Unknown reach {reach_id!r}")
        if (
            node.outlet
            or node.identifier in {item.identifier for item in self.nodes}
            or (upstream.upstream, upstream.downstream) != (original.upstream, node.identifier)
            or (downstream.upstream, downstream.downstream) != (node.identifier, original.downstream)
        ):
            _fail("insert", "Supply a new interior node and two segments with exactly matching directed endpoints")
        for segment in (upstream, downstream):
            _number(segment.length_km, f"insert.{segment.identifier}.length_km", positive=True)
        # An exactly matching sum must fit the original coefficient. Trap
        # inexact addition instead of using the caller's Decimal context or
        # constructing an arbitrarily large rational denominator.
        precision = max(len(v.as_tuple().digits) for v in (
            original.length_km, upstream.length_km, downstream.length_km,
        )) + 1
        context = Context(prec=precision, Emin=MIN_EMIN, Emax=MAX_EMAX)
        context.traps[Inexact] = True
        try:
            with localcontext(context):
                total = upstream.length_km + downstream.length_km
        except DecimalException as exc:
            raise CatgValidationError(CatgDiagnostic(
                "invalid", "insert", "Segment lengths must sum exactly to the original physical length in km"
            )) from exc
        if total != original.length_km:
            _fail("insert", "Segment lengths must sum exactly to the original physical length in km")
        operations: list[CatgOperation] = []
        for operation in self.operations:
            if operation.reach_id == reach_id:
                operations.extend(
                    (replace(operation, reach_id=upstream.identifier),
                     CatgOperation(5, node.identifier, reach_id=downstream.identifier))
                )
            else:
                operations.append(operation)
        reaches = tuple(
            segment
            for reach in self.reaches
            for segment in ((upstream, downstream) if reach.identifier == reach_id else (reach,))
        )
        edited = self.derive(nodes=(*self.nodes, node), reaches=reaches, operations=tuple(operations))
        edited.preview()
        return edited

    def convert_actual_to_dummy(self, output_id: str, native_label: str) -> CatgModel:
        """Return a validated interior 7.1→7.2 edit preserving physical membership.

        Terminal 7.1 is not a characterised terminal 7.2 configuration.
        For DESIGN explicitly replace that terminal station with code 7.
        No observed data or parameter choices are changed by this CATG edit.
        """
        _identifier(output_id, "output_id")
        before = self.preview()
        output = next((item for item in before.outputs if item.output_id == output_id), None)
        if output is None or output.code != "7.1":
            _fail("output_id", "Expected an existing actual station output ID")
        if output.control_ordinal == len(self.operations):
            _fail("output_id", "Terminal actual station cannot become a terminal dummy in this profile",
                  unsupported=True)
        index = output.control_ordinal - 1
        edited = self.derive(operations=(
            *self.operations[:index],
            replace(self.operations[index], code="7.2", physical_print=native_label, graphical_station_label=None),
            *self.operations[index + 1:],
        ))
        edited.preview()
        return edited

    def convert_actual_stations_for_design(self, native_labels: Mapping[str, str]) -> CatgModel:
        """Convert all actual stations in one validated, nonmutating CATG edit.

        Every interior actual station becomes 7.2; a terminal actual station
        becomes ordinary 7, not an unsupported terminal dummy station.
        Require explicit native names keyed by stable output ID, with no
        implicit labels or missing/extra stations. PAR/STM, adopted routing
        parameters, losses and observed-flow data are not modified.
        """
        before = self.preview()
        if not isinstance(native_labels, Mapping):
            _fail("native_labels", "Expected explicit native names keyed by actual station output ID")
        actual = {output.output_id: output for output in before.outputs if output.code == "7.1"}
        if not actual:
            _fail("native_labels", "No actual stations to convert")
        for identifier in native_labels:
            _identifier(identifier, "native_labels key")
        if set(native_labels) != set(actual):
            _fail("native_labels", "Provide exactly one native name for every actual station output ID")
        replacements: dict[int, CatgOperation] = {}
        for identifier, output in actual.items():
            label = native_labels[identifier]
            try:
                validate_station_name(label)
            except ValueError as exc:
                _fail(f"native_labels[{identifier!r}]", str(exc))
            index = output.control_ordinal - 1
            operation = self.operations[index]
            code: OrderedCode = 7 if index == len(self.operations) - 1 else "7.2"
            replacements[index] = replace(operation, code=code, physical_print=label, graphical_station_label=None)
        edited = self.derive(operations=tuple(
            replacements.get(index, operation) for index, operation in enumerate(self.operations)
        ))
        after = edited.preview()
        if (after.source_ordinals != before.source_ordinals or after.reach_ordinals != before.reach_ordinals
                or after.node_ordinals != before.node_ordinals or after.interstation_areas != before.interstation_areas
                or tuple((o.output_id, o.ordinal, o.control_ordinal, o.node_id, o.source_ids, o.reach_ids)
                         for o in after.outputs) != tuple(
                    (o.output_id, o.ordinal, o.control_ordinal, o.node_id, o.source_ids, o.reach_ids)
                    for o in before.outputs
                )):
            _fail("native_labels", "Station conversion cannot change physical membership or native ordinals")
        return edited

    def validate(self) -> tuple[CatgDiagnostic, ...]:
        """Return no diagnostics for a valid draft, or its first actionable failure."""
        try:
            self.preview()
        except CatgValidationError as exc:
            return (exc.diagnostic,)
        return ()

    def prepare(self) -> PreparedCatg:
        """Validate and render once for inspection and repeated exports."""
        return PreparedCatg(self)

    def preview(self) -> CatgPreview:
        """Validate the complete graph, controls and actual renderer profile."""
        return self.prepare().preview

    def render(self) -> str:
        """Render through the existing ordered writer."""
        return self.prepare().text

    def export(self, path: str | Path, *, overwrite: bool = False) -> Path:
        """Write deterministic ASCII/LF bytes, exclusively creating by default."""
        _check_overwrite(overwrite)
        return self.prepare().export(path, overwrite=overwrite)


def _check_overwrite(overwrite: bool) -> None:
    if type(overwrite) is not bool:
        _fail("export.overwrite", "Overwrite must be an explicit boolean")


@dataclass(frozen=True, slots=True, init=False)
class PreparedCatg:
    """Immutable snapshot of a validated model and its exact CATG text."""

    preview: CatgPreview
    text: str

    def __init__(self, model: CatgModel) -> None:
        preview, text = _prepare(model)
        object.__setattr__(self, "preview", preview)
        object.__setattr__(self, "text", text)

    def export(self, path: str | Path, *, overwrite: bool = False) -> Path:
        """Write the inspected text without another graph traversal or render."""
        _check_overwrite(overwrite)
        data = self.text.encode("ascii")
        destination = Path(path)
        with destination.open("wb" if overwrite else "xb") as stream:
            stream.write(data)
        return destination


@dataclass(frozen=True, slots=True)
class _StorageEdge:
    """A directed physical storage edge, not an ordinary hydraulic reach."""

    upstream: str
    downstream: str


def _validate_area_provenance(area: CatgSubarea) -> None:
    provenance = area.area_provenance
    if provenance is not None and (
        not isinstance(provenance, CatgAreaProvenance)
        or provenance.origin not in ("caller-supplied", "geometry-derived")
        or not isinstance(provenance.reference, str)
        or not provenance.reference.strip() and provenance.origin == "geometry-derived"
    ):
        _fail(f"subarea {area.identifier!r}",
              "Area provenance requires a recognised origin and a nonempty geometry reference")


@dataclass(frozen=True, slots=True)
class _PhysicalGraph:
    """Indexed physical elements before the ordered computation is applied."""

    nodes: Mapping[str, CatgNode]
    reaches: Mapping[str, CatgReach]
    areas: Mapping[str, CatgSubarea]
    outgoing: Mapping[str, CatgReach | _StorageEdge]
    outlet: str


def _check_connectivity(
    nodes: Mapping[str, CatgNode], adjacency: Mapping[str, list[CatgReach | _StorageEdge]], outlet: str,
) -> None:
    """Release a node only when every outgoing path has reached the sole outlet."""
    upstream: dict[str, list[str]] = {}
    pending = {node_id: len(adjacency.get(node_id, ())) for node_id in nodes}
    for node_id in nodes:
        if node_id != outlet and pending[node_id] == 0:
            _fail("graph", f"Node {node_id!r} is disconnected from outlet {outlet!r}")
    for edges in adjacency.values():
        for edge in edges:
            upstream.setdefault(edge.downstream, []).append(edge.upstream)
    queue = [outlet]
    while queue:
        for node_id in upstream.get(queue.pop(), ()):
            pending[node_id] -= 1
            if pending[node_id] == 0:
                queue.append(node_id)
    if any(pending.values()):
        _fail("graph", "Directed cycle or path disconnected from outlet")


def _graph(model: CatgModel) -> _PhysicalGraph:
    if not isinstance(model.profile, CatgProfile):
        _fail("profile", f"Unsupported native profile {model.profile!r}; use CatgProfile", unsupported=True)
    try:
        background_record(model.profile, model.background_reference)
    except ValueError as exc:
        _fail("background_reference", str(exc), unsupported=True)
    if type(model.unprinted_outlet) is not bool:
        _fail("unprinted_outlet", "Unprinted outlet selection must be boolean")
    if model.unprinted_outlet and model.profile not in (CatgProfile.GE_652_TF, CatgProfile.GE_652_TT):
        _fail("unprinted_outlet", "An explicitly unprinted outlet requires GE 6.52 T F or T T", unsupported=True)
    if model.units != CatgUnits():
        _fail("units", "Use km, km2, m/m, impervious fraction and calculation increments; convert other units explicitly")
    if not isinstance(model.impervious_table, CatgImperviousTable):
        _fail("impervious_table", "Expected a CatgImperviousTable choice")
    if model.profile is CatgProfile.GE_002 and model.impervious_table is CatgImperviousTable.PER_SOURCE:
        _fail("impervious_table", "This headless implicit-natural profile cannot encode a per-source FI table",
              unsupported=True)
    _label(model.title, "title", required=True)
    nodes = _index(model.nodes, CatgNode, "nodes")
    reaches = _index(model.reaches, CatgReach, "reaches")
    areas = _index(model.subareas, CatgSubarea, "subareas")
    if not nodes.keys().isdisjoint(reaches):
        _fail("graph", "Node and reach IDs must be globally unique")
    for node in nodes.values():
        _xy(node.x, node.y, f"node {node.identifier!r}", required=model.profile is not CatgProfile.GE_002)
        _label(node.display_name, f"node {node.identifier!r} display_name",
               required=model.profile is CatgProfile.GE_645)
        if type(node.outlet) is not bool:
            _fail(f"node {node.identifier!r}", "Outlet flag must be boolean")
        if type(node.terminal_excess) is not int or node.terminal_excess not in (0, 7):
            _fail(f"node {node.identifier!r}", "Terminal excess must be explicit 0 or 7")
        if node.terminal_excess and (not node.outlet or model.profile is not CatgProfile.GE_652_TF):
            _fail(f"node {node.identifier!r}", "Terminal excess 7 requires the GE 6.52 T F physical outlet", unsupported=True)
    outlets = [node.identifier for node in nodes.values() if node.outlet]
    if len(outlets) != 1:
        _fail("graph", "Expected exactly one outlet node")
    outlet = outlets[0]
    splits = [
        (op.node_id, op.transfer.diversion)
        for op in model.operations if isinstance(op, CatgOperation)
        and isinstance(op.transfer, CatgTransfer) and op.transfer.diversion is not None
    ]
    if len(splits) > 1:
        _fail("graph", "Only one explicitly evidenced diversion split is supported", unsupported=True)
    split_node, paths = splits[0] if splits else (None, None)
    if paths is not None and model.profile is not CatgProfile.GE_002:
        _fail("graph", "Graphical diversion records are not characterised", unsupported=True)
    adjacency: dict[str, list[CatgReach | _StorageEdge]] = {}
    for reach in reaches.values():
        location = f"reach {reach.identifier!r}"
        _label(reach.display_name, location, required=model.profile in (CatgProfile.GE_645, CatgProfile.GE_652_TF))
        _identifier(reach.upstream, f"{location}.upstream")
        _identifier(reach.downstream, f"{location}.downstream")
        _xy(reach.x, reach.y, location, required=model.profile is not CatgProfile.GE_002)
        if not isinstance(reach.additional_midpoints, tuple):
            _fail(location, "Additional midpoints must be an immutable tuple of coordinate pairs")
        if reach.additional_midpoints and model.profile is CatgProfile.GE_002:
            _fail(location, "Headless GE 002 cannot encode additional drawing midpoints", unsupported=True)
        if len(reach.additional_midpoints) + 1 > model.profile.max_midpoints:
            _fail(location, f"{model.profile.value} midpoint count exceeds evidenced limit", unsupported=True)
        for point in reach.additional_midpoints:
            if not isinstance(point, tuple) or len(point) != 2:
                _fail(location, "Additional midpoint must be a coordinate pair")
            _xy(*point, location, required=True)
        _number(reach.length_km, f"{location}.length_km", positive=True)
        _number(reach.slope_m_per_m, f"{location}.slope_m_per_m")
        if not isinstance(reach.reach_type, ReachType):
            _fail(location, "Unknown ordinary reach type; use ReachType")
        if reach.reach_type in (ReachType.NATURAL, ReachType.DROWNED) and reach.slope_m_per_m != 0:
            _fail(location, "Native natural reaches and drowned reaches have no slope operand; supply zero",
                  unsupported=True)
        if reach.upstream not in nodes or reach.downstream not in nodes:
            _fail(location, "Unknown physical endpoint ID")
        if reach.upstream == reach.downstream or reach.upstream == outlet:
            _fail(location, "Self-loop or outlet outflow is invalid")
        adjacency.setdefault(reach.upstream, []).append(reach)
    # A directed storage edge is owned by its ordered operation. It has
    # endpoints but no ordinary reach length/type and consumes no reach ID.
    for ordinal, operation in enumerate(model.operations, 1):
        if not isinstance(operation, CatgOperation):
            _fail(f"operation {ordinal}", "Expected CatgOperation")
        target = operation.storage_outlet_id
        if target is None:
            continue
        location = f"operation {ordinal}.storage_outlet_id"
        if type(operation.code) is not int or operation.code not in STORAGE_CODES:
            _fail(location, "Only fixed-storage controls may declare a storage outlet")
        _identifier(operation.node_id, f"operation {ordinal}.node_id")
        _identifier(target, location)
        if operation.node_id not in nodes or target not in nodes:
            _fail(location, "Unknown physical storage endpoint")
        if target == operation.node_id or operation.node_id == outlet or operation.node_id in adjacency:
            _fail(location, "Storage edge must be distinct and the only downstream edge from its inlet")
        adjacency[operation.node_id] = [_StorageEdge(operation.node_id, target)]
    for node_id, edges in adjacency.items():
        if len(edges) > 1 and node_id != split_node:
            _fail("graph", "Multiple outgoing reaches require explicit native diversion paths")
    if paths is not None:
        if (
            split_node is None or split_node not in nodes
            or paths.rejoin_node_id not in nodes or split_node == paths.rejoin_node_id
        ):
            _fail("graph", "Invalid diversion split/rejoin node")
        expected = {paths.main_reach_ids[0], paths.effluent_reach_ids[0]}
        if {r.identifier for r in adjacency.get(split_node, ()) if isinstance(r, CatgReach)} != expected:
            _fail("graph", "Split edges must match explicit main and effluent paths")
        visited: set[str] = set()
        for path in (paths.main_reach_ids, paths.effluent_reach_ids):
            cursor = split_node
            for reach_id in path:
                edge = reaches.get(reach_id)
                if edge is None or edge.upstream != cursor:
                    _fail("graph", "Diversion path is not a continuous directed reach sequence")
                cursor = edge.downstream
                if cursor != paths.rejoin_node_id:
                    if cursor in visited or cursor == split_node:
                        _fail("graph", "Diversion paths must not intersect before the declared rejoin")
                    visited.add(cursor)
            if cursor != paths.rejoin_node_id:
                _fail("graph", "Diversion path does not end at its declared rejoin")
    _check_connectivity(nodes, adjacency, outlet)
    # Only ordinary graphical models use this one-edge lookup; diversions
    # are headless and all of their physical edges were validated above.
    outgoing = {} if model.profile is CatgProfile.GE_002 else {
        node_id: edges[0] for node_id, edges in adjacency.items()
    }
    source_nodes: set[str] = set()
    for area in areas.values():
        location = f"subarea {area.identifier!r}"
        _identifier(area.node_id, f"{location}.node_id")
        _number(area.area_km2, f"{location}.area_km2", positive=True)
        _number(area.impervious_fraction, f"{location}.impervious_fraction")
        if area.impervious_fraction > 1:
            _fail(location, "Impervious fraction must be in [0, 1]")
        _validate_area_provenance(area)
        if type(area.raw_excess) is not bool:
            _fail(location, "Raw excess selection must be boolean")
        if area.raw_excess and model.profile is not CatgProfile.GE_652_TF:
            _fail(location, "Raw rainfall-excess CSV selection requires an annotated GE 6.52 T F profile (#16)",
                  unsupported=True)
        if model.impervious_table is CatgImperviousTable.NONE and area.impervious_fraction != 0:
            _fail(location, "Zero impervious table flag cannot discard nonzero per-source fractions")
        if area.node_id not in nodes or area.node_id == outlet or area.node_id in source_nodes:
            _fail(location, "Expected a unique non-outlet physical source node")
        source_nodes.add(area.node_id)
        if model.profile is CatgProfile.GE_002 and area.impervious_fraction != 0:
            _fail(location, "GE 002 headless profile cannot encode nonzero per-source FI", unsupported=True)
    if not reaches and (areas or not any(isinstance(op, CatgOperation) and op.code in STORAGE_CODES for op in model.operations)):
        _fail("graph", "Catchment requires a physical reach or prescribed-only storage", unsupported=True)
    if not areas and model.profile is not CatgProfile.GE_002:
        _fail("graph", "Area-free networks require the evidenced headless profile", unsupported=True)
    return _PhysicalGraph(nodes, reaches, areas, outgoing, outlet)


def _diversion_recovery(model: CatgModel) -> int | None:
    """Validate the bounded native split/recovery/rejoin schedule, not a solver."""
    ops = model.operations
    for index, split in enumerate(ops):
        if not isinstance(split, CatgOperation) or not isinstance(split.transfer, CatgTransfer):
            continue
        transfer = split.transfer
        paths = transfer.diversion
        if paths is None:
            continue
        first, second = (paths.main_reach_ids, paths.effluent_reach_ids)
        if transfer.direction == -1:
            first, second = second, first
        cursor = index + 1

        def take(code: int, *, node_id: str | None = None, reach_id: str | None = None) -> CatgOperation:
            nonlocal cursor
            if cursor >= len(ops):
                _fail("diversion", "Incomplete split/recovery/rejoin schedule")
            op = ops[cursor]
            if (not isinstance(op, CatgOperation) or op.code != code
                    or (node_id is not None and op.node_id != node_id)
                    or (reach_id is not None and op.reach_id != reach_id)):
                _fail("diversion", "Explicit main/effluent routing, prints, save and rejoin must follow native order")
            cursor += 1
            return op

        for reach_id in first:
            take(5, reach_id=reach_id)
        first_print = take(7, node_id=paths.rejoin_node_id)
        take(3, node_id=paths.rejoin_node_id)
        if cursor >= len(ops):
            _fail("diversion", "Missing stored hydrograph recovery")
        recovery = ops[cursor]
        if not isinstance(recovery, CatgOperation) or recovery.code not in TRANSFER_CODES:
            _fail("diversion", "Missing flag-2 stored hydrograph recovery")
        take(recovery.code, node_id=split.node_id)
        binding = recovery.transfer
        if (not isinstance(binding, CatgTransfer) or binding.direction != 1 or binding.reach_count
                or not isinstance(binding.definition, CatgStoredHydrograph)
                or binding.definition.native_id != transfer.store_id):
            _fail("diversion", "Recovery must select the split's stored hydrograph ID as concentrated inflow")
        recovery_ordinal = cursor
        for reach_id in second:
            take(5, reach_id=reach_id)
        second_print = take(7, node_id=paths.rejoin_node_id)
        if first_print.physical_print == second_print.physical_print:
            _fail("diversion", "Main and effluent outputs need distinct native print labels")
        take(4, node_id=paths.rejoin_node_id)
        return recovery_ordinal
    return None


def _reach_settings(model: CatgModel, graph: _PhysicalGraph) -> tuple[int, ImperviousTableMode]:
    """Resolve header defaults and the matching native impervious table."""
    modern = model.profile is not CatgProfile.GE_002
    annotated = model.profile.requires_annotated_controls
    mode = (0 if model.profile is CatgProfile.GE_645 else 1) if model.reach_header is None else model.reach_header
    if annotated and mode != 1:
        _fail("reach_header", "Annotated profiles require implicit natural reach mode 1", unsupported=True)
    if type(mode) is not int or mode not in (0, 1, 2, 3, 4):
        _fail("reach_header", "Use 0 (mixed) or a homogeneous reach type 1–4")
    if mode and any(reach.reach_type.value != mode for reach in graph.reaches.values()):
        _fail("reach_header", "Homogeneous reach header disagrees with a physical reach type")
    has_fi = any(area.impervious_fraction != 0 for area in graph.areas.values())
    if mode != 0 and has_fi and model.profile is not CatgProfile.GE_652_TF:
        _fail("reach_header", "Homogeneous headers do not yet admit per-source FI tables", unsupported=True)
    table: ImperviousTableMode = (
        "per-source" if model.impervious_table is CatgImperviousTable.PER_SOURCE
        or (model.impervious_table is CatgImperviousTable.PROFILE_DEFAULT and modern and (mode == 0 or has_fi))
        else "none"
    )
    return mode, table


def _validate_operation(
    model: CatgModel, graph: _PhysicalGraph, operation: CatgOperation, ordinal: int, natural_reaches: bool,
) -> None:
    """Check each operation immediately before executing its stack transition."""
    modern = model.profile is not CatgProfile.GE_002
    location = f"operation {ordinal}"
    code = operation.code
    if not supported_code(code):
        _fail(location, f"Unsupported native code {code!r}; advanced families require explicit encoding",
              unsupported=True)
    if (modern and code in IMPLICIT_ONLY_CODES
            and not (model.profile is CatgProfile.GE_652_TT and code == "7.1")
            and not (model.profile is CatgProfile.GE_652_TF and code in ("7.1", "7.2"))):
        _fail(location, f"Unsupported native code {code!r} for this graphical profile", unsupported=True)
    if operation.graphical_station_label is not None:
        if code != "7.1" or model.profile is not CatgProfile.GE_652_TT:
            _fail(location, "Drawing-only actual station label requires a GE 6.52 T T actual station")
        try:
            validate_station_name(operation.graphical_station_label)
        except ValueError as exc:
            _fail(location, str(exc))
    restriction = control_restriction(code, natural_reaches=natural_reaches, first=ordinal == 1)
    if restriction:
        _fail(location, restriction, unsupported=True)
    is_output = code in OUTPUT_CODES
    if not graph.areas and code not in (3, 4, 5, 6, 7, 8, 9, 16, 18):
        _fail(location, "Unsupported control in the prescribed-only area-free profile", unsupported=True)
    _identifier(operation.node_id, f"{location}.node_id")
    if operation.reach_id is not None:
        _identifier(operation.reach_id, f"{location}.reach_id")
    if operation.subarea_id is not None:
        _identifier(operation.subarea_id, f"{location}.subarea_id")
    if operation.node_id not in graph.nodes:
        _fail(location, f"Unknown node {operation.node_id!r}")
    _label(operation.label, f"{location}.label")
    _label(operation.physical_print, f"{location}.physical_print", required=code in NAMED_PRINT_CODES)
    if code not in NAMED_PRINT_CODES and operation.physical_print:
        _fail(location, "Only code 7 or 7.2 carries a physical CATG print label; 7.1 names belong to STM")
    if operation.output_id is not None:
        _identifier(operation.output_id, f"{location}.output_id")
        if not is_output:
            _fail(location, "Only station/ordinary print operations carry an output ID")
    if code not in TRANSLATION_CODES and operation.translation_increments is not None:
        _fail(location, "Only codes 8/18 carry translation increments")
    if (code in TRANSFER_CODES) != (operation.transfer is not None):
        _fail(location, "Code 9/19 requires exactly one typed transfer operand")
    if (code in STORAGE_CODES) != (operation.storage is not None):
        _fail(location, "Only code 6/16 may carry a storage payload; these codes require one")


@dataclass(frozen=True, slots=True)
class _OrderedPlan:
    """Resolved native order. Graphical links also include translated reaches."""

    controls: tuple[OrderedControl, ...]
    sources: tuple[CatgSubarea, ...]
    reaches: tuple[CatgReach, ...]
    links: tuple[tuple[CatgReach, OrderedControl], ...]
    outputs: tuple[CatgOutput, ...]
    translations: tuple[CatgTranslationOutput, ...]
    taps: tuple[CatgDiagnosticTap, ...]
    storages: tuple[CatgStorageBinding, ...]
    transfers: tuple[CatgTransferBinding, ...]


def _translation_link(
    model: CatgModel, graph: _PhysicalGraph, mode: int, operation: CatgOperation,
    translation_ordinal: int, seen_reaches: set[str], location: str,
) -> CatgReach:
    """Resolve the one translated link supported in a graphical serial tree."""
    link_id = operation.reach_id
    if link_id is None:
        _fail(location, "Graphical translation requires an explicit replaced link", unsupported=True)
    # Keep annotated GE profiles and unobserved cross-products separate.
    if (model.profile is not CatgProfile.GE_645 or mode != 0 or len(graph.areas) != 1
            or translation_ordinal != 1
            or any(op.code not in (1, 5, 7, 8, 18) for op in model.operations)
            or sum(op.code == 7 for op in model.operations) != 1):
        _fail(location, "Graphical translation is bounded to one link in a mixed single-source serial tree with one terminal print",
              unsupported=True)
    if operation.label:
        _fail(location, "Graphical translation has no characterised independent annotation",
              unsupported=True)
    link = graph.reaches.get(link_id)
    if (link is None or link.identifier in seen_reaches
            or link.upstream != operation.node_id):
        _fail(location, "Expected an unused graphical translation link starting at the running node")
    if link.downstream == graph.outlet:
        _fail(location, "Graphical translation of the terminal link is unqualified", unsupported=True)
    return link


def _resolve_controls(model: CatgModel, graph: _PhysicalGraph, mode: int) -> _OrderedPlan:
    """Follow the native stack in computational order and bind physical identities."""
    nodes, reaches, areas, outlet = graph.nodes, graph.reaches, graph.areas, graph.outlet
    modern = model.profile is not CatgProfile.GE_002
    annotated = model.profile.requires_annotated_controls
    natural_reaches = all(reach.reach_type is ReachType.NATURAL for reach in reaches.values())
    area_free = not areas
    recovery_ordinal = _diversion_recovery(model)
    if area_free and (not model.operations or not isinstance(model.operations[0], CatgOperation) or model.operations[0].code != 9):
        _fail("operations", "Area-free routing must start with an explicit prescribed code-9 inlet")
    controls: list[OrderedControl] = []
    ordered_sources: list[CatgSubarea] = []
    ordered_reaches: list[CatgReach] = []
    ordered_links: list[tuple[CatgReach, OrderedControl]] = []
    seen_sources: set[str] = set()
    seen_reaches: set[str] = set()
    outputs: list[CatgOutput] = []
    translation_outputs: list[CatgTranslationOutput] = []
    translation_ordinal = 0
    storages: list[CatgStorageBinding] = []
    seen_storages: set[str] = set()
    current: str | None = None
    stack: list[tuple[str, set[str], set[str]]] = []
    running_sources: set[str] = set()
    running_reaches: set[str] = set()
    output_ids: set[str] = set()
    output_labels: set[str] = set()
    diagnostic_taps: list[CatgDiagnosticTap] = []
    stored_io: dict[int, CatgTransfer] = {}
    recovered_io: set[int] = set()
    transfer_bindings: list[CatgTransferBinding] = []
    transfer_ids: set[str] = set()
    distributed_reaches: set[str] = set()
    prescribed_assets: list[CatgPrescribedAsset] = []
    route_ids: tuple[str | None, ...] | None = None
    for ordinal, operation in enumerate(model.operations, 1):
        _validate_operation(model, graph, operation, ordinal, natural_reaches)
        location = f"operation {ordinal}"
        code = operation.code
        if code in STORAGE_CODES:
            storage = operation.storage
            if not isinstance(storage, CatgStorage):
                _fail(location, "Code 6/16 requires typed CatgStorage operands")
            if modern and (model.profile is not CatgProfile.GE_652_TF
                           or operation.storage_outlet_id is None or operation.label):
                _fail(location, "Nonempty graphical storage requires GE 6.52 T F and a directed storage edge",
                      unsupported=True)
            if operation.reach_id is not None or operation.subarea_id is not None or current != operation.node_id:
                _fail(location, "Storage requires the running hydrograph at its physical node and no reach/source operand")
            _identifier(storage.identifier, f"{location}.storage.identifier")
            if (storage.identifier in seen_storages or storage.identifier in nodes
                    or storage.identifier in reaches or storage.identifier in areas):
                _fail(location, f"Duplicate storage identifier {storage.identifier!r}")
            seen_storages.add(storage.identifier)
            storages.append(CatgStorageBinding(storage.identifier, operation.node_id, len(storages) + 1, ordinal,
                                               code, operation.storage_outlet_id))
            controls.append(OrderedControl(code, label=operation.label, storage=storage))
            if operation.storage_outlet_id is not None:
                current = operation.storage_outlet_id
            continue
        if code in TRANSFER_CODES:
            if modern and model.profile is not CatgProfile.GE_652_TF:
                _fail(location, "Nonempty graphical I/O requires GE 6.52 T F", unsupported=True)
            transfer = operation.transfer
            if not isinstance(transfer, CatgTransfer):
                _fail(location, "Expected a typed CatgTransfer")
            if operation.reach_id is not None or operation.subarea_id is not None or operation.label:
                _fail(location, "Transfer location and reach scope belong to its typed operand")
            definition = transfer.definition
            if area_free and (
                code != 9 or not isinstance(definition, CatgPrescribedAsset)
                or transfer.direction != 1 or transfer.reach_count or transfer.store_id
            ):
                _fail(location, "Area-free routing requires concentrated prescribed code-9 inflows", unsupported=True)
            if isinstance(definition, CatgStoredHydrograph):
                stored = stored_io.get(definition.native_id)
                if stored is None or definition.native_id in recovered_io:
                    _fail(location, "Unresolved or duplicate stored hydrograph recovery")
                if stored.diversion is not None and ordinal != recovery_ordinal:
                    _fail(location, "Diversion hydrograph must be recovered at its explicit branch position")
                recovered_io.add(definition.native_id)
            elif transfer.store_id:
                if transfer.store_id in stored_io:
                    _fail(location, "Duplicate stored hydrograph ID")
                stored_io[transfer.store_id] = transfer
            if current is None and (area_free or ordinal == recovery_ordinal):
                current = operation.node_id
                running_sources, running_reaches = set(), set()
            if current != operation.node_id:
                _fail(location, "Transfer requires the running hydrograph at the declared physical node")
            if transfer.identifier in transfer_ids:
                _fail(location, "Duplicate transfer identifier")
            transfer_ids.add(transfer.identifier)
            if transfer.reach_count:
                # Count only routed controls. A translated link consumes no routed ordinal.
                if route_ids is None:
                    route_ids = tuple(op.reach_id for op in model.operations if op.code in ROUTING_CODES)
                start = len(ordered_reaches)
                stop = None if transfer.reach_count == -1 else start + transfer.reach_count
                population = route_ids[start:stop]
                if not population or population != transfer.reach_ids:
                    _fail(location, "Distributed reach membership must equal the effective ordered reach population")
                if distributed_reaches.intersection(transfer.reach_ids):
                    _fail(location, "Distributed transfer reach populations overlap")
                distributed_reaches.update(transfer.reach_ids)
            if isinstance(definition, CatgPrescribedAsset):
                if definition.series_ordinal != len(prescribed_assets) + 1:
                    _fail(location, "Prescribed STM series must be consumed exactly once in native order")
                if prescribed_assets and (definition.filename, definition.sha256) != (
                    prescribed_assets[0].filename, prescribed_assets[0].sha256
                ):
                    _fail(location, "All prescribed series must bind the same explicit STM asset")
                prescribed_assets.append(definition)
            sites = transfer.reach_ids or (operation.node_id,)
            diagnostics = tuple((site, role) for site in sites
                                for role in ("downstream", "transfer")) if code == 19 else ()
            transfer_bindings.append(CatgTransferBinding(
                ordinal, operation.node_id, transfer, diagnostics,
                tuple(a.identifier for a in ordered_sources if a.identifier in running_sources),
            ))
            controls.append(OrderedControl(code, transfer=transfer))
            continue
        if code in ROUTING_CODES:
            reach = reaches.get(operation.reach_id or "")
            if reach is None or reach.identifier in seen_reaches or reach.upstream != operation.node_id:
                _fail(location, "Expected an unused reach starting at the operation's physical node")
            if code in (1, 11):
                if current is not None:
                    _fail(location, "Code 1 needs an empty running hydrograph; store the previous branch first")
            elif current != operation.node_id:
                _fail(location, f"Code {code} must route from the running node {current!r}")
            if code in (1, 2, 11, 12):
                if code == 2 and mode == 1 and modern and not annotated:
                    _fail(location, "Code 2 needs a characterised reach header", unsupported=True)
                area = areas.get(operation.subarea_id or "")
                if area is None or area.identifier in seen_sources or area.node_id != operation.node_id:
                    _fail(location, "Expected an unused subarea belonging to the operation's physical node")
                if code in (11, 12):
                    diagnostic_taps.extend((
                        CatgDiagnosticTap(ordinal, code, "source_upstream", operation.node_id,
                                          tuple(a.identifier for a in ordered_sources if a.identifier in running_sources), ()),
                        CatgDiagnosticTap(ordinal, code, "source_excess", operation.node_id, (area.identifier,), ()),
                    ))
                ordered_sources.append(area)
                seen_sources.add(area.identifier)
                running_sources.add(area.identifier)
            elif operation.subarea_id is not None:
                _fail(location, "Code 5 cannot introduce a source")
            if modern and operation.label:
                _fail(location, "GE 6.45 route labels cannot be encoded independently", unsupported=True)
            ordered_reaches.append(reach)
            seen_reaches.add(reach.identifier)
            running_reaches.add(reach.identifier)
            if code in (11, 12, 15):
                membership = tuple(a.identifier for a in ordered_sources if a.identifier in running_sources)
                diagnostic_taps.extend((
                    CatgDiagnosticTap(ordinal, code, "reach_downstream", reach.downstream, membership, (reach.identifier,)),
                    CatgDiagnosticTap(ordinal, code, "reach_upstream", reach.upstream, membership, (reach.identifier,)),
                ))
            try:
                slope_percent = (
                    native_slope_percent(reach.slope_m_per_m)
                    if reach.reach_type in (ReachType.UNLINED, ReachType.LINED) else None
                )
            except ValueError as exc:
                _fail(location, str(exc))
            control = OrderedControl(code, reach.length_km, operation.label,
                                     reach_type=reach.reach_type, slope_percent=slope_percent)
            controls.append(control)
            ordered_links.append((reach, control))
            current = reach.downstream
        else:
            if operation.subarea_id is not None or (operation.reach_id is not None
                                                    and (not modern or code not in TRANSLATION_CODES)):
                _fail(location, f"Code {code} cannot carry a reach or subarea reference")
            if current is None or current != operation.node_id:
                _fail(location, f"Code {code} requires the running hydrograph at the specified node")
            if code == 3:
                stack.append((operation.node_id, running_sources, running_reaches))
                current = None
                running_sources, running_reaches = set(), set()
            elif code in (4, 14):
                if not stack or stack[-1][0] != current:
                    _fail(location, "Code 4 must join the last stored hydrograph at the same physical node")
                _, stored_sources, stored_reaches = stack.pop()
                if stored_sources.intersection(running_sources):
                    _fail(location, "Confluence would count a source twice")
                if code == 14:
                    branches: tuple[tuple[Literal["confluence_running", "confluence_stored"], set[str], set[str]], ...] = (
                        ("confluence_running", running_sources, running_reaches),
                        ("confluence_stored", stored_sources, stored_reaches),
                    )
                    for role, source_set, reach_set in branches:
                        diagnostic_taps.append(CatgDiagnosticTap(
                            ordinal, 14, role, operation.node_id,
                            tuple(a.identifier for a in ordered_sources if a.identifier in source_set),
                            tuple(r.identifier for r in ordered_reaches if r.identifier in reach_set),
                        ))
                running_sources.update(stored_sources)
                running_reaches.update(stored_reaches)
            elif code in TRANSLATION_CODES:
                try:
                    shift = validate_translation_increments(operation.translation_increments)
                except ValueError as exc:
                    _fail(location, str(exc), unsupported=operation.translation_increments == 0
                          and type(operation.translation_increments) is int)
                translation_ordinal += 1
                after_node = operation.node_id
                link_id = None
                if modern:
                    link = _translation_link(model, graph, mode, operation, translation_ordinal, seen_reaches, location)
                    link_id = link.identifier
                    after_node = link.downstream
                    current = after_node
                    seen_reaches.add(link_id)
                    ordered_links.append((link, OrderedControl(code, translation_increments=shift)))
                if code == 18:
                    translation_outputs.extend((
                        CatgTranslationOutput(ordinal, translation_ordinal, after_node, "after", link_id),
                        CatgTranslationOutput(ordinal, translation_ordinal, operation.node_id, "before", link_id),
                    ))
            elif code in OUTPUT_CODES:
                if reserved_print(operation.physical_print):
                    _fail(location, "Print label cannot be a terminator or native comment")
                identifier = operation.node_id if operation.output_id is None else operation.output_id
                if identifier in output_ids:
                    _fail(location, f"Duplicate physical output ID {identifier!r}")
                if operation.physical_print and operation.physical_print in output_labels:
                    _fail(location, "Duplicate native print label")
                output_ids.add(identifier)
                if operation.physical_print:
                    output_labels.add(operation.physical_print)
                outputs.append(CatgOutput(
                    len(outputs) + 1, ordinal, operation.node_id, operation.physical_print,
                    graphical_print_flag(code) if modern else None, identifier, code,
                    tuple(a.identifier for a in ordered_sources if a.identifier in running_sources),
                    tuple(r.identifier for r in ordered_reaches if r.identifier in running_reaches),
                    operation.graphical_station_label,
                ))
            controls.append(OrderedControl(code, label=operation.label, physical_print=operation.physical_print,
                                           translation_increments=operation.translation_increments))
    if stack or current != outlet or not controls:
        _fail("operations", "Finish at the outlet with an empty native computation stack")
    if model.unprinted_outlet:
        if (len(outputs) != 1 or outputs[0].code != 7 or outputs[0].node_id == outlet
                or controls[-1].code not in (1, 2, 5)):
            _fail("operations", "Unprinted outlet requires one intermediate ordinary print and final routing to the terminal",
                  unsupported=True)
    elif controls[-1].code not in (7, "7.1"):
        _fail("operations", "Finish at the outlet with a terminal print and an empty native computation stack")
    if model.profile is CatgProfile.GE_652_TT and any(output.code == "7.1" for output in outputs) and (
        len(outputs) != 1
        or outputs[0].node_id != outlet or controls[-1].code != "7.1"
    ):
        _fail("operations", "GE 6.52 T T actual station authoring requires a single terminal actual gauge", unsupported=True)
    if stored_io.keys() != recovered_io:
        _fail("operations", "Every authored stored hydrograph must have exactly one explicit recovery")
    if running_sources != areas.keys():
        _fail("operations", "Final branch does not retain every original source exactly once")
    if seen_reaches != reaches.keys() or seen_sources != areas.keys():
        _fail("operations", f"Unconsumed reaches {sorted(set(reaches) - seen_reaches)} or "
              f"subareas {sorted(set(areas) - seen_sources)}")
    if controls[0].code == 11 and (len(outputs) != 1 or outputs[0].code != 7):
        _fail("operations", "Code 11 requires one ordinary terminal print in the evidenced profile", unsupported=True)
    return _OrderedPlan(
        tuple(controls), tuple(ordered_sources), tuple(ordered_reaches), tuple(ordered_links),
        tuple(outputs), tuple(translation_outputs), tuple(diagnostic_taps), tuple(storages), tuple(transfer_bindings),
    )


def _interstation_areas(
    model: CatgModel, graph: _PhysicalGraph, plan: _OrderedPlan,
) -> tuple[CatgInterstationArea, ...]:
    # A station partitions only the running physical branch, never every
    # source encountered so far. In particular, a stored branch at the same
    # node must not be allocated to the intermediate station.
    interstation_areas: list[CatgInterstationArea] = []
    if model.unprinted_outlet:
        interstation_areas.append(CatgInterstationArea(
            1, None, graph.outlet, tuple(area.identifier for area in plan.sources),
            tuple(reach.identifier for reach in plan.reaches),
        ))
    elif graph.areas:
        allocated_sources: set[str] = set()
        allocated_reaches: set[str] = set()
        for output in plan.outputs:
            if output.code == 7 and output is not plan.outputs[-1]:
                continue
            local_sources = tuple(identifier for identifier in output.source_ids if identifier not in allocated_sources)
            local_reaches = tuple(identifier for identifier in output.reach_ids if identifier not in allocated_reaches)
            if not local_sources or not local_reaches:
                _fail("operations", f"Station {output.output_id!r} has an empty local source or reach partition",
                      unsupported=True)
            interstation_areas.append(CatgInterstationArea(
                len(interstation_areas) + 1, output.output_id, output.node_id, local_sources, local_reaches,
            ))
            allocated_sources.update(local_sources)
            allocated_reaches.update(local_reaches)
        if allocated_sources != graph.areas.keys() or allocated_reaches != {reach.identifier for reach in plan.reaches}:
            _fail("operations", "Interstation partitions do not exhaust the physical graph")
    return tuple(interstation_areas)


def _drawing(
    model: CatgModel, graph: _PhysicalGraph, plan: _OrderedPlan, *, connected: bool = False,
) -> tuple[tuple[tuple[str, int], ...], tuple[OrderedNode, ...], tuple[OrderedReach, ...]]:
    """Number the native drawing after all controls and station partitions are known."""
    if model.profile is CatgProfile.GE_002:
        return (), (), ()
    annotated = model.profile.requires_annotated_controls
    nodes, outlet = graph.nodes, graph.outlet
    # The native source order is determined only by code 1/2. Other nodes
    # follow their routed upstream positions, with the outlet last.
    source_by_node = {area.node_id: area for area in plan.sources}
    print_codes = {output.node_id: output.code for output in plan.outputs}
    print_labels = {
        output.node_id: output.graphical_station_label if output.code == "7.1" else output.physical_label
        for output in plan.outputs
    }
    if len(print_codes) != len(plan.outputs):
        _fail("operations", "GE 6.45 supports at most one ordinary print per graphical node", unsupported=True)
    if annotated and any(output.node_id in source_by_node for output in plan.outputs):
        _fail("operations", "Annotated ordinary prints require non-source nodes", unsupported=True)
    if not annotated and len(plan.outputs) > 1 and any(
        output.node_id in source_by_node or output.physical_label != nodes[output.node_id].display_name
        for output in plan.outputs
    ):
        _fail("operations", "Multiple GE 6.45 prints require distinct named non-source nodes with matching labels",
              unsupported=True)
    # A storage consumes a node ordinal but never a reach ordinal.
    upstream_nodes = (
        (op.node_id for op in model.operations if op.code in (1, 2, 5, 6, 16))
        if plan.storages else (reach.upstream for reach, _ in plan.links)
    )
    # Original Traveller drawings interleave non-source junctions in routing order.
    node_ids = ((*upstream_nodes, outlet) if connected else
                (*source_by_node, *(node for node in upstream_nodes if node not in source_by_node), outlet))
    numbers = {identifier: i for i, identifier in enumerate(node_ids, 1)}
    node_ordinals = tuple(numbers.items())
    node_records = tuple(
        OrderedNode(
            numbers[node_id], nodes[node_id].display_name, cast(float, nodes[node_id].x),
            cast(float, nodes[node_id].y),
            numbers[graph.outgoing[node_id].downstream] if node_id != outlet else 0,
            node_id in source_by_node, node_id == outlet,
            source_by_node[node_id].area_km2 if node_id in source_by_node else Decimal(0),
            source_by_node[node_id].impervious_fraction if node_id in source_by_node else Decimal(0),
            graphical_print_flag(print_codes.get(node_id)),
            physical_print_label=print_labels.get(node_id) if annotated else None,
            raw_excess=source_by_node[node_id].raw_excess if node_id in source_by_node else False,
            terminal_excess=nodes[node_id].terminal_excess,
        )
        for node_id in node_ids
    )
    # Translated links retain inactive drawing metadata, but no routed ordinal.
    try:
        reach_records = tuple(
            OrderedReach(i, reach.display_name, numbers[reach.upstream], numbers[reach.downstream],
                         cast(float, reach.x), cast(float, reach.y), reach.length_km,
                         reach.reach_type,
                         native_slope_percent(reach.slope_m_per_m)
                         if reach.reach_type in (ReachType.UNLINED, ReachType.LINED) else None,
                         reach.additional_midpoints, control.translation_increments, control.code == 18)
            for i, (reach, control) in enumerate(plan.links, 1)
        )
    except ValueError as exc:
        _fail("drawing", str(exc))
    return node_ordinals, node_records, reach_records


def _encode(model: CatgModel, preview: CatgPreview, layout: _ConnectedLayout | None = None) -> str:
    """Run the ordered writer even for previews to catch native encoding failures."""
    modern = model.profile is not CatgProfile.GE_002
    try:
        # The widest existing graphical field is 33 columns. Isolate
        # encoding precision/traps from the application's Decimal context.
        with localcontext(Context(prec=33)):
            return render_ordered_catg(
                model.title, preview.controls,
                tuple(area.area_km2 for area in preview.sources),
                tuple(area.impervious_fraction for area in preview.sources),
                explicit_reach_types=modern and not model.profile.requires_annotated_controls, nodes=preview.nodes, reaches=preview.reaches,
                reach_header=preview.reach_header,
                impervious_table=preview.impervious_table, profile=model.profile,
                background_reference=model.background_reference,
                unprinted_outlet=model.unprinted_outlet,
                _transfer_rows=_transfer_rows(preview, model.transfer_drawings), _connected=layout,
            )
    except (ValueError, DecimalException, OverflowError) as exc:
        raise CatgValidationError(CatgDiagnostic("unsupported", "native encoding", str(exc))) from exc


def _prepare(model: CatgModel, *, connected_slopes: dict[str, float] | None = None) -> tuple[CatgPreview, str]:
    graph = _graph(model)
    mode, table = _reach_settings(model, graph)
    plan = _resolve_controls(model, graph, mode)
    partitions = _interstation_areas(model, graph, plan)
    node_ordinals, node_records, reach_records = _drawing(model, graph, plan, connected=connected_slopes is not None)
    layout = None
    if connected_slopes is not None:
        layout = _ConnectedLayout(
            dict(node_ordinals)[model.nodes[-1].identifier],
            tuple(connected_slopes.get(link.identifier, 0.0) for link, _ in plan.links),
        )
    preview = CatgPreview(
        model.profile, plan.controls, plan.sources,
        tuple((area.identifier, i) for i, area in enumerate(plan.sources, 1)),
        tuple((reach.identifier, i) for i, reach in enumerate(plan.reaches, 1)),
        node_ordinals, plan.outputs, node_records, reach_records,
        reach_header=mode, translation_outputs=plan.translations,
        interstation_areas=partitions, diagnostic_taps=plan.taps,
        impervious_table=table, storages=plan.storages, transfers=plan.transfers,
        unprinted_outlet_node_id=graph.outlet if model.unprinted_outlet else None,
        graphical_reach_ordinals=tuple((reach.identifier, i) for i, (reach, _) in enumerate(plan.links, 1))
        if model.profile is not CatgProfile.GE_002 else (),
    )
    return preview, _encode(model, preview, layout)


def _transfer_rows(
    preview: CatgPreview, drawings: tuple[CatgTransferDrawing, ...],
) -> tuple[GraphicalTransferFields, ...]:
    """Bind the three evidenced GE 6.52 T F layouts to the validated computation."""
    if not drawings and (not preview.transfers or preview.profile is CatgProfile.GE_002):
        return ()
    if preview.profile is not CatgProfile.GE_652_TF or not preview.transfers:
        raise ValueError("Transfer drawings require GE 6.52 T F and matching transfer operations")
    if preview.storages:
        raise ValueError("Combined graphical storage and transfers require separate evidence")
    if any(not isinstance(item, CatgTransferDrawing) for item in drawings):
        raise ValueError("Expected typed transfer drawings")
    by_id = {item.transfer_id: item for item in drawings}
    if len(by_id) != len(drawings) or set(by_id) != {b.transfer.identifier for b in preview.transfers}:
        raise ValueError("Require one drawing per transfer ID")
    # Graphical record one is the prescribed point. In the reversed case
    # the distributed formula runs first despite being graphical record two.
    signature = tuple(
        (by_id[b.transfer.identifier].graphical_ordinal, b.transfer.flag, b.transfer.direction)
        for b in preview.transfers
    )
    if signature not in (((1, 0, 1),), ((1, 0, 1), (2, 1, 0)), ((2, 1, 1), (1, 0, 0))):
        raise ValueError("Unsupported graphical transfer order or operands")
    codes = tuple(c.code for c in preview.controls)
    if (codes not in ((1, 19, 5, 5, 7), (1, 19, 19, 5, 5, 7), (1, 9, 19, 5, 5, 7))
            or preview.impervious_table != "none"
            or any(n.raw_excess or n.terminal_excess for n in preview.nodes)):
        raise ValueError("Graphical transfers require three serial natural reaches and one terminal print")
    numbers = dict(preview.node_ordinals)
    fields: list[GraphicalTransferFields] = []
    for binding in preview.transfers:
        ordinal = numbers[binding.node_id]
        node = preview.nodes[ordinal - 1]
        code = preview.controls[binding.control_ordinal - 1].code
        fields.append(transfer_graphic_fields(
            binding, by_id[binding.transfer.identifier], node_ordinal=ordinal,
            node_xy=(node.x, node.y), code=cast(Literal[9, 19], code),
        ))
    return tuple(fields)
