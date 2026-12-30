"""Ordinary transfer authoring: native operands, physical membership, refusal and assets."""
from dataclasses import replace
from decimal import Decimal as D
from decimal import InvalidOperation, localcontext
from hashlib import sha256

import pytest

from pyromb import (
    CatgModel, CatgNode, CatgOperation, CatgPrescribedAsset, CatgProfile,
    CatgReach, CatgSubarea, CatgTransfer, CatgTransferFormula, CatgTransferTable,
    CatgValidationError, stage_prescribed_asset,
)
from pyromb.models.rorb import OrderedControl, render_ordered_catg


def transfer_model(transfer: CatgTransfer, code: int = 19) -> CatgModel:
    return CatgModel(
        "Transfer", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in ("a", "b", "c", "out")),
        reaches=(CatgReach("r1", "r1", "a", "b", D("0.65"), D(0)),
                 CatgReach("r2", "r2", "b", "c", D("0.7"), D(0)),
                 CatgReach("r3", "r3", "c", "out", D("1.4"), D(0))),
        subareas=(CatgSubarea("s1", "a", D("2.75"), D(0)),),
        operations=(CatgOperation(1, "a", "r1", "s1"),
                    CatgOperation(code, "b", transfer=transfer),
                    CatgOperation(5, "b", "r2"), CatgOperation(5, "c", "r3"),
                    CatgOperation(7, "out", physical_print="Outlet")),
    )


FORMULA = CatgTransferFormula(D("0.1"), D(2), D("0.7"), D("1.3"))
TABLE = CatgTransferTable(((D(2), D(0)), (D(4), D(1)), (D(80), D(100))))
ASSET = CatgPrescribedAsset("event.stm", "a" * 64, 1, "External", 2, 5)


@pytest.mark.parametrize(("definition", "direction", "expected"), [
    (ASSET, 1, "19,0,0,1,0,-99\n"),
    (FORMULA, 0, "19,1,0,0,0\nSite\n0.1,2,0.7,1.3,-99\n"),
    (TABLE, 0, "19,3,0,0,0\nSite\n3\n2,0,4,1,80,100,-99\n"),
])
def test_concentrated(definition, direction, expected):
    transfer = CatgTransfer("t", direction, "Site", definition)
    model = transfer_model(transfer)
    assert model.validate() == ()
    assert expected in model.render()
    assert model.preview().transfers[0].diagnostic_sites == (("b", "downstream"), ("b", "transfer"))
    assert model.preview().transfers[0].control_ordinal == 2
    assert model.preview().source_ordinals == (("s1", 1),)
    assert model.preview().reach_ordinals == (("r1", 1), ("r2", 2), ("r3", 3))
    assert not transfer_model(transfer, 9).preview().transfers[0].diagnostic_sites


@pytest.mark.parametrize("count", [2, -1, 4])
def test_distributed(count):
    model = transfer_model(CatgTransfer("t", 0, "Transmission", FORMULA, count, ("r2", "r3")))
    assert f"19,1,{count},0,0\nTransmission\n" in model.render()
    assert model.preview().transfers[0].diagnostic_sites == (
        ("r2", "downstream"), ("r2", "transfer"), ("r3", "downstream"), ("r3", "transfer"))


def test_bad_scope_and_overlap():
    bad = transfer_model(CatgTransfer("t", 0, "Site", TABLE, 2, ("r3", "r2")))
    with pytest.raises(CatgValidationError, match="ordered reach population"):
        bad.preview()
    model = transfer_model(CatgTransfer("t", 0, "Site", TABLE, -1, ("r2", "r3")))
    second = CatgOperation(19, "c", transfer=CatgTransfer("other", 1, "Other", FORMULA, 1, ("r3",)))
    with pytest.raises(CatgValidationError, match="overlap"):
        model.derive(operations=(*model.operations[:3], second, *model.operations[3:])).preview()


def test_asset_order_identity_and_no_clobber(tmp_path):
    data = b"Explicit supplied STM bytes\n"
    source = tmp_path / "source.stm"
    source.write_bytes(data)
    destination = tmp_path / "staged"
    destination.mkdir()
    asset = replace(ASSET, sha256=sha256(data).hexdigest())
    staged = stage_prescribed_asset(asset, source, destination)
    assert staged.read_bytes() == data
    with pytest.raises(FileExistsError):
        stage_prescribed_asset(asset, source, destination)
    with pytest.raises(ValueError, match="SHA-256"):
        stage_prescribed_asset(ASSET, source, destination)
    with pytest.raises(ValueError, match="basename"):
        replace(asset, filename="../event.stm")
    model = transfer_model(CatgTransfer("t", 1, "Site", replace(asset, series_ordinal=2)))
    with pytest.raises(CatgValidationError, match="native order"):
        model.render()


@pytest.mark.parametrize("trap", [False, True])
def test_location_is_independent_of_decimal_context(trap: bool) -> None:
    with localcontext() as ctx:
        ctx.traps[InvalidOperation] = trap
        ctx.clear_flags()
        CatgTransfer("t", 0, "Site", FORMULA)
        replace(ASSET, label="External")
        with pytest.raises(ValueError, match="numeric record"):
            CatgTransfer("t", 0, "1e2", FORMULA)
        assert not ctx.flags[InvalidOperation]


def test_asset_basename_uses_ascii_case_folding() -> None:
    assert replace(ASSET, filename="Event.STM").filename == "Event.STM"
    for filename in ("\u212a.stm", "event.\u017ftm"):
        with pytest.raises(ValueError, match="portable STM basename"):
            replace(ASSET, filename=filename)


def test_invalid_transfer_definitions_and_operands():
    with pytest.raises(ValueError, match="strictly increasing"):
        CatgTransferTable(((D(2), D(0)), (D(2), D(3))))
    with pytest.raises(ValueError, match="sign domain"):
        replace(FORMULA, c=D(-1))
    with pytest.raises(ValueError, match="numeric record"):
        CatgTransfer("t", 1, "7", FORMULA)
    with pytest.raises(ValueError, match="at least two"):
        replace(ASSET, finish_increment=2)
    model = transfer_model(CatgTransfer("t", 1, "Site", FORMULA))
    bad = replace(model.operations[1], node_id="c")
    with pytest.raises(CatgValidationError, match="running hydrograph"):
        model.derive(operations=(model.operations[0], bad, *model.operations[2:])).render()
    with pytest.raises(ValueError, match="typed transfer"):
        render_ordered_catg("Invalid", (OrderedControl(9),), (D(1),), (D(0),),
                            explicit_reach_types=False)


@pytest.mark.parametrize("definition", [ASSET, FORMULA, TABLE])
@pytest.mark.parametrize("count", [0, -1])
def test_canonical_reader_semantics(definition, count):
    pytest.importorskip("pyrorb.rorb_codec")
    from pyrorb.rorb_codec import parse_catg
    transfer = CatgTransfer("t", 1, "Site", definition, count, ("r2", "r3") if count else ())
    model = transfer_model(transfer)
    parsed = parse_catg(model.render().encode("ascii")).model
    assert [step.code for step in parsed.controls] == [1, 19, 5, 5, 7]
    step = parsed.controls[1]
    assert step.channel_io_type == transfer.direction
    assert step.channel_io_reaches == count
    assert step.channel_io_id == 0 and not step.reuse_channel_io
    assert step.requires_prescribed_hydrograph == (definition is ASSET)
    if definition is FORMULA:
        assert tuple(getattr(step.channel_io_formula, x) for x in ("a", "b", "c", "d")) == (
            FORMULA.a, FORMULA.b, FORMULA.c, FORMULA.d)
    if definition is TABLE:
        assert step.channel_io_table.pairs == TABLE.pairs
    assert [r.length_km for r in parsed.reaches] == [D("0.65"), D("0.7"), D("1.4")]


@pytest.mark.parametrize("case", ["point-in", "distributed", "reversed"])
def test_render_transfer_reader(case: str, released_reader: bool) -> None:
    from test_transfer_graphics import graphical_case

    codec = pytest.importorskip("pyrorb.rorb_codec")
    model = graphical_case(case)
    # Vary a signed coefficient and label independently from the retained editor cases.
    if case == "distributed":
        op = model.operations[2]
        assert op.transfer is not None
        assert isinstance(op.transfer.definition, CatgTransferFormula)
        formula = replace(op.transfer.definition, b=D("-0.375"))
        update = replace(op.transfer, location_label="Withdrawal 2", definition=formula)
        model = model.derive(operations=(*model.operations[:2], replace(op, transfer=update), *model.operations[3:]))
    data = model.render().encode("ascii")
    if not released_reader:
        with pytest.raises(codec.RorbFormatError, match="Graphical #INFLOW/OUTFLOW") as error:
            codec.parse_catg(data)
        assert error.value.status == "unsupported"
        return
    parsed = codec.parse_catg(data)
    assert codec.original_bytes(parsed) == data
    assert tuple(c.code for c in parsed.model.controls) == tuple(o.code for o in model.operations)
    assert [r.length_km for r in parsed.model.reaches] == [r.length_km for r in model.reaches]
    assert parsed.model.print_locations[0].label == "Outlet"
    for binding in model.preview().transfers:
        transfer = binding.transfer
        control = parsed.model.controls[binding.control_ordinal - 1]
        assert (control.channel_io_type, control.channel_io_reaches) == (transfer.direction, transfer.reach_count)
        key = f"control_{binding.control_ordinal}_graphical_transfer_"
        fields = {s.field.removeprefix(key): s.source_text for s in parsed.source_map if s.field.startswith(key)}
        assert fields["id"] == ("1" if transfer.identifier == "point" else "2")
        assert fields["node_id"] == "2"
        assert fields["label"] == transfer.location_label
        assert fields["print_flag"] == str(int(control.code == 19))
        if transfer.reach_count:
            assert [s.source_text for s in parsed.source_map if s.field == key + "reach_id"] == ["2", "3"]
            formula = transfer.definition
            assert isinstance(formula, CatgTransferFormula)
            f = control.channel_io_formula
            assert (f.a, f.b, f.c, f.d) == (formula.a, formula.b, formula.c, formula.d)


@pytest.mark.parametrize("coefficient", ["-99", "-99.00", "-9.9E1"])
def test_formula_b_cannot_terminate_the_native_record(coefficient: str) -> None:
    with pytest.raises(ValueError, match="terminator"):
        CatgTransferFormula(D("0.5"), D(coefficient), D(2), D(1))
    assert CatgTransferFormula(D("0.5"), D("-99.01"), D(2), D(1)).b == D("-99.01")
