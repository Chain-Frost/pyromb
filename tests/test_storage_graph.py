"""Directed storage binding and bounded graphical field handoff."""
from dataclasses import replace
from decimal import Decimal

import pytest

from pyromb.models.catg import (
    CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach,
    CatgSubarea, CatgValidationError,
)
from pyromb.models.storage import InitialElevation, UnsupportedStorageError
from pyromb.models.storage_graphics import free_weir_graphic_fields
from test_storage_authoring import parametric, tabulated
from test_structure_authoring import outlet_storage

D = Decimal


def directed() -> CatgModel:
    return CatgModel(
        "Directed basin network", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "end") for n in
                    ("alpha", "beta", "inlet", "join", "after", "end")),
        reaches=(CatgReach("r1", "r1", "alpha", "inlet", D(1), D(0)),
                 CatgReach("r2", "r2", "beta", "join", D(1), D(0)),
                 CatgReach("r3", "r3", "after", "end", D(1), D(0))),
        subareas=(CatgSubarea("a", "alpha", D(1), D(0)), CatgSubarea("b", "beta", D(1), D(0))),
        operations=(
            CatgOperation(1, "alpha", "r1", "a"),
            CatgOperation(16, "inlet", storage=parametric(), storage_outlet_id="join"),
            CatgOperation(3, "join"), CatgOperation(1, "beta", "r2", "b"),
            CatgOperation(4, "join"),
            CatgOperation(6, "join", storage=tabulated(), storage_outlet_id="after"),
            CatgOperation(5, "after", "r3"), CatgOperation(7, "end", physical_print="Outlet"),
        ),
    )


def test_directed_storage_graph_and_preview():
    model = directed()
    preview = model.preview()
    assert [(s.storage_id, s.node_id, s.outlet_node_id, s.control_ordinal) for s in preview.storages] == [
        ("basin-a", "inlet", "join", 2), ("basin-b", "join", "after", 6)]
    assert preview.reach_ordinals == (("r1", 1), ("r2", 2), ("r3", 3))
    assert preview.outputs[0].control_ordinal == 8
    assert model.render() == model.render()


@pytest.mark.parametrize("target", ["missing", "inlet", "alpha", "end"])
def test_directed_storage_rejects_unknown_loop_or_broken_path(target):
    draft = directed()
    model = draft.derive(operations=(draft.operations[0],
        replace(draft.operations[1], storage_outlet_id=target), *draft.operations[2:]))
    with pytest.raises(CatgValidationError):
        model.render()


def test_storage_edge_cannot_be_a_second_downstream_reach():
    draft = directed()
    model = draft.derive(operations=(draft.operations[0], replace(draft.operations[1], node_id="alpha"),
                                    *draft.operations[2:]))
    with pytest.raises(CatgValidationError, match="only downstream edge"):
        model.render()


def test_graphical_payload_matches_evidenced_field_order():
    storage = replace(outlet_storage(multiple=True), initial=InitialElevation(D("99.5")))
    fields = free_weir_graphic_fields(storage, ordinal=1, inlet_node_ordinal=2, outlet_node_ordinal=3,
                                      x=1.5, y=0, code=16)
    assert tuple(v for _, v in fields.header) == (1, "Hydraulic basin", 2, 3, 1.5, 0, 1, 3, D("99.5"), 2, 1, 0, 0, 0, 0)
    assert fields.continuations == (
        (D(101), D(4)), (D("101.5"), D(3)), (D("1.7"), 0, 0, 0),
        (0, 0, 1, 0, 0, 0, 0), (3,), (D(99), D(100), D(110)), (D(0), D(5000), D(55000)))
    no_print = free_weir_graphic_fields(storage, ordinal=1, inlet_node_ordinal=2, outlet_node_ordinal=3,
                                       x=1.5, y=0, code=6)
    assert dict(no_print.header)["print_flag"] == 0
    with pytest.raises(UnsupportedStorageError):
        free_weir_graphic_fields(storage, ordinal=2, inlet_node_ordinal=2, outlet_node_ordinal=3,
                                 x=1.5, y=0, code=16)
    with pytest.raises(UnsupportedStorageError):
        free_weir_graphic_fields(outlet_storage(combined=True), ordinal=1, inlet_node_ordinal=2,
                                 outlet_node_ordinal=3, x=1.5, y=0, code=16)
    with pytest.raises(ValueError):
        free_weir_graphic_fields(storage, ordinal=1, inlet_node_ordinal=2, outlet_node_ordinal=2,
                                 x=1.5, y=0, code=16)
