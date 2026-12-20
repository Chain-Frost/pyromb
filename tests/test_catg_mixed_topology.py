"""Compose transfer, reach, station and directed storage authoring contracts."""
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path

import pytest

from pyromb import CatgModel, CatgNode, CatgOperation, CatgProfile, CatgSubarea, CatgTransfer, CatgValidationError
from pyromb.models.rorb import OrderedControl, render_ordered_catg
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


def test_area_free_ordered_writer_refuses_per_source_impervious_table():
    with pytest.raises(ValueError, match="Area-free.*per-source impervious table"):
        render_ordered_catg(
            "Prescribed reservoir",
            reservoir().preview().controls,
            (),
            (),
            explicit_reach_types=False,
            impervious_table="per-source",
        )


@pytest.mark.parametrize("factory", [cross_station, mixed_storage, reservoir])
def test_mixed_canonical_readback(factory):
    pytest.importorskip("pyrorb.rorb_codec")
    from pyrorb.rorb_codec import parse_catg
    model = factory()
    parsed = parse_catg(model.render().encode("ascii")).model
    assert [str(c.code) for c in parsed.controls] == [str(op.code) for op in model.operations]
    assert len(parsed.subareas) == len(model.subareas)
    assert len(parsed.reaches) == len(model.reaches)


# ROMB1-I findings I-01/I-02 (review #28). These regressions exercise both
# dispatch boundaries rather than relying on later renderer validation.
@pytest.mark.parametrize("code", [6, 16])
def test_storage_operation_cannot_discard_transfer(code: int, tmp_path: Path) -> None:
    model = mixed_storage()
    operation = replace(model.operations[2], code=code)
    valid = model.derive(operations=(*model.operations[:2], operation, *model.operations[3:]))
    assert not valid.validate()
    bad = replace(operation, transfer=model.operations[1].transfer)
    invalid = model.derive(operations=(*model.operations[:2], bad, *model.operations[3:]))
    assert invalid.validate()
    with pytest.raises(CatgValidationError, match="typed transfer operand"):
        invalid.preview()
    destination = tmp_path / "invalid.catg"
    with pytest.raises(CatgValidationError):
        invalid.export(destination)
    assert not destination.exists()


@pytest.mark.parametrize("code", [9, 19])
def test_ordered_transfer_cannot_discard_storage(code: int) -> None:
    transfer = CatgTransfer("test", 1, "Baseflow", FORMULA)
    valid = (
        OrderedControl(1, D("0.65")),
        OrderedControl(code, transfer=transfer),
        OrderedControl(7, physical_print="Outlet"),
    )
    assert render_ordered_catg("Transfer", valid, (D("2.75"),), (D(0),),
                               explicit_reach_types=False)
    invalid = (valid[0], replace(valid[1], storage=parametric()), valid[2])
    with pytest.raises(ValueError, match="storage operands"):
        render_ordered_catg("Transfer", invalid, (D("2.75"),), (D(0),),
                            explicit_reach_types=False)


@pytest.mark.parametrize("code", [9, 19])
def test_typed_transfer_cannot_discard_storage(code: int) -> None:
    model = mixed_storage()
    operation = replace(model.operations[1], code=code, storage=parametric())
    invalid = model.derive(operations=(model.operations[0], operation, *model.operations[2:]))
    with pytest.raises(CatgValidationError, match="storage payload"):
        invalid.preview()


@pytest.mark.parametrize("code", [6, 16])
def test_ordered_storage_cannot_discard_transfer(code: int) -> None:
    transfer = CatgTransfer("test", 1, "Baseflow", FORMULA)
    controls = (
        OrderedControl(1, D("0.65")),
        OrderedControl(code, storage=parametric(), transfer=transfer),
        OrderedControl(7, physical_print="Outlet"),
    )
    with pytest.raises(ValueError, match="typed transfer operand"):
        render_ordered_catg("Storage", controls, (D("2.75"),), (D(0),),
                            explicit_reach_types=False)
