"""Read-only network checks against native authoring identities and legacy orientations."""

import csv
import json
from dataclasses import replace
from decimal import Decimal as D
from decimal import localcontext
from typing import cast

import pytest
from test_catg_topology import diversion
from test_storage_graph import directed

from pyromb import Catchment, CatgValidationError
from pyromb.core.attributes.basin import Basin
from pyromb.core.attributes.confluence import Confluence
from pyromb.core.attributes.reach import Reach
from pyromb.network import inspect_features, inspect_network


def test_directed_stores_and_branch_membership() -> None:
    model = directed()
    before = model.render()
    view = inspect_network(model)
    assert view.diagnostics == ()
    assert view.upstream_nodes("join") == ("alpha", "beta", "inlet")
    assert view.downstream_nodes("alpha") == ("inlet", "join", "after", "end")
    assert view.upstream_storages("end") == ("basin-a", "basin-b")
    assert view.upstream_reaches("end") == ("r1", "r2", "r3")
    assert view.contributing_area_km2("end") == 2
    assert view.interstation_areas == model.preview().interstation_areas
    assert view.impervious_fraction("end") == 0
    assert tuple(tuple(e.identifier for e in path) for path in view.paths_to_outlet("alpha")) == (
        ("r1", "basin-a", "basin-b", "r3"),
    )
    assert len(view.connected_components()) == 1
    assert model.render() == before
    with pytest.raises(KeyError):
        view.upstream_nodes("missing")


def test_diversion_distinct_links_unique_contributors_and_stable_json() -> None:
    model = diversion()
    view = inspect_network(model)
    assert view.find_cycles() == ()
    assert view.upstream_reaches("join") == ("source", "main", "effluent")
    assert view.contributing_subareas("out") == ("s",)
    with localcontext() as context:
        context.prec = 1
        assert view.contributing_area_km2("out") == D("2.75")
    assert [path[0].identifier for path in view.paths_to_outlet("split")] == ["main", "effluent"]
    assert view.to_json() == inspect_network(model).to_json()
    assert json.loads(view.to_json())["subareas"][0]["area_km2"] == "2.75"
    assert [row["identifier"] for row in csv.DictReader(view.to_csv().splitlines())] == [
        "source",
        "main",
        "effluent",
        "tail",
    ]


def test_independent_draft_failures_and_export_refusal() -> None:
    base = directed()
    model = base.derive(
        reaches=(
            replace(base.reaches[0], upstream="join"),
            replace(base.reaches[1], upstream="unknown"),
            *base.reaches[2:],
        ),
        subareas=(replace(base.subareas[0], node_id="missing"), base.subareas[1]),
    )
    view = inspect_network(model)
    assert view.find_cycles() == (("inlet", "join"),)
    assert {"missing_endpoint", "cycle", "unreachable", "subarea"} <= {i.code for i in view.diagnostics}
    assert next(i for i in view.diagnostics if i.code == "cycle").reach_ids == ("r1", "basin-a")
    with pytest.raises(ValueError, match="Resolve"):
        view.contributing_area_km2("end")
    with pytest.raises(CatgValidationError):
        model.render()


def test_legacy_preserves_dense_state_and_original_vertices() -> None:
    reach = Reach("R,1", [(10, 0), (5, 0), (0.5, 0)])
    model = Catchment([Confluence("OUT", 10, 0, True)], [Basin("B", 0, 0, 2.8, 0.14)], [reach])
    view = inspect_network(model, tolerance=0.5)
    assert model._incidenceMatrixDS == []
    assert [d.code for d in view.diagnostics] == ["reversed"]
    assert view.edges[0].points == ((0.5, 0), (5, 0), (10, 0))
    assert reach.getStart().coordinates() == (10, 0)
    assert view.edges[0].length_km == D("0.0095")
    assert view.impervious_fraction("OUT") == D("0.14")
    assert list(csv.DictReader(view.to_csv().splitlines()))[0]["identifier"] == "R,1"
    assert model.connect(0.5)[0][1, 0] == 0


def test_bad_features_without_constructible_catchment() -> None:
    view = inspect_features(
        [Confluence("OUT", 10, 0, True)],
        [Basin("B", 0, 0), Basin("B", 0, 0.1), Basin("C", 2, 3)],
        [Reach("A", [(0, 0), (10, 1)]), Reach("B", [(2, 3), (2, 3)])],
        tolerance=0.15,
        short_reach=1,
    )
    assert {"identifier", "near_nodes", "ambiguous", "unsnapped", "self_loop", "short", "disconnected"} <= {
        d.code for d in view.diagnostics
    }
    assert next(d for d in view.diagnostics if d.code == "unsnapped").points == ((10, 1), (10, 0))
    assert next(d for d in view.diagnostics if d.code == "ambiguous").points == ((0, 0), (0, 0), (0, 0.1))
    assert all(e.upstream is None for e in view.edges)


def test_crossing_is_warning_and_no_added_junction() -> None:
    view = inspect_features(
        [Confluence("O", 2, 2, True), Confluence("J", 2, 0)],
        [Basin("B1", 0, 0), Basin("B2", 0, 2)],
        [Reach("R1", [(0, 0), (2, 2)]), Reach("R2", [(0, 2), (2, 0)]), Reach("R3", [(2, 0), (2, 2)])],
    )
    assert len(view.nodes) == 4
    assert [(d.code, d.severity, d.points) for d in view.diagnostics if d.severity == "warning"] == [
        ("crossing", "warning", ((1, 1),))
    ]


@pytest.mark.parametrize("bad", [-1, float("nan"), float("inf"), True, 10**400])
def test_invalid_tolerance(bad: float) -> None:
    with pytest.raises(ValueError):
        inspect_features([], [], [], tolerance=bad)


def test_unique_upstream_length_and_longest_path_at_rejoin() -> None:
    view = inspect_network(diversion())
    assert view.cumulative_length_km("out") == D("3.25")
    assert view.longest_path_km("out") == D("2.55")
    assert inspect_network(directed()).longest_path_km("end") == D(2)


def test_length_threshold_is_explicit_and_inclusive() -> None:
    features = [Confluence("O", 10, 0, True)], [Basin("B", 0, 0)], [Reach("R", [(0, 0), (10, 0)])]
    view = inspect_features(*features, declared_lengths_m={"R": 12}, length_tolerance_m=2)
    assert not view.diagnostics
    assert inspect_features(*features, declared_lengths_m={"R": 12}).diagnostics[0].code == "length_difference"
    with pytest.raises(ValueError, match="Unknown"):
        inspect_features(*features, declared_lengths_m={"Q": 12})


@pytest.mark.parametrize("x", [None, "missing", float("nan"), float("inf")])
def test_invalid_node_coordinates_keep_other_diagnostics(x: object) -> None:
    basin = Basin("B", cast(float, x), 0, 1, 0)
    view = inspect_features([Confluence("O", 10, 0, True)], [basin], [Reach("R", [(0, 0), (10, 0)])])
    assert any(f.code == "coordinates" and f.node_ids == ("B",) for f in view.diagnostics)
    assert any(f.code == "unsnapped" for f in view.diagnostics)
    assert view.edges[0].upstream is None and view.edges[0].downstream is None
