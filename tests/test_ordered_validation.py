"""Check the ordered entry point without relying on the typed graph preflight."""

from dataclasses import replace
from decimal import Decimal as D

import pytest

from pyromb import CatgPrescribedAsset, CatgStoredHydrograph, CatgTransfer, CatgTransferFormula
from pyromb.models.rorb import OrderedControl, render_ordered_catg
from pyromb.models.storage import CatgStorage, ParametricDischarge

SOURCE = OrderedControl(1, D(1))
ROUTE = OrderedControl(5, D(1))
SAVE = OrderedControl(3)
JOIN = OrderedControl(4)
OUT = OrderedControl(7, physical_print="Outlet")
STORAGE = CatgStorage("basin", "Reservoir", ParametricDischarge(D(1), D("0.8")))
FORMULA = CatgTransferFormula(D(1), D(0), D(0), D(1))
POINT = CatgTransfer("point", 1, "Inflow", FORMULA)
ASSET = CatgPrescribedAsset("in.stm", "a" * 64, 1, "Inlet", 0, 2)


def render(*controls: OrderedControl, area: D = D(1)) -> str:
    areas = tuple(area for record in controls if record.code in (1, 2, 11, 12))
    return render_ordered_catg("Catchment", controls, areas, (D(0),) * len(areas), explicit_reach_types=False)


@pytest.mark.parametrize("area", [D(0), D("-0"), D(-1), D("NaN"), D("Infinity")])
def test_source_area_must_be_positive_and_finite(area: D) -> None:
    with pytest.raises(ValueError, match="finite positive"):
        render(SOURCE, OUT, area=area)


@pytest.mark.parametrize("control", [
    SAVE, ROUTE, OrderedControl(15, D(1)), OrderedControl(6, storage=STORAGE),
    OrderedControl(16, storage=STORAGE), OrderedControl(2, D(1)), OrderedControl(12, D(1)),
    OrderedControl(9, transfer=POINT), OrderedControl(19, transfer=POINT), OUT,
])
def test_no_operation_on_absent_branch(control: OrderedControl) -> None:
    with pytest.raises(ValueError, match="running hydrograph"):
        render(control, SOURCE, OUT)


@pytest.mark.parametrize("join", [JOIN, OrderedControl(14)])
def test_balanced_branch_stack(join: OrderedControl) -> None:
    with pytest.raises(ValueError, match="stored hydrograph"):
        render(SOURCE, join, OUT)
    with pytest.raises(ValueError, match="running hydrograph"):
        render(SOURCE, SAVE, join, OUT)
    with pytest.raises(ValueError, match="unjoined"):
        render(SOURCE, SAVE, SOURCE, OUT)
    assert render(SOURCE, SAVE, SOURCE, join, OUT)
    assert render(SOURCE, SOURCE, OUT)  # Legacy adjacent sources accumulate.


def test_ordered_storage_and_recovery() -> None:
    store = OrderedControl(9, transfer=replace(POINT, store_id=23))
    reuse = OrderedControl(19, transfer=CatgTransfer("recover", 1, "Recovery", CatgStoredHydrograph(23)))
    with pytest.raises(ValueError, match="Unresolved"):
        render(SOURCE, reuse, OUT)
    with pytest.raises(ValueError, match="Duplicate"):
        render(SOURCE, store, store, OUT)
    assert render(SOURCE, store, ROUTE, SAVE, reuse, ROUTE, JOIN, OUT)
    # The ordered reader allows an unused definition and multiple recoveries.
    assert render(SOURCE, store, ROUTE, OUT)
    assert render(SOURCE, store, reuse, reuse, ROUTE, OUT)


def test_prescribed_inlet_requires_sequential_series_from_one_asset() -> None:
    first = OrderedControl(9, transfer=replace(POINT, definition=ASSET))
    second = replace(ASSET, series_ordinal=2)
    other = replace(POINT, identifier="other", definition=second)
    with pytest.raises(ValueError, match="native order"):
        render(OrderedControl(9, transfer=other), ROUTE, OUT)
    with pytest.raises(ValueError, match="same explicit STM"):
        mismatched = replace(other, definition=replace(second, sha256="b" * 64))
        render(first, OrderedControl(9, transfer=mismatched), ROUTE, OUT)
    assert render(first, ROUTE, SAVE, OrderedControl(9, transfer=other), ROUTE, JOIN, OUT)


@pytest.mark.parametrize("count", [-1, 2, 4])
def test_distributed_reach_population(count: int) -> None:
    lateral = OrderedControl(19, transfer=replace(POINT, reach_count=count, reach_ids=("r2", "r3")))
    with pytest.raises(ValueError, match="remaining reach population"):
        render(SOURCE, lateral, OUT)
    with pytest.raises(ValueError, match="remaining reach population"):
        render(SOURCE, lateral, ROUTE, OUT)
    with pytest.raises(ValueError, match="overlap"):
        render(SOURCE, lateral, ROUTE, lateral, ROUTE, OUT)
    assert render(SOURCE, lateral, ROUTE, ROUTE, OUT)
    # A distributed declaration may precede the source but cannot seed a branch.
    assert render(lateral, SOURCE, ROUTE, OUT)
    with pytest.raises(ValueError, match="running hydrograph"):
        render(lateral, ROUTE, SOURCE, OUT)


def test_legacy_route_annotations_preserve_commas_after_terminator() -> None:
    text = render(
        replace(SOURCE, label="Headwater, Sub-area A"),
        OrderedControl(2, D("2.5"), "Tributary,  Sub-area B"),
        replace(ROUTE, label="Main, reach, -99, 7"),
        OUT,
    )
    assert "1, 1, -99, Headwater, Sub-area A\n2, 2.5, -99, Tributary,  Sub-area B\n5, 1, -99, Main, reach, -99, 7\n7\n" in text


@pytest.mark.parametrize("label", ["A,\n7", "A,\rB", "A,\tB", " A,B", "A,B ", "A,é"])
def test_comma_annotations_must_remain_one_ascii_record(label: str) -> None:
    with pytest.raises(ValueError, match="printable ASCII"):
        render(replace(SOURCE, label=label), OUT)


@pytest.mark.parametrize("outlet", [replace(OUT, label="Site, B"), replace(OUT, physical_print="Site, B")])
def test_print_operands_still_refuse_commas(outlet: OrderedControl) -> None:
    with pytest.raises(ValueError, match="cannot contain commas"):
        render(SOURCE, outlet)
