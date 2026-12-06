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
from typing import Literal, NoReturn, TypeVar, cast

from ..core.attributes.reach import ReachType
from .output_selection import graphical_print_flag, validate_station_name
from .rorb import ImperviousTableMode, OrderedCode, OrderedControl, OrderedNode, OrderedReach, render_ordered_catg


class CatgProfile(StrEnum):
    """Bounded native encodings, not numerical-engine acceptance claims."""

    GE_002 = "002"
    GE_645 = "6.45"


@dataclass(frozen=True, slots=True)
class CatgUnits:
    """Explicit input-unit contract; there is no implicit conversion."""

    length: Literal["km"] = "km"
    area: Literal["km2"] = "km2"
    slope: Literal["m/m"] = "m/m"
    impervious: Literal["fraction"] = "fraction"


@dataclass(frozen=True, slots=True)
class CatgNode:
    """Physical node identity and independent schematic coordinates."""

    identifier: str
    display_name: str
    x: float | None = None
    y: float | None = None
    outlet: bool = False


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
    """

    code: OrderedCode
    node_id: str
    reach_id: str | None = None
    subarea_id: str | None = None
    label: str = ""
    physical_print: str = ""
    output_id: str | None = None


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


@dataclass(frozen=True, slots=True)
class CatgInterstationArea:
    """Local source/reach partition ending at an explicit physical output."""

    ordinal: int
    boundary_output_id: str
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
class CatgPreview:
    """Validated effective ordered records and stable-ID/native mappings.

    Ordinals are one-based. Graphical node IDs are absent for headless 002.
    Reach ordinals refer to routed reaches; source ordinals to the area table.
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
    interstation_areas: tuple[CatgInterstationArea, ...] = ()
    diagnostic_taps: tuple[CatgDiagnosticTap, ...] = ()
    impervious_table: ImperviousTableMode = "none"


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
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (positive and value == 0):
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
    impervious_table: CatgImperviousTable = CatgImperviousTable.PROFILE_DEFAULT

    def __post_init__(self) -> None:
        """Snapshot element sequences so derived drafts do not share mutable lists."""
        object.__setattr__(self, "nodes", tuple(self.nodes))
        object.__setattr__(self, "reaches", tuple(self.reaches))
        object.__setattr__(self, "subareas", tuple(self.subareas))
        object.__setattr__(self, "operations", tuple(self.operations))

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
        impervious_table: CatgImperviousTable | None = None,
    ) -> CatgModel:
        """Return a new draft, preserving every unspecified field and identity."""
        return replace(
            self,
            title=self.title if title is None else title,
            profile=self.profile if profile is None else profile,
            nodes=self.nodes if nodes is None else nodes,
            reaches=self.reaches if reaches is None else reaches,
            subareas=self.subareas if subareas is None else subareas,
            operations=self.operations if operations is None else operations,
            units=self.units if units is None else units,
            impervious_table=self.impervious_table if impervious_table is None else impervious_table,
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
        """
        self.preview()
        _identifier(reach_id, "insert.reach_id")
        if not isinstance(node, CatgNode) or not isinstance(upstream, CatgReach) or not isinstance(downstream, CatgReach):
            _fail("insert", "Expected a CatgNode and two CatgReach segment records")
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
            replace(self.operations[index], code="7.2", physical_print=native_label),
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
            replacements[index] = replace(operation, code=code, physical_print=label)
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

    def preview(self) -> CatgPreview:
        """Validate the complete graph, controls and actual renderer profile."""
        return _prepare(self)[0]

    def render(self) -> str:
        """Render through the existing ordered writer, never a second formatter."""
        return _prepare(self)[1]

    def export(self, path: str | Path, *, overwrite: bool = False) -> Path:
        """Write deterministic ASCII/LF bytes; exclusively create by default."""
        if type(overwrite) is not bool:
            _fail("export.overwrite", "Overwrite must be an explicit boolean")
        data = self.render().encode("ascii")
        destination = Path(path)
        with destination.open("wb" if overwrite else "xb") as stream:
            stream.write(data)
        return destination


def _graph(
    model: CatgModel,
) -> tuple[dict[str, CatgNode], dict[str, CatgReach], dict[str, CatgSubarea], dict[str, CatgReach], str]:
    if not isinstance(model.profile, CatgProfile):
        _fail("profile", f"Unsupported native profile {model.profile!r}; use GE_002 or GE_645", unsupported=True)
    if model.units != CatgUnits():
        _fail("units", "Use km, km2, m/m and impervious fraction; convert other units explicitly")
    if not isinstance(model.impervious_table, CatgImperviousTable):
        _fail("impervious_table", "Expected a CatgImperviousTable choice")
    if model.profile is CatgProfile.GE_002 and model.impervious_table is CatgImperviousTable.PER_SOURCE:
        _fail("impervious_table", "This headless implicit-natural profile cannot encode a per-source FI table",
              unsupported=True)
    _label(model.title, "title", required=True)
    nodes = _index(model.nodes, CatgNode, "nodes")
    reaches = _index(model.reaches, CatgReach, "reaches")
    areas = _index(model.subareas, CatgSubarea, "subareas")
    if set(nodes) & set(reaches):
        _fail("graph", "Node and reach IDs must be globally unique")
    for node in nodes.values():
        _xy(node.x, node.y, f"node {node.identifier!r}", required=model.profile is CatgProfile.GE_645)
        _label(node.display_name, f"node {node.identifier!r} display_name",
               required=model.profile is CatgProfile.GE_645)
        if type(node.outlet) is not bool:
            _fail(f"node {node.identifier!r}", "Outlet flag must be boolean")
    outlets = [node.identifier for node in nodes.values() if node.outlet]
    if len(outlets) != 1:
        _fail("graph", "Expected exactly one outlet node")
    outlet = outlets[0]
    outgoing: dict[str, CatgReach] = {}
    for reach in reaches.values():
        location = f"reach {reach.identifier!r}"
        _label(reach.display_name, location, required=model.profile is CatgProfile.GE_645)
        _identifier(reach.upstream, f"{location}.upstream")
        _identifier(reach.downstream, f"{location}.downstream")
        _xy(reach.x, reach.y, location, required=model.profile is CatgProfile.GE_645)
        _number(reach.length_km, f"{location}.length_km", positive=True)
        _number(reach.slope_m_per_m, f"{location}.slope_m_per_m")
        if reach.reach_type is not ReachType.NATURAL or reach.slope_m_per_m != 0:
            _fail(location, "Initial profiles encode only natural reaches with slope 0; see #9", unsupported=True)
        if reach.upstream not in nodes or reach.downstream not in nodes:
            _fail(location, "Unknown physical endpoint ID")
        if reach.upstream == reach.downstream or reach.upstream == outlet or reach.upstream in outgoing:
            _fail(location, "Self-loop, outlet outflow or multiple outgoing reaches are not a directed tree")
        outgoing[reach.upstream] = reach
    # Follow each path once using memoised outlet reachability; no recursion.
    complete = {outlet}
    for node_id in nodes:
        path: set[str] = set()
        current = node_id
        while current not in complete:
            if current in path:
                _fail("graph", f"Directed cycle at node {current!r}")
            path.add(current)
            if current not in outgoing:
                _fail("graph", f"Node {current!r} is disconnected from outlet {outlet!r}")
            current = outgoing[current].downstream
        complete.update(path)
    source_nodes: set[str] = set()
    for area in areas.values():
        location = f"subarea {area.identifier!r}"
        _identifier(area.node_id, f"{location}.node_id")
        _number(area.area_km2, f"{location}.area_km2", positive=True)
        _number(area.impervious_fraction, f"{location}.impervious_fraction")
        if area.impervious_fraction > 1:
            _fail(location, "Impervious fraction must be in [0, 1]")
        provenance = area.area_provenance
        if provenance is not None and (
            not isinstance(provenance, CatgAreaProvenance)
            or provenance.origin not in ("caller-supplied", "geometry-derived")
            or not isinstance(provenance.reference, str)
            or not provenance.reference.strip() and provenance.origin == "geometry-derived"
        ):
            _fail(location, "Area provenance requires a recognised origin and a nonempty geometry reference")
        if type(area.raw_excess) is not bool:
            _fail(location, "Raw excess selection must be boolean")
        if area.raw_excess:
            _fail(location, "Raw rainfall-excess CSV selection requires an annotated GE 6.52 profile (#16)",
                  unsupported=True)
        if model.impervious_table is CatgImperviousTable.NONE and area.impervious_fraction != 0:
            _fail(location, "Zero impervious table flag cannot discard nonzero per-source fractions")
        if area.node_id not in nodes or area.node_id == outlet or area.node_id in source_nodes:
            _fail(location, "Expected a unique non-outlet physical source node")
        source_nodes.add(area.node_id)
        if model.profile is CatgProfile.GE_002 and area.impervious_fraction != 0:
            _fail(location, "GE 002 headless profile cannot encode nonzero per-source FI", unsupported=True)
    if not areas or not reaches:
        _fail("graph", "Ordinary catchment requires a source and reach; area-free networks are not implemented",
              unsupported=True)
    return nodes, reaches, areas, outgoing, outlet


def _prepare(model: CatgModel) -> tuple[CatgPreview, str]:
    nodes, reaches, areas, outgoing, outlet = _graph(model)
    modern = model.profile is CatgProfile.GE_645
    controls: list[OrderedControl] = []
    ordered_sources: list[CatgSubarea] = []
    ordered_reaches: list[CatgReach] = []
    seen_sources: set[str] = set()
    seen_reaches: set[str] = set()
    outputs: list[CatgOutput] = []
    current: str | None = None
    stack: list[tuple[str, set[str], set[str]]] = []
    running_sources: set[str] = set()
    running_reaches: set[str] = set()
    output_ids: set[str] = set()
    output_labels: set[str] = set()
    diagnostic_taps: list[CatgDiagnosticTap] = []
    for ordinal, operation in enumerate(model.operations, 1):
        location = f"operation {ordinal}"
        if not isinstance(operation, CatgOperation):
            _fail(location, "Expected CatgOperation")
        code = operation.code
        if not (type(code) is int and code in (1, 2, 3, 4, 5, 7, 11, 12, 14, 15)
                or type(code) is str and code in ("7.1", "7.2")):
            _fail(location, f"Unsupported native code {code!r}; advanced families require explicit encoding",
                  unsupported=True)
        if modern and code in (11, 12, 14, 15, "7.1", "7.2"):
            _fail(location, f"Unsupported native code {code!r} for this graphical profile", unsupported=True)
        if code == 11 and ordinal != 1:
            _fail(location, "Code 11 is characterised only as the first source", unsupported=True)
        is_output = code in (7, "7.1", "7.2")
        _identifier(operation.node_id, f"{location}.node_id")
        if operation.reach_id is not None:
            _identifier(operation.reach_id, f"{location}.reach_id")
        if operation.subarea_id is not None:
            _identifier(operation.subarea_id, f"{location}.subarea_id")
        if operation.node_id not in nodes:
            _fail(location, f"Unknown node {operation.node_id!r}")
        _label(operation.label, f"{location}.label")
        _label(operation.physical_print, f"{location}.physical_print", required=code in (7, "7.2"))
        if code not in (7, "7.2") and operation.physical_print:
            _fail(location, "Only code 7 or 7.2 carries a physical CATG print label; 7.1 names belong to STM")
        if operation.output_id is not None:
            _identifier(operation.output_id, f"{location}.output_id")
            if not is_output:
                _fail(location, "Only station/ordinary print operations carry an output ID")
        if code in (1, 2, 5, 11, 12, 15):
            reach = reaches.get(operation.reach_id or "")
            if reach is None or reach.identifier in seen_reaches or reach.upstream != operation.node_id:
                _fail(location, "Expected an unused reach starting at the operation's physical node")
            if code in (1, 11):
                if current is not None:
                    _fail(location, "Code 1 needs an empty running hydrograph; store the previous branch first")
            elif current != operation.node_id:
                _fail(location, f"Code {code} must route from the running node {current!r}")
            if code in (1, 2, 11, 12):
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
            controls.append(OrderedControl(code, reach.length_km, operation.label))
            current = reach.downstream
        else:
            if operation.reach_id is not None or operation.subarea_id is not None:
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
                if code == 14:
                    for role, source_set, reach_set in (
                        ("confluence_running", running_sources, running_reaches),
                        ("confluence_stored", stored_sources, stored_reaches),
                    ):
                        diagnostic_taps.append(CatgDiagnosticTap(
                            ordinal, 14, role, operation.node_id,
                            tuple(a.identifier for a in ordered_sources if a.identifier in source_set),
                            tuple(r.identifier for r in ordered_reaches if r.identifier in reach_set),
                        ))
                running_sources.update(stored_sources)
                running_reaches.update(stored_reaches)
            elif is_output:
                if operation.physical_print in ("0", "C") or operation.physical_print.startswith(("C ", "C\t")):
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
                ))
            controls.append(OrderedControl(code, label=operation.label, physical_print=operation.physical_print))
    if stack or current != outlet or not controls or controls[-1].code not in (7, "7.1"):
        _fail("operations", "Finish at the outlet with a terminal print and an empty native computation stack")
    if seen_reaches != set(reaches) or seen_sources != set(areas):
        _fail("operations", f"Unconsumed reaches {sorted(set(reaches) - seen_reaches)} or "
              f"subareas {sorted(set(areas) - seen_sources)}")
    if controls[0].code == 11 and (len(outputs) != 1 or outputs[0].code != 7):
        _fail("operations", "Code 11 requires one ordinary terminal print in the evidenced profile", unsupported=True)
    # A station partitions only the running physical branch, never every
    # source encountered so far. In particular, a stored branch at the same
    # node must not be allocated to the intermediate station.
    interstation_areas: list[CatgInterstationArea] = []
    allocated_sources: set[str] = set()
    allocated_reaches: set[str] = set()
    for output in outputs:
        if output.code == 7 and output is not outputs[-1]:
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
    if allocated_sources != seen_sources or allocated_reaches != seen_reaches:
        _fail("operations", "Interstation partitions do not exhaust the physical graph")
    node_records: tuple[OrderedNode, ...] = ()
    reach_records: tuple[OrderedReach, ...] = ()
    node_ordinals: tuple[tuple[str, int], ...] = ()
    if modern:
        # The native source order is determined only by code 1/2. Other nodes
        # follow their routed upstream positions, with the outlet last.
        source_by_node = {area.node_id: area for area in ordered_sources}
        print_nodes = {output.node_id for output in outputs}
        if len(print_nodes) != len(outputs):
            _fail("operations", "GE 6.45 supports at most one ordinary print per graphical node", unsupported=True)
        if len(outputs) > 1 and any(
            output.node_id in source_by_node or output.physical_label != nodes[output.node_id].display_name
            for output in outputs
        ):
            _fail("operations", "Multiple GE 6.45 prints require distinct named non-source nodes with matching labels",
                  unsupported=True)
        node_ids = (*source_by_node, *(reach.upstream for reach in ordered_reaches
                                      if reach.upstream not in source_by_node), outlet)
        numbers = {identifier: i for i, identifier in enumerate(node_ids, 1)}
        node_ordinals = tuple(numbers.items())
        node_records = tuple(
            OrderedNode(
                numbers[node_id], nodes[node_id].display_name, cast(float, nodes[node_id].x),
                cast(float, nodes[node_id].y),
                numbers[outgoing[node_id].downstream] if node_id != outlet else 0,
                node_id in source_by_node, node_id == outlet,
                source_by_node[node_id].area_km2 if node_id in source_by_node else Decimal(0),
                source_by_node[node_id].impervious_fraction if node_id in source_by_node else Decimal(0),
                70 if node_id in print_nodes else 0,
            )
            for node_id in node_ids
        )
        reach_records = tuple(
            OrderedReach(i, reach.display_name, numbers[reach.upstream], numbers[reach.downstream],
                         cast(float, reach.x), cast(float, reach.y), reach.length_km)
            for i, reach in enumerate(ordered_reaches, 1)
        )
        # Transitional guards for the existing fixed-width writer; #16 owns
        # moving these to the common checked graphical formatting path.
        for record in node_records:
            if record.area_km2.adjusted() > 25 or len(format(record.area_km2, ".6f")) > 33:
                _fail(f"node {record.identifier}", "Area exceeds native graphical field width", unsupported=True)
        for reach_record in reach_records:
            if reach_record.length_km.adjusted() > 10 or len(format(reach_record.length_km, ".3f")) > 15:
                _fail(f"reach {reach_record.identifier}", "Length exceeds native graphical field width",
                      unsupported=True)
        xs = [node.x for node in node_records]
        ys = [node.y for node in node_records]
        extent = max(max(xs) - min(xs), max(ys) - min(ys))
        if not math.isfinite(extent) or extent <= 0:
            _fail("drawing", "GE 6.45 requires a finite nondegenerate schematic extent")
        for record in (*node_records, *reach_records):
            for value, origin in ((record.x, min(xs)), (record.y, min(ys))):
                normalized = (value - origin) / extent * 90.0 + 2.5
                if not math.isfinite(normalized) or len(format(normalized, ".3f")) > 15:
                    _fail("drawing", "Normalized schematic coordinate exceeds native field width",
                          unsupported=True)
    table: ImperviousTableMode = (
        "per-source" if model.impervious_table is CatgImperviousTable.PER_SOURCE
        or (model.impervious_table is CatgImperviousTable.PROFILE_DEFAULT and modern) else "none"
    )
    preview = CatgPreview(
        model.profile, tuple(controls), tuple(ordered_sources),
        tuple((area.identifier, i) for i, area in enumerate(ordered_sources, 1)),
        tuple((reach.identifier, i) for i, reach in enumerate(ordered_reaches, 1)),
        node_ordinals, tuple(outputs), node_records, reach_records,
        tuple(interstation_areas), tuple(diagnostic_taps), table,
    )
    try:
        # The widest existing graphical field is 33 columns. Isolate
        # encoding precision/traps from the application's Decimal context.
        with localcontext(Context(prec=33)):
            result = render_ordered_catg(
                model.title, preview.controls,
                tuple(area.area_km2 for area in preview.sources),
                tuple(area.impervious_fraction for area in preview.sources),
                explicit_reach_types=modern, nodes=preview.nodes, reaches=preview.reaches,
                impervious_table=preview.impervious_table,
            )
    except (ValueError, DecimalException, OverflowError) as exc:
        raise CatgValidationError(CatgDiagnostic("unsupported", "native encoding", str(exc))) from exc
    return preview, result
