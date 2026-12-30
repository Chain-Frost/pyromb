"""Independent validation at the optional advanced GIS boundary."""

import math

import pytest
from test_gis_authoring_witness import SPLIT_NODE, SPLIT_REACHES, layers_for

from pyromb.core.gis._authoring_preflight import (
    EndpointIndex,
    directed_line,
    index_records,
    physical_id,
    require_join,
    validate_projected_crs,
    validate_split,
)


@pytest.mark.parametrize("value", [None, 1, True, "", " ", " A", "A ", float("nan")])
def test_invalid_physical_ids(value):
    with pytest.raises(ValueError, match="string ID"):
        physical_id(value, "reach")


def test_named_join_exact_and_order_independent():
    records = [{"reach_key": "r2"}, {"reach_key": "R2"}, {"reach_key": "r1"}]
    indexed = index_records(records, field="reach_key", kind="reach")
    require_join(indexed, ["r1", "R2", "r2"], kind="reach")
    assert indexed["r2"] is records[0]
    assert indexed["R2"] is records[1]


@pytest.mark.parametrize("records,match", [
    ([{}], "missing ID"),
    ([{"key": "r"}, {"key": "r"}], "duplicate ID"),
    ([{"key": None}], "string ID"),
])
def test_bad_join_records(records, match):
    with pytest.raises(ValueError, match=match):
        index_records(records, field="key", kind="reach")


@pytest.mark.parametrize("supplied,expected,match", [
    (("a",), ("b",), "missing IDs.*b.*unused IDs.*a"),
    (("a", "a"), ("a",), "duplicate supplied"),
    (("a",), ("a", "a"), "duplicate expected"),
])
def test_join_completeness(supplied, expected, match):
    with pytest.raises(ValueError, match=match):
        require_join(supplied, expected, kind="reach")


NODES = {"A": (0, 0), "B": (10, 0), "C": (10, 10)}
LINE = [(0, 0), (4, 2), (10, 0)]


def orient(points=LINE, nodes=NODES, upstream="A", downstream="B", tolerance=0):
    return directed_line(points, nodes, upstream_id=upstream, downstream_id=downstream,
                         tolerance_m=tolerance, location="R1")


def test_directed_line_is_independent_of_digitisation():
    reversed_line = LINE[::-1]
    assert orient(LINE) == orient(reversed_line) == tuple(LINE)
    assert reversed_line == LINE[::-1]


def test_tolerance_does_not_move_vertices():
    points = [(0.125, 0), (10, 0)]
    assert orient(points, tolerance=0.125) == tuple(points)
    with pytest.raises(ValueError, match="start endpoint matches"):
        orient(points, tolerance=math.nextafter(0.125, 0))


@pytest.mark.parametrize("tolerance", [-1, True, "0", float("nan"), float("inf"), 10**400])
def test_invalid_endpoint_tolerance(tolerance):
    with pytest.raises(ValueError, match="tolerance"):
        orient(tolerance=tolerance)


@pytest.mark.parametrize("kwargs,match", [
    ({"nodes": {**NODES, "D": (10, 0)}}, "end endpoint matches.*B.*D"),
    ({"downstream": "C"}, "endpoint ID mismatch"),
    ({"upstream": "absent"}, "unknown endpoint ID"),
    ({"downstream": "A"}, "IDs must differ"),
    ({"points": [(0, 0), (float("nan"), 1), (10, 0)]}, "finite real"),
    ({"points": [(0, 0), (0, 0)]}, "non-zero-length"),
    ({"points": [(0, 0, 0), (10, 0)]}, "two XY"),
    ({"points": [None, (10, 0)]}, "two XY"),
    ({"nodes": {**NODES, "D": (float("inf"), 0)}}, "finite real"),
])
def test_invalid_named_endpoint_geometry(kwargs, match):
    with pytest.raises(ValueError, match=match):
        orient(**kwargs)


@pytest.mark.parametrize("original,first,second,p", [
    ([(0, 0), (10, 10)], [(0, 0), (3, 3)], [(3, 3), (10, 10)], (3, 3)),
    (LINE, LINE[:2], LINE[1:], LINE[1]),
    ([(0, 0), (4, 2), (10, 0)], [(0, 0), (4, 2), (7, 1)], [(7, 1), (10, 0)], (7, 1)),
])
def test_valid_split(original, first, second, p):
    validate_split(original, first, second, split_point=p, location="R1")


@pytest.mark.parametrize("original,first,second,p,match", [
    (LINE, LINE, LINE, LINE[0], "interior"),
    (LINE, LINE, LINE, (5, 5), "off-line"),
    (LINE, [(0, 0), (7, 1)], [(7, 1), (10, 0)], (7, 1), "partition"),
    (LINE, LINE[:2], [(4, 2), (8, 1), (10, 0)], (4, 2), "partition"),
    (LINE, LINE[:2][::-1], LINE[1:], LINE[1], "partition"),
    ([(0, 0), (10, 10), (0, 10), (10, 0)], LINE, LINE, (5, 5), "ambiguous"),
    ([(0, 0), (4, 2), (0, 0), (10, 0)], LINE, LINE, (4, 2), "overlapping"),
    ([(0, 0), (0, 0), (10, 0)], LINE, LINE, (5, 0), "zero-length segment"),
    ([(0, 0), (10, 0), (5, 0)], [(0, 0), (10, 0)], [(10, 0), (5, 0)], (10, 0), "overlapping"),
    ([(0, 0), (10, 0)], [(0, 0), (5, 0)], [(5, 0.01), (10, 0)], (5, 0), "partition"),
])
def test_unsafe_split(original, first, second, p, match):
    with pytest.raises(ValueError, match=match):
        validate_split(original, first, second, split_point=p, location="R1")


def test_missing_crs_declaration_before_optional_import():
    with pytest.raises(ValueError, match="missing IDs.*basins"):
        validate_projected_crs({"nodes": "EPSG:28350"}, layers=("nodes", "basins"))


def test_equivalent_crs_authority_and_wkt():
    osr = pytest.importorskip("osgeo.osr")
    srs = osr.SpatialReference()
    assert srs.ImportFromEPSG(28350) == 0
    validate_projected_crs({"nodes": "EPSG:28350", "reaches": srs.ExportToWkt()}, layers=("nodes", "reaches"))


@pytest.mark.parametrize("value", ["EPSG:4326", "EPSG:28351", "EPSG:2227", "invalid", "", "EPSG:0"])
def test_incompatible_or_invalid_crs(value):
    pytest.importorskip("osgeo.osr")
    with pytest.raises(ValueError, match="reaches"):
        validate_projected_crs({"nodes": "EPSG:28350", "reaches": value}, layers=("nodes", "reaches"))


@pytest.mark.parametrize("case", ["mixed", "cross_station", "directed_storage", "diversion"])
def test_projected_witness_joins(case):
    layers = layers_for(case)
    rows = (*layers["centroids"], *layers["confluences"])
    nodes = {row.fields["id"]: row.points[0] for row in rows}
    reaches = index_records((row.fields for row in layers["reaches"]), field="id", kind="reach")
    require_join(reaches, (row.fields["id"] for row in layers["reaches"]), kind="reach")
    for row in layers["reaches"]:
        line = directed_line(row.points, nodes, upstream_id=row.fields["upstream_id"],
                             downstream_id=row.fields["downstream_id"], tolerance_m=0,
                             location=row.fields["id"])
        assert line[0] == nodes[row.fields["upstream_id"]]
        assert line[-1] == nodes[row.fields["downstream_id"]]
    sources = index_records((row.fields for row in layers["centroids"]), field="subarea_id", kind="source")
    require_join(sources, (row.fields["id"] for row in layers["basins"]), kind="basin")


def test_projected_witness_split():
    original = layers_for("mixed")["reaches"][1]
    first, second = SPLIT_REACHES
    validate_split(original.points, first.points, second.points,
                   split_point=SPLIT_NODE.points[0], location="r2")


@pytest.mark.parametrize("vertical", [False, True])
def test_indexed_matches_preserve_provider_order_and_circular_distance(vertical):
    points = {"first": (4.0, 3.0), "far": (-100.0, 0.0), "corner": (5.0, 5.0), "last": (-5.0, 0.0)}
    if vertical:
        points = {key: (y, x) for key, (x, y) in points.items()}
    index = EndpointIndex(points)
    assert index.matches(0.0, 0.0, 5.0) == ["first", "last"]
    assert index.matches(0.0, 0.0, math.nextafter(5.0, 0.0)) == []
    with pytest.raises(ValueError, match=r"start endpoint matches \['first', 'last'\]"):
        orient([(0, 0), points["far"]], index, "first", "far", 5.0)


def test_index_preserves_rounded_distance_boundary():
    # Computing the upper search bound as -1 + 1 would miss this candidate.
    index = EndpointIndex({"a": (1e-20, 0.0)})
    assert index.matches(-1.0, 0.0, 1.0) == ["a"]


def test_indexed_endpoints_match_direct_distance_scan():
    points = {str(i): (float(i % 20), float(i // 20)) for i in range(400)}
    index = EndpointIndex(points)
    for x, y in ((1.0, 9.0), (2.1, 15.1), (-1.0, -2.0), (10.0, 10.0)):
        for tolerance in (0.0, 0.15, 1.0, 2.5, 5.0, 100.0):
            expected = [k for k, (a, b) in points.items() if math.hypot(x - a, y - b) <= tolerance]
            assert index.matches(x, y, tolerance) == expected
