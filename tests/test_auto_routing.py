"""Exercise outlet-directed topology and deterministic native branch controls."""

from dataclasses import replace
from decimal import Decimal

import pytest

from pyromb.core.gis.auto_routing import auto_operations, orient
from pyromb.models.catg import CatgModel, CatgNode, CatgOperation, CatgReach, CatgSubarea
from pyromb.models.ge_format import CatgProfile


def reach(identifier: str, upstream: str, downstream: str) -> CatgReach:
    return CatgReach(identifier, identifier, upstream, downstream, Decimal(1), Decimal(0), 0.5, 0.5)


def area(node: str) -> CatgSubarea:
    return CatgSubarea(f"area-{node}", node, Decimal(1), Decimal(0))


def test_infer_direction_from_reversed_lines() -> None:
    nodes = {"a": (0, 1), "b": (0, -1), "j": (0, 0), "out": (1, 0)}
    lines = {"aj": ((0, 0), (0.1, 1)), "bj": ((0, -1), (0, 0)), "jo": ((1, 0), (0, 0))}
    assert orient(nodes, lines, "out", 0.1) == {"aj": ("a", "j"), "bj": ("b", "j"), "jo": ("j", "out")}


@pytest.mark.parametrize(
    ("nodes", "lines", "message"),
    [
        ({"a": (0, 0), "b": (0, 0), "out": (1, 0)}, {"r": ((0, 0), (1, 0))}, "matches"),
        ({"a": (0, 0), "out": (1, 0)}, {"r": ((0, 1), (1, 0))}, "matches"),
        ({"a": (0, 0), "out": (1, 0)}, {"r": ((0, 0), (1, 0)), "s": ((1, 0), (0, 0))}, "parallel"),
        ({"a": (0, 0), "b": (0, 1), "out": (1, 0)}, {"r": ((0, 0), (1, 0))}, "disconnected"),
    ],
)
def test_unknown_ambiguous_or_nontree_geometry_is_refused(nodes, lines, message) -> None:
    with pytest.raises(ValueError, match=message):
        orient(nodes, lines, "out", 0)


def test_three_inflows_and_local_subarea_generate_complete_stable_stack() -> None:
    nodes = tuple(CatgNode(n, n[0].upper(), i, 0, n == "out") for i, n in enumerate(("a", "b", "c", "j", "out")))
    reaches = (reach("a-j", "a", "j"), reach("b-j", "b", "j"), reach("c-j", "c", "j"), reach("j-out", "j", "out"))
    subareas = tuple(map(area, ("a", "b", "c", "j")))
    rows = {"c-j": {"seq": 1}, "a-j": {"seq": 2}}
    ops = auto_operations(nodes, reaches, subareas, {}, rows)
    assert ops == (
        CatgOperation.start("c", "c-j", "area-c"),
        CatgOperation.store("j"),
        CatgOperation.start("a", "a-j", "area-a"),
        CatgOperation.join("j"),
        CatgOperation.store("j"),
        CatgOperation.start("b", "b-j", "area-b"),
        CatgOperation.join("j"),
        CatgOperation.add_source("j", "j-out", "area-j"),
        CatgOperation.print_at("out", "O"),
    )
    assert ops == auto_operations(nodes[::-1], reaches[::-1], subareas[::-1], {}, rows)
    preview = CatgModel("Tree", CatgProfile.GE_645, nodes, reaches, subareas, ops).preview()
    assert preview.outputs[0].source_ids == ("area-c", "area-a", "area-b", "area-j")
    assert preview.outputs[0].reach_ids == ("c-j", "a-j", "b-j", "j-out")


def test_signed_link_replacement_and_actual_gauge_semantics() -> None:
    nodes = tuple(CatgNode(n, n[0].upper(), i, 0, n == "out") for i, n in enumerate(("a", "b", "c", "out")))
    reaches = (reach("a-b", "a", "b"), reach("b-c", "b", "c"), reach("c-out", "c", "out"))
    subareas = (area("a"),)
    ops = auto_operations(nodes, reaches, subareas, {}, {"b-c": {"shift": -2}})
    assert ops[1] == CatgOperation.translate("b", -2, reach_id="b-c")
    preview = CatgModel("Translation", CatgProfile.GE_645, nodes, reaches, subareas, ops).preview()
    assert preview.reach_ordinals == (("a-b", 1), ("c-out", 2))
    assert preview.graphical_reach_ordinals == (("a-b", 1), ("b-c", 2), ("c-out", 3))
    gauge = {"out": {"gauge": 1, "station": "Actual outlet"}}
    assert auto_operations(nodes, reaches, subareas, gauge, {})[-1] == CatgOperation.actual_gauge("out")
    assert auto_operations(nodes, reaches, subareas, gauge, {}, profile=CatgProfile.GE_652_TT)[
        -1
    ] == CatgOperation.actual_gauge("out", graphical_station_label="Actual outlet")


def test_dummy_gauge_and_invalid_tree_operations() -> None:
    nodes = (CatgNode("a", "A"), CatgNode("j", "J"), CatgNode("out", "O", outlet=True))
    reaches = (reach("aj", "a", "j"), reach("jo", "j", "out"))
    rows = {"j": {"gauge": 2, "station": "Dummy"}}
    assert auto_operations(nodes, reaches, (area("a"),), rows, {})[1] == CatgOperation.dummy_gauge("j", "Dummy")
    with pytest.raises(ValueError, match="upstream leaf requires a subarea"):
        auto_operations(nodes, reaches, (), {}, {})
    with pytest.raises(ValueError, match="translation cannot introduce a subarea"):
        auto_operations(nodes, reaches, (area("a"),), {}, {"aj": {"shift": 1}})
    with pytest.raises(ValueError, match="multiple outgoing"):
        auto_operations(nodes, (*reaches, reach("ao", "a", "out")), (area("a"),), {}, {})
    with pytest.raises(ValueError, match="directed cycle"):
        auto_operations(nodes, (reaches[0], replace(reaches[1], downstream="a")), (area("a"),), {}, {})
