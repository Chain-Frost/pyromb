"""Independent ROMB1-I synthetic acceptance probes; no native/private inputs."""

from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path

import pytest

from pyromb import (
    CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea,
    CatgTransfer, CatgTransferFormula, CatgValidationError,
)
from pyromb.core.attributes.reach import ReachType
from pyromb.models.rorb import OrderedControl, render_ordered_catg
from pyromb.models.storage import CatgStorage, ParametricDischarge


def _storage() -> CatgStorage:
    return CatgStorage("basin", "Basin", ParametricDischarge(D("2.25"), D("0.8")))


def _transfer() -> CatgTransfer:
    return CatgTransfer("lateral", 1, "Baseflow", CatgTransferFormula(
        D("0.1"), D(2), D("0.7"), D("1.3"),
    ))


def composite() -> CatgModel:
    """Independent direct construction, deliberately not a developer fixture."""
    return CatgModel(
        "Independent mixed catchment", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in ("a", "b", "c", "out")),
        reaches=(
            CatgReach("upper", "Upper", "a", "b", D("0.65"), D(0)),
            CatgReach("middle", "Middle", "b", "c", D("0.7"), D("0.0015"),
                      reach_type=ReachType.UNLINED),
            CatgReach("lower", "Lower", "c", "out", D("1.4"), D(0),
                      reach_type=ReachType.DROWNED),
        ),
        subareas=(CatgSubarea("upper-area", "a", D("2.75"), D(0)),
                  CatgSubarea("lower-area", "c", D("1.5"), D(0))),
        operations=(
            CatgOperation(1, "a", "upper", "upper-area"),
            CatgOperation(19, "b", transfer=_transfer()),
            CatgOperation(16, "b", storage=_storage()),
            CatgOperation(18, "b", translation_increments=-2),
            CatgOperation(5, "b", "middle"),
            CatgOperation("7.1", "c", output_id="gauge"),
            CatgOperation(2, "c", "lower", "lower-area"),
            CatgOperation(7, "out", physical_print="Outlet", output_id="outlet"),
        ),
        reach_header=0,
    )


@pytest.mark.parametrize("code", [6, 16])
def test_storage_operation_cannot_discard_transfer(code: int, tmp_path: Path) -> None:
    """I-01: reject an operand inconsistent with the selected control."""
    model = composite()
    valid_storage = replace(model.operations[2], code=code)
    valid = model.derive(operations=(*model.operations[:2], valid_storage, *model.operations[3:]))
    assert not valid.validate()
    invalid_storage = replace(valid_storage, transfer=_transfer())
    invalid = model.derive(operations=(*model.operations[:2], invalid_storage, *model.operations[3:]))
    assert invalid.validate(), "Invalid storage + transfer was silently accepted"
    with pytest.raises(CatgValidationError):
        invalid.preview()
    destination = tmp_path / "invalid.catg"
    with pytest.raises(CatgValidationError):
        invalid.export(destination)
    assert not destination.exists()


@pytest.mark.parametrize("code", [9, 19])
def test_ordered_transfer_cannot_discard_storage(code: int) -> None:
    """I-02: ordered public API must enforce reciprocal operand exclusivity."""
    valid = (
        OrderedControl(1, D("0.65")),
        OrderedControl(code, transfer=_transfer()),
        OrderedControl(7, physical_print="Outlet"),
    )
    assert render_ordered_catg("Transfer", valid, (D("2.75"),), (D(0),),
                               explicit_reach_types=False)
    invalid = (valid[0], replace(valid[1], storage=_storage()), valid[2])
    with pytest.raises(ValueError):
        render_ordered_catg("Transfer", invalid, (D("2.75"),), (D(0),),
                            explicit_reach_types=False)


def test_composite_edit_identity_and_export(tmp_path: Path) -> None:
    """Independent positive composition and deliberate edit/re-export."""
    model = composite()
    assert model.validate() == ()
    preview = model.preview()
    assert preview.source_ordinals == (("upper-area", 1), ("lower-area", 2))
    assert preview.reach_ordinals == (("upper", 1), ("middle", 2), ("lower", 3))
    assert [x.output_id for x in preview.outputs] == ["gauge", "outlet"]
    assert [x.source_ids for x in preview.interstation_areas] == [("upper-area",), ("lower-area",)]
    assert [x.reach_ids for x in preview.interstation_areas] == [("upper", "middle"), ("lower",)]
    assert [(x.node_id, x.control_ordinal) for x in preview.storages] == [("b", 3)]
    assert [(x.node_id, x.control_ordinal) for x in preview.transfers] == [("b", 2)]
    assert [(x.node_id, x.phase) for x in preview.translation_outputs] == [
        ("b", "after"), ("b", "before"),
    ]
    original = model.export(tmp_path / "original.catg")
    before = original.read_bytes()
    assert before == model.render().encode("ascii")
    edited = model.convert_actual_to_dummy("gauge", "Gauge").replace_element(
        replace(model.subareas[1], area_km2=D("1.75")),
    )
    assert edited.validate() == ()
    after = edited.preview()
    assert after.source_ordinals == preview.source_ordinals
    assert after.reach_ordinals == preview.reach_ordinals
    assert after.interstation_areas == preview.interstation_areas
    assert [x.output_id for x in after.outputs] == ["gauge", "outlet"]
    assert after.outputs[0].code == "7.2"
    assert edited.export(tmp_path / "edited.catg").read_bytes() != before
    with pytest.raises(FileExistsError):
        edited.export(original)
    assert original.read_bytes() == before
    assert model.render().encode("ascii") == before


@pytest.mark.parametrize("use_dummy", [False, True], ids=["mixed-actual", "mixed-dummy"])
def test_composite_effective_fields_with_canonical_reader(use_dummy: bool) -> None:
    pytest.importorskip("pyrorb.rorb_codec")
    from pyrorb.rorb_codec import original_bytes, parse_catg

    model = composite()
    edited = model.convert_actual_to_dummy("gauge", "Gauge").replace_element(
        replace(model.subareas[1], area_km2=D("1.75")),
    )
    # Keep the mixed actual-gauge reader refusal visible, while independently
    # checking every effective operand in the edited dummy-gauge case.
    draft, gauge_code, gauge_label, second_area = (
        (edited, "7.2", "Gauge", D("1.75")) if use_dummy
        else (model, "7.1", "", D("1.5"))
    )
    data = draft.render().encode("ascii")
    document = parse_catg(data)
    assert original_bytes(document) == data
    actual = document.model
    assert [c.code for c in actual.controls] == [1, 19, 16, 18, 5, gauge_code, 2, 7]
    assert [(a.area_km2, a.impervious_fraction) for a in actual.subareas] == [
        (D("2.75"), D(0)), (second_area, D(0)),
    ]
    assert [(r.length_km, int(r.reach_type), r.slope_percent) for r in actual.reaches] == [
        (D("0.65"), 1, None), (D("0.7"), 2, D("0.15")), (D("1.4"), 4, None),
    ]
    assert [p.label for p in actual.print_locations] == [gauge_label, "Outlet"]
    assert actual.controls[0].subarea_id == "area_1"
    assert actual.controls[6].subarea_id == "area_2"
    assert [actual.controls[i].reach_id for i in (0, 4, 6)] == [
        "reach_1", "reach_2", "reach_3",
    ]
    transfer = actual.controls[1]
    assert transfer.channel_io_type == 1 and transfer.channel_io_reaches == 0
    assert transfer.channel_io_id == 0 and not transfer.reuse_channel_io
    assert not transfer.requires_prescribed_hydrograph
    assert tuple(getattr(transfer.channel_io_formula, n) for n in ("a", "b", "c", "d")) == (
        D("0.1"), D(2), D("0.7"), D("1.3"),
    )
    storage, = actual.storages
    assert storage.label == "Basin"
    assert (storage.ks, storage.ms) == (D("2.25"), D("0.8"))
    assert actual.controls[2].storage_id == storage.identifier
    assert actual.controls[3].translation_increments == -2
