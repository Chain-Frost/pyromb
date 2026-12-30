"""Projected GIS inputs for existing direct CATG witnesses (issue #17).

Test-only attributes; not a production interchange schema. The direct typed
factories remain the computational oracle after the coordinator pins the
combined authoring API.
"""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pytest


XY = tuple[float, float]
D = Decimal
EPSG = 28350


@dataclass(frozen=True)
class Feature:
    points: tuple[XY, ...]
    fields: dict[str, str | int | float]


# Local offsets translated to a common projected metre grid. Neither these
# coordinates nor feature order specify the physical length or control order.
def xy(x: float, y: float) -> XY:
    return 400_000 + x, 6_500_000 + y


def node(name: str, x: float, y: float, *, outlet: bool = False) -> Feature:
    return Feature((xy(x, y),), {"id": name, "out": int(outlet)})


def source(name: str, subarea: str, x: float, y: float,
           width: int, height: int) -> tuple[Feature, Feature]:
    centroid = Feature((xy(x, y),), {"id": name, "subarea_id": subarea, "fi": 0.0})
    ring = tuple(xy(x + dx * width / 2, y + dy * height / 2)
                 for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)))
    return centroid, Feature(ring, {"id": subarea})


def reach(name: str, upstream: str, downstream: str, points: tuple[XY, ...],
          length: str, kind: int = 1, slope: float = 0.0) -> Feature:
    return Feature(points, {"id": name, "upstream_id": upstream, "downstream_id": downstream,
                            "length_km": length, "t": kind, "s": slope})


def layers_for(case: str) -> dict[str, tuple[Feature, ...]]:
    """Geometry for the named, independently authored direct reference cases."""
    if case == "mixed":  # test_catg_reaches.mixed
        a, sa = source("a", "source", 0, 0, 1000, 2000)
        nodes = (node("b", 1000, 100), node("c", 2000, 0), node("d", 3000, 100),
                 node("e", 4000, 0, outlet=True))
        points = (a.points[0], *(n.points[0] for n in nodes))
        edges = tuple(reach(f"r{i}", u, v, (points[i-1], points[i]), length, kind, slope)
                      for i, (u, v, length, kind, slope) in enumerate((
                          ("a", "b", "1.700", 1, 0.0), ("b", "c", "2.100", 2, 0.0015),
                          ("c", "d", "2.400", 3, 0.001), ("d", "e", "4.200", 4, 0.0),
                      ), 1))
        return {"centroids": (a,), "basins": (sa,), "confluences": nodes, "reaches": edges}
    if case == "cross_station":  # test_catg_mixed_topology.cross_station
        a, sa = source("a", "s1", 0, 0, 1000, 2750)
        c, sc = source("c", "s2", 2000, 0, 1000, 1000)
        return {"centroids": (c, a), "basins": (sa, sc),  # deliberately different orders
                "confluences": (node("out", 3000, 0, outlet=True), node("b", 1000, 0)),
                "reaches": (reach("r3", "c", "out", (xy(2000, 0), xy(3000, 0)), "1.4"),
                            reach("r1", "a", "b", (xy(1000, 0), xy(0, 0)), "0.65"),
                            reach("r2", "b", "c", (xy(1000, 0), xy(2000, 0)), "0.7"))}
    if case == "directed_storage":  # test_storage_graph.directed / mixed_storage
        a, sa = source("alpha", "a", 0, 0, 1000, 1000)
        b, sb = source("beta", "b", 0, 2000, 1000, 1000)
        return {"centroids": (b, a), "basins": (sa, sb),
                "confluences": (node("inlet", 1000, 0), node("join", 2000, 1000),
                                node("after", 3000, 1000), node("end", 4000, 1000, outlet=True)),
                "reaches": (reach("r1", "alpha", "inlet", (xy(0, 0), xy(1000, 0)), "1"),
                            reach("r2", "beta", "join", (xy(0, 2000), xy(2000, 1000)), "1"),
                            reach("r3", "after", "end", (xy(3000, 1000), xy(4000, 1000)), "1"))}
    if case == "diversion":  # test_catg_topology.diversion, both direction flags
        a, sa = source("a", "s", 0, 0, 1000, 2750)
        return {"centroids": (a,), "basins": (sa,),
                "confluences": (node("split", 600, 0), node("join", 1200, 0),
                                node("out", 1700, 0, outlet=True)),
                "reaches": (reach("source", "a", "split", (xy(0, 0), xy(600, 0)), "0.65"),
                            reach("main", "split", "join", (xy(600, 0), xy(1200, 0)), "0.7"),
                            reach("effluent", "split", "join",
                                  (xy(1200, 0), xy(900, 400), xy(600, 0)), "1.4"),
                            reach("tail", "join", "out", (xy(1200, 0), xy(1700, 0)), "0.5"))}
    raise ValueError(f"Unknown GIS witness {case!r}")


# Source IDs/areas are in *computational* order, not provider order.
EXPECTED_SOURCES = {"mixed": (("source", 2.0),),
                    "cross_station": (("s1", 2.75), ("s2", 1.0)),
                    "directed_storage": (("a", 1.0), ("b", 1.0)),
                    "diversion": (("s", 2.75),)}

# Storage links are not ordinary line reaches. They will be explicitly bound
# by the accepted storage controls. Neither proximity nor a tree traversal
# may invent these edges.
STORAGE_EDGES = (("basin-a", "inlet", "join"), ("basin-b", "join", "after"))

# Explicit physical replacement for mixed/r2: do not use plan-length ratios.
SPLIT_NODE = node("middle", 1500, 50)
SPLIT_REACHES = (reach("r2", "b", "middle", (xy(1000, 100), xy(1500, 50)), "0.800", 2, 0.001),
                 reach("r2-tail", "middle", "c", (xy(1500, 50), xy(2000, 0)), "1.300", 2, 0.0018))


@pytest.mark.parametrize("case", tuple(EXPECTED_SOURCES))
def test_projected_witness_integrity(case: str) -> None:
    layers = layers_for(case)
    nodes = {n.fields["id"]: n.points[0] for name in ("centroids", "confluences") for n in layers[name]}
    assert len(nodes) == len(layers["centroids"]) + len(layers["confluences"])
    assert len({r.fields["id"] for r in layers["reaches"]}) == len(layers["reaches"])
    for r in layers["reaches"]:
        assert {r.points[0], r.points[-1]} == {nodes[r.fields["upstream_id"]], nodes[r.fields["downstream_id"]]}
        assert D(str(r.fields["length_km"])) > 0
    polygons = {p.fields["id"]: p.points for p in layers["basins"]}
    expected = dict(EXPECTED_SOURCES[case])
    assert set(polygons) == expected.keys()
    for centroid in layers["centroids"]:
        key = centroid.fields["subarea_id"]
        polygon = polygons[key]
        xs, ys = zip(*polygon)
        x, y = centroid.points[0]
        assert min(xs) < x < max(xs) and min(ys) < y < max(ys)
        assert polygon[0] == polygon[-1]
        assert (max(xs) - min(xs)) * (max(ys) - min(ys)) / 1e6 == expected[key]


def test_split_witness_has_exact_endpoints_and_physical_length() -> None:
    old = layers_for("mixed")["reaches"][1]
    first, second = SPLIT_REACHES
    assert first.fields["id"] == old.fields["id"]
    assert second.fields["id"] not in {r.fields["id"] for r in layers_for("mixed")["reaches"]}
    assert first.points[0] == old.points[0] and second.points[-1] == old.points[-1]
    assert first.points[-1] == second.points[0] == SPLIT_NODE.points[0]
    assert sum(D(str(r.fields["length_km"])) for r in SPLIT_REACHES) == D(str(old.fields["length_km"]))
    assert first.fields["s"] != second.fields["s"]


def ogr_layers(case: str, directory: Path):
    """Write real projected GeoPackages; consume the existing OGR Vector adapter."""
    ogr = pytest.importorskip("osgeo.ogr")
    osr = pytest.importorskip("osgeo.osr")
    from conftest import Vector

    srs = osr.SpatialReference()
    assert srs.ImportFromEPSG(EPSG) == 0
    assert srs.IsProjected() and srs.GetLinearUnits() == 1.0
    types = {"centroids": ogr.wkbPoint, "confluences": ogr.wkbPoint,
             "basins": ogr.wkbPolygon, "reaches": ogr.wkbLineString}
    result = {}
    for name, rows in layers_for(case).items():
        path = directory / f"{name}.gpkg"
        dataset = ogr.GetDriverByName("GPKG").CreateDataSource(str(path))
        assert dataset is not None
        layer = dataset.CreateLayer(name, srs=srs, geom_type=types[name])
        for field, value in rows[0].fields.items():
            field_type = {str: ogr.OFTString, int: ogr.OFTInteger, float: ogr.OFTReal}[type(value)]
            assert layer.CreateField(ogr.FieldDefn(field, field_type)) == 0
        for row in rows:
            feature = ogr.Feature(layer.GetLayerDefn())
            for key, value in row.fields.items():
                feature.SetField(key, value)
            geom = ogr.Geometry(ogr.wkbLinearRing if name == "basins" else types[name])
            for x, y in row.points:
                geom.AddPoint_2D(x, y)
            if name == "basins":
                polygon = ogr.Geometry(ogr.wkbPolygon)
                polygon.AddGeometry(geom)
                geom = polygon
            assert geom.IsValid()
            feature.SetGeometry(geom)
            assert layer.CreateFeature(feature) == 0
        feature = layer = dataset = None
        vector = Vector(str(path))
        actual_srs = vector.dataset.GetLayer().GetSpatialRef()
        assert actual_srs.IsSame(srs)
        assert len(vector) == len(rows)
        for i, row in enumerate(rows):
            assert vector.record(i) == row.fields
            assert tuple(vector.geometry(i)) == row.points
        result[name] = vector
    return result


@pytest.mark.parametrize("case", tuple(EXPECTED_SOURCES))
def test_existing_ogr_boundary_with_projected_witnesses(case: str, tmp_path: Path) -> None:
    vectors = ogr_layers(case, tmp_path)
    from pyromb import Builder, Catchment

    builder = Builder()
    basins = builder.basin(vectors["centroids"], vectors["basins"])
    sources = {f.fields["id"]: f.fields["subarea_id"] for f in layers_for(case)["centroids"]}
    assert {sources[b.name]: b.area for b in basins} == dict(EXPECTED_SOURCES[case])
    catchment = Catchment(builder.confluence(vectors["confluences"]), basins,
                          builder.reach(vectors["reaches"]))
    if case == "diversion":
        with pytest.raises(ValueError, match="cycle or parallel"):
            catchment.connect(tolerance=0)
    elif case == "directed_storage":
        with pytest.raises(ValueError, match="Disconnected"):
            catchment.connect(tolerance=0)
    else:
        catchment.connect(tolerance=0)
