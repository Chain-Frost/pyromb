"""Contract tests for the ordered, geometry-independent PyRomb CATG writer."""

from decimal import Decimal

import pytest

from pyromb.models.rorb import OrderedControl, OrderedNode, OrderedReach, render_ordered_catg


def _modern() -> tuple[str, tuple[OrderedControl, ...], tuple[OrderedNode, ...], tuple[OrderedReach, ...]]:
    controls = (
        OrderedControl(1, Decimal("5.000")),
        OrderedControl(3),
        OrderedControl(1, Decimal("4.000")),
        OrderedControl(4),
        OrderedControl(5, Decimal("2.500")),
        OrderedControl(7, physical_print="Outlet"),
    )
    nodes = (
        OrderedNode(1, "A", 0, 0, 2, True, False, Decimal("1.25000"), Decimal("0.2")),
        OrderedNode(2, "J", 5000, 0, 4, False, False),
        OrderedNode(3, "B", 5000, 4000, 2, True, False, Decimal("2.50000"), Decimal("0.3")),
        OrderedNode(4, "O", 7500, 0, 0, False, True),
    )
    reaches = (
        OrderedReach(1, "R1", 1, 2, 2500, 0, Decimal("5.000")),
        OrderedReach(2, "R2", 3, 2, 5000, 2000, Decimal("4.000")),
        OrderedReach(3, "R3", 2, 4, 6250, 0, Decimal("2.500")),
    )
    return "MODEL", controls, nodes, reaches


def test_order_and_physical_lengths_are_not_derived_from_normalized_xy() -> None:
    title, controls, nodes, reaches = _modern()
    data = render_ordered_catg(title, controls, (Decimal("1.25"), Decimal("2.5")),
                               (Decimal("0.2"), Decimal("0.3")), explicit_reach_types=True,
                               nodes=nodes, reaches=reaches)
    assert data.startswith("MODEL\nC RORB_GE 6.45\n")
    vector = data.split("C END RORB_GE\n", 1)[1]
    assert "0\n1,1,5.000,-99\n3\n1,1,4.000,-99\n4\n5,1,2.500,-99\n7\nOutlet\n0\n" in vector
    assert "5,1,2.500,-99" in data
    assert "7\nOutlet\n0\n" in data
    assert "C #NODES\nC      4\n" in data
    assert "C #REACHES\nC      3\n" in data
    assert "1.250000" in data
    assert "0.300000" in data


def test_legacy_no_drawing_and_print_annotations() -> None:
    result = render_ordered_catg(
        "Legacy", (OrderedControl(1, Decimal("1.000"), "Source Sub-area A"),
                   OrderedControl(7, label="Note", physical_print="Actual Outlet")),
        (Decimal("2.123456789"),), (Decimal(0),), explicit_reach_types=False,
    )
    assert "C RORB_GE 002\nC #NODES\nC 0" in result
    assert "1, 1.000, -99, Source Sub-area A" in result
    assert "7, Note\nActual Outlet\n0\n" in result
    assert "2.123456789" in result


@pytest.mark.parametrize(("which", "message"), [
    ("length", "3-decimal"),
    ("label", "independent code-1 label"),
    ("missing_drawing", "requires explicit ordered graphical"),
    ("area", "6-decimal"),
])
def test_unsupported_values_are_rejected(which: str, message: str) -> None:
    title, controls, nodes, reaches = _modern()
    areas = (Decimal("1.25"), Decimal("2.5"))
    if which == "length":
        controls = (OrderedControl(1, Decimal("5.0001")), *controls[1:])
    elif which == "label":
        controls = (OrderedControl(1, Decimal(5), label="not serializable"), *controls[1:])
    elif which == "missing_drawing":
        nodes, reaches = (), ()
    else:
        areas = (Decimal("1.2500001"), Decimal("2.5"))
        nodes = (OrderedNode(1, "A", 0, 0, 2, True, False, Decimal("1.2500001"), Decimal("0.2")),
                 *nodes[1:])
    with pytest.raises(ValueError, match=message):
        render_ordered_catg(title, controls, areas, (Decimal("0.2"), Decimal("0.3")),
                            explicit_reach_types=True, nodes=nodes, reaches=reaches)


def test_legacy_intermediate_and_terminal_prints_preserve_order() -> None:
    records = (
        OrderedControl(1, Decimal("1.0"), label="Reach Sub-area A"),
        OrderedControl(7, physical_print="Interior"),
        OrderedControl(5, Decimal("2.5"), label="Downstream"),
        OrderedControl(7, physical_print="Outlet"),
    )
    data = render_ordered_catg(
        "Two print sites", records, (Decimal("1.25"),), (Decimal(0),),
        explicit_reach_types=False,
    )
    assert "1, 1.0, -99, Reach Sub-area A\n7\nInterior\n5, 2.5, -99, Downstream\n7\nOutlet\n0\n" in data


@pytest.mark.parametrize(("kind", "message"), [
    ("source_area", "Graphical source order"),
    ("source_fi", "Graphical source order"),
    ("reach_length", "Graphical reach order"),
    ("node_name", "Graphical node name"),
    ("reach_name", "Graphical reach name"),
])
def test_conflicting_or_overwidth_graphical_records_fail_closed(kind: str, message: str) -> None:
    from dataclasses import replace

    title, controls, nodes, reaches = _modern()
    if kind == "source_area":
        nodes = (replace(nodes[0], area_km2=Decimal("9")), *nodes[1:])
    elif kind == "source_fi":
        nodes = (replace(nodes[0], impervious_fraction=Decimal("0.1")), *nodes[1:])
    elif kind == "reach_length":
        reaches = (replace(reaches[0], length_km=Decimal("9.000")), *reaches[1:])
    elif kind == "node_name":
        nodes = (nodes[0], replace(nodes[1], name="Join"), *nodes[2:])
    else:
        reaches = (replace(reaches[0], name="VeryLongName"), *reaches[1:])
    with pytest.raises(ValueError, match=message):
        render_ordered_catg(
            title, controls, (Decimal("1.25"), Decimal("2.5")),
            (Decimal("0.2"), Decimal("0.3")), explicit_reach_types=True,
            nodes=nodes, reaches=reaches,
        )


@pytest.mark.parametrize("case", ["edge", "node", "unknown", "outlet", "boolean", "branch", "source-order", "duplicate"])
def test_single_print_requires_a_consistent_directed_drawing(case: str) -> None:
    from dataclasses import replace

    title, controls, nodes, reaches = _modern()
    a, j, b, outlet = nodes
    left, right, trunk = reaches
    if case == "edge":
        left = replace(left, downstream=4)
    elif case == "node":
        a = replace(a, downstream=3)
    elif case == "unknown":
        a = replace(a, downstream=99)
    elif case == "boolean":
        outlet = replace(outlet, downstream=False)
    elif case == "outlet":
        outlet = replace(outlet, downstream=1)
    elif case == "branch":
        # Both records agree locally but the two stored branches cannot join.
        a = replace(a, downstream=4)
        left = replace(left, downstream=4)
    elif case == "source-order":
        left, right = replace(left, upstream=3), replace(right, upstream=1)
    else:
        right = replace(right, upstream=1)
    with pytest.raises(ValueError, match="graphical|Graphical"):
        render_ordered_catg(
            title, controls, (a.area_km2, b.area_km2), (a.impervious_fraction, b.impervious_fraction),
            explicit_reach_types=True, nodes=(a, j, b, outlet), reaches=(left, right, trunk),
        )


@pytest.mark.parametrize("field", ["area_km2", "impervious_fraction"])
def test_outlet_cannot_contribute_runoff(field: str) -> None:
    from dataclasses import replace

    title, controls, nodes, reaches = _modern()
    outlet = replace(nodes[-1], **{field: Decimal("0.5")})
    with pytest.raises(ValueError, match="Non-source nodes"):
        render_ordered_catg(
            title, controls, (Decimal("1.25"), Decimal("2.5")), (Decimal("0.2"), Decimal("0.3")),
            explicit_reach_types=True, nodes=(*nodes[:-1], outlet), reaches=reaches,
        )


@pytest.mark.parametrize("case", ["reverse", "length", "area"])
def test_reject_inconsistent_or_overflowing_graphical_records(case: str) -> None:
    from dataclasses import replace

    title, controls, nodes, reaches = _modern()
    if case == "reverse":
        reaches = (replace(reaches[0], upstream=2, downstream=1), *reaches[1:])
    elif case == "length":
        length = Decimal("1000000000000")
        controls = (replace(controls[0], length_km=length), *controls[1:])
        reaches = (replace(reaches[0], length_km=length), *reaches[1:])
    else:
        nodes = (replace(nodes[0], area_km2=Decimal("1E26")), *nodes[1:])
    with pytest.raises(ValueError, match="graphical|Graphical|field width"):
        render_ordered_catg(
            title, controls, (nodes[0].area_km2, nodes[2].area_km2),
            (Decimal("0.2"), Decimal("0.3")), explicit_reach_types=True, nodes=nodes, reaches=reaches,
        )


def test_reject_consistent_graphical_cycle_with_isolated_outlet() -> None:
    from dataclasses import replace

    title, controls, nodes, reaches = _modern()
    nodes = (nodes[0], replace(nodes[1], downstream=1), *nodes[2:])
    reaches = (*reaches[:2], replace(reaches[2], downstream=1))
    with pytest.raises(ValueError, match="outlet|graphical print"):
        render_ordered_catg(
            title, controls, (Decimal("1.25"), Decimal("2.5")),
            (Decimal("0.2"), Decimal("0.3")), explicit_reach_types=True,
            nodes=nodes, reaches=reaches,
        )


def test_reject_acyclic_drawing_that_bypasses_computational_join() -> None:
    from dataclasses import replace

    title, controls, nodes, reaches = _modern()
    nodes = (*nodes[:2], replace(nodes[2], downstream=4), nodes[3])
    reaches = (reaches[0], replace(reaches[1], downstream=4), reaches[2])
    with pytest.raises(ValueError, match="join"):
        render_ordered_catg(
            title, controls, (Decimal("1.25"), Decimal("2.5")),
            (Decimal("0.2"), Decimal("0.3")), explicit_reach_types=True,
            nodes=nodes, reaches=reaches,
        )


def test_reject_annotated_duplicate_edge_hiding_orphan() -> None:
    from pyromb.models.ge_format import CatgProfile

    nodes = (
        OrderedNode(1, "A", 0, 0, 3, True, False, Decimal(1)),
        OrderedNode(2, "B", 0, 2, 3, True, False, Decimal(1)),
        OrderedNode(3, "J", 1, 1, 4, False, False),
        OrderedNode(4, "K", 2, 1, 5, False, False),
        OrderedNode(5, "O", 3, 1, 0, False, True, physical_print_label="Outlet"),
        OrderedNode(6, "X", 2, 2, 6, False, False),
    )
    controls = tuple(OrderedControl(code, Decimal(1) if code in (1, 5) else None)
                     for code in (1, 5, 3, 1, 5, 4, 5)) + (OrderedControl(7, physical_print="Outlet"),)
    reaches = tuple(OrderedReach(i, "", start, end, 1, 1, Decimal(1))
                    for i, (start, end) in enumerate(((1, 3), (3, 4), (2, 3), (3, 4), (4, 5)), 1))
    with pytest.raises(ValueError, match="downstream edge"):
        render_ordered_catg(
            "MODEL", controls, (Decimal(1), Decimal(1)), (Decimal(0), Decimal(0)),
            explicit_reach_types=False, nodes=nodes, reaches=reaches, profile=CatgProfile.GE_645_FF,
        )
