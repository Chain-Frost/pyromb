"""Regression tests for robust centroid-to-basin assignment."""

from __future__ import annotations

import pytest

from pyromb import Builder, VectorLayer


class MemoryLayer(VectorLayer):
    def __init__(self, features: list[tuple[list[tuple[float, float]], dict[str, object]]]) -> None:
        self.features = features

    def geometry(self, i: int) -> list[tuple[float, float]]:
        return self.features[i][0]

    def record(self, i: int) -> dict[str, object]:
        return self.features[i][1]

    def __len__(self) -> int:
        return len(self.features)


def rectangle(x0: float, x1: float) -> list[tuple[float, float]]:
    return [(x0, 0), (x1, 0), (x1, 10), (x0, 10), (x0, 0)]


@pytest.fixture
def ogr_backend():
    # Production uses OGR packaged with QGIS. Plain Python test environments
    # without GDAL can still execute the other Builder validation tests.
    return pytest.importorskip("osgeo.ogr")


def test_containment_not_nearest_polygon_centroid(ogr_backend):
    # A centroid near the end of a long basin is far closer to the small
    # neighbouring polygon's centre. Nearest-centre matching repeated B.
    basins = MemoryLayer([
        (rectangle(0, 1000), {}),
        (rectangle(1000, 1010), {}),
    ])
    centroids = MemoryLayer([
        ([(999, 5)], {"id": "A", "fi": 0.1}),
        ([(1005, 5)], {"id": "B", "fi": 0.2}),
    ])
    result = Builder().basin(centroids, basins)
    assert [b.name for b in result] == ["A", "B"]
    assert [b.area for b in result] == pytest.approx([0.01, 0.0001])
    assert [b.fi for b in result] == pytest.approx([0.1, 0.2])


def test_centroid_outside_all_polygons_is_error(ogr_backend):
    basins = MemoryLayer([(rectangle(0, 10), {})])
    centroids = MemoryLayer([([(20, 5)], {"id": "outside", "fi": 0.0})])
    with pytest.raises(ValueError, match="exactly one basin"):
        Builder().basin(centroids, basins)


def test_overlapping_basin_polygons_are_ambiguous(ogr_backend):
    basins = MemoryLayer([
        (rectangle(0, 10), {}),
        (rectangle(5, 15), {}),
    ])
    centroids = MemoryLayer([([(7, 5)], {"id": "overlap", "fi": 0.0})])
    with pytest.raises(ValueError, match="exactly one basin"):
        Builder().basin(centroids, basins)


@pytest.mark.parametrize("left", [5, 10 - 1e-9])
def test_shared_area_away_from_both_centroids_is_rejected(ogr_backend, left):
    basins = MemoryLayer([(rectangle(0, 10), {}), (rectangle(left, 15), {})])
    centroids = MemoryLayer([
        ([(2, 5)], {"id": "A", "fi": 0.0}),
        ([(13, 5)], {"id": "B", "fi": 0.0}),
    ])
    with pytest.raises(ValueError, match="features 0 and 1 overlap in area"):
        Builder().basin(centroids, basins)


def test_nested_basins_keep_ambiguous_centroid_diagnostic(ogr_backend):
    inner = [(4, 4), (6, 4), (6, 6), (4, 6)]
    basins = MemoryLayer([(rectangle(0, 10), {}), (inner, {})])
    centroids = MemoryLayer([
        ([(2, 5)], {"id": "outer", "fi": 0.0}),
        ([(5, 5)], {"id": "inner", "fi": 0.0}),
    ])
    with pytest.raises(ValueError, match="inner.*exactly one basin"):
        Builder().basin(centroids, basins)


@pytest.mark.parametrize("second", [
    [(10, 0), (10, 10), (0, 10)],  # shared diagonal
    [(10, 0), (10, 10), (1, 10)],  # shared vertex
    [(10, 2), (10, 10), (2, 10)],  # gap despite intersecting envelopes
])
def test_diagonal_contact_and_disjoint_interiors_are_allowed(ogr_backend, second):
    first = [(0, 0), (10, 0), (0, 10)]
    basins = MemoryLayer([(first, {}), (second, {})])
    centroids = MemoryLayer([
        ([(2, 2)], {"id": "A", "fi": 0.0}),
        ([(9, 9)], {"id": "B", "fi": 0.0}),
    ])
    assert [b.name for b in Builder().basin(centroids, basins)] == ["A", "B"]


def test_failed_overlay_does_not_certify_disjoint_basins(ogr_backend, monkeypatch):
    basins = MemoryLayer([(rectangle(0, 10), {}), (rectangle(5, 15), {})])
    centroids = MemoryLayer([
        ([(2, 5)], {"id": "A", "fi": 0.0}),
        ([(13, 5)], {"id": "B", "fi": 0.0}),
    ])
    monkeypatch.setattr(ogr_backend.Geometry, "Intersection", lambda left, right: None)
    with pytest.raises(ValueError, match="features 0 and 1.*could not check overlap"):
        Builder().basin(centroids, basins)


def test_two_centroids_in_one_basin_is_error(ogr_backend):
    basins = MemoryLayer([(rectangle(0, 10), {})])
    centroids = MemoryLayer([
        ([(2, 5)], {"id": "A", "fi": 0.0}),
        ([(8, 5)], {"id": "B", "fi": 0.0}),
    ])
    with pytest.raises(ValueError, match="multiple centroids"):
        Builder().basin(centroids, basins)


def test_basin_without_a_centroid_is_error(ogr_backend):
    basins = MemoryLayer([
        (rectangle(0, 10), {}),
        (rectangle(20, 30), {}),
    ])
    centroids = MemoryLayer([([(2, 5)], {"id": "A", "fi": 0.0})])
    with pytest.raises(ValueError, match="without centroids"):
        Builder().basin(centroids, basins)


def test_invalid_polygon_is_error(ogr_backend):
    crossed = [(0, 0), (10, 10), (0, 10), (10, 0), (0, 0)]
    basins = MemoryLayer([(crossed, {})])
    centroids = MemoryLayer([([(2, 5)], {"id": "A", "fi": 0.0})])
    with pytest.raises(ValueError, match="invalid"):
        Builder().basin(centroids, basins)


def test_missing_reach_field_is_reported_without_ogr():
    reach = MemoryLayer([([(0, 0), (1, 1)], {"id": "R", "t": 1})])
    with pytest.raises(ValueError, match="missing required field 's'"):
        Builder().reach(reach)


def test_invalid_confluence_geometry_is_reported_without_ogr():
    confluence = MemoryLayer([
        ([(0, 0), (1, 1)], {"id": "C", "out": True}),
    ])
    with pytest.raises(ValueError, match="exactly one point"):
        Builder().confluence(confluence)


def test_boundary_centroid_is_error(ogr_backend):
    with pytest.raises(ValueError, match="exactly one basin"):
        Builder().basin(
            MemoryLayer([([(0, 5)], {"id": "boundary", "fi": 0.0})]),
            MemoryLayer([(rectangle(0, 10), {})]),
        )


def test_missing_centroid_attribute_is_error(ogr_backend):
    with pytest.raises(ValueError, match="missing required field 'fi'"):
        Builder().basin(
            MemoryLayer([([(5, 5)], {"id": "A"})]),
            MemoryLayer([(rectangle(0, 10), {})]),
        )


def test_zero_length_reach_is_error():
    with pytest.raises(ValueError, match="non-zero-length"):
        Builder().reach(MemoryLayer([
            ([(0, 0), (0, 0)], {"id": "R", "t": 1, "s": 0.01}),
        ]))


@pytest.mark.parametrize("point", [
    (float("nan"), 0), (float("inf"), 0), ("invalid", 0), (0,),
])
def test_invalid_reach_coordinates_are_rejected_by_builder(point):
    with pytest.raises(ValueError, match="Reach feature 0.*coordinates"):
        Builder().reach(MemoryLayer([
            ([(0, 0), point, (10, 0)], {"id": "R", "t": 1, "s": 0.01}),
        ]))


def test_duplicate_catchment_ids_are_error(ogr_backend):
    with pytest.raises(ValueError, match="duplicate.*id"):
        Builder().basin(
            MemoryLayer([
                ([(5, 5)], {"id": "A", "fi": 0.0}),
                ([(25, 5)], {"id": "A", "fi": 0.0}),
            ]),
            MemoryLayer([(rectangle(0, 10), {}), (rectangle(20, 30), {})]),
        )


@pytest.mark.parametrize(
    "category,geometry,record,expected",
    [
        ("Confluence", [], {"id": "OUT", "out": 1}, "Confluence feature 0"),
        ("Reach", [], {"id": "R", "t": 1, "s": 0.01}, "Reach feature 0"),
        ("Centroid", [], {"id": "B1", "fi": 0.0}, "Centroid feature 0"),
        ("Basin", [], {}, "Basin polygon feature 0"),
    ],
)
def test_geometryless_features_raise_actionable_errors(
    category, geometry, record, expected
):
    """Missing feature geometry is not an IndexError (issues #13, #21)."""
    layer = MemoryLayer([(geometry, record)])
    builder = Builder()
    with pytest.raises(ValueError, match=rf"{expected} has no geometry.*QGIS"):
        if category == "Confluence":
            builder.confluence(layer)
        elif category == "Reach":
            builder.reach(layer)
        elif category == "Centroid":
            pytest.importorskip("osgeo.ogr")
            builder.basin(layer, MemoryLayer([(rectangle(0, 10), {})]))
        else:
            builder.basin(
                MemoryLayer([([(5, 5)], {"id": "B1", "fi": 0.0})]),
                layer,
            )


@pytest.mark.parametrize("coordinates", [[None], [(0,)], [3]])
def test_malformed_single_point_reports_valueerror(coordinates):
    with pytest.raises(ValueError, match="Confluence feature 0 has invalid coordinates"):
        Builder().confluence(
            MemoryLayer([(coordinates, {"id": "OUT", "out": True})])
        )


def test_basin_lookup_limits_ogr_checks_and_preserves_centroid_order(ogr_backend, monkeypatch):
    from pyromb.math import geometry

    calls = []
    contains = geometry.contains

    def record_call(polygon, point):
        calls.append(point)
        return contains(polygon, point)

    monkeypatch.setattr(geometry, "contains", record_call)
    polygons = MemoryLayer([(rectangle(i, i + 1), {}) for i in range(100)])
    points = MemoryLayer([([(i + 0.5, 5)], {"id": str(i), "fi": 0.0}) for i in reversed(range(100))])
    result = Builder().basin(points, polygons)
    assert [b.name for b in result] == [str(i) for i in reversed(range(100))]
    assert len(calls) == 100


def test_long_basin_envelope_remains_candidate_after_shorter_neighbours(ogr_backend):
    polygons = MemoryLayer([(rectangle(0, 100), {}), (rectangle(10, 20), {}), (rectangle(80, 95), {})])
    points = MemoryLayer([([(90, 5)], {"id": "A", "fi": 0.0})])
    with pytest.raises(ValueError, match=r"matched \[0, 2\]"):
        Builder().basin(points, polygons)
