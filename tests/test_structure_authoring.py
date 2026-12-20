"""Hydraulic structures reuse the fixed-storage authoring path."""
from dataclasses import replace
from decimal import Decimal

import pytest

from pyromb.models.catg import CatgOperation, CatgValidationError
from pyromb.models.storage import (
    CatgStorage, CombinedDischarge, ElevationStorageFormula, ElevationStorageTable,
    FreeWeirDischarge, InitialElevation, PipeGroup, UnsupportedStorageError,
    VolumeDrawdown, WeirOutlet,
)
from test_storage_authoring import headless, with_storage

D = Decimal


def weirs(*, multiple: bool = False) -> FreeWeirDischarge:
    first = WeirOutlet(D(101), D(4))
    return FreeWeirDischarge((first, WeirOutlet(D("101.5"), D(3))) if multiple else (first,), D("1.7"))


def pipes(*, multiple: bool = False) -> tuple[PipeGroup, ...]:
    first = PipeGroup(D(30), D("0.5"), D(100), 1, D(1))
    return (first, PipeGroup(D(18), D("1.5"), D("100.35"), 2, D("0.75"))) if multiple else (first,)


def outlet_storage(*, combined: bool = False, multiple: bool = False) -> CatgStorage:
    spillways = weirs(multiple=multiple)
    discharge = (CombinedDischarge(spillways, pipes(multiple=multiple), D("0.5"), D("0.2"))
                 if combined else spillways)
    return CatgStorage("hydraulic-a", "Hydraulic basin", discharge,
                       ElevationStorageTable(((D(99), D(0)), (D(100), D(5000)), (D(110), D(55000)))),
                       datum="AHD")


@pytest.mark.parametrize("code", [6, 16])
@pytest.mark.parametrize("combined,multiple", [(False, False), (False, True), (True, False), (True, True)])
def test_outlet_records_and_deterministic_export(code, combined, multiple, tmp_path):
    storage = outlet_storage(combined=combined, multiple=multiple)
    model = with_storage(storage, code=code)
    raw = model.render()
    assert storage.discharge_flag == (2 if combined else 3)
    assert storage.elevation_flag == 1
    assert f"\n{code}\nHydraulic basin\n" in raw
    if combined and multiple:
        assert "\n2,0,2\n101,4,101.5,3,1.7,0.5,0.2,2\n30,0.5,100,1,1\n18,1.5,100.35,2,0.75,-99\n" in raw
    elif combined:
        assert "\n2,0,1\n101,4,1.7,0.5,0.2,1\n30,0.5,100,1,1,-99\n" in raw
    elif multiple:
        assert "\n3,0,2\n101,4,101.5,3,1.7,-99\n" in raw
    else:
        assert "\n3,0,1\n101,4,1.7,-99\n" in raw
    assert "\n1,3\n99,0\n100,5000\n110,55000,-99\n" in raw
    assert model.preview().storages[0].code == code
    assert model.export(tmp_path / "outlet.catg").read_bytes() == raw.encode("ascii")
    assert model.render() == raw


def test_formula_and_signed_state_variants():
    storage = outlet_storage(combined=True, multiple=True)
    formula = ElevationStorageFormula(D(4600), D("1.35"), D("98.75"))
    for initial, token in ((VolumeDrawdown(D(5000)), "-5000"), (InitialElevation(D("99.15")), "99.15")):
        draft = replace(storage, elevation_storage=formula, initial=initial)
        assert draft.elevation_flag == 2
        raw = with_storage(draft).render()
        assert f"\n2,{token},2\n" in raw
        assert "\n2,4600,1.35,98.75,-99\n" in raw


def test_below_table_free_weir_retains_source_elevation():
    storage = replace(outlet_storage(), initial=InitialElevation(D("98.5")))
    assert "\n3,98.5,1\n" in with_storage(storage).render()
    with pytest.raises(ValueError, match="outside"):
        replace(outlet_storage(combined=True), initial=InitialElevation(D("98.5")))


def test_maximum_documented_group_count_and_order():
    spillways = FreeWeirDischarge(tuple(WeirOutlet(D("101.000") + D(i) / 1000, D("0.1")) for i in range(100)), D("1.7"))
    groups = tuple(PipeGroup(D(30), D("0.5"), D("100.000") + D(i) / 1000, 1, D("0.2")) for i in range(100))
    storage = replace(outlet_storage(), discharge=CombinedDischarge(spillways, groups, D("0.5"), D("0.2")))
    records = storage.records()
    assert records[1] == "2,0,100"
    assert records[2].endswith(",1.7,0.5,0.2,100")
    assert records[102].endswith("100.099,1,0.2,-99")
    with pytest.raises(ValueError):
        FreeWeirDischarge((*spillways.weirs, spillways.weirs[-1]), D("1.7"))
    with pytest.raises(ValueError):
        CombinedDischarge(spillways, (*groups, groups[-1]), D("0.5"), D("0.2"))


@pytest.mark.parametrize("factory", [
    lambda: WeirOutlet(D(100), D(0)),
    lambda: FreeWeirDischarge((WeirOutlet(D(101), D(1)), WeirOutlet(D(100), D(1))), D(1)),
    lambda: FreeWeirDischarge((), D(1)),
    lambda: PipeGroup(D(30), D("0.5"), D(100), 0, D(1)),
    lambda: PipeGroup(D(30), D("0.5"), D(100), True, D(1)),
    lambda: PipeGroup(D(30), D(0), D(100), 1, D(1)),
    lambda: PipeGroup(D(30), D("0.5"), D(100), 1, D(0)),
    lambda: CombinedDischarge(weirs(), (), D(0), D(0)),
    lambda: CombinedDischarge(weirs(), pipes(multiple=True)[::-1], D(0), D(0)),
    lambda: CombinedDischarge(weirs(), pipes(), D("-0.1"), D(0)),
    lambda: CombinedDischarge(weirs(), (replace(pipes()[0], invert_m=D(102)),), D(0), D(0)),
    lambda: replace(outlet_storage(), datum=None),
    lambda: replace(outlet_storage(), elevation_storage=None, datum=None),
    lambda: replace(outlet_storage(), elevation_storage=ElevationStorageTable(((D(102), D(0)), (D(110), D(10))))),
    lambda: replace(outlet_storage(), elevation_storage=ElevationStorageTable(((D(99), D(0)), (D(102), D(0)), (D(110), D(100))))),
    lambda: replace(outlet_storage(), initial=InitialElevation(D(102))),
    lambda: replace(outlet_storage(), elevation_storage=ElevationStorageFormula(D(10), D(1), D(102))),
    lambda: replace(outlet_storage(), elevation_storage=ElevationStorageFormula(D(10), D(1), D(98)), initial=InitialElevation(D(97))),
])
def test_invalid_outlet_operands(factory):
    with pytest.raises(ValueError):
        factory()


def test_unsupported_design_codes_and_pipe_only():
    with pytest.raises(UnsupportedStorageError, match="pipe-only"):
        FreeWeirDischarge((), D(1))
    draft = headless()
    # Fractional controls are not fixed-storage declarations.
    for code in (6.1, 16.1):
        model = draft.derive(operations=(*draft.operations[:-1],
            CatgOperation(code, "outlet", storage=outlet_storage()), draft.operations[-1]))
        with pytest.raises(CatgValidationError, match="Unsupported native code"):
            model.render()
