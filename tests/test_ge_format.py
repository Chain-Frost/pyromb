"""Independent checks for the shared native graphical formatting primitives."""

from decimal import Decimal
from pathlib import Path

import pytest

from pyromb.models.ge_format import (
    CatgProfile,
    attached_print_record,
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
    assert graphical_header("REACH", CatgProfile.GE_645) == GRAPHICAL_HEADER
    data = graphical_header("New model", CatgProfile.GE_645)
    assert data.startswith("New model\nC RORB_GE 6.45\n")
    assert "\nC New model\n" in data
    assert "\nC REACH\n" not in data


@pytest.mark.parametrize(
    ("profile", "reference"),
    [(CatgProfile.GE_652_TF, None), (CatgProfile.GE_652_TT, r"C:\Example\background.wmf")],
)
def test_ge652_header_matches_native_preamble(profile: CatgProfile, reference: str | None) -> None:
    native = (
        Path(__file__).resolve().parents[1]
        / "documentation/evidence/romb1-e-storage-ge652/parametric-native.catg"
    ).read_text(encoding="ascii").splitlines()
    authored = graphical_header("Model", profile, reference=reference).splitlines()

    assert [line.rstrip() for line in authored[1:5]] == [line.rstrip() for line in native[1:5]]
    assert [line.rstrip() for line in authored[6:16]] == [line.rstrip() for line in native[6:16]]
    assert authored[5] == "C Model"


@pytest.mark.parametrize("value", ["", "#NODES", "C #NODES", "C RORB_GE 002", "C END RORB_GE", "RORB_GE 6.52", "END RORB_GE", "A\nB", "A\tB", "é", " A"])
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
    with pytest.raises(ValueError, match="field width"):
        checked_field(Decimal("1e100000"), ">15.3f", "length")
    with pytest.raises(ValueError, match="finite"):
        checked_field(Decimal("NaN"), ">15.3f", "length")
    with pytest.raises(ValueError, match="3-decimal"):
        checked_field(Decimal("1.2345"), ">15.3f", "length")
    assert checked_field(Decimal("1.234000"), ">15.3f", "length") == "          1.234"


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
    assert coordinate_records(points, CatgProfile.GE_645_FF, ">16.3f", ">16.3f").splitlines() == [
        "C           1.000           3.000",
        "C           2.000           4.000",
    ]
    with pytest.raises(ValueError, match="midpoint"):
        coordinate_records(points, CatgProfile.GE_645, ">16.3f", ">16.3f")
    assert len(coordinate_records(points * 2, CatgProfile.GE_652_TT, ">16.3f", ">16.3f").splitlines()) == 2
    with pytest.raises(ValueError, match="midpoint"):
        coordinate_records(points * 3, CatgProfile.GE_652_TT, ">16.3f", ">16.3f")


@pytest.mark.parametrize(
    "value", [r"..\map.wmf", r"C:map.wmf", r"\\host\share\map.wmf", r"C:\..\map.wmf",
              r"C:\map.png", r"C:\NUL.wmf", r"C:\a\\map.wmf", "C:\\map.wmf\nC #NODES"],
)
def test_background_paths_fail_closed(value: str) -> None:
    with pytest.raises(ValueError, match="[Bb]ackground"):
        background_record(CatgProfile.GE_652_TT, value)


def test_background_explicit_profiles() -> None:
    ref = r"Z:\Authored test\map.wmf"
    assert background_record(CatgProfile.GE_652_TT, ref) == f"C  T  T {ref}\n"
    assert background_record(CatgProfile.GE_645_FF) == "C  F  F\n"
    assert graphical_header("Model", CatgProfile.GE_652_TT, reference=ref).count(ref) == 1
    with pytest.raises(ValueError, match="requires"):
        background_record(CatgProfile.GE_652_TT)
    with pytest.raises(ValueError, match="requires"):
        background_record(CatgProfile.GE_645, ref)


def test_ordered_renderer_integration() -> None:
    from dataclasses import replace

    from pyromb.models.rorb import OrderedControl, OrderedNode, OrderedReach, render_ordered_catg

    controls = (OrderedControl(1, Decimal("1.250")), OrderedControl(7, physical_print="Outlet"))
    nodes = (
        OrderedNode(1, "A", 10.0, 10.0, 2, True, False, Decimal("2.5")),
        OrderedNode(2, "B", 10.0, 10.0, 0, False, True),
    )
    reaches = (OrderedReach(1, "R", 1, 2, 10.0, 10.0, Decimal("1.250")),)

    def render(current_nodes=nodes, *, profile=CatgProfile.GE_645):
        return render_ordered_catg(
            "Coincident", controls, (Decimal("2.5"),), (Decimal(0),),
            explicit_reach_types=True, nodes=current_nodes, reaches=reaches, profile=profile,
        )

    output = render()
    assert output == render()
    assert output.startswith("Coincident\nC RORB_GE 6.45\n")
    assert "\nC Coincident\n" in output
    assert "1,1,1.250,-99" in output
    assert "2.500000" in output
    assert "nan" not in output.lower()
    with pytest.raises(ValueError, match="Duplicate node"):
        render((nodes[0], replace(nodes[1], name="a")))
    with pytest.raises(ValueError, match="annotated"):
        render(profile=CatgProfile.GE_652_TF)


def test_repeated_graphics_build_does_not_normalize_input_twice() -> None:
    from pyromb.models.rorb import GraphicsBlock

    drawing = GraphicsBlock()
    drawing._nodeVector = [
        dict(id=1, x=0.0, y=0.0, icon=1.0, basin=1, end=0, ds=2, name=" A",
             area=Decimal("1.5"), fi=Decimal(0), print=0, excess=0, comment=0),
        dict(id=2, x=2.0, y=0.0, icon=1.0, basin=0, end=1, ds=0, name=" B",
             area=Decimal(0), fi=Decimal(0), print=70, excess=0, comment=0),
    ]
    drawing._reachVector = [
        dict(id=1, name=" ", us=1, ds=2, translation=0, type=1, print=0, length=Decimal("9.125"),
             slope=Decimal("0.1"), npoints=2, comment=0, x=0.5, y=4.0, additional_midpoints=((1.5, 2.0),)),
    ]
    first = drawing.build(profile=CatgProfile.GE_645_FF, preserve_aspect=True)
    assert first == drawing.build(profile=CatgProfile.GE_645_FF, preserve_aspect=True)
    assert drawing._nodeVector[1]["x"] == 2.0
    assert drawing._reachVector[0]["additional_midpoints"] == ((1.5, 2.0),)
    assert drawing._reachVector[0]["length"] == Decimal("9.125")
    assert drawing._reachVector[0]["slope"] == Decimal("0.1")
    lines = first.splitlines()
    reach_line = lines.index("C #REACHES") + 2
    assert lines[reach_line].split()[-4:] == ["9.125", "0.100", "2", "0"]
    assert lines[reach_line + 1].split()[1:] == ["13.750", "36.250"]
    assert lines[reach_line + 2].split()[1:] == ["92.500", "47.500"]


def test_single_public_profile_enum() -> None:
    from pyromb.models.catg import CatgProfile as AuthoringProfile

    assert AuthoringProfile is CatgProfile
    assert CatgProfile.GE_645.value == "6.45"
    assert CatgProfile.GE_002.value == "002"
    assert CatgProfile.GE_645_FF.requires_annotated_controls


@pytest.mark.parametrize("label", ["", "1", "2.5 Station", "#NODES", "C File", "END RORB_GE", "RORB_GE 6.52", "Station\nNew", "x" * 29])
def test_invalid_attached_print_record(label: str) -> None:
    with pytest.raises(ValueError, match="Physical print label"):
        attached_print_record(label)


def test_attached_print_record() -> None:
    assert attached_print_record("North outlet") == "C North outlet\n"
    assert attached_print_record("x" * 28) == "C " + "x" * 28 + "\n"


def test_graphical_reference_and_attachment_checks() -> None:
    from pyromb.models.rorb import GraphicsBlock

    drawing = GraphicsBlock()
    drawing._nodeVector = [
        dict(id=1, x=0.0, y=0.0, icon=1.0, basin=1, end=0, ds=2, name=" A",
             area=Decimal("1.5"), fi=Decimal(0), print=0, excess=0, comment=0),
        dict(id=2, x=2.0, y=0.0, icon=1.0, basin=0, end=1, ds=0, name=" B",
             area=Decimal(0), fi=Decimal(0), print=70, excess=0, comment=0,
             physical_print_label="North outlet"),
    ]
    drawing._reachVector = [
        dict(id=1, name=" ", us=1, ds=2, translation=0, type=1, print=0, length=Decimal("1.0"),
             slope=Decimal(0), npoints=1, comment=0, x=1.0, y=0.0),
    ]
    result = drawing.build(profile=CatgProfile.GE_645_FF, preserve_aspect=True)
    assert "\nC North outlet\n" in result
    drawing._reachVector[0]["ds"] = 99
    with pytest.raises(ValueError, match="endpoint"):
        drawing.build()
    drawing._reachVector[0]["ds"] = 2
    drawing._nodeVector[1]["print"] = 0
    with pytest.raises(ValueError, match="print flag"):
        drawing.build()
