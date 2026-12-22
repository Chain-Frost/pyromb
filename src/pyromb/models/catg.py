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
from ._catg_rules import ROUTING_CODES, reserved_print, supported_code, valid_quantity
from .rorb import OrderedControl, OrderedNode, OrderedReach, render_ordered_catg


class CatgProfile(StrEnum):
    """Supported CATG file encodings."""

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


@dataclass(frozen=True, slots=True)
class CatgSubarea:
    """Stable source identity and membership at a physical node."""

    identifier: str
    node_id: str
    area_km2: Decimal
    impervious_fraction: Decimal


@dataclass(frozen=True, slots=True)
class CatgOperation:
    """One ordered native operation at a physical node, not a drawing position.

    Codes 1/2 introduce a source and route, 3/4 store/join, 5 routes,
    and 7 prints. Route operations reference a reach; 1/2 also reference a
    subarea. Print operations carry the separate physical print label.
    """

    code: int
    node_id: str
    reach_id: str | None = None
    subarea_id: str | None = None
    label: str = ""
    physical_print: str = ""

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
    def print_at(cls, node_id: str, physical_print: str) -> CatgOperation:
        """Request an ordinary named print (7)."""
        return cls(7, node_id, physical_print=physical_print)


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
    """One-based native print and logical control ordinals and physical ID."""

    ordinal: int
    control_ordinal: int
    node_id: str
    physical_label: str
    graphical_flag: int | None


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
        if not isinstance(node, CatgNode) or not all(isinstance(r, CatgReach) for r in (upstream, downstream)):
            _fail("insert", "Expected a CatgNode and two CatgReach segment records")
        original = next((reach for reach in self.reaches if reach.identifier == reach_id), None)
        if original is None:
            _fail("insert", f"Unknown reach {reach_id!r}")
        _identifier(node.identifier, "insert.node_id")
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
class _PhysicalGraph:
    """Indexed physical elements before the ordered computation is applied."""

    nodes: Mapping[str, CatgNode]
    reaches: Mapping[str, CatgReach]
    areas: Mapping[str, CatgSubarea]
    outgoing: Mapping[str, CatgReach]
    outlet: str


def _check_connectivity(
    nodes: Mapping[str, CatgNode], outgoing: Mapping[str, CatgReach], outlet: str,
) -> None:
    """Follow each path once using memoised outlet reachability."""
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


def _graph(model: CatgModel) -> _PhysicalGraph:
    if not isinstance(model.profile, CatgProfile):
        _fail("profile", f"Unsupported native profile {model.profile!r}; use GE_002 or GE_645", unsupported=True)
    if model.units != CatgUnits():
        _fail("units", "Use km, km2, m/m and impervious fraction; convert other units explicitly")
    _label(model.title, "title", required=True)
    if model.title.startswith(("#", "C #", "RORB_GE", "END RORB_GE", "C RORB_GE", "C END RORB_GE")):
        _fail("title", "Title resembles a reserved graphical record")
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
            _fail(location, "These profiles encode only natural reaches with slope 0", unsupported=True)
        if reach.upstream not in nodes or reach.downstream not in nodes:
            _fail(location, "Unknown physical endpoint ID")
        if reach.upstream == reach.downstream or reach.upstream == outlet or reach.upstream in outgoing:
            _fail(location, "Self-loop, outlet outflow or multiple outgoing reaches are not a directed tree")
        outgoing[reach.upstream] = reach
    _check_connectivity(nodes, outgoing, outlet)
    source_nodes: set[str] = set()
    for area in areas.values():
        location = f"subarea {area.identifier!r}"
        _identifier(area.node_id, f"{location}.node_id")
        _number(area.area_km2, f"{location}.area_km2", positive=True)
        _number(area.impervious_fraction, f"{location}.impervious_fraction")
        if area.impervious_fraction > 1:
            _fail(location, "Impervious fraction must be in [0, 1]")
        if area.node_id not in nodes or area.node_id == outlet or area.node_id in source_nodes:
            _fail(location, "Expected a unique non-outlet physical source node")
        source_nodes.add(area.node_id)
        if model.profile is CatgProfile.GE_002 and area.impervious_fraction != 0:
            _fail(location, "GE 002 headless profile cannot encode nonzero per-source FI", unsupported=True)
    if not areas or not reaches:
        _fail("graph", "Ordinary catchment requires a source and reach; area-free networks are not implemented",
              unsupported=True)
    return _PhysicalGraph(nodes, reaches, areas, outgoing, outlet)


def _validate_operation(graph: _PhysicalGraph, operation: CatgOperation, ordinal: int) -> None:
    """Check each operation immediately before executing its stack transition."""
    location = f"operation {ordinal}"
    if not isinstance(operation, CatgOperation):
        _fail(location, "Expected CatgOperation")
    code = operation.code
    if not supported_code(code):
        _fail(location, f"Unsupported native code {code!r}; advanced families require explicit encoding",
              unsupported=True)
    _identifier(operation.node_id, f"{location}.node_id")
    if operation.reach_id is not None:
        _identifier(operation.reach_id, f"{location}.reach_id")
    if operation.subarea_id is not None:
        _identifier(operation.subarea_id, f"{location}.subarea_id")
    if operation.node_id not in graph.nodes:
        _fail(location, f"Unknown node {operation.node_id!r}")
    _label(operation.label, f"{location}.label")
    _label(operation.physical_print, f"{location}.physical_print", required=code == 7)
    if code != 7 and operation.physical_print:
        _fail(location, "Only code 7 carries a physical print label")


@dataclass(frozen=True, slots=True)
class _OrderedPlan:
    """Resolved native order for the physical graph."""

    controls: tuple[OrderedControl, ...]
    sources: tuple[CatgSubarea, ...]
    reaches: tuple[CatgReach, ...]
    outputs: tuple[CatgOutput, ...]


def _resolve_controls(model: CatgModel, graph: _PhysicalGraph) -> _OrderedPlan:
    """Follow the native stack in computational order and bind physical identities."""
    reaches, areas, outlet = graph.reaches, graph.areas, graph.outlet
    modern = model.profile is CatgProfile.GE_645
    controls: list[OrderedControl] = []
    ordered_sources: list[CatgSubarea] = []
    ordered_reaches: list[CatgReach] = []
    seen_sources: set[str] = set()
    seen_reaches: set[str] = set()
    outputs: list[CatgOutput] = []
    output_nodes: set[str] = set()
    output_labels: set[str] = set()
    current: str | None = None
    stack: list[str] = []
    for ordinal, operation in enumerate(model.operations, 1):
        _validate_operation(graph, operation, ordinal)
        location = f"operation {ordinal}"
        code = operation.code
        if code in ROUTING_CODES:
            reach = reaches.get(operation.reach_id or "")
            if reach is None or reach.identifier in seen_reaches or reach.upstream != operation.node_id:
                _fail(location, "Expected an unused reach starting at the operation's physical node")
            if code == 1:
                if current is not None:
                    _fail(location, "Code 1 needs an empty running hydrograph; store the previous branch first")
            elif current != operation.node_id:
                _fail(location, f"Code {code} must route from the running node {current!r}")
            if code in (1, 2):
                if code == 2 and not modern:
                    _fail(location, "GE 002 does not encode code 2 in the existing ordered writer", unsupported=True)
                area = areas.get(operation.subarea_id or "")
                if area is None or area.identifier in seen_sources or area.node_id != operation.node_id:
                    _fail(location, "Expected an unused subarea belonging to the operation's physical node")
                ordered_sources.append(area)
                seen_sources.add(area.identifier)
            elif operation.subarea_id is not None:
                _fail(location, "Code 5 cannot introduce a source")
            if modern and operation.label:
                _fail(location, "GE 6.45 route labels cannot be encoded independently", unsupported=True)
            ordered_reaches.append(reach)
            seen_reaches.add(reach.identifier)
            controls.append(OrderedControl(code, reach.length_km, operation.label))
            current = reach.downstream
        else:
            if operation.reach_id is not None or operation.subarea_id is not None:
                _fail(location, f"Code {code} cannot carry a reach or subarea reference")
            if current is None or current != operation.node_id:
                _fail(location, f"Code {code} requires the running hydrograph at the specified node")
            if code == 3:
                stack.append(operation.node_id)
                current = None
            elif code == 4:
                if not stack or stack[-1] != current:
                    _fail(location, "Code 4 must join the last stored hydrograph at the same physical node")
                stack.pop()
            elif code == 7:
                if reserved_print(operation.physical_print):
                    _fail(location, "Print label cannot be a terminator or native comment")
                if modern and (ordinal != len(model.operations) or current != outlet):
                    _fail(location, "GE 6.45 initially supports only a terminal outlet print", unsupported=True)
                if operation.node_id in output_nodes or operation.physical_print in output_labels:
                    _fail(location, "Each print requires a distinct physical node and label")
                output_nodes.add(operation.node_id)
                output_labels.add(operation.physical_print)
                outputs.append(
                    CatgOutput(len(outputs) + 1, ordinal, operation.node_id, operation.physical_print,
                               70 if modern else None)
                )
            controls.append(OrderedControl(code, label=operation.label, physical_print=operation.physical_print))
    if stack or current != outlet or not controls or controls[-1].code != 7:
        _fail("operations", "Finish at the outlet with a terminal print and an empty native computation stack")
    if seen_reaches != reaches.keys() or seen_sources != areas.keys():
        _fail("operations", f"Unconsumed reaches {sorted(set(reaches) - seen_reaches)} or "
              f"subareas {sorted(set(areas) - seen_sources)}")
    return _OrderedPlan(tuple(controls), tuple(ordered_sources), tuple(ordered_reaches), tuple(outputs))


def _drawing(
    model: CatgModel, graph: _PhysicalGraph, plan: _OrderedPlan,
) -> tuple[tuple[tuple[str, int], ...], tuple[OrderedNode, ...], tuple[OrderedReach, ...]]:
    """Number the native drawing after all controls are known."""
    if model.profile is CatgProfile.GE_002:
        return (), (), ()
    nodes, outlet = graph.nodes, graph.outlet
    # The native source order is determined only by code 1/2. Other nodes
    # follow their routed upstream positions, with the outlet last.
    source_by_node = {area.node_id: area for area in plan.sources}
    node_ids = (*source_by_node, *(reach.upstream for reach in plan.reaches
                                  if reach.upstream not in source_by_node), outlet)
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
        )
        for node_id in node_ids
    )
    reach_records = tuple(
        OrderedReach(i, reach.display_name, numbers[reach.upstream], numbers[reach.downstream],
                     cast(float, reach.x), cast(float, reach.y), reach.length_km)
        for i, reach in enumerate(plan.reaches, 1)
    )
    if any(" " in item.name for item in (*node_records, *reach_records)):
        _fail("drawing", "Graphical names cannot contain whitespace")
    if len({node.name.casefold() for node in node_records}) != len(node_records):
        _fail("drawing", "Duplicate graphical node name")
    if len({reach.name.casefold() for reach in reach_records}) != len(reach_records):
        _fail("drawing", "Duplicate graphical reach name")
    # Reserve one leading space so adjacent numeric fields remain separate.
    for record in node_records:
        if record.area_km2.adjusted() >= 25 or len(format(record.area_km2, ".6f")) >= 33:
            _fail(f"node {record.identifier}", "Area exceeds native graphical field width", unsupported=True)
    for reach_record in reach_records:
        if reach_record.length_km.adjusted() >= 10 or len(format(reach_record.length_km, ".3f")) >= 15:
            _fail(f"reach {reach_record.identifier}", "Length exceeds native graphical field width",
                  unsupported=True)
    xs = [float(node.x) for node in node_records]
    ys = [float(node.y) for node in node_records]
    extent = max(max(xs) - min(xs), max(ys) - min(ys))
    if not math.isfinite(extent) or extent <= 0:
        _fail("drawing", "GE 6.45 requires a finite nondegenerate schematic extent")
    min_x, min_y = min(xs), min(ys)
    for record in (*node_records, *reach_records):
        width = 15 if isinstance(record, OrderedNode) else 16
        for value, origin in ((record.x, min_x), (record.y, min_y)):
            normalized = (value - origin) / extent * 90.0 + 2.5
            if not math.isfinite(normalized) or len(format(normalized, ".3f")) >= width:
                _fail("drawing", "Normalized schematic coordinate exceeds native field width",
                      unsupported=True)
    return node_ordinals, node_records, reach_records


def _encode(model: CatgModel, preview: CatgPreview) -> str:
    """Run the ordered writer even for previews to catch native encoding failures."""
    try:
        # The widest existing graphical field is 33 columns. Isolate
        # encoding precision/traps from the application's Decimal context.
        with localcontext(Context(prec=33)):
            return render_ordered_catg(
                model.title, preview.controls,
                tuple(area.area_km2 for area in preview.sources),
                tuple(area.impervious_fraction for area in preview.sources),
                explicit_reach_types=model.profile is CatgProfile.GE_645, nodes=preview.nodes, reaches=preview.reaches,
            )
    except (ValueError, DecimalException, OverflowError) as exc:
        raise CatgValidationError(CatgDiagnostic("unsupported", "native encoding", str(exc))) from exc


def _prepare(model: CatgModel) -> tuple[CatgPreview, str]:
    graph = _graph(model)
    plan = _resolve_controls(model, graph)
    node_ordinals, node_records, reach_records = _drawing(model, graph, plan)
    preview = CatgPreview(
        model.profile, plan.controls, plan.sources,
        tuple((area.identifier, i) for i, area in enumerate(plan.sources, 1)),
        tuple((reach.identifier, i) for i, reach in enumerate(plan.reaches, 1)),
        node_ordinals, plan.outputs, node_records, reach_records,
    )
    return preview, _encode(model, preview)
