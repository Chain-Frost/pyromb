"""Explicit physical diversion and area-free channel authoring."""
from dataclasses import replace
from decimal import Decimal as D

import pytest

from pyromb import (
    CatgDiversionPaths, CatgModel, CatgNode, CatgOperation, CatgPrescribedAsset,
    CatgProfile, CatgReach, CatgStoredHydrograph, CatgSubarea, CatgTransfer,
    CatgTransferFormula, CatgValidationError,
)
from test_catg_transfers import ASSET, transfer_model


def diversion(direction: int = 0) -> CatgModel:
    split = CatgTransfer(
        "split", direction, "Split", CatgTransferFormula(D(0), D(0), D("0.25"), D(1)),
        store_id=23, diversion=CatgDiversionPaths(("main",), ("effluent",), "join"),
    )
    recovery = CatgTransfer("recover", 1, "Recovery", CatgStoredHydrograph(23))
    first, second = ("main", "effluent") if direction == 0 else ("effluent", "main")
    return CatgModel(
        "Diversion", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in ("a", "split", "join", "out")),
        reaches=(CatgReach("source", "Source", "a", "split", D("0.65"), D(0)),
                 CatgReach("main", "Main", "split", "join", D("0.7"), D(0)),
                 CatgReach("effluent", "Effluent", "split", "join", D("1.4"), D(0)),
                 CatgReach("tail", "Tail", "join", "out", D("0.5"), D(0))),
        subareas=(CatgSubarea("s", "a", D("2.75"), D(0)),),
        operations=(CatgOperation(1, "a", "source", "s"),
                    CatgOperation(19, "split", transfer=split),
                    CatgOperation(5, "split", first),
                    CatgOperation(7, "join", physical_print=first, output_id=first),
                    CatgOperation(3, "join"),
                    CatgOperation(19, "split", transfer=recovery),
                    CatgOperation(5, "split", second),
                    CatgOperation(7, "join", physical_print=second, output_id=second),
                    CatgOperation(4, "join"),
                    CatgOperation(5, "join", "tail"),
                    CatgOperation(7, "out", physical_print="Outlet")),
    )


@pytest.mark.parametrize("direction", [0, -1])
def test_split_recovery_rejoin(direction):
    model = diversion(direction)
    preview = model.preview()
    assert f"19,1,0,{direction},23\nSplit\n0,0,0.25,1,-99\n" in model.render()
    assert "19,2,0,1,23,-99\n" in model.render()
    assert preview.transfers[0].source_ids == ("s",)
    assert preview.transfers[1].source_ids == ()
    assert [o.physical_label for o in preview.outputs] == (
        ["main", "effluent", "Outlet"] if direction == 0 else ["effluent", "main", "Outlet"])
    assert len(preview.reach_ordinals) == 4 and preview.source_ordinals == (("s", 1),)


def test_invalid_diversion_graph_order_and_reuse():
    model = diversion()
    original = model.operations[1]
    with pytest.raises(CatgValidationError, match="Multiple outgoing"):
        model.derive(operations=(model.operations[0],
                                 replace(original, transfer=replace(original.transfer, diversion=None)),
                                 *model.operations[2:])).render()
    with pytest.raises(CatgValidationError, match="native order"):
        model.derive(operations=(*model.operations[:2], replace(model.operations[2], reach_id="effluent"),
                                 *model.operations[3:])).render()
    with pytest.raises(CatgValidationError, match="stored hydrograph ID"):
        bad = replace(model.operations[5], transfer=CatgTransfer("other", 1, "Other", CatgStoredHydrograph(24)))
        model.derive(operations=(*model.operations[:5], bad, *model.operations[6:])).render()
    with pytest.raises(CatgValidationError, match="Missing flag-2"):
        model.derive(operations=(*model.operations[:5], *model.operations[6:])).render()


def test_lateral_reuse_and_unresolved_duplicate_lifecycle():
    model = transfer_model(CatgTransfer("define", 1, "Define", ASSET, store_id=23))
    reuse = CatgOperation(19, "b", transfer=CatgTransfer("reuse", 1, "Reuse", CatgStoredHydrograph(23),
                                                        2, ("r2", "r3")))
    with pytest.raises(CatgValidationError, match="exactly one explicit recovery"):
        model.render()
    derived = model.derive(operations=(*model.operations[:2], reuse, *model.operations[2:]))
    assert "19,2,2,1,23,-99" in derived.render()
    duplicate = replace(reuse, transfer=CatgTransfer("dup", 1, "Dup", CatgStoredHydrograph(23)))
    with pytest.raises(CatgValidationError, match="duplicate stored hydrograph recovery"):
        derived.derive(operations=(*derived.operations[:3], duplicate, *derived.operations[3:])).render()


def area_free() -> CatgModel:
    inlet = CatgTransfer("inlet", 1, "Inlet", ASSET)
    return CatgModel(
        "Prescribed channel", CatgProfile.GE_002,
        nodes=(CatgNode("in", "I"), CatgNode("out", "O", outlet=True)),
        reaches=(CatgReach("r", "R", "in", "out", D(4), D(0)),),
        operations=(CatgOperation(9, "in", transfer=inlet),
                    CatgOperation(7, "in", physical_print="Upstream"),
                    CatgOperation(5, "in", "r"),
                    CatgOperation(7, "out", physical_print="Downstream")),
    )


def test_area_free_channel():
    model = area_free()
    assert model.preview().source_ordinals == ()
    assert model.render().startswith("Prescribed channel\nC RORB_GE 002\nC END RORB_GE\n1\n")
    assert model.render().endswith("7\nDownstream\n0\n")
    assert "Sub Area Data" not in model.render() and "Impervious" not in model.render()
    with pytest.raises(CatgValidationError, match="prescribed code-9"):
        model.derive(operations=model.operations[1:]).render()


@pytest.mark.parametrize("direction", [0, -1])
def test_diversion_reader(direction):
    pytest.importorskip("pyrorb.rorb_codec")
    from pyrorb.rorb_codec import parse_catg
    parsed = parse_catg(diversion(direction).render().encode("ascii")).model
    assert parsed.controls[1].channel_io_type == direction
    assert parsed.controls[1].channel_io_id == 23
    assert parsed.controls[5].reuse_channel_io and parsed.controls[5].channel_io_id == 23
    assert len(parsed.subareas) == 1 and len(parsed.reaches) == 4


def test_area_free_reader():
    pytest.importorskip("pyrorb.rorb_codec")
    from pyrorb.rorb_codec import parse_catg
    parsed = parse_catg(area_free().render().encode("ascii")).model
    assert parsed.subareas == () and parsed.reaches[0].length_km == D(4)
    assert [c.code for c in parsed.controls] == [9, 7, 5, 7]
