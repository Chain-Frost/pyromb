"""Infer a bounded drainage tree and its native branch controls from GIS data."""

from collections.abc import Mapping, Sequence

from ...models.catg import CatgNode, CatgOperation, CatgReach, CatgSubarea
from ...models.ge_format import CatgProfile
from ...models.rorb import validate_translation_increments
from ._authoring_preflight import XY, EndpointIndex, endpoint_tolerance, line_xy, point_xy


def orient(
    node_xy: Mapping[str, XY],
    lines: Mapping[str, Sequence[XY]],
    outlet: str,
    tolerance: float,
    *,
    storage_edges: Sequence[tuple[str, str]] = (),
) -> dict[str, tuple[str, str]]:
    """Match unique endpoints and direct every edge of a tree toward its outlet."""
    if outlet not in node_xy:
        raise ValueError(f"Unknown outlet node {outlet!r}")
    tolerance = endpoint_tolerance(tolerance)
    endpoints = EndpointIndex(
        {identifier: point_xy(point, f"Node {identifier!r}") for identifier, point in node_xy.items()}
    )
    adjacent: dict[str, list[tuple[str, str | None]]] = {identifier: [] for identifier in node_xy}
    # Walk these fixed links upstream only. They are never ordinary reach records.
    for inlet, target in storage_edges:
        if inlet not in adjacent or target not in adjacent or inlet == target:
            raise ValueError(f"Invalid directed storage edge {inlet!r} to {target!r}")
        adjacent[target].append((inlet, None))
    for identifier, points in lines.items():
        location = f"Reach {identifier!r}"
        line = line_xy(points, location)
        matched = []
        for end, (x, y) in zip(("start", "end"), (line[0], line[-1]), strict=True):
            candidates = endpoints.matches(x, y, tolerance)
            if len(candidates) != 1:
                raise ValueError(f"{location}: {end} endpoint matches {candidates!r} within {tolerance:g} m")
            matched.append(candidates[0])
        first, second = matched
        if first == second:
            raise ValueError(f"{location}: both endpoints match node {first!r}")
        adjacent[first].append((second, identifier))
        adjacent[second].append((first, identifier))

    directed: dict[str, tuple[str, str]] = {}
    visited = {outlet}
    pending = [outlet]
    while pending:
        downstream = pending.pop()
        for upstream, identifier in adjacent[downstream]:
            if identifier is not None and identifier in directed:
                continue
            if upstream in visited:
                raise ValueError(f"Reach {identifier!r}: cycle or parallel reaches in drainage tree")
            visited.add(upstream)
            if identifier is not None:
                directed[identifier] = upstream, downstream
            pending.append(upstream)
    if missing := node_xy.keys() - visited:
        raise ValueError(f"Nodes disconnected from outlet {outlet!r}: {sorted(missing)!r}")
    return directed


def _integer(row: Mapping[str, object], field: str, location: str, default: int | None = None) -> int | None:
    value = row.get(field)
    if value is None:
        return default
    if type(value) is not int:
        raise ValueError(f"{location}: {field} must be an integer")
    return value


def _output(node: CatgNode, row: Mapping[str, object], profile: CatgProfile | None) -> CatgOperation | None:
    identifier = node.identifier
    location = f"Node {identifier!r}"
    gauge = _integer(row, "gauge", location, 0)
    print_out = _integer(row, "print_out", location, 0)
    if gauge not in (0, 1, 2):
        raise ValueError(f"{location}: gauge must be 0, 1 (actual), or 2 (dummy)")
    if print_out not in (0, 1):
        raise ValueError(f"{location}: print_out must be 0 or 1")
    station = row.get("station")
    if station is not None and not isinstance(station, str):
        raise ValueError(f"{location}: station must be text")
    label = station or node.display_name
    if gauge == 1:
        drawing_label = (station or None) if profile is CatgProfile.GE_652_TT else None
        return CatgOperation.actual_gauge(identifier, graphical_station_label=drawing_label)
    if gauge == 2:
        if node.outlet:
            raise ValueError(f"{location}: a dummy gauge cannot be the terminal print")
        return CatgOperation.dummy_gauge(identifier, label)
    if node.outlet or print_out:
        return CatgOperation.print_at(identifier, label)
    return None


def auto_operations(
    nodes: Sequence[CatgNode],
    reaches: Sequence[CatgReach],
    subareas: Sequence[CatgSubarea],
    node_rows: Mapping[str, Mapping[str, object]],
    reach_rows: Mapping[str, Mapping[str, object]],
    *,
    profile: CatgProfile | None = None,
) -> tuple[CatgOperation, ...]:
    """Compile an outlet-rooted directed tree into native CATG operations.

    Sibling inflows are ordered by supplied sequence, then stable reach ID.
    Each leaf starts from its assigned subarea. A non-leaf source contributes
    after its inflows have joined. A nonzero shift replaces an ordinary reach.
    The typed CATG validator determines which graphs and controls a profile
    can encode.
    """
    by_node = {node.identifier: node for node in nodes}
    if len(by_node) != len(nodes):
        raise ValueError("Duplicate node IDs in drainage tree")
    outlets = [node.identifier for node in nodes if node.outlet]
    if len(outlets) != 1:
        raise ValueError("Automatic routing requires exactly one outlet")
    outlet = outlets[0]
    incoming: dict[str, list[tuple[bool, int, str, str]]] = {identifier: [] for identifier in by_node}
    outgoing: dict[str, tuple[str, int | None]] = {}
    reach_ids: set[str] = set()
    for reach in reaches:
        identifier = reach.identifier
        location = f"Reach {identifier!r}"
        upstream, downstream = reach.upstream, reach.downstream
        if identifier in reach_ids:
            raise ValueError(f"{location}: duplicate reach ID")
        reach_ids.add(identifier)
        if upstream not in by_node or downstream not in by_node or upstream == downstream:
            raise ValueError(f"{location}: invalid directed node IDs {upstream!r}, {downstream!r}")
        if upstream == outlet:
            raise ValueError(f"{location}: outlet cannot have an outgoing reach")
        if upstream in outgoing:
            raise ValueError(f"Node {upstream!r}: multiple outgoing reaches")
        row = reach_rows.get(identifier, {})
        seq = _integer(row, "seq", location)
        shift = _integer(row, "shift", location)
        if shift:
            try:
                validate_translation_increments(shift)
            except ValueError as exc:
                raise ValueError(f"{location}: {exc}") from exc
        incoming[downstream].append((seq is None, seq or 0, identifier, upstream))
        outgoing[upstream] = identifier, shift

    visited: set[str] = set()
    pending = [outlet]
    while pending:
        identifier = pending.pop()
        visited.add(identifier)
        pending.extend(branch[3] for branch in incoming[identifier])
    if missing := by_node.keys() - visited:
        raise ValueError(f"Nodes disconnected from outlet {outlet!r} or in a directed cycle: {sorted(missing)!r}")

    source_at: dict[str, str] = {}
    source_ids: set[str] = set()
    for source in subareas:
        identifier, node_id = source.identifier, source.node_id
        if identifier in source_ids:
            raise ValueError(f"Subarea {identifier!r}: duplicate subarea ID")
        if node_id not in by_node or node_id == outlet or node_id in source_at:
            raise ValueError(f"Subarea {identifier!r}: expected a unique non-outlet source node")
        source_ids.add(identifier)
        source_at[node_id] = identifier

    events: list[str | CatgOperation] = [outlet]
    operations: list[CatgOperation] = []
    while events:
        event = events.pop()
        if isinstance(event, CatgOperation):
            operations.append(event)
            continue
        node_id = event
        branches = sorted(incoming[node_id])
        source_id = source_at.get(node_id)
        if not branches and source_id is None:
            raise ValueError(f"Node {node_id!r}: upstream leaf requires a subarea")
        if output := _output(by_node[node_id], node_rows.get(node_id, {}), profile):
            if source_id is not None:
                raise ValueError(f"Node {node_id!r}: automatic outputs require a non-source node")
        tail: list[CatgOperation] = []
        if output is not None:
            tail.append(output)
        if node_id != outlet:
            reach_id, shift = outgoing[node_id]
            if shift:
                if source_id is not None:
                    raise ValueError(f"Reach {reach_id!r}: translation cannot introduce a subarea")
                tail.append(CatgOperation.translate(node_id, shift, reach_id=reach_id))
            elif source_id is None:
                tail.append(CatgOperation.route(node_id, reach_id))
            elif branches:
                tail.append(CatgOperation.add_source(node_id, reach_id, source_id))
            else:
                tail.append(CatgOperation.start(node_id, reach_id, source_id))

        events.extend(reversed(tail))
        for index in range(len(branches) - 1, -1, -1):
            if index:
                events.append(CatgOperation.join(node_id))
            events.append(branches[index][3])
            if index:
                events.append(CatgOperation.store(node_id))
    return tuple(operations)
