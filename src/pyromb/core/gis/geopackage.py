"""Load QGIS model layers from one GeoPackage or a folder of GeoPackages."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from ...math import geometry
from ...models.catg import (
    CatgAreaProvenance,
    CatgImperviousTable,
    CatgModel,
    CatgNode,
    CatgOperation,
    CatgReach,
    CatgSubarea,
)
from ...models.ge_format import CatgProfile
from ..attributes.reach import ReachType
from . import hydraulics
from ._authoring_preflight import EndpointIndex, directed_line, physical_id, validate_projected_crs
from ._spatial import EnvelopeIndex
from .auto_routing import auto_operations, orient
from .builder import Builder
from .vector_layer import VectorLayer

_POINT = dict(id="text", name="text", station="text", gauge="int", print_out="int")
_SPATIAL = {
    "basins": dict(id="text"),
    "centroids": dict(_POINT, subarea_id="text", fi="real", raw_excess="int", area_km2="real"),
    "confluences": dict(
        _POINT,
        out="int",
        profile="text",
        header="int",
        title="text",
        excess="int",
        fi_table="text",
        background="text",
        no_print="int",
    ),
    "reaches": dict(
        id="text",
        name="text",
        up_id="text",
        down_id="text",
        length_km="real",
        s="real",
        t="int",
        shift="int",
        seq="int",
    ),
}
FIELDS = {
    **_SPATIAL,
    "controls": dict(
        seq="int",
        kind="text",
        node_id="text",
        reach_id="text",
        ref_id="text",
        code="text",
        station="text",
        shift="int",
        store_id="int",
        label="text",
        **hydraulics.FIELDS["controls"],
    ),
    "structures": hydraulics.FIELDS["structures"],
    "curves": hydraulics.FIELDS["curves"],
}
_Row = dict[str, Any]
_XY = tuple[float, float]


def _types() -> dict[str, int]:
    from osgeo import ogr

    return dict(basins=ogr.wkbPolygon, centroids=ogr.wkbPoint, confluences=ogr.wkbPoint, reaches=ogr.wkbLineString)


def _create(path: Path, names: list[str], crs: Any) -> None:
    from osgeo import ogr

    types = dict(text=ogr.OFTString, int=ogr.OFTInteger, real=ogr.OFTReal)
    ds = ogr.GetDriverByName("GPKG").CreateDataSource(str(path))
    if ds is None:
        raise OSError(f"Cannot create {path}")
    for name in names:
        layer = ds.CreateLayer(name, crs if name in _SPATIAL else None, _types().get(name, ogr.wkbNone))
        if layer is None:
            raise OSError(f"Cannot create {name}")
        for field_name, kind in FIELDS[name].items():
            if layer.CreateField(ogr.FieldDefn(field_name, types[kind])) != 0:
                raise OSError(f"Cannot create {name}.{field_name}")
        if layer.SyncToDisk() != 0:
            raise OSError(f"Cannot flush {name}")
    ds.FlushCache()


def create_template(path: Path, epsg: int, advanced: bool = False) -> None:
    """Create one .gpkg or one file per layer in a directory, without replacing files."""
    from osgeo import osr

    crs = osr.SpatialReference()
    if crs.ImportFromEPSG(epsg) != 0:
        raise ValueError(f"Unknown EPSG:{epsg}")
    validate_projected_crs({"template": crs.ExportToWkt()}, layers=("template",))
    names = list(FIELDS if advanced else _SPATIAL)
    combined = path.suffix.lower() == ".gpkg"
    folder = path.parent if combined else path
    folder.mkdir(parents=True, exist_ok=True)
    if not combined:
        existing = next((entry for entry in sorted(folder.iterdir()) if entry.suffix.lower() == ".gpkg"), None)
        if existing is not None:
            raise FileExistsError(existing)
    outputs = {path: names} if combined else {folder / f"{name}.gpkg": [name] for name in names}
    for target in outputs:
        if target.exists():
            raise FileExistsError(target)
    with TemporaryDirectory(dir=folder) as tmp:
        for target, layers in outputs.items():
            _create(Path(tmp) / target.name, layers, crs)
        published = []
        try:
            for target in outputs:
                target.hardlink_to(Path(tmp) / target.name)
                published.append(target)
        except OSError:
            for target in published:
                target.unlink()
            raise


@dataclass
class LayerData(VectorLayer):
    """Provider records and single-part XY geometries in corresponding order.

    Spatial layers carry a projected CRS definition. Tables carry records only.
    """

    rows: list[_Row]
    xy: list[list[_XY]] = field(default_factory=list)
    crs: str = ""

    def geometry(self, i: int) -> list[_XY]:
        """Return the geometry at the given record index."""
        return self.xy[i]

    def record(self, i: int) -> _Row:
        """Return the attributes at the given record index."""
        return self.rows[i]

    def __len__(self) -> int:
        """Return the record count."""
        return len(self.rows)


def _read_ogr_layer(layer: Any, name: str) -> LayerData:
    data = LayerData([])
    if name in _SPATIAL:
        if layer.GetSpatialRef() is None or layer.GetGeomType() != _types()[name]:
            raise ValueError(f"{name}: expected projected single-part XY geometry of the declared type")
        data.crs = layer.GetSpatialRef().ExportToWkt()
    for feature in layer:
        data.rows.append(feature.items())
        if name not in _SPATIAL:
            continue
        where = f"{name} feature {feature.GetFID()}"
        shape = feature.GetGeometryRef()
        if shape is None or shape.IsEmpty() or shape.GetGeometryType() != _types()[name]:
            raise ValueError(f"{where}: missing or invalid single-part XY geometry")
        if name == "basins":
            if shape.GetGeometryCount() != 1:
                raise ValueError(f"{where}: holes are unsupported")
            shape = shape.GetGeometryRef(0)
        data.xy.append(shape.GetPoints())
    return data


def load_layers(path: Path) -> dict[str, LayerData]:
    """Read recognized layers from a combined GeoPackage or a split model directory."""
    from osgeo import ogr

    layers: dict[str, LayerData] = {}
    files = sorted(p for p in path.iterdir() if p.suffix.lower() == ".gpkg") if path.is_dir() else [path]
    for file in files:
        ds = ogr.Open(str(file), 0)
        if ds is None or ds.GetDriver().GetName() != "GPKG":
            raise ValueError(f"Cannot open GeoPackage {file}")
        for layer in ds:
            name = layer.GetName()
            if name in FIELDS:
                if name in layers:
                    raise ValueError(f"Duplicate layer {name} in {file}")
                layers[name] = _read_ogr_layer(layer, name)
    return layers


def _normalise_layer(layer: LayerData, name: str) -> LayerData:
    spatial = name in _SPATIAL
    if spatial and len(layer.xy) != len(layer.rows):
        raise ValueError(f"{name}: each feature requires one geometry")
    if not spatial and (layer.xy or layer.crs):
        raise ValueError(f"{name}: expected a table without geometry or CRS")
    data = LayerData([], [list(vertices) for vertices in layer.xy], layer.crs)
    for i, values in enumerate(layer.rows):
        where = f"{name} feature {i}"
        row = {key: value for key, value in values.items() if value is not None and key in FIELDS[name]}
        if name == "reaches":
            for old, short in (("upstream_id", "up_id"), ("downstream_id", "down_id")):
                if values.get(old) is not None and row.setdefault(short, values[old]) != values[old]:
                    raise ValueError(f"{where}: conflicting {old} and {short}")
        for key, value in row.items():
            if FIELDS[name][key] == "int" and type(value) is not int:
                raise ValueError(f"{where}: {key} must be an integer")
            if FIELDS[name][key] == "real" and (type(value) not in (int, float) or not math.isfinite(value)):
                raise ValueError(f"{where}: {key} must be finite numeric data")
        data.rows.append(row)
        if spatial:
            vertices = data.xy[i]
            if (name in ("centroids", "confluences") and len(vertices) != 1) or not vertices:
                raise ValueError(f"{where}: missing or invalid single-part XY geometry")
            if any(len(point) != 2 or not all(math.isfinite(value) for value in point) for point in vertices):
                raise ValueError(f"{where}: geometry requires finite XY coordinates")
    return data


_CODES = {
    "start": (1, 11),
    "add": (2, 12),
    "store": (3,),
    "join": (4, 14),
    "route": (5, 15),
    "storage": (6, 16),
    "output": (7, "7.1", "7.2"),
    "translate": (8, 18),
    "transfer": (9, 19),
}


def _operation(
    row: _Row, sources: dict[str, str], structures: list[_Row], curves: list[_Row], directory: Path | None
) -> CatgOperation:
    kind = row.get("kind")
    if kind not in _CODES:
        raise ValueError(f"Unknown kind {kind!r}")
    codes = _CODES[kind]
    token = str(row.get("code", codes[0]))
    code = next((c for c in codes if str(c) == token), None)
    if code is None:
        raise ValueError(f"Invalid code {token!r} for {kind}")
    node = physical_id(row.get("node_id"), "node_id")
    kwargs: dict[str, Any] = {}
    allowed = {"seq", "kind", "code", "node_id", "label"}
    if kind in ("start", "add", "route", "translate"):
        allowed.add("reach_id")
        kwargs["reach_id"] = row.get("reach_id")
    if kind in ("start", "add"):
        if node not in sources:
            raise ValueError(f"No centroid at {node}")
        kwargs["subarea_id"] = sources[node]
    if kind in ("storage", "transfer"):
        allowed.update(hydraulics.FIELDS["controls"])
        allowed.update(("ref_id", "station"))
        if kind == "transfer":
            allowed.add("store_id")
        kwargs.update(hydraulics.hydraulic_kwargs(row, structures, curves, directory))
    if kind == "output":
        allowed.update(("station", "ref_id"))
        kwargs["output_id"] = row.get("ref_id")
        if code == "7.1":
            kwargs["graphical_station_label"] = row.get("station")
        else:
            kwargs["physical_print"] = row.get("station", node)
    if kind == "translate":
        allowed.add("shift")
        kwargs["translation_increments"] = row.get("shift")
    if extra := row.keys() - allowed:
        raise ValueError(f"Unexpected fields for {kind}: {sorted(extra)}")
    return CatgOperation(code, node, label=row.get("label", ""), **kwargs)


def _basin_ids(basins: LayerData, points: LayerData) -> None:
    # Legacy polygons need no attributes. Preserve explicit joins, checking containment below.
    shapes = [geometry.ogr_polygon(vertices) for vertices in basins.xy]
    index = EnvelopeIndex(shape.GetEnvelope() for shape in shapes)
    for i, row in enumerate(points.rows):
        point = points.xy[i][0]
        matches = [j for j in index.candidates(*point) if geometry.contains(shapes[j], point)]
        if len(matches) != 1:
            raise ValueError(f"centroids {row['id']}: expected exactly one containing basin")
        basin = basins.rows[matches[0]]
        basin.setdefault("id", row.get("subarea_id", row["id"]))
        row.setdefault("subarea_id", basin["id"])


def _flag(row: _Row, field: str) -> bool:
    if row.get(field, 0) not in (0, 1):
        raise ValueError(f"{row.get('id')}: {field} must be 0 or 1")
    return bool(row.get(field))


def read_model(path: Path, *, tolerance_m: float = 0.01) -> CatgModel:
    """Read saved edits, infer simple tree operations or bind explicit controls, and validate."""
    return read_layers(load_layers(path), directory=path if path.is_dir() else path.parent, tolerance_m=tolerance_m)


def read_layers(
    layers: dict[str, LayerData],
    *,
    directory: Path | None = None,
    tolerance_m: float = 0.01,
    legacy_natural_slopes: bool = False,
) -> CatgModel:
    """Build a CATG model from saved or in-memory spatial layers and tables.

    Prescribed STM assets resolve relative to the explicitly supplied directory.
    Set legacy_natural_slopes for older layer schemas that populated the unused
    slope field of natural reaches. Caller records and geometries are preserved.
    """
    missing = _SPATIAL.keys() - layers.keys()
    if missing:
        raise ValueError(f"Missing layers: {sorted(missing)}")
    layers = {name: _normalise_layer(layer, name) for name, layer in layers.items() if name in FIELDS}
    crs = {name: layers[name].crs for name in _SPATIAL}
    validate_projected_crs(crs, layers=tuple(_SPATIAL))
    node_rows: dict[str, _Row] = {}
    xy: dict[str, _XY] = {}
    outlets = []
    for name in ("centroids", "confluences"):
        for i, row in enumerate(layers[name].rows):
            key = physical_id(row.get("id"), f"{name} feature {i}")
            if key in xy:
                raise ValueError(f"Duplicate node {key}")
            xy[key] = layers[name].xy[i][0]
            node_rows[key] = row
            if name == "confluences":
                if "out" not in row:
                    raise ValueError(f"confluences {key}: missing out")
                if _flag(row, "out"):
                    outlets.append(key)
                elif extra := row.keys() & {
                    "profile",
                    "header",
                    "title",
                    "excess",
                    "fi_table",
                    "background",
                    "no_print",
                }:
                    raise ValueError(f"confluences {key}: outlet-only fields {sorted(extra)}")
    if len(outlets) != 1:
        raise ValueError("confluences: set out=1 on exactly one outlet")
    outlet = outlets[0]
    settings = node_rows[outlet]
    profile = CatgProfile(settings.get("profile", "6.45"))
    assumptions = []
    if "profile" not in settings:
        assumptions.append("CATG profile defaults to 6.45.")
    if "title" not in settings:
        assumptions.append("CATG title defaults to QGIS catchment.")
    nodes = tuple(
        CatgNode(key, row.get("name", key), *xy[key], outlet=key == outlet, terminal_excess=row.get("excess", 0))
        for key, row in sorted(node_rows.items())
    )
    points, basins, lines = (layers[k] for k in ("centroids", "basins", "reaches"))
    _basin_ids(basins, points)
    sources = {row["id"]: row["subarea_id"] for row in points.rows}
    areas = tuple(
        CatgSubarea(
            row["subarea_id"],
            row["id"],
            Decimal(str(row.get("area_km2", 0))),
            Decimal(0),
            CatgAreaProvenance("caller-supplied", row["subarea_id"]) if "area_km2" in row else None,
            raw_excess=_flag(row, "raw_excess"),
        )
        for row in points.rows
    )
    reach_rows = {physical_id(row.get("id"), "reaches.id"): row for row in lines.rows}
    if len(reach_rows) != len(lines):
        raise ValueError("reaches: duplicate id")
    line_xy = {row["id"]: lines.xy[i] for i, row in enumerate(lines.rows)}
    infer = not any("up_id" in row or "down_id" in row for row in lines.rows)
    controls, structures, curves = (layers[k].rows if k in layers else [] for k in ("controls", "structures", "curves"))
    storage_edges = [
        (physical_id(row.get("node_id"), "controls.node_id"), physical_id(row["outlet_id"], "controls.outlet_id"))
        for row in controls
        if row.get("kind") == "storage" and "outlet_id" in row
    ]
    directions = orient(xy, line_xy, outlet, tolerance_m, storage_edges=storage_edges) if infer else {}
    if directions:
        assumptions.append("Reach directions were inferred toward the outlet from the connected network.")
    endpoints = EndpointIndex(xy)
    reaches = []
    for key, row in sorted(reach_rows.items()):
        if legacy_natural_slopes and row.get("t") == ReachType.NATURAL.value and "s" in row:
            if row["s"] != 0:
                assumptions.append(f"Reach {key!r}: unused legacy natural slope was set to zero.")
            row["s"] = 0
        if infer:
            row["up_id"], row["down_id"] = directions[key]
        up = row["upstream_id"] = physical_id(row.get("up_id"), f"reaches {key}.up_id")
        down = row["downstream_id"] = physical_id(row.get("down_id"), f"reaches {key}.down_id")
        coords = directed_line(
            line_xy[key],
            endpoints,
            upstream_id=up,
            downstream_id=down,
            tolerance_m=tolerance_m,
            location=f"reaches {key}",
        )
        if "length_km" not in row:
            row["length_km"] = round(math.fsum(math.dist(a, b) for a, b in zip(coords, coords[1:])) / 1000, 3)
            assumptions.append(f"Reach {key!r}: routing length was calculated from the line and rounded to 0.001 km.")
        bends = coords[1:-1]
        if not bends or len(bends) > profile.max_midpoints:
            # The schematic has fewer vertices than a typical surveyed polyline.
            # Sample by chainage, independently of the engineering routing length.
            from osgeo import ogr

            shape = ogr.Geometry(ogr.wkbLineString)
            for x, y in coords:
                shape.AddPoint_2D(x, y)
            count = min(profile.max_midpoints, max(1, len(bends)))
            bends = tuple(shape.Value(shape.Length() * i / (count + 1)).GetPoint_2D(0) for i in range(1, count + 1))
        default = "" if profile in (CatgProfile.GE_645_FF, CatgProfile.GE_652_TT) else key
        reaches.append(
            CatgReach(
                key,
                row.get("name", default),
                up,
                down,
                Decimal(0),
                Decimal(0),
                bends[0][0],
                bends[0][1],
                additional_midpoints=bends[1:],
            )
        )
    hydraulics.validate_children(controls, structures, curves)
    drawings = []
    if controls:
        if any(
            row.keys() & {"gauge", "station", "print_out", "shift", "seq"} for row in (*node_rows.values(), *lines.rows)
        ):
            raise ValueError("Explicit controls: clear automatic station/gauge/print_out/shift/seq fields")
        seqs = [row.get("seq") for row in controls]
        if any(v is None or v <= 0 for v in seqs) or len(set(seqs)) != len(seqs):
            raise ValueError("controls.seq must be unique positive integers")
        ops = []
        for row in sorted(controls, key=lambda r: r["seq"]):
            try:
                ops.append(_operation(row, sources, structures, curves, directory))
                if row["kind"] == "transfer" and (drawing := hydraulics.transfer_drawing(row)):
                    drawings.append(drawing)
            except ValueError as exc:
                raise ValueError(f"controls seq {row['seq']}: {exc}") from exc
        operations = tuple(ops)
    else:
        assumptions.append("Control order was generated from the tree using sequence values and stable reach IDs.")
        if _flag(settings, "no_print"):
            raise ValueError("no_print=1 requires explicit controls")
        for key, row in node_rows.items():
            if "station" in row and not (row.get("print_out") or row.get("gauge") or key == outlet):
                raise ValueError(f"Node {key}: station requires a print or gauge")
            if "station" in row and row.get("gauge") == 1 and profile != CatgProfile.GE_652_TT:
                raise ValueError(f"Node {key}: actual gauge names belong in STM for this profile")
        operations = auto_operations(nodes, reaches, areas, node_rows, reach_rows, profile=profile)
    draft = CatgModel(
        settings.get("title", "QGIS catchment"),
        profile,
        nodes,
        tuple(reaches),
        areas,
        operations,
        reach_header=settings.get("header"),
        transfer_drawings=tuple(drawings),
        impervious_table=CatgImperviousTable(settings.get("fi_table", "profile-default")),
        background_reference=settings.get("background"),
        unprinted_outlet=_flag(settings, "no_print"),
        authoring_assumptions=tuple(assumptions),
    )
    return Builder().catg_from_layers(
        draft,
        crs=crs,
        endpoint_tolerance_m=tolerance_m,
        basins=basins,
        centroids=points,
        confluences=layers["confluences"],
        reaches=lines,
    )
