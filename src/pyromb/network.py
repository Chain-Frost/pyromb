"""Read-only physical connectivity queries and diagnostics for catchment drafts."""

from __future__ import annotations

import csv
import io
import json
import math
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from decimal import Context, Decimal, localcontext
from graphlib import TopologicalSorter
from itertools import pairwise
from typing import Literal

from .core.attributes.basin import Basin
from .core.attributes.confluence import Confluence
from .core.attributes.reach import Reach, ReachType
from .core.catchment import Catchment, _coordinate
from .core.gis._spatial import EnvelopeIndex
from .models.catg import CatgInterstationArea, CatgModel, CatgSubarea, CatgValidationError

XY = tuple[float, float]
Graph = dict[str, list[str]]


@dataclass(frozen=True, slots=True)
class NodeView:
    """Stable identity and optional original drawing position."""

    identifier: str
    xy: XY | None
    outlet: bool = False


@dataclass(frozen=True, slots=True)
class Edge:
    """Physical link. Unresolved legacy links retain digitised coordinates."""

    identifier: str
    upstream: str | None
    downstream: str | None
    points: tuple[XY, ...] = ()
    kind: Literal["reach", "storage"] = "reach"
    length_km: Decimal | None = None
    slope_m_per_m: Decimal | None = None
    reach_type: str = "natural"


@dataclass(frozen=True, slots=True)
class Finding:
    """Independent issue with stable references and optional XY evidence."""

    code: str
    severity: Literal["error", "warning", "info"]
    message: str
    node_ids: tuple[str, ...] = ()
    reach_ids: tuple[str, ...] = ()
    points: tuple[XY, ...] = ()
    tolerance: float | None = None


def _visit(graph: Graph, origin: str) -> set[str]:
    if origin not in graph:
        raise KeyError(origin)
    pending = [origin]
    seen = {origin}
    while pending:
        for neighbour in graph[pending.pop()]:
            if neighbour not in seen:
                pending.append(neighbour)
                seen.add(neighbour)
    return seen


def _components(graph: Graph) -> Iterator[tuple[str, ...]]:
    seen: set[str] = set()
    for node in graph:
        if node not in seen:
            group = _visit(graph, node)
            seen.update(group)
            yield tuple(sorted(group))


def _cycles(graph: Graph, reverse: Graph) -> Iterator[tuple[str, ...]]:
    """Find cyclic strongly connected components using iterative Kosaraju passes."""
    seen: set[str] = set()
    order: list[str] = []
    for start in graph:
        if start in seen:
            continue
        seen.add(start)
        stack = [(start, iter(graph[start]))]
        while stack:
            node, neighbours = stack[-1]
            child = next(neighbours, None)
            if child is None:
                order.append(node)
                stack.pop()
            elif child not in seen:
                seen.add(child)
                stack.append((child, iter(graph[child])))
    seen.clear()
    for start in reversed(order):
        if start in seen:
            continue
        pending = [start]
        seen.add(start)
        group = []
        while pending:
            node = pending.pop()
            group.append(node)
            for child in reverse[node]:
                if child not in seen:
                    seen.add(child)
                    pending.append(child)
        if len(group) > 1 or start in graph[start]:
            yield tuple(sorted(group))


@dataclass(frozen=True, slots=True)
class Network:
    """Physical membership snapshot. No transfer volumes or runoff allocations."""

    nodes: tuple[NodeView, ...]
    edges: tuple[Edge, ...]
    diagnostics: tuple[Finding, ...] = ()
    subareas: tuple[CatgSubarea, ...] = ()
    interstation_areas: tuple[CatgInterstationArea, ...] = ()
    storages: tuple[tuple[str, str], ...] = ()

    def _graph(self, *, reverse: bool = False, both: bool = False) -> Graph:
        graph: Graph = {node.identifier: [] for node in self.nodes}
        for edge in self.edges:
            a, b = edge.upstream, edge.downstream
            if a is not None and b is not None and a in graph and b in graph:
                if not reverse:
                    graph[a].append(b)
                if reverse or both:
                    graph[b].append(a)
        return graph

    def _require_valid(self) -> None:
        if any(item.severity == "error" for item in self.diagnostics):
            raise ValueError("Resolve network errors before querying physical membership")

    def upstream_nodes(self, node_id: str) -> tuple[str, ...]:
        """Return unique upstream nodes in input order, excluding the query node."""
        self._require_valid()
        ids = _visit(self._graph(reverse=True), node_id) - {node_id}
        return tuple(n.identifier for n in self.nodes if n.identifier in ids)

    def downstream_nodes(self, node_id: str) -> tuple[str, ...]:
        """Return all downstream nodes across every branch, in input order."""
        self._require_valid()
        ids = _visit(self._graph(), node_id) - {node_id}
        return tuple(n.identifier for n in self.nodes if n.identifier in ids)

    def upstream_reaches(self, node_id: str) -> tuple[str, ...]:
        """Return reaches leading to this node, excluding storage links."""
        ids = {*self.upstream_nodes(node_id), node_id}
        return tuple(e.identifier for e in self.edges if e.kind == "reach" and e.downstream in ids)

    def upstream_storages(self, node_id: str) -> tuple[str, ...]:
        """Return storage identifiers at upstream nodes in control order."""
        ids = set(self.upstream_nodes(node_id))
        return tuple(key for key, node in self.storages if node in ids)

    def contributing_subareas(self, node_id: str) -> tuple[str, ...]:
        """Return physical sources once each, including the current node."""
        ids = {*self.upstream_nodes(node_id), node_id}
        return tuple(s.identifier for s in self.subareas if s.node_id in ids)

    def contributing_area_km2(self, node_id: str) -> Decimal:
        """Sum unique physical areas. Never apportion by flow."""
        sources = set(self.contributing_subareas(node_id))
        with localcontext(Context(prec=34)):
            return sum((s.area_km2 for s in self.subareas if s.identifier in sources), Decimal(0))

    def impervious_fraction(self, node_id: str) -> Decimal | None:
        """Return area-weighted impervious fraction or None for zero area."""
        sources = set(self.contributing_subareas(node_id))
        total = self.contributing_area_km2(node_id)
        if not total:
            return None
        with localcontext(Context(prec=34)):
            return (
                sum((s.area_km2 * s.impervious_fraction for s in self.subareas if s.identifier in sources), Decimal(0))
                / total
            )

    def paths_to_outlet(self, node_id: str) -> Iterator[tuple[Edge, ...]]:
        """Yield link paths in input order, preserving parallel diversions."""
        self._require_valid()
        outgoing: dict[str, list[Edge]] = {n.identifier: [] for n in self.nodes}
        for edge in self.edges:
            if edge.upstream is not None:
                outgoing[edge.upstream].append(edge)
        outlets = {n.identifier for n in self.nodes if n.outlet}
        pending: list[tuple[str, tuple[Edge, ...]]] = [(node_id, ())]
        while pending:
            node, path = pending.pop()
            if node in outlets:
                yield path
            for edge in reversed(outgoing[node]):
                if edge.downstream is None or edge in path:
                    raise ValueError("Unresolved link or cycle")
                pending.append((edge.downstream, (*path, edge)))

    def cumulative_length_km(self, node_id: str) -> Decimal | None:
        """Sum each unique upstream reach once, excluding storage links."""
        ids = set(self.upstream_reaches(node_id))
        with localcontext(Context(prec=34)):
            total = Decimal(0)
            for edge in self.edges:
                if edge.kind == "reach" and edge.identifier in ids:
                    if edge.length_km is None:
                        return None
                    total += edge.length_km
            return total

    def longest_path_km(self, node_id: str) -> Decimal | None:
        """Maximum summed upstream reach length. Storages add no reach distance."""
        ids = {*self.upstream_nodes(node_id), node_id}
        incoming: dict[str, list[Edge]] = {key: [] for key in ids}
        for edge in self.edges:
            if edge.downstream in ids and edge.kind == "reach" and edge.length_km is None:
                return None
            if edge.downstream is not None and edge.downstream in ids:
                incoming[edge.downstream].append(edge)
        order = TopologicalSorter(
            {key: [e.upstream for e in links if e.upstream is not None] for key, links in incoming.items()}
        )
        distances: dict[str, Decimal] = {}
        with localcontext(Context(prec=34)):
            for key in order.static_order():
                distances[key] = max(
                    (
                        distances[e.upstream] + (e.length_km or Decimal(0))
                        for e in incoming[key]
                        if e.upstream is not None
                    ),
                    default=Decimal(0),
                )
        return distances[node_id]

    def connected_components(self) -> tuple[tuple[str, ...], ...]:
        """Return weak components including isolated nodes."""
        return tuple(_components(self._graph(both=True)))

    def find_cycles(self) -> tuple[tuple[str, ...], ...]:
        """Return cyclic directed components, not one row per simple cycle."""
        return tuple(_cycles(self._graph(), self._graph(reverse=True)))

    def to_csv(self) -> str:
        """Return an input-ordered schedule. Empty fields are unavailable."""
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("identifier", "kind", "upstream", "downstream", "length_km", "slope_m_per_m", "reach_type"))
        for e in self.edges:
            writer.writerow(
                (e.identifier, e.kind, e.upstream, e.downstream, e.length_km, e.slope_m_per_m, e.reach_type)
            )
        return stream.getvalue()

    def to_json(self) -> str:
        """Serialise diagnostics and graph, preserving Decimal values as strings."""
        return json.dumps(asdict(self), default=str, allow_nan=False, sort_keys=True)


def _identity_checks(nodes: Sequence[NodeView], edges: Sequence[Edge]) -> Iterator[Finding]:
    counts = Counter(n.identifier for n in nodes)
    counts.update(e.identifier for e in edges if e.kind == "reach")
    for key, count in counts.items():
        if not key or count > 1:
            yield Finding(
                "identifier",
                "error",
                f"Expected one nonblank ID, found {key!r} {count} times",
                tuple(n.identifier for n in nodes if n.identifier == key),
                tuple(e.identifier for e in edges if e.identifier == key),
            )
    outlets = tuple(n.identifier for n in nodes if n.outlet)
    if len(outlets) != 1:
        yield Finding("outlet_count", "error", f"Expected exactly one outlet, found {len(outlets)}", outlets)


def _physical_checks(network: Network) -> Iterator[Finding]:
    """Check identity and directed connectivity independently of control records."""
    yield from _identity_checks(network.nodes, network.edges)
    reverse = network._graph(reverse=True)
    outlets = {n.identifier for n in network.nodes if n.outlet}
    for edge in network.edges:
        missing = tuple(x for x in (edge.upstream, edge.downstream) if x is not None and x not in reverse)
        if missing:
            yield Finding("missing_endpoint", "error", f"Unknown {edge.kind} endpoint", missing, (edge.identifier,))
        if edge.upstream in outlets:
            yield Finding("outlet_outflow", "error", "Outlet has an outgoing link", (), (edge.identifier,))
    if len(outlets) == 1:
        missing = tuple(sorted(reverse.keys() - _visit(reverse, next(iter(outlets)))))
        if missing:
            yield Finding(
                "unreachable",
                "error",
                "No directed path to outlet",
                missing,
                tuple(e.identifier for e in network.edges if e.upstream in missing),
            )
    for cycle in network.find_cycles():
        links = tuple(e.identifier for e in network.edges if e.upstream in cycle and e.downstream in cycle)
        yield Finding("cycle", "error", "Directed cycle", cycle, links)


def _typed_checks(model: CatgModel, network: Network) -> Iterator[Finding]:
    yield from _physical_checks(network)
    node_ids = {n.identifier for n in network.nodes}
    outlets = {n.identifier for n in network.nodes if n.outlet}
    sources = Counter(s.node_id for s in model.subareas)
    for source in model.subareas:
        if source.node_id not in node_ids or source.node_id in outlets or sources[source.node_id] > 1:
            yield Finding("subarea", "error", f"Invalid assignment of {source.identifier!r}", (source.node_id,))
    reaches = {r.identifier for r in model.reaches}
    for ordinal, op in enumerate(model.operations, 1):
        ids = set(op.transfer.reach_ids) if op.transfer else set()
        if op.reach_id is not None:
            ids.add(op.reach_id)
        if op.node_id not in node_ids or ids - reaches:
            yield Finding(
                "control_reference",
                "error",
                f"Unknown reference at operation {ordinal}",
                (op.node_id,),
                tuple(sorted(ids - reaches)),
            )


def _xy(x: float | None, y: float | None) -> XY | None:
    try:
        valid = x is not None and y is not None and math.isfinite(x) and math.isfinite(y)
    except (TypeError, OverflowError):
        return None
    if not valid or x is None or y is None:
        return None
    return _coordinate(x), _coordinate(y)


def inspect_network(model: CatgModel | Catchment, *, tolerance: float = 1e-6) -> Network:
    """Inspect a typed CATG or a legacy catchment without changing either."""
    if isinstance(model, Catchment):
        return inspect_features(
            [n for n in model._vertices if isinstance(n, Confluence)],
            [n for n in model._vertices if isinstance(n, Basin)],
            model._edges,
            tolerance=tolerance,
        )
    view = _typed_network(model)
    try:
        preview = model.preview()
    except CatgValidationError as exc:
        d = exc.diagnostic
        return replace(view, diagnostics=(*view.diagnostics, Finding(d.kind, "error", f"{d.location}: {d.message}")))
    return replace(view, interstation_areas=preview.interstation_areas)


def _typed_network(model: CatgModel) -> Network:
    """Inspect typed physical references independently of ordered CATG encoding."""
    nodes = tuple(NodeView(n.identifier, _xy(n.x, n.y), n.outlet) for n in model.nodes)
    positions = {n.identifier: n.xy for n in nodes}
    edges: list[Edge] = []
    for reach in model.reaches:
        start, end = positions.get(reach.upstream), positions.get(reach.downstream)
        middle = _xy(reach.x, reach.y)
        vertices = (middle,) if middle else ()
        if isinstance(reach.additional_midpoints, (tuple, list)):
            vertices += tuple(
                p for xy in reach.additional_midpoints
                if isinstance(xy, (tuple, list)) and len(xy) == 2 and (p := _xy(*xy)) is not None
            )
        points = (start, *vertices, end) if start and end else ()
        edges.append(
            Edge(
                reach.identifier,
                reach.upstream,
                reach.downstream,
                points,
                length_km=reach.length_km,
                slope_m_per_m=reach.slope_m_per_m,
                reach_type=reach.reach_type.name.lower() if isinstance(reach.reach_type, ReachType) else "unknown",
            )
        )
    for index, op in enumerate(model.operations, 1):
        if op.storage_outlet_id is not None:
            a, b = positions.get(op.node_id), positions.get(op.storage_outlet_id)
            edges.append(
                Edge(
                    op.storage.identifier if op.storage else f"operation {index}",
                    op.node_id,
                    op.storage_outlet_id,
                    (a, b) if a and b else (),
                    "storage",
                    reach_type="storage",
                )
            )
    stores = tuple((op.storage.identifier, op.node_id) for op in model.operations if op.storage)
    view = Network(nodes, tuple(edges), subareas=model.subareas, storages=stores)
    return replace(view, diagnostics=tuple(_typed_checks(model, view)))


def _crossings(edges: Sequence[Edge]) -> Iterator[Finding]:
    """Check proper segment crossings in the projected legacy drawing only."""
    segments = [(i, a, b) for i, edge in enumerate(edges) for a, b in pairwise(edge.points)]
    active: list[tuple[int, XY, XY]] = []
    reported: set[tuple[int, int]] = set()
    for i, a, b in sorted(segments, key=lambda s: min(s[1][0], s[2][0])):
        active = [s for s in active if max(s[1][0], s[2][0]) >= min(a[0], b[0])]
        for j, c, d in active:
            pair = min(i, j), max(i, j)
            if i == j or pair in reported:
                continue
            ax, ay = b[0] - a[0], b[1] - a[1]
            bx, by = d[0] - c[0], d[1] - c[1]
            wx, wy = c[0] - a[0], c[1] - a[1]
            det = ax * by - ay * bx
            if not det:
                continue
            t, u = (wx * by - wy * bx) / det, (wx * ay - wy * ax) / det
            if 0 < t < 1 and 0 < u < 1:
                reported.add(pair)
                yield Finding(
                    "crossing",
                    "warning",
                    "Reaches cross inside segments without a junction",
                    (),
                    (edges[i].identifier, edges[j].identifier),
                    ((a[0] + t * ax, a[1] + t * ay),),
                )
        active.append((i, a, b))


def _legacy_checks(nodes: tuple[NodeView, ...], edges: list[Edge], tolerance: float) -> Iterator[Finding]:
    """Explain failures without inventing directions or snapping endpoints."""
    valid = [n for n in nodes if n.xy is not None]
    positions = [n.xy for n in nodes if n.xy is not None]
    index = EnvelopeIndex((x, x, y, y) for x, y in positions)
    for i, p in enumerate(positions):
        for j in index.candidates(*p, tolerance):
            if j < i and math.dist(p, positions[j]) <= tolerance:
                yield Finding(
                    "near_nodes",
                    "warning",
                    "Nodes within endpoint tolerance",
                    (valid[i].identifier, valid[j].identifier),
                    (),
                    (p, positions[j]),
                )
    graph: Graph = {n.identifier: [] for n in valid}
    matched: list[tuple[str, str]] = []
    for edge in edges:
        if len(edge.points) < 2:
            continue
        endpoints = []
        for side, point in (("start", edge.points[0]), ("end", edge.points[-1])):
            hits = [i for i in index.candidates(*point, tolerance) if math.dist(point, positions[i]) <= tolerance]
            if len(hits) == 1:
                endpoints.append(valid[hits[0]].identifier)
                continue
            nearest = hits or sorted(range(len(positions)), key=lambda i: math.dist(point, positions[i]))[:1]
            ids = tuple(valid[i].identifier for i in nearest)
            points = tuple(positions[i] for i in nearest)
            distances = tuple(math.dist(point, q) for q in points)
            code = "ambiguous" if hits else "unsnapped"
            yield Finding(
                code,
                "error",
                f"{edge.identifier} {side} {code}, tolerance {tolerance:g}, candidate distances {distances} CRS units",
                ids,
                (edge.identifier,),
                (point, *points),
                tolerance,
            )
        if len(endpoints) == 2:
            a, b = endpoints
            if a == b:
                yield Finding("self_loop", "error", "Both endpoints match one node", (a,), (edge.identifier,))
            else:
                matched.append((a, edge.identifier))
                graph[a].append(b)
                graph[b].append(a)
    outlets = {n.identifier for n in valid if n.outlet}
    for group in _components(graph):
        links = tuple(key for origin, key in matched if origin in group)
        if not outlets.intersection(group):
            yield Finding("disconnected", "error", "Component has no outlet", group, links)
        if sum(len(graph[node]) for node in group) >= 2 * len(group):
            yield Finding("legacy_cycle", "error", "Cycle or parallel links in legacy tree", group, links)


def inspect_features(
    confluences: Sequence[Confluence],
    basins: Sequence[Basin],
    reaches: Sequence[Reach],
    *,
    tolerance: float = 1e-6,
    short_reach: float | None = None,
    declared_lengths_m: Mapping[str, float] | None = None,
    length_tolerance_m: float = 0.0,
) -> Network:
    """Inspect even rejected features. Use Builder units (metres, km², m/m)."""
    lengths = declared_lengths_m or {}
    for value in (tolerance, short_reach if short_reach is not None else 0, length_tolerance_m, *lengths.values()):
        try:
            valid = type(value) in (float, int) and math.isfinite(value) and value >= 0
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError("Expected finite non-negative distance thresholds")
    nodes = tuple(
        NodeView(
            str(n.name).strip() if n.name is not None else "",
            _xy(*n.coordinates()),
            isinstance(n, Confluence) and n.isOut,
        )
        for n in (*confluences, *basins)
    )
    sources = tuple(
        CatgSubarea(n.identifier, n.identifier, Decimal(str(b.area)), Decimal(str(b.fi)))
        for n, b in zip(nodes[len(confluences) :], basins)
    )
    findings = [Finding("coordinates", "error", "Invalid coordinates", (n.identifier,)) for n in nodes if n.xy is None]
    edges: list[Edge] = []
    for reach in reaches:
        key = str(reach.name).strip() if reach.name is not None else ""
        if not isinstance(reach.type, ReachType):
            findings.append(Finding("reach_type", "error", "Unknown reach type", (), (key,)))
        raw = reach.toVector()
        points = tuple(p for vertex in raw if (p := _xy(*vertex.coordinates())) is not None)
        length = None
        if len(points) < 2 or len(points) != len(raw):
            findings.append(Finding("geometry", "error", "Invalid reach geometry", (), (key,), points))
            points = ()
        else:
            distance = math.fsum(math.dist(a, b) for a, b in pairwise(points))
            length = Decimal(str(distance / 1000))
            if key in lengths and abs(lengths[key] - distance) > length_tolerance_m:
                findings.append(
                    Finding(
                        "length_difference",
                        "warning",
                        f"Geometry {distance:g} m, declared {lengths[key]:g} m",
                        (),
                        (key,),
                    )
                )
            if short_reach is not None and distance < short_reach:
                findings.append(
                    Finding("short", "warning", f"Length {distance:g} m below {short_reach:g} m", (), (key,))
                )
        edges.append(
            Edge(
                key,
                None,
                None,
                points,
                length_km=length,
                slope_m_per_m=Decimal(str(reach.slope)),
                reach_type=reach.type.name.lower() if isinstance(reach.type, ReachType) else "unknown",
            )
        )
    unknown = lengths.keys() - {edge.identifier for edge in edges}
    if unknown:
        raise ValueError(f"Unknown reach IDs in declared lengths: {sorted(unknown)}")
    for source in sources:
        area, fi = source.area_km2, source.impervious_fraction
        if not area.is_finite() or area < 0 or not fi.is_finite() or not 0 <= fi <= 1:
            findings.append(Finding("basin", "error", "Invalid basin area or impervious fraction", (source.node_id,)))
    findings.extend(_identity_checks(nodes, edges))
    findings.extend(_crossings(edges))
    if not any(f.code in ("geometry", "coordinates") for f in findings):
        try:
            tree = Catchment(list(confluences), list(basins), list(reaches))
            _, oriented = tree._validate_topology(tolerance)
        except ValueError as exc:
            findings.append(Finding("legacy_invalid", "error", str(exc)))
        else:
            degree = Counter(node for start, end, _ in oriented for node in (start, end))
            for idx, confluence in enumerate(confluences):
                if not confluence.isOut and degree[idx] == 2:
                    findings.append(
                        Finding("junction", "info", "Single incoming and outgoing reach", (nodes[idx].identifier,))
                    )
            for start, end, i in oriented:
                edge = edges[i]
                upstream, downstream = nodes[start], nodes[end]
                upstream_xy = upstream.xy
                if upstream_xy is None:
                    raise RuntimeError(f"Validated node {upstream.identifier!r} has no coordinates")
                if math.dist(edge.points[0], upstream_xy) > tolerance:
                    findings.append(Finding("reversed", "info", "Digitised opposite to flow", (), (edge.identifier,)))
                    edge = replace(edge, points=edge.points[::-1])
                edges[i] = replace(edge, upstream=upstream.identifier, downstream=downstream.identifier)
    if any(item.severity == "error" for item in findings):
        findings.extend(_legacy_checks(nodes, edges, tolerance))
    return Network(nodes, tuple(edges), tuple(findings), sources)
