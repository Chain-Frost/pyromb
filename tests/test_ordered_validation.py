"""Check the ordered entry point without relying on the typed graph preflight."""

from decimal import Decimal as D

import pytest

from pyromb.models.rorb import OrderedControl, render_ordered_catg
from pyromb.models.storage import CatgStorage, ParametricDischarge

SOURCE = OrderedControl(1, D(1))
ROUTE = OrderedControl(5, D(1))
SAVE = OrderedControl(3)
JOIN = OrderedControl(4)
OUT = OrderedControl(7, physical_print="Outlet")
STORAGE = CatgStorage("basin", "Reservoir", ParametricDischarge(D(1), D("0.8")))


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
    OUT,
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
