"""Headless catchment figures. No routing, geometric repairs or global style changes."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal
from graphlib import CycleError, TopologicalSorter
from math import dist, isfinite
from typing import Any

import numpy as np
from matplotlib.axes import Axes
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.transforms import Bbox, offset_copy

from .core.catchment import Catchment
from .models.catg import CatgModel, CatgSubarea
from .models.catg_transfers import CatgStoredHydrograph
from .models.storage import CombinedDischarge, FreeWeirDischarge
from .network import Edge, Network, NodeView, inspect_network

XY = tuple[float, float]
Document = Mapping[str, Any]
Source = CatgModel | Catchment | Network | Document
_STYLES = {
    "natural": ("#12658a", "-"),
    "unlined": ("#147b88", "--"),
    "lined": ("#243456", "-."),
    "drowned": ("#84509e", ":"),
    "translation": ("#97520f", (0, (1, 2))),
    "storage": ("#28726b", (0, (6, 2, 1, 2))),
}
_SYMBOLS = {
    "Storage": ("s", "#216a94"),
    "Weir": ("P", "#27674d"),
    "Pipe": ("h", "#75551d"),
    "Actual gauge": ("^", "#245a4c"),
    "Dummy gauge": ("^", "white"),
    "Inflow": (">", "#059669"),
    "Outflow": ("<", "#ca5035"),
    "Effluent": ("D", "#bd6b20"),
    "Print": ("X", "#725095"),
    "Diagnostic": ("*", "#a45a10"),
}


def _check(document: Document) -> None:
    if document.get("schema") != "catg-network/1" or document.get("status") != "parsed":
        raise ValueError("Expected a parsed catg-network/1 inspection")


def _point(x: float, y: float) -> XY:
    if not all(type(v) in (int, float) and isfinite(v) for v in (x, y)):
        raise ValueError("Expected finite inspection coordinates")
    return x, y


def _physical(source: Source) -> Network:
    if isinstance(source, Network):
        return source
    if not isinstance(source, Mapping):
        return inspect_network(source)
    _check(source)
    nodes = {}
    for n in source["nodes"]:
        key = n["id"]
        if key in nodes:
            raise ValueError("Duplicate inspection node")
        xy = None if n["x"] is None and n["y"] is None else _point(n["x"], n["y"])
        nodes[key] = NodeView(key, xy, n.get("outlet", False))
    if not nodes:
        raise ValueError("No physical network available. Use plot_operations for computational relationships")
    edges = []
    names = set()
    for row in source["reaches"]:
        u, v = row["upstream"], row["downstream"]
        if u not in nodes or v not in nodes or row["id"] in names:
            raise ValueError("Unresolved endpoint or duplicate inspection reach")
        names.add(row["id"])
        points = tuple(_point(*p) for p in row["points"])
        a, b = nodes[u].xy, nodes[v].xy
        kind = {0: "translation", 1: "natural", 2: "unlined", 3: "lined", 4: "drowned", 5: "connector"}.get(
            row.get("reach_type"), "unknown"
        )
        edges.append(
            Edge(
                row["id"],
                u,
                v,
                (a, *points, b) if a and b else (),
                reach_type=kind,
                length_km=_quantity(row.get("length_km")),
                slope_m_per_m=_quantity(row["slope_percent"] / 100) if row.get("slope_percent") is not None else None,
            )
        )
    for storage in source.get("storages", ()):
        u, v = storage["upstream"], storage["downstream"]
        if u is None and v is None:
            continue
        if u not in nodes or v not in nodes:
            raise ValueError("Unresolved storage endpoints")
        edges.append(Edge(storage["id"], u, v, kind="storage", reach_type="storage"))
    areas = tuple(
        CatgSubarea(a["id"], a["node_id"], Decimal(str(a["area_km2"])), Decimal(str(a["impervious_fraction"])))
        for a in source.get("subareas", ())
        if a.get("node_id") in nodes
    )
    return Network(tuple(nodes.values()), tuple(edges), subareas=areas)


def _quantity(value: float | None) -> Decimal | None:
    if value is None:
        return None
    if not isfinite(value):
        raise ValueError("Nonfinite inspection quantity")
    return Decimal(str(value))


def _layout(keys: list[str], links: list[tuple[str, str]]) -> dict[str, XY]:
    """Layer by longest path, then centre parents over their children."""
    forward: dict[str, list[str]] = {k: [] for k in sorted(keys)}
    if not forward or len(forward) != len(keys):
        raise ValueError("Expected unique nodes in a nonempty schematic")
    for u, v in sorted(links):
        if u not in forward or v not in forward:
            raise ValueError("Unresolved schematic link")
        forward[u].append(v)
    levels: dict[str, int] = {}
    rows: dict[int, list[str]] = defaultdict(list)
    try:
        for k in TopologicalSorter(forward).static_order():
            levels[k] = max((levels[v] + 1 for v in forward[k]), default=0)
            rows[levels[k]].append(k)
    except CycleError as exc:
        raise ValueError("Cannot arrange a cyclic schematic. Inspect the geometry instead") from exc
    positions: dict[str, XY] = {}
    for level, row in sorted(rows.items()):

        def centre(k: str) -> float:
            return sum(positions[v][0] for v in forward[k]) / max(1, len(forward[k]))

        for i, k in enumerate(sorted(row, key=lambda k: (centre(k), k))):
            positions[k] = (i - (len(row) - 1) / 2, level)
    return positions


def _figure(ax: Axes) -> Figure:
    fig = ax.figure
    if not isinstance(fig, Figure):
        raise ValueError("Supply an axis on a standalone figure")
    return fig


def _axes(ax: Axes | None, figsize: XY) -> Axes:
    return ax if ax is not None else Figure(figsize=figsize, layout="constrained").subplots()


def _labels(ax: Axes, labels: list[tuple[XY, str]]) -> None:
    """Try offsets in display space and favour the least overlap."""
    _figure(ax).draw_without_rendering()
    occupied: list[Bbox] = []
    for xy, label in labels:
        artist = ax.annotate(
            label,
            xy,
            xytext=(6, 6),
            textcoords="offset points",
            fontsize=8,
            color="#152e40",
            bbox=dict(boxstyle="round,pad=0.16", facecolor="white", alpha=0.87, edgecolor="none"),
            zorder=7,
        )
        candidates = []
        for dx, dy in ((7, 6), (7, -10), (-7, 6), (-7, -10), (7, 20), (-7, 20), (7, -24), (-7, -24)):
            artist.set_horizontalalignment("left" if dx > 0 else "right")
            artist.set_verticalalignment("bottom" if dy > 0 else "top")
            artist.set_position((dx, dy))
            box = artist.get_window_extent().padded(2)
            score = box.count_overlaps(occupied) + int(not ax.bbox.contains(*box.min) or not ax.bbox.contains(*box.max))
            candidates.append((score, dx, dy, box))
            if not score:
                break
        _, x, y, chosen = min(candidates, key=lambda c: c[0])
        artist.set_horizontalalignment("left" if x > 0 else "right")
        artist.set_verticalalignment("bottom" if y > 0 else "top")
        artist.set_position((x, y))
        occupied.append(chosen)


def _line(ax: Axes, points: Sequence[XY], colour: str, style: Any, arrow: bool) -> XY:
    ax.plot(*zip(*points), color=colour, linestyle=style, lw=1.8, zorder=2)
    a, b = max(zip(points, points[1:]), key=lambda pair: dist(*pair))
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    if arrow and a != b:
        ax.annotate(
            "",
            xy=mid,
            xytext=a,
            arrowprops=dict(arrowstyle="-|>", color=colour, lw=0, mutation_scale=15, shrinkB=0),
            zorder=3,
        )
    return mid


def _controls(source: Source) -> dict[str, list[str]]:
    symbols: dict[str, list[str]] = defaultdict(list)
    if isinstance(source, CatgModel):
        for op in source.operations:
            items = symbols[op.node_id]
            if op.storage:
                items.append("Storage")
                if isinstance(op.storage.discharge, (CombinedDischarge, FreeWeirDischarge)):
                    items.append("Weir")
                if isinstance(op.storage.discharge, CombinedDischarge):
                    items.append("Pipe")
            if op.transfer:
                items.append({1: "Inflow", 0: "Outflow", -1: "Effluent"}[op.transfer.direction])
            if op.code in (7, "7.1", "7.2"):
                items.append({7: "Print", "7.1": "Actual gauge", "7.2": "Dummy gauge"}[op.code])
            if isinstance(op.code, int) and op.code >= 10:
                items.append("Diagnostic")
    elif isinstance(source, Mapping):
        for storage in source.get("storages", ()):
            items = symbols[storage["upstream"]]
            items.append("Storage")
            if storage.get("weir_count"):
                items.append("Weir")
            if storage.get("pipe_groups"):
                items.append("Pipe")
        for op in source.get("operations", ()):
            if op.get("node_id"):
                items = symbols[op["node_id"]]
                if op["code"] in ("7", "7.1", "7.2"):
                    items.append({"7": "Print", "7.1": "Actual gauge", "7.2": "Dummy gauge"}[op["code"]])
                if op["code"] in ("9", "19") and op.get("channel_io_type") in (-1, 0, 1):
                    items.append({1: "Inflow", 0: "Outflow", -1: "Effluent"}[op["channel_io_type"]])
    return symbols


def _scale(ax: Axes, network: Network, field: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
    if field is None or field == "reach_type":
        return {}, {}
    by_edge = field in ("length_km", "slope_m_per_m", "interstation_area")
    if field in ("area_km2", "impervious_fraction"):
        values = {a.node_id: float(getattr(a, field)) for a in network.subareas}
        if len(values) != len(network.subareas):
            raise ValueError("Cannot colour multiple subareas at the same node by a single value")
    elif field == "contributing_area_km2":
        values = {
            n.identifier: float(area)
            for n in network.nodes
            if (area := network.contributing_area_km2(n.identifier)) is not None
        }
    elif field == "interstation_area":
        values = {r: float(isa.ordinal) for isa in network.interstation_areas for r in isa.reach_ids}
    elif by_edge:
        values = {e.identifier: float(v) for e in network.edges if (v := getattr(e, field)) is not None}
    else:
        raise ValueError(f"Unknown colour field {field!r}")
    if not values or not all(map(isfinite, values.values())):
        raise ValueError(f"No usable values for {field}")
    mapper = ScalarMappable(Normalize(min(values.values()), max(values.values())), cmap="viridis")
    ax.figure.colorbar(mapper, ax=ax, label=field.replace("_", " "), shrink=0.68)
    colours = {k: mapper.to_rgba(np.asarray([x]))[0] for k, x in values.items()}
    return ({}, colours) if by_edge else (colours, {})


def plot_geometry(
    source: Source,
    *,
    ax: Axes | None = None,
    figsize: XY = (10, 7),
    polygons: Mapping[str, Sequence[XY]] | None = None,
    colour_by: str | None = None,
    show_flow_direction: bool = True,
    show_reach_labels: bool = True,
    show_node_labels: bool = True,
    show_details: bool = False,
    show_controls: bool = True,
    show_diagnostics: bool = True,
    show_ordinals: bool = False,
    legend: bool = True,
    schematic: bool = False,
) -> Figure:
    """Draw original coordinates or a layered schematic. Polygon rings are keyed by subarea ID."""
    net = _physical(source)
    if (
        isinstance(source, Mapping)
        and colour_by == "contributing_area_km2"
        and (
            len(net.subareas) != len(source.get("subareas", ()))
            or any(d["code"] == "unbound_drawing" for d in source.get("diagnostics", ()))
        )
    ):
        raise ValueError("Cannot infer contributing area from unbound drawing records")
    if schematic:
        if polygons or any(e.upstream is None or e.downstream is None for e in net.edges):
            raise ValueError("Schematic requires resolved links and no spatial polygons")
        pos = _layout(
            [n.identifier for n in net.nodes],
            [(e.upstream, e.downstream) for e in net.edges if e.upstream is not None and e.downstream is not None],
        )
    else:
        pos = {n.identifier: n.xy for n in net.nodes if n.xy is not None}
        if len(pos) != len(net.nodes) or not pos:
            raise ValueError("Incomplete node coordinates. Use plot_schematic")
    ax = _axes(ax, figsize)
    ax.set_title("Catchment schematic" if schematic else "Catchment geometry", loc="left", weight="bold")
    if schematic:
        ax.set_axis_off()
    else:
        ax.set_aspect("equal", adjustable="datalim")
    keys: dict[str, Line2D] = {}
    labels = []
    node_colours, edge_colours = _scale(ax, net, colour_by)
    areas = {a.identifier: a for a in net.subareas}
    for identifier, ring in (polygons or {}).items():
        if identifier not in areas or len(ring) < 3:
            raise ValueError(f"Unknown subarea or incomplete polygon {identifier!r}")
        ax.fill(
            *zip(*(_point(*p) for p in ring)),
            facecolor=node_colours.get(areas[identifier].node_id, "#b8ded2"),
            edgecolor="#438775",
            alpha=0.35,
            zorder=0,
        )
    preview = None
    if show_ordinals:
        if not isinstance(source, CatgModel):
            raise ValueError("Native ordinals require a typed model")
        preview = source.preview()
    reaches = dict(preview.reach_ordinals) if preview else {}
    nodes = dict(preview.node_ordinals) if preview else {}
    shifts = {o.reach_id for o in source.operations if o.code in (8, 18)} if isinstance(source, CatgModel) else set()
    findings = net.diagnostics if show_diagnostics else ()
    errors = {r for f in findings if f.severity == "error" for r in f.reach_ids}
    bad_nodes = {k for f in findings if f.severity == "error" for k in f.node_ids}
    counts = Counter((e.upstream, e.downstream) for e in net.edges)
    used: Counter[tuple[str | None, str | None]] = Counter()
    for edge in net.edges:
        key = edge.identifier
        kind = "translation" if key in shifts else ("storage" if edge.kind == "storage" else edge.reach_type)
        colour, style = _STYLES.get(kind, ("#566471", "-"))
        colour = edge_colours.get(key, colour)
        if key in errors:
            kind, colour = "Error", "#c22b35"
        points = edge.points
        if schematic or len(points) < 2:
            if edge.upstream not in pos or edge.downstream not in pos:
                continue
            points = (pos[edge.upstream], pos[edge.downstream])
        pair = (edge.upstream, edge.downstream)
        if schematic and counts[pair] > 1:
            a, b = points
            offset = (used[pair] - (counts[pair] - 1) / 2) * 0.55
            used[pair] += 1
            points = (a, ((a[0] + b[0]) / 2 + offset, (a[1] + b[1]) / 2), b)
        mid = _line(
            ax, points, colour, style, show_flow_direction and edge.upstream is not None and edge.downstream is not None
        )
        keys[kind] = Line2D(
            [], [], color=colour if not edge_colours else "#506272", linestyle=style, label=kind.title()
        )
        if show_reach_labels:
            label = f"{key} [{reaches[key]}]" if key in reaches else key
            if show_details:
                label += f" · {kind}"
                if edge.length_km is not None:
                    label += f" · {edge.length_km} km"
                if edge.slope_m_per_m is not None:
                    label += f" · {edge.slope_m_per_m} m/m"
            labels.append((mid, label))
    controls = _controls(source) if show_controls else {}
    sources: dict[str, list[str]] = defaultdict(list)
    for a in net.subareas:
        sources[a.node_id].append(f"{a.identifier} · {a.area_km2} km² · {a.impervious_fraction:.1%}")
    names = {n["id"]: n.get("label") for n in source["nodes"]} if isinstance(source, Mapping) else {}
    if isinstance(source, Mapping):
        for row in source["nodes"]:
            if row.get("source"):
                sources.setdefault(row["id"], [])
        if any(d["code"] == "unbound_drawing" for d in source.get("diagnostics", ())):
            ax.set_title("Drawing only · unbound routing order", loc="left", weight="bold")
    for node in net.nodes:
        k = node.identifier
        xy = pos[k] if schematic else node.xy
        if xy is None:
            continue
        name, marker, colour = (
            ("Outlet", "v", "#d14d2f")
            if node.outlet
            else (("Source", "o", "#39957f") if k in sources else ("Junction", "o", "#f2f5f7"))
        )
        ax.scatter(
            *xy,
            marker=marker,
            s=90 if node.outlet else 48,
            color=node_colours.get(k, colour),
            edgecolors="#cc2333" if k in bad_nodes else "#153643",
            zorder=4,
        )
        keys[name] = Line2D([], [], marker=marker, ls="", color=colour, markeredgecolor="#153643", label=name)
        if show_node_labels:
            label = f"{k} [{nodes[k]}]" if k in nodes else k
            if names.get(k) and names[k] != k:
                label += " · " + names[k]
            if show_details and sources.get(k):
                label += "\n" + "\n".join(sources[k])
            labels.append((xy, label))
        for i, name in enumerate(dict.fromkeys(controls.get(k, ()))):
            marker, colour = _SYMBOLS[name]
            symbol = Line2D(
                [], [], marker=marker, ls="", color=colour, markeredgecolor="#163a4b", label=name, markersize=8
            )
            keys[name] = symbol
            ax.plot(
                *xy,
                marker=marker,
                ls="",
                color=colour,
                markeredgecolor="#163a4b",
                markersize=8,
                transform=offset_copy(ax.transData, fig=_figure(ax), x=-11 * (i + 1), y=0, units="points"),
                zorder=5,
            )
    if not schematic:
        for finding in findings:
            if finding.severity == "info" or not finding.points:
                continue
            p, *candidates = finding.points
            c = "#c22b35" if finding.severity == "error" else "#a75c00"
            ax.scatter(*p, facecolors="none", edgecolors=c, s=180, lw=2, zorder=6)
            for other in candidates:
                ax.plot(*zip(p, other), ":", color=c, zorder=5)
            tag = finding.code
            if finding.tolerance is not None:
                tag += f" · tolerance {finding.tolerance:g}"
            labels.insert(0, (p, tag + "".join(f" · Δ {dist(p, q):.4g}" for q in candidates)))
    ax.margins(0.15)
    if legend and keys:
        ax.legend(handles=list(keys.values()), loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False)
    _labels(ax, labels)
    return _figure(ax)


def plot_schematic(source: Source, **options: Any) -> Figure:
    """Arrange a physical network by drainage order, independent of coordinates."""
    return plot_geometry(source, schematic=True, **options)


def _operations(model: CatgModel) -> list[dict[str, Any]]:
    """Annotate already validated controls with their stack dependencies."""
    preview = model.preview()
    stack = []
    current = None
    saved = {}
    rows = []
    for i, (op, control) in enumerate(zip(model.operations, preview.controls, strict=True), 1):
        key = f"op{i}"
        inputs = [] if current is None else [current]
        if control.code in (4, 14):
            inputs.append(stack.pop())
        if op.transfer:
            if isinstance(op.transfer.definition, CatgStoredHydrograph):
                inputs.append(saved[op.transfer.definition.native_id])
            elif op.transfer.store_id:
                saved[op.transfer.store_id] = key
        if control.code == 3:
            stack.append(key)
            current = None
        else:
            current = key
        rows.append(
            dict(
                id=key,
                code=str(op.code),
                node_id=op.node_id,
                reach_id=op.reach_id,
                subarea_id=op.subarea_id,
                storage_id=op.storage.identifier if op.storage else None,
                location_id=op.output_id,
                inputs=inputs,
                stack_depth=len(stack),
            )
        )
    return rows


def plot_operations(source: CatgModel | Document, *, ax: Axes | None = None, figsize: XY | None = None) -> Figure:
    """Show operation sequence, running and saved inputs, stack depth and physical IDs."""
    if isinstance(source, CatgModel):
        rows = _operations(source)
    else:
        _check(source)
        rows = source["operations"]
    keys = [row["id"] for row in rows]
    links = [(u, row["id"]) for row in rows for u in row["inputs"]]
    pos = _layout(keys, links)
    ax = _axes(
        ax,
        figsize
        or (
            max(8, 3 * (max(x for x, y in pos.values()) * 2 + 1)),
            max(4, 1.15 * (max(y for x, y in pos.values()) + 1)),
        ),
    )
    ax.set_title("Computational dependencies", weight="bold", loc="left")
    ax.set_axis_off()
    boxes = {}
    for row in rows:
        code = row["code"]
        identity = " · ".join(
            str(row[k]) for k in ("node_id", "subarea_id", "reach_id", "storage_id", "location_id") if row.get(k)
        )
        if not row.get("reach_id") and row.get("routing_id"):
            identity += " " + row["routing_id"]
        line = f" · L{row['line']}" if row.get("line") else ""
        label = f"{row['id']} · code {code} · stack {row['stack_depth']}{line}\n{identity}"
        artist = ax.text(
            *pos[row["id"]],
            label,
            ha="center",
            va="center",
            fontsize=9,
            color="#112e3b",
            bbox=dict(boxstyle="round,pad=.48", fc="#ffebc7" if code in ("3", "4", "14") else "#dcefeb", ec="#447685"),
        )
        boxes[row["id"]] = artist.get_bbox_patch()
    for u, v in links:
        ax.annotate(
            "",
            xy=pos[v],
            xytext=pos[u],
            arrowprops=dict(
                arrowstyle="-|>",
                lw=1.6,
                color="#447685",
                patchA=boxes[u],
                patchB=boxes[v],
                shrinkA=2,
                shrinkB=2,
                connectionstyle="arc3,rad=.09",
            ),
        )
    ax.update_datalim(list(pos.values()))
    ax.margins(x=0.38, y=0.55 / max(1, max(y for x, y in pos.values())))
    ax.autoscale_view()
    return _figure(ax)


def plot_incidence(matrix: Any, *, ax: Axes | None = None, title: str = "Incidence") -> Figure:
    """Mark connections in a legacy matrix, including valid zero-index destinations."""
    ax = _axes(ax, (8, 6))
    ax.spy(matrix != -1, marker=".", markersize=4)
    ax.set(title=title, xlabel="Reach index", ylabel="Node index")
    return _figure(ax)
