"""Independent checks for the shared native graphical formatting primitives."""

from decimal import Decimal

import pytest

from pyromb.models.ge_format import (
    GeProfile,
    background_record,
    checked_field,
    coordinate_records,
    fixed_record,
    graphical_header,
    graphical_name,
    normalize_points,
    validate_title,
    validate_unique_names,
)
from pyromb.resources.rorb import GRAPHICAL_HEADER


def test_existing_header_and_title() -> None:
    assert graphical_header("REACH", GeProfile.GE_645_TF) == GRAPHICAL_HEADER
    data = graphical_header("New model", GeProfile.GE_645_TF)
    assert data.startswith("New model\nC RORB_GE 6.45\n")
    assert "\nC New model\n" in data
    assert "\nC REACH\n" not in data


@pytest.mark.parametrize("value", ["", "#NODES", "C RORB_GE 002", "C END RORB_GE", "A\nB", "A\tB", "é", " A"])
def test_unsafe_title(value: str) -> None:
    with pytest.raises(ValueError, match="Catchment title"):
        validate_title(value)


def test_field_boundaries() -> None:
    assert checked_field(graphical_name("AB", "node", 3), "<3", "name") == " AB"
    assert checked_field(graphical_name("12345678", "reach", 9), "<9", "name") == " 12345678"
    assert checked_field(999999, ">7", "id") == " 999999"
    assert checked_field(Decimal("1.25"), ">15.3f", "length") == "          1.250"
    with pytest.raises(ValueError, match="separator"):
        checked_field(1000000, ">7", "id")
    with pytest.raises(ValueError, match="separator"):
        checked_field(100, ">3d", "print")
    with pytest.raises(ValueError, match="finite"):
        checked_field(Decimal("NaN"), ">15.3f", "length")


@pytest.mark.parametrize("value", ["ABC", "A\t", "A,", "é", " A", "A\n"])
def test_node_label_refusal(value: str) -> None:
    with pytest.raises(ValueError, match="node"):
        graphical_name(value, "node", 3)


def test_schema_order_and_collisions() -> None:
    assert fixed_record({"b": 2, "a": 1}, {"a": ">3", "b": ">3"}, section="node") == "C  1  2"
    with pytest.raises(ValueError, match="schema"):
        fixed_record({"a": 1}, {"a": ">3", "b": ">3"}, section="node")
    with pytest.raises(ValueError, match="Duplicate"):
        validate_unique_names(("A", "a"), "node")
    validate_unique_names(("", "", "A", "B"), "reach")


def test_normalization_preserves_aspect_and_includes_bends() -> None:
    points = ((0.0, 0.0), (2.0, 0.0), (1.0, 4.0))
    assert normalize_points(points) == ((2.5, 2.5), (47.5, 2.5), (25.0, 92.5))
    assert normalize_points(points) == normalize_points(points)
    assert points == ((0.0, 0.0), (2.0, 0.0), (1.0, 4.0))


@pytest.mark.parametrize(
    ("points", "expected"),
    [
        (((5.0, 2.0), (5.0, 2.0)), ((2.5, 2.5), (2.5, 2.5))),
        (((5.0, 0.0), (5.0, 3.0)), ((2.5, 2.5), (2.5, 92.5))),
        (((-1e308, 0.0), (1e308, 0.0)), ((2.5, 2.5), (92.5, 2.5))),
    ],
)
def test_degenerate_and_extreme_finite_extents(points, expected) -> None:
    assert normalize_points(points) == expected


def test_nonfinite_drawing_refused() -> None:
    with pytest.raises(ValueError, match="finite"):
        normalize_points(((0.0, float("inf")),))


def test_evidenced_coordinate_vectors() -> None:
    points = ((1.0, 2.0), (3.0, 4.0))
    assert coordinate_records(points, GeProfile.GE_645_FF, ">16.3f", ">16.3f").splitlines() == [
        "C           1.000           3.000",
        "C           2.000           4.000",
    ]
    with pytest.raises(ValueError, match="midpoint"):
        coordinate_records(points, GeProfile.GE_645_TF, ">16.3f", ">16.3f")
    assert len(coordinate_records(points * 2, GeProfile.GE_652_TT, ">16.3f", ">16.3f").splitlines()) == 2
    with pytest.raises(ValueError, match="midpoint"):
        coordinate_records(points * 3, GeProfile.GE_652_TT, ">16.3f", ">16.3f")


@pytest.mark.parametrize(
    "value", [r"..\map.wmf", r"C:map.wmf", r"\\host\share\map.wmf", r"C:\..\map.wmf",
              r"C:\map.png", r"C:\NUL.wmf", r"C:\a\\map.wmf", "C:\\map.wmf\nC #NODES"],
)
def test_background_paths_fail_closed(value: str) -> None:
    with pytest.raises(ValueError, match="[Bb]ackground"):
        background_record(GeProfile.GE_652_TT, value)


def test_background_explicit_profiles() -> None:
    ref = r"Z:\Authored test\map.wmf"
    assert background_record(GeProfile.GE_652_TT, ref) == f"C  T  T {ref}\n"
    assert background_record(GeProfile.GE_645_FF) == "C  F  F\n"
    assert graphical_header("Model", GeProfile.GE_652_TT, reference=ref).count(ref) == 1
    with pytest.raises(ValueError, match="requires"):
        background_record(GeProfile.GE_652_TT)
    with pytest.raises(ValueError, match="requires"):
        background_record(GeProfile.GE_645_TF, ref)
