"""Typed, geometry-independent authoring for the existing ordered CATG writer.

Stable application identities and explicit computational order are authoritative.
The schematic is display-only; this module does not infer hydraulics from XY.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from decimal import MAX_EMAX, MIN_EMIN, Context, Decimal, DecimalException, Inexact, localcontext
from enum import StrEnum
from pathlib import Path
from typing import Literal, NoReturn, TypeVar, cast

from ..core.attributes.reach import ReachType
from .rorb import (
    OrderedControl, OrderedNode, OrderedReach, native_slope_percent,
    render_ordered_catg, validate_translation_increments,
)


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
    translation: Literal["increments"] = "increments"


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
    7 prints, and 8/18 translate the running hydrograph by signed calculation
    increments (18 emits after/before diagnostic taps). Headless shifts
    reference a node only; a graphical shift explicitly references the link
    it replaces. Route operations reference a reach; 1/2 also reference a
    subarea. Print operations carry the separate physical print label.
    """

    code: int
    node_id: str
    reach_id: str | None = None
    subarea_id: str | None = None
    label: str = ""
    physical_print: str = ""
    translation_increments: int | None = None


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
class CatgPreview:
    """Validated effective ordered records and stable-ID/native mappings.

    Ordinals are one-based. Graphical node IDs are absent for headless 002.
    Reach ordinals refer only to computationally routed reaches; graphical
    reach ordinals include translated links. Source ordinals refer to the area table.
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
    # None preserves the historical defaults: 002 -> 1, 6.45 -> 0.
    reach_header: int | None = None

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
        reach_header: int | None = None,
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
            reach_header=self.reach_header if reach_header is None else reach_header,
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
        if any(operation.reach_id == reach_id and operation.code in (8, 18)
               for operation in self.operations):
            _fail("insert", "A translated link must be edited explicitly, not split as a routed reach",
                  unsupported=True)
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
        _fail("units", "Use km, km2, m/m, impervious fraction and calculation increments; convert other units explicitly")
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
        if not isinstance(reach.reach_type, ReachType):
            _fail(location, "Unknown ordinary reach type; use ReachType")
        if reach.reach_type in (ReachType.NATURAL, ReachType.DROWNED) and reach.slope_m_per_m != 0:
            _fail(location, "Native natural reaches and drowned reaches have no slope operand; supply zero",
                  unsupported=True)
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
    mode = (0 if modern else 1) if model.reach_header is None else model.reach_header
    if type(mode) is not int or mode not in (0, 1, 2, 3, 4):
        _fail("reach_header", "Use 0 (mixed) or a homogeneous reach type 1–4")
    if mode and any(reach.reach_type.value != mode for reach in reaches.values()):
        _fail("reach_header", "Homogeneous reach header disagrees with a physical reach type")
    if mode != 0 and any(area.impervious_fraction != 0 for area in areas.values()):
        _fail("reach_header", "Homogeneous headers do not yet admit per-source FI tables", unsupported=True)
    controls: list[OrderedControl] = []
    ordered_sources: list[CatgSubarea] = []
    ordered_reaches: list[CatgReach] = []
    ordered_links: list[tuple[CatgReach, OrderedControl]] = []
    seen_sources: set[str] = set()
    seen_reaches: set[str] = set()
    outputs: list[CatgOutput] = []
    translation_outputs: list[CatgTranslationOutput] = []
    translation_ordinal = 0
    current: str | None = None
    stack: list[str] = []
    for ordinal, operation in enumerate(model.operations, 1):
        location = f"operation {ordinal}"
        if not isinstance(operation, CatgOperation):
            _fail(location, "Expected CatgOperation")
        code = operation.code
        if type(code) is not int or code not in (1, 2, 3, 4, 5, 7, 8, 18):
            _fail(location, f"Unsupported native code {code!r}; advanced families require explicit encoding",
                  unsupported=True)
        _identifier(operation.node_id, f"{location}.node_id")
        if operation.reach_id is not None:
            _identifier(operation.reach_id, f"{location}.reach_id")
        if operation.subarea_id is not None:
            _identifier(operation.subarea_id, f"{location}.subarea_id")
        if operation.node_id not in nodes:
            _fail(location, f"Unknown node {operation.node_id!r}")
        _label(operation.label, f"{location}.label")
        _label(operation.physical_print, f"{location}.physical_print", required=code == 7)
        if code != 7 and operation.physical_print:
            _fail(location, "Only code 7 carries a physical print label")
        if code not in (8, 18) and operation.translation_increments is not None:
            _fail(location, "Only codes 8/18 carry translation increments")
        if code in (1, 2, 5):
            reach = reaches.get(operation.reach_id or "")
            if reach is None or reach.identifier in seen_reaches or reach.upstream != operation.node_id:
                _fail(location, "Expected an unused reach starting at the operation's physical node")
            if code == 1:
                if current is not None:
                    _fail(location, "Code 1 needs an empty running hydrograph; store the previous branch first")
            elif current != operation.node_id:
                _fail(location, f"Code {code} must route from the running node {current!r}")
            if code in (1, 2):
                if code == 2 and mode == 1 and (modern or model.reach_header is None):
                    _fail(location, "Code 2 needs a characterised reach header", unsupported=True)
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
                                                    and (not modern or code not in (8, 18))):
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
            elif code in (8, 18):
                try:
                    shift = validate_translation_increments(operation.translation_increments)
                except ValueError as exc:
                    _fail(location, str(exc), unsupported=operation.translation_increments == 0
                          and type(operation.translation_increments) is int)
                translation_ordinal += 1
                after_node = operation.node_id
                link_id = None
                if modern:
                    # GE 6.52 native save/reopen evidence: replace a link's
                    # routing control, not add a shift at an arbitrary node.
                    # The GE 6.45 input envelope is a bounded editor candidate;
                    # the pinned reader does not admit its translation flags.
                    if operation.reach_id is None:
                        _fail(location, "Graphical translation requires an explicit replaced link",
                              unsupported=True)
                    if (mode != 0 or len(areas) != 1 or translation_ordinal != 1
                            or any(isinstance(op, CatgOperation) and op.code in (2, 3, 4)
                                   for op in model.operations)):
                        _fail(location, "Graphical translation is bounded to one link in a mixed single-source serial tree",
                              unsupported=True)
                    if operation.label:
                        _fail(location, "Graphical translation has no characterised independent annotation",
                              unsupported=True)
                    link = reaches.get(operation.reach_id)
                    if (link is None or link.identifier in seen_reaches
                            or link.upstream != operation.node_id):
                        _fail(location, "Expected an unused graphical translation link starting at the running node")
                    if link.downstream == outlet:
                        _fail(location, "Graphical translation of the terminal link is unqualified", unsupported=True)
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
            elif code == 7:
                if operation.physical_print in ("0", "C") or operation.physical_print.startswith("C "):
                    _fail(location, "Print label cannot be a terminator or native comment")
                if modern and (ordinal != len(model.operations) or current != outlet):
                    _fail(location, "GE 6.45 initially supports only a terminal outlet print", unsupported=True)
                outputs.append(
                    CatgOutput(len(outputs) + 1, ordinal, operation.node_id, operation.physical_print,
                               70 if modern else None)
                )
            controls.append(OrderedControl(code, label=operation.label, physical_print=operation.physical_print,
                                           translation_increments=operation.translation_increments))
    if stack or current != outlet or not controls or controls[-1].code != 7:
        _fail("operations", "Finish at the outlet with a terminal print and an empty native computation stack")
    if seen_reaches != set(reaches) or seen_sources != set(areas):
        _fail("operations", f"Unconsumed reaches {sorted(set(reaches) - seen_reaches)} or "
              f"subareas {sorted(set(areas) - seen_sources)}")
    node_records: tuple[OrderedNode, ...] = ()
    reach_records: tuple[OrderedReach, ...] = ()
    node_ordinals: tuple[tuple[str, int], ...] = ()
    if modern:
        # The native source order is determined only by code 1/2. Other nodes
        # follow their routed upstream positions, with the outlet last.
        source_by_node = {area.node_id: area for area in ordered_sources}
        node_ids = (*source_by_node, *(reach.upstream for reach, _ in ordered_links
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
            )
            for node_id in node_ids
        )
        # Translation links retain inactive drawing metadata but do not
        # acquire a computational reach ordinal or routing operands.
        try:
            reach_records = tuple(
                OrderedReach(i, reach.display_name, numbers[reach.upstream], numbers[reach.downstream],
                             cast(float, reach.x), cast(float, reach.y), reach.length_km,
                             reach.reach_type,
                             native_slope_percent(reach.slope_m_per_m)
                             if reach.reach_type in (ReachType.UNLINED, ReachType.LINED) else None,
                             control.translation_increments, control.code == 18)
                for i, (reach, control) in enumerate(ordered_links, 1)
            )
        except ValueError as exc:
            _fail("drawing", str(exc))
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
    preview = CatgPreview(
        model.profile, tuple(controls), tuple(ordered_sources),
        tuple((area.identifier, i) for i, area in enumerate(ordered_sources, 1)),
        tuple((reach.identifier, i) for i, reach in enumerate(ordered_reaches, 1)),
        node_ordinals, tuple(outputs), node_records, reach_records, mode, tuple(translation_outputs),
        tuple((reach.identifier, i) for i, (reach, _) in enumerate(ordered_links, 1)) if modern else (),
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
                reach_header=model.reach_header,
            )
    except (ValueError, DecimalException, OverflowError) as exc:
        raise CatgValidationError(CatgDiagnostic("unsupported", "native encoding", str(exc))) from exc
    return preview, result
