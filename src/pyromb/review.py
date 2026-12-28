"""Review typed CATG drafts without writing files or executing a model."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import fields, is_dataclass, replace
from decimal import Decimal
from enum import Enum
from typing import Literal, TypedDict

from .core.gis._authoring_preflight import EndpointIndex, directed_line, endpoint_tolerance, line_xy, point_xy
from .core.gis.geopackage import LayerData
from .models._catg_rules import OUTPUT_CODES
from .models.catg import (
    CatgAreaProvenance,
    CatgDiagnostic,
    CatgImperviousTable,
    CatgModel,
    CatgNode,
    CatgOperation,
    CatgReach,
    CatgSubarea,
    CatgValidationError,
    PreparedCatg,
)
from .models.catg_transfers import CatgTransfer
from .models.storage import CatgStorage
from .models.transfer_graphics import CatgTransferDrawing
from .network import (
    Edge,
    Finding,
    Network,
    NodeView,
    _identity_checks,
    _legacy_checks,
    _physical_checks,
    _typed_network,
)

_SCHEMA_VERSION = 1
_ROLES = (
    "nodes", "reaches", "subareas", "operations", "outputs", "storages", "transfers", "transfer_drawings", "settings",
)
_SHA256 = re.compile(r"[0-9a-f]{64}")


class ReviewDiagnostic(TypedDict):
    """Finding referenced to stable physical IDs and optional XY positions."""

    code: str
    severity: Literal["error", "warning", "info"]
    message: str
    node_ids: list[str]
    reach_ids: list[str]
    points: list[list[float]]


class FeatureChanges(TypedDict):
    """Membership, semantic content and relative order changes within one role."""

    added: list[str]
    removed: list[str]
    modified: list[str]
    order_changed: bool


class ReviewReport(TypedDict):
    """JSON-safe snapshot and comparison of an authoring draft."""

    schema_version: int
    model_sha256: str | None
    features: dict[str, dict[str, str]]
    feature_order: dict[str, list[str]]
    changes: dict[str, FeatureChanges]
    diagnostics: list[ReviewDiagnostic]
    assumptions: list[str]


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def _canonical(value: object) -> object:
    if isinstance(value, Enum):
        return [type(value).__name__, _canonical(value.value)]
    if isinstance(value, Decimal):
        if not value.is_finite():
            return ["Decimal", str(value)]
        sign, digits, exponent = value.as_tuple()
        if not any(digits):
            return ["Decimal", "0"]
        coefficient = "".join(map(str, digits))
        trimmed = coefficient.rstrip("0")
        # Strip trailing zeros without consulting the caller's Decimal context.
        return ["Decimal", sign, trimmed, int(exponent) + len(coefficient) - len(trimmed)]
    if isinstance(value, float):
        if not math.isfinite(value):
            return ["float", str(value)]
        return int(value) if value.is_integer() else value
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if is_dataclass(value) and not isinstance(value, type):
        return [type(value).__name__, {field.name: _canonical(getattr(value, field.name)) for field in fields(value)}]
    if value is None or isinstance(value, (str, int)):
        return value
    return ["invalid value type", type(value).__qualname__]


def _feature_snapshot(model: CatgModel) -> dict[str, dict[str, str]]:
    features: dict[str, dict[str, str]] = {role: {} for role in _ROLES}

    def add(role: str, identifier: str, value: object) -> None:
        if isinstance(identifier, str) and identifier and identifier not in features[role]:
            features[role][identifier] = hashlib.sha256(_json(_canonical(value)).encode("ascii")).hexdigest()

    for node in model.nodes:
        if isinstance(node, CatgNode):
            add("nodes", node.identifier, node)
    for reach in model.reaches:
        if isinstance(reach, CatgReach):
            add("reaches", reach.identifier, reach)
    for area in model.subareas:
        if isinstance(area, CatgSubarea):
            add("subareas", area.identifier, area)
    for drawing in model.transfer_drawings:
        if isinstance(drawing, CatgTransferDrawing):
            add("transfer_drawings", drawing.transfer_id, drawing)

    occurrences: Counter[tuple[str, str]] = Counter()
    for op in model.operations:
        if not isinstance(op, CatgOperation):
            continue
        if isinstance(op.storage, CatgStorage):
            key = "storage", op.storage.identifier
            add("storages", op.storage.identifier, (op.node_id, op.storage_outlet_id, op.storage))
        elif isinstance(op.transfer, CatgTransfer):
            key = "transfer", op.transfer.identifier
            add("transfers", op.transfer.identifier, (op.node_id, op.transfer))
        elif op.code in OUTPUT_CODES:
            output_id = op.node_id if op.output_id is None else op.output_id
            key = "output", _id(output_id)
            add("outputs", output_id, (op.code, op.node_id, op.physical_print, op.graphical_station_label))
        elif op.reach_id is not None:
            key = "reach", _id(op.reach_id)
        else:
            key = str(op.code), _id(op.node_id)
        occurrences[key] += 1
        add("operations", _json((*key, occurrences[key])), op)

    add("settings", "model", (
        model.title, model.profile, model.units, model.reach_header, model.impervious_table,
        model.background_reference, model.unprinted_outlet, model.authoring_assumptions,
    ))
    return features


def _baseline(previous: Mapping[str, object] | None) -> tuple[dict[str, dict[str, str]], dict[str, list[str]]]:
    features: dict[str, dict[str, str]] = {role: {} for role in _ROLES}
    order: dict[str, list[str]] = {role: [] for role in _ROLES}
    if previous is None:
        return features, order
    if not isinstance(previous, Mapping) or type(previous.get("schema_version")) is not int:
        raise ValueError("Previous CATG review must contain an integer schema_version")
    if previous["schema_version"] != _SCHEMA_VERSION:
        raise ValueError("Previous CATG review has an unsupported schema_version")
    prior_features, prior_order = previous.get("features"), previous.get("feature_order")
    if (
        not isinstance(prior_features, dict) or prior_features.keys() != features.keys()
        or not isinstance(prior_order, dict) or prior_order.keys() != order.keys()
    ):
        raise ValueError("Previous CATG review must contain the same feature roles and order")
    for role in _ROLES:
        items, ordered = prior_features[role], prior_order[role]
        if (
            not isinstance(items, dict)
            or any(not isinstance(key, str) or not isinstance(digest, str) or not _SHA256.fullmatch(digest)
                   for key, digest in items.items())
            or not isinstance(ordered, list)
            or any(not isinstance(key, str) for key in ordered)
            or len(ordered) != len(items)
            or set(ordered) != items.keys()
        ):
            raise ValueError(f"Previous CATG review has invalid {role} fingerprints or order")
        features[role] = items
        order[role] = ordered
    return features, order


def _changes(
    features: dict[str, dict[str, str]], previous: Mapping[str, object] | None,
) -> dict[str, FeatureChanges]:
    old_features, old_order = _baseline(previous)
    changes: dict[str, FeatureChanges] = {}
    for role, current in features.items():
        old = old_features[role]
        common = current.keys() & old.keys()
        current_common = [key for key in current if key in common]
        previous_common = [key for key in old_order[role] if key in common]
        changes[role] = {
            "added": sorted(current.keys() - old.keys()),
            "removed": sorted(old.keys() - current.keys()),
            "modified": sorted(key for key in common if old[key] != current[key]),
            "order_changed": current_common != previous_common,
        }
    return changes


def _diagnostic(finding: Finding, view: Network | None = None) -> ReviewDiagnostic:
    points = finding.points
    if not points and view is not None:
        nodes, reaches = set(finding.node_ids), set(finding.reach_ids)
        points = tuple(dict.fromkeys(
            point for point in (
                *(node.xy for node in view.nodes if node.identifier in nodes and node.xy is not None),
                *(point for edge in view.edges if edge.identifier in reaches for point in edge.points),
            )
        ))
    return {
        "code": finding.code,
        "severity": finding.severity,
        "message": finding.message,
        "node_ids": list(dict.fromkeys(finding.node_ids)),
        "reach_ids": list(dict.fromkeys(finding.reach_ids)),
        "points": [[float(x), float(y)] for x, y in points],
    }


def _validation_finding(model: CatgModel, diagnostic: CatgDiagnostic) -> Finding:
    location = diagnostic.location
    node_ids: tuple[str, ...] = ()
    reach_ids: tuple[str, ...] = ()
    if match := re.fullmatch(r"operation ([1-9][0-9]*)(?:\..+)?", location):
        operation = model.operations[int(match[1]) - 1]
        if isinstance(operation, CatgOperation):
            node_ids = tuple(key for key in (operation.node_id, operation.storage_outlet_id) if isinstance(key, str))
            reach_ids = (operation.reach_id,) if isinstance(operation.reach_id, str) else ()
            if isinstance(operation.transfer, CatgTransfer):
                reach_ids += operation.transfer.reach_ids
                if operation.transfer.diversion is not None:
                    diversion = operation.transfer.diversion
                    node_ids += (diversion.rejoin_node_id,)
                    reach_ids += (*diversion.main_reach_ids, *diversion.effluent_reach_ids)
    elif location.startswith("node "):
        node_ids = tuple(
            n.identifier for n in model.nodes
            if isinstance(n, CatgNode) and location in (f"node {n.identifier!r}", f"node {n.identifier!r} display_name")
        )
    elif location.startswith("reach "):
        reach_ids = tuple(
            r.identifier for r in model.reaches if isinstance(r, CatgReach)
            and (location == f"reach {r.identifier!r}" or location.startswith(f"reach {r.identifier!r}."))
        )
    elif location.startswith("subarea "):
        node_ids = tuple(
            a.node_id for a in model.subareas if isinstance(a, CatgSubarea) and isinstance(a.node_id, str)
            and (location == f"subarea {a.identifier!r}" or location.startswith(f"subarea {a.identifier!r}."))
        )
    return Finding(diagnostic.kind, "error", f"{location}: {diagnostic.message}", node_ids, reach_ids)


def _assumptions(model: CatgModel, preparation: PreparedCatg | None) -> list[str]:
    assumptions = [value for value in model.authoring_assumptions if isinstance(value, str)]
    if model.reach_header is None:
        value = f" to {preparation.preview.reach_header}" if preparation is not None else ""
        assumptions.append(f"Reach header defaults{value} according to the CATG profile.")
    if model.impervious_table is CatgImperviousTable.PROFILE_DEFAULT:
        value = f" to {preparation.preview.impervious_table}" if preparation is not None else ""
        assumptions.append(f"Impervious table defaults{value} according to the CATG profile and source fractions.")
    areas = sorted(
        (item for item in model.subareas if isinstance(item, CatgSubarea)), key=lambda item: _id(item.identifier),
    )
    for area in areas:
        if isinstance(area.area_provenance, CatgAreaProvenance) and area.area_provenance.origin == "geometry-derived":
            assumptions.append(f"Subarea {area.identifier!r}: area was calculated from its polygon.")
    for op in model.operations:
        if isinstance(op, CatgOperation) and op.code in OUTPUT_CODES and op.output_id is None:
            assumptions.append(f"Output at node {op.node_id!r}: output ID defaults to the node ID.")
    return list(dict.fromkeys(assumptions))


def review_model(model: CatgModel, previous: Mapping[str, object] | None = None) -> ReviewReport:
    """Return deterministic authoring fingerprints, changes, and spatial diagnostics.

    A blocking error leaves the CATG byte digest null. The first ordered
    validation error and independent physical network findings are retained.
    """
    if not isinstance(model, CatgModel):
        raise TypeError("CATG review requires a CatgModel")
    preparation = None
    validation = ()
    try:
        preparation = model.prepare()
    except CatgValidationError as exc:
        validation = (_validation_finding(model, exc.diagnostic),)
    # A malformed draft may even contain an operand of the wrong Python type.
    # Preserve the validator's diagnostic and inspect the remaining typed data.
    view = _typed_network(model if not validation else replace(
        model,
        nodes=tuple(n for n in model.nodes if isinstance(n, CatgNode) and isinstance(n.identifier, str)),
        reaches=tuple(r for r in model.reaches if isinstance(r, CatgReach)
                      and all(isinstance(key, str) for key in (r.identifier, r.upstream, r.downstream))),
        subareas=tuple(a for a in model.subareas if isinstance(a, CatgSubarea) and isinstance(a.node_id, str)),
        operations=tuple(
            op for op in model.operations if isinstance(op, CatgOperation) and isinstance(op.node_id, str)
            and (op.reach_id is None or isinstance(op.reach_id, str))
            and (op.storage_outlet_id is None or isinstance(op.storage_outlet_id, str))
            and (op.storage is None or isinstance(op.storage, CatgStorage))
            and (op.transfer is None or isinstance(op.transfer, CatgTransfer))
        ),
    ))
    findings = (*view.diagnostics, *validation)
    digest = None
    if preparation is not None and not any(finding.severity == "error" for finding in findings):
        digest = hashlib.sha256(preparation.text.encode("ascii")).hexdigest()
    features = _feature_snapshot(model)
    return {
        "schema_version": _SCHEMA_VERSION,
        "model_sha256": digest,
        "features": features,
        "feature_order": {role: list(items) for role, items in features.items()},
        "changes": _changes(features, previous),
        "diagnostics": [_diagnostic(finding, view) for finding in findings],
        "assumptions": _assumptions(model, preparation),
    }


def _id(value: object) -> str:
    return value if isinstance(value, str) else ""


def _coordinates(layer: LayerData, index: int) -> Sequence[Sequence[float]]:
    return layer.xy[index] if index < len(layer.xy) else ()


def diagnostics_for_layers(
    layers: Mapping[str, LayerData], *, tolerance_m: float = 0.01,
) -> list[ReviewDiagnostic]:
    """Locate topology and geometry problems in rejected provider snapshots.

    These findings supplement the original reader error. They use physical IDs
    and coordinates from the supplied layer snapshots.
    """
    tolerance = endpoint_tolerance(tolerance_m)
    findings: list[Finding] = []
    nodes: list[NodeView] = []
    for role in ("centroids", "confluences"):
        if (layer := layers.get(role)) is None:
            continue
        for i, row in enumerate(layer.rows):
            identifier = _id(row.get("id"))
            vertices = _coordinates(layer, i)
            try:
                xy = point_xy(vertices[0], role) if len(vertices) == 1 else None
            except ValueError:
                xy = None
            if xy is None:
                findings.append(Finding("coordinates", "error", "Expected one finite XY position", (identifier,)))
            nodes.append(NodeView(identifier, xy, role == "confluences" and row.get("out") == 1))
    index = EndpointIndex({node.identifier: node.xy for node in nodes if node.xy is not None})
    reaches = layers.get("reaches")
    endpoint_ids = [(_id(row.get("up_id") or row.get("upstream_id")),
                     _id(row.get("down_id") or row.get("downstream_id"))) for row in reaches.rows] if reaches else []
    explicit = any(start or end for start, end in endpoint_ids)
    edges: list[Edge] = []
    for i, row in enumerate(reaches.rows if reaches else ()):
        identifier = _id(row.get("id"))
        upstream, downstream = endpoint_ids[i]
        try:
            points = line_xy(_coordinates(reaches, i), f"Reach {identifier!r}") if reaches is not None else ()
        except ValueError as exc:
            findings.append(Finding("geometry", "error", str(exc), (), (identifier,)))
            points = ()
        if points and explicit:
            try:
                points = directed_line(points, index, upstream_id=upstream, downstream_id=downstream,
                                       tolerance_m=tolerance, location=f"Reach {identifier!r}")
            except ValueError as exc:
                expected = tuple(key for key in (upstream, downstream) if key)
                findings.append(
                    Finding("endpoint", "error", str(exc), expected, (identifier,), (points[0], points[-1])),
                )
        edges.append(Edge(identifier, upstream or None, downstream or None, points))

    controls = layers.get("controls")
    for row in controls.rows if controls else ():
        if row.get("kind") == "storage" and (target := _id(row.get("outlet_id"))):
            source = _id(row.get("node_id"))
            a, b = index.coordinates.get(source), index.coordinates.get(target)
            points = (a, b) if a is not None and b is not None else ()
            edges.append(Edge(_id(row.get("ref_id")), source, target, points, "storage"))
    view = Network(tuple(nodes), tuple(edges))
    if explicit:
        findings.extend(_physical_checks(view))
    else:
        findings.extend(_identity_checks(view.nodes, view.edges))
        findings.extend(_legacy_checks(view.nodes, edges, tolerance))
    return [_diagnostic(finding, view) for finding in findings]
