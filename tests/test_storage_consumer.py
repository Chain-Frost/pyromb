"""Optional canonical-reader semantic checks for authored fixed-storage files."""
from dataclasses import replace
from decimal import Decimal

import pytest

from test_storage_authoring import headless, parametric, tabulated, with_storage

pytest.importorskip("pyrorb.rorb_codec")
from pyrorb.rorb_codec import parse_catg  # noqa: E402
from pyromb.models.catg import CatgOperation
from pyromb.models.storage import (
    ElevationStorageFormula, ElevationStorageTable, InitialElevation,
    ParametricDischarge, TabulatedDischarge, VolumeDrawdown,
)


@pytest.mark.parametrize("code", [6, 16])
@pytest.mark.parametrize("factory", [parametric, tabulated])
def test_fixed_storage_semantic_readback(code, factory):
    authored = factory()
    model = with_storage(authored, code=code)
    parsed = parse_catg(model.render().encode("ascii")).model
    assert [int(c.code) for c in parsed.controls] == [c.code for c in model.preview().controls]
    (actual,) = parsed.storages
    assert actual.label == authored.name
    assert parsed.controls[-2].storage_id == actual.identifier
    assert actual.identifier == "storage_1"
    if isinstance(authored.discharge, TabulatedDischarge):
        assert actual.storage_discharge == authored.discharge.pairs
    elif isinstance(authored.discharge, ParametricDischarge):
        assert (actual.ks, actual.ms) == (authored.discharge.ks, authored.discharge.ms)
    assert parsed.subareas[0].area_km2 == Decimal("1.25")


def test_mixed_storage_initial_state_and_elevation_readback():
    D = Decimal
    a = replace(parametric(), elevation_storage=ElevationStorageFormula(D("3780"), D("2.3"), D(65)),
                datum="AHD")
    b = replace(tabulated(), elevation_storage=ElevationStorageTable(
        ((D(50), D(-100)), (D(51), D(0)), (D(60), D(10000)))),
        initial=InitialElevation(D("50.5")), datum="AHD")
    draft = headless()
    model = draft.derive(operations=(*draft.operations[:4], CatgOperation(6, "join", storage=a),
        draft.operations[4], CatgOperation(16, "outlet", storage=b), draft.operations[-1]))
    actual = parse_catg(model.render().encode("ascii")).model
    assert [int(c.code) for c in actual.controls] == [c.code for c in model.preview().controls]
    assert tuple(x.label for x in actual.storages) == (a.name, b.name)
    assert actual.controls[4].storage_id == actual.storages[0].identifier
    assert actual.controls[6].storage_id == actual.storages[1].identifier
    assert actual.storages[1].storage_discharge == b.discharge.pairs
    assert actual.storages[1].elevation_storage.pairs == b.elevation_storage.pairs
    assert actual.storages[1].drawdown.elevation_m == b.initial.elevation_m
    assert actual.storages[0].elevation_storage.a == a.elevation_storage.a
    assert actual.storages[0].elevation_storage.b == a.elevation_storage.b
    assert actual.storages[0].elevation_storage.zero_storage_elevation_m == a.elevation_storage.zero_storage_elevation_m


def test_signed_drawdown_prefix_is_not_table_terminator():
    model = with_storage(replace(parametric(), initial=VolumeDrawdown(Decimal(99))))
    actual = parse_catg(model.render().encode("ascii")).model.storages[0]
    assert actual.drawdown.volume_m3 == Decimal(99)
