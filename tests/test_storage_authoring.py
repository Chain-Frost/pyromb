"""Headless fixed-storage authoring; no GIS or solver dependency."""
from dataclasses import replace
from decimal import Decimal

import pytest

from pyromb.models.catg import CatgModel, CatgOperation, CatgProfile, CatgValidationError
from pyromb.models.rorb import OrderedControl, render_ordered_catg
from pyromb.models.storage import (
    CatgStorage, ElevationStorageFormula, ElevationStorageTable, InitialElevation,
    ParametricDischarge, TabulatedDischarge, VolumeDrawdown,
)
from test_catg_authoring import branched

D = Decimal


def headless() -> CatgModel:
    model = branched()
    return model.derive(profile=CatgProfile.GE_002, subareas=tuple(
        replace(a, impervious_fraction=D(0)) for a in model.subareas))


def with_storage(storage: CatgStorage, *, code: int = 16) -> CatgModel:
    model = headless()
    return model.derive(operations=(*model.operations[:-1],
        CatgOperation(code, "outlet", storage=storage), model.operations[-1]))


def parametric() -> CatgStorage:
    return CatgStorage("basin-a", "Detention A", ParametricDischarge(D("2.25"), D("0.8")))


def tabulated() -> CatgStorage:
    return CatgStorage("basin-b", "Detention B", TabulatedDischarge(
        ((D(0), D(0)), (D(100), D(2)), (D(100), D(3)), (D(10000), D(40)))))


@pytest.mark.parametrize("code", [6, 16])
def test_parametric_records_and_binding(code, tmp_path):
    storage = replace(parametric(), initial=VolumeDrawdown(D(99)))
    model = with_storage(storage, code=code)
    assert model.validate() == ()
    preview = model.preview()
    assert preview.storages[0].storage_id == "basin-a"
    assert preview.storages[0].node_id == "outlet"
    assert preview.storages[0].control_ordinal == 6
    assert preview.storages[0].code == code
    assert preview.outputs[0].ordinal == 1
    assert preview.outputs[0].control_ordinal == 7
    assert f"\n{code}\nDetention A\n0,-99,2.25,0.8,-99\n0,-99\n7\n" in model.render()
    path = model.export(tmp_path / "basin.catg")
    assert path.read_bytes() == model.render().encode("ascii")
    with pytest.raises(FileExistsError):
        model.export(path)


def test_mixed_storages_and_elevation_records():
    a = replace(parametric(), elevation_storage=ElevationStorageFormula(D("3780"), D("2.3"), D(65)),
                datum="AHD")
    b = replace(tabulated(), elevation_storage=ElevationStorageTable(
        ((D(50), D(-100)), (D(51), D(0)), (D(60), D(10000)))),
        initial=InitialElevation(D("50.5")), datum="AHD")
    model = headless()
    model = model.derive(operations=(*model.operations[:4], CatgOperation(6, "join", storage=a),
        model.operations[4], CatgOperation(16, "outlet", storage=b), model.operations[-1]))
    assert model.validate() == ()
    assert [(x.storage_id, x.node_id, x.control_ordinal) for x in model.preview().storages] == [
        ("basin-a", "join", 5), ("basin-b", "outlet", 7)]
    rendered = model.render()
    assert "2,3780,2.3,65,-99\n" in rendered
    assert "1,50.5,4\n0,0\n100,2\n100,3\n10000,40\n-99\n1,3\n50,-100\n51,0\n60,10000\n-99\n" in rendered
    assert rendered == model.render()


@pytest.mark.parametrize("factory", [
    lambda: ParametricDischarge(D(0), D(1)),
    lambda: TabulatedDischarge(((D(0), D(1)), (D(10), D(2)))),
    lambda: TabulatedDischarge(((D(0), D(0)), (D(10), D(2)), (D(10), D(3)))),
    lambda: TabulatedDischarge(((D(0), D(0)), (D(10), D(0)))),
    lambda: ElevationStorageTable(((D(2), D(0)), (D(1), D(5)))),
    lambda: ElevationStorageTable(((D(1), D(0)), (D(2), D(-99)))),
    lambda: VolumeDrawdown(D(-1)),
    lambda: InitialElevation(D(0)),
    lambda: replace(parametric(), initial=InitialElevation(D(5))),
    lambda: replace(parametric(), elevation_storage=ElevationStorageFormula(D(2), D(1), D(0))),
    lambda: replace(parametric(), name="bad\nrecord"),
])
def test_invalid_operands(factory):
    with pytest.raises(ValueError):
        factory()


def test_invalid_binding_and_graphical_refusal():
    model = with_storage(parametric())
    operation = model.operations[-2]
    invalid = [
        model.derive(operations=(*model.operations[:-2], replace(operation, node_id="join"), model.operations[-1])),
        model.derive(operations=(*model.operations[:-2], replace(operation, storage=None), model.operations[-1])),
        model.derive(operations=(*model.operations[:-1], operation, model.operations[-1])),
        model.derive(operations=(*model.operations[:-2], replace(operation, code=7, physical_print="bad"), model.operations[-1])),
    ]
    for draft in invalid:
        with pytest.raises(CatgValidationError):
            draft.render()
    graphical = model.derive(profile=CatgProfile.GE_645)
    assert graphical.validate()[0].kind == "unsupported"
    with pytest.raises(ValueError, match="graphical"):
        render_ordered_catg("test", (OrderedControl(1, D(1)), OrderedControl(6, storage=parametric()),
            OrderedControl(7, physical_print="Outlet")), (D(1),), (D(0),), explicit_reach_types=True)
