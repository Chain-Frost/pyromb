"""Compose transfer, reach, station and directed storage authoring contracts."""
from decimal import Decimal as D

import pytest

from pyromb import CatgModel, CatgNode, CatgOperation, CatgProfile, CatgSubarea, CatgTransfer
from test_catg_transfers import ASSET, FORMULA, transfer_model
from test_storage_authoring import parametric
from test_storage_graph import directed


def cross_station() -> CatgModel:
    base = transfer_model(CatgTransfer("lateral", 1, "Baseflow", FORMULA, 2, ("r2", "r3")))
    return base.derive(
        subareas=(*base.subareas, CatgSubarea("s2", "c", D(1), D(0))),
        operations=(*base.operations[:3], CatgOperation("7.2", "c", physical_print="Gauge"),
                    CatgOperation(2, "c", "r3", "s2"), base.operations[-1]),
    )


def test_distributed_transfer_spans_station():
    model = cross_station()
    preview = model.preview()
    assert preview.transfers[0].transfer.reach_ids == ("r2", "r3")
    assert [a.source_ids for a in preview.interstation_areas] == [("s1",), ("s2",)]
    assert [a.reach_ids for a in preview.interstation_areas] == [("r1", "r2"), ("r3",)]
    assert "19,1,2,1,0" in model.render()


def mixed_storage() -> CatgModel:
    base = directed()
    return base.derive(operations=(base.operations[0],
        CatgOperation(19, "inlet", transfer=CatgTransfer("inflow", 1, "Inflow", ASSET)),
        *base.operations[1:]))


def test_mixed_storage_and_transfer():
    p = mixed_storage().preview()
    assert p.transfers[0].source_ids == ("a",)
    assert p.storages[0].outlet_node_id == "join"
    assert p.outputs[-1].source_ids == ("a", "b")


def reservoir() -> CatgModel:
    return CatgModel(
        "Prescribed reservoir", CatgProfile.GE_002,
        nodes=(CatgNode("in", "I"), CatgNode("out", "O", outlet=True)),
        operations=(CatgOperation(9, "in", transfer=CatgTransfer("inlet", 1, "Inlet", ASSET)),
                    CatgOperation(16, "in", storage=parametric(), storage_outlet_id="out"),
                    CatgOperation(7, "out", physical_print="Outflow")),
    )


def test_area_free_reservoir():
    model = reservoir()
    assert not model.preview().source_ordinals
    assert not model.preview().reach_ordinals
    assert not model.preview().interstation_areas
    assert model.preview().storages[0].outlet_node_id == "out"
    assert model.render().endswith("7\nOutflow\n0\n")


@pytest.mark.parametrize("factory", [cross_station, mixed_storage, reservoir])
def test_mixed_canonical_readback(factory):
    pytest.importorskip("pyrorb.rorb_codec")
    from pyrorb.rorb_codec import parse_catg
    model = factory()
    parsed = parse_catg(model.render().encode("ascii")).model
    assert [str(c.code) for c in parsed.controls] == [str(op.code) for op in model.operations]
    assert len(parsed.subareas) == len(model.subareas)
    assert len(parsed.reaches) == len(model.reaches)
