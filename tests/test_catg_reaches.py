"""Typed ordinary-reach and translation authoring; no GIS or native solver required."""

from dataclasses import replace
from decimal import Context, Decimal, localcontext
from hashlib import sha256
from typing import cast

import pytest

from pyromb import RORB, Catchment, CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea, Traveller
from pyromb.core.attributes.basin import Basin
from pyromb.core.attributes.confluence import Confluence
from pyromb.core.attributes.reach import Reach, ReachType
from pyromb.models.rorb import OrderedControl, render_ordered_catg

D = Decimal


def mixed(profile: CatgProfile = CatgProfile.GE_002, *, translation: bool = True) -> CatgModel:
    """One wet source and four distinct physical reaches, with independent XY."""
    nodes = tuple(CatgNode(name, name.upper(), float(i), float(i % 2), name == "e")
                  for i, name in enumerate("abcde"))
    reaches = tuple(
        CatgReach(f"r{i}", f"R{i}", upstream, downstream, D(length), D(slope),
                  i - 0.5, 0.5, kind)
        for i, (upstream, downstream, length, slope, kind) in enumerate((
            ("a", "b", "1.700", "0", ReachType.NATURAL),
            ("b", "c", "2.100", "0.0015", ReachType.UNLINED),
            ("c", "d", "2.400", "0.001", ReachType.LINED),
            ("d", "e", "4.200", "0", ReachType.DROWNED),
        ), 1)
    )
    operations = (
        CatgOperation(1, "a", "r1", "source"),
        *((CatgOperation(8, "b", translation_increments=2),) if translation else ()),
        CatgOperation(5, "b", "r2"),
        *((CatgOperation(7, "c", physical_print="Before shift", output_id="before-shift"),
           CatgOperation(18, "c", translation_increments=-2),
           CatgOperation(7, "c", physical_print="After shift", output_id="after-shift")) if translation else ()),
        CatgOperation(5, "c", "r3"),
        CatgOperation(5, "d", "r4"),
        CatgOperation(7, "e", physical_print="Outlet"),
    )
    return CatgModel("Synthetic mixed reach witness", profile, nodes, reaches,
                     (CatgSubarea("source", "a", D("2"), D(0)),), operations,
                     reach_header=0)


def vector(model: CatgModel) -> list[str]:
    # Both graphical envelopes finish with a standalone comment separator.
    return [line for line in model.render().split("C END RORB_GE\n", 1)[1].splitlines()
            if line != "C"]


def test_mixed_reaches_and_translation_diagnostics() -> None:
    model = mixed()
    preview = model.preview()
    assert preview.reach_header == 0
    assert [c.reach_type.value for c in preview.controls if c.length_km is not None] == [1, 2, 3, 4]
    assert [c.slope_percent for c in preview.controls if c.length_km is not None] == [
        None, D("0.15"), D("0.1"), None,
    ]
    assert preview.reach_ordinals == (("r1", 1), ("r2", 2), ("r3", 3), ("r4", 4))
    assert [o.node_id for o in preview.outputs] == ["c", "c", "e"]
    assert [o.output_id for o in preview.outputs] == ["before-shift", "after-shift", "e"]
    assert [(o.control_ordinal, o.translation_ordinal, o.node_id, o.phase, o.series_id)
            for o in preview.translation_outputs] == [
        (5, 2, "c", "after", "code18:5:translation_after_flow"),
        (5, 2, "c", "before", "code18:5:translation_before_flow"),
    ]
    assert vector(model)[:11] == [
        "0", "1, 1, 1.700, -99, ", "8,2,-99", "5, 2, 2.100, 0.15, -99, ",
        "7", "Before shift", "18,-2,-99", "7", "After shift",
        "5, 3, 2.400, 0.1, -99, ", "5, 4, 4.200, -99, ",
    ]
    # Coordinates and application record order are independent of physical order.
    changed = model.derive(
        nodes=tuple(replace(n, x=-10 * cast(float, n.x), y=2 * cast(float, n.y)) for n in model.nodes[::-1]),
        reaches=tuple(replace(r, x=-10 * cast(float, r.x), y=2 * cast(float, r.y)) for r in model.reaches[::-1]),
    )
    assert changed.render() == model.render()
    with localcontext(Context(prec=1)):
        assert model.render() == changed.render()


def test_graphical_reach_type_length_and_slope_match_computation() -> None:
    model = mixed(CatgProfile.GE_645, translation=False)
    preview = model.preview()
    lines = model.render().splitlines()
    reach_start = lines.index("C #REACHES") + 2
    for i, reach in enumerate(preview.reaches):
        row = lines[reach_start + 3 * i].split()
        assert int(row[-6]) == reach.reach_type.value
        assert D(row[-4]) == reach.length_km
        assert D(row[-3]) == (reach.slope_percent or D(0))
        assert int(row[-7]) == int(row[-5]) == 0
    assert vector(model)[:5] == [
        "0", "1,1,1.700,-99", "5,2,2.100,0.15,-99", "5,3,2.400,0.1,-99", "5,4,4.200,-99",
    ]
    assert model.render() == model.render()
    bad = (replace(preview.reaches[0], reach_type=ReachType.DROWNED), *preview.reaches[1:])
    with pytest.raises(ValueError, match="Graphical reach order"):
        render_ordered_catg(model.title, preview.controls, (D(2),), (D(0),),
                            explicit_reach_types=True, nodes=preview.nodes, reaches=bad)


@pytest.mark.parametrize("profile", [CatgProfile.GE_002, CatgProfile.GE_645])
@pytest.mark.parametrize("kind", list(ReachType))
def test_homogeneous_header(kind: ReachType, profile: CatgProfile) -> None:
    model = mixed(profile, translation=False)
    slope = D("0.0015") if kind in (ReachType.UNLINED, ReachType.LINED) else D(0)
    model = model.derive(reach_header=kind.value,
                         reaches=tuple(replace(r, reach_type=kind, slope_m_per_m=slope) for r in model.reaches))
    records = vector(model)
    assert records[0] == str(kind.value)
    expected = ["1", "1.700"]
    if slope:
        expected.append("0.15")
    assert [v.strip() for v in records[1].split(",")][:len(expected) + 1] == [*expected, "-99"]
    assert model.preview().reach_header == kind.value
    assert model.preview().controls[-2].length_km == D("4.2")


@pytest.mark.parametrize("bad", [None, 0, 1.5, True, 16_777_217, -16_777_217])
def test_invalid_translation_is_refused(bad) -> None:
    model = mixed()
    operations = list(model.operations)
    operations[1] = replace(operations[1], translation_increments=bad)
    assert model.derive(operations=tuple(operations)).validate()
    assert "translation" in model.derive(operations=tuple(operations)).validate()[0].message.lower()


@pytest.mark.parametrize("shift", [-16_777_216, -99, 16_777_216])
def test_nonzero_exact_translation_range(shift: int) -> None:
    model = mixed()
    operations = list(model.operations)
    operations[1] = replace(operations[1], translation_increments=shift)
    assert f"8,{shift},-99" in vector(model.derive(operations=tuple(operations)))


def test_translation_requires_running_node_and_no_reach_reference() -> None:
    model = mixed()
    op = model.operations[1]
    for invalid in (
        model.derive(operations=(op, model.operations[0], *model.operations[2:])),
        model.derive(operations=(model.operations[0], replace(op, node_id="a"), *model.operations[2:])),
        model.derive(operations=(model.operations[0], replace(op, reach_id="r2"), *model.operations[2:])),
        model.derive(operations=(model.operations[0], replace(op, physical_print="Bad"), *model.operations[2:])),
        model.derive(profile=CatgProfile.GE_645),
    ):
        assert invalid.validate()
    assert "Graphical translation" in model.derive(profile=CatgProfile.GE_645).validate()[0].message
    with pytest.raises(ValueError, match="running hydrograph"):
        render_ordered_catg("Invalid", (OrderedControl(8, translation_increments=1), *model.preview().controls),
                            (D(2),), (D(0),), explicit_reach_types=False, reach_header=0)


@pytest.mark.parametrize(("field", "value"), [
    ("length_km", D(0)), ("length_km", D(-1)), ("length_km", D("NaN")),
    ("slope_m_per_m", D(-1)), ("slope_m_per_m", D("Infinity")),
    ("reach_type", 9), ("downstream", "missing"),
])
def test_invalid_physical_operands(field, value) -> None:
    model = mixed()
    assert model.replace_element(replace(model.reaches[1], **{field: value})).validate()


def test_homogeneous_mismatch_and_graphical_precision_refused() -> None:
    model = mixed(CatgProfile.GE_645, translation=False)
    assert "Homogeneous" in model.derive(reach_header=1).validate()[0].message
    assert "3-decimal" in model.replace_element(
        replace(model.reaches[1], slope_m_per_m=D("0.001234"))).validate()[0].message
    assert "no slope operand" in model.replace_element(
        replace(model.reaches[3], slope_m_per_m=D("0.001"))).validate()[0].message


def legacy(*, reverse: bool = False, kind: ReachType = ReachType.UNLINED) -> Traveller:
    points = [(0, 0), (2100, 0)]
    if reverse:
        points.reverse()
    catchment = Catchment([Confluence("O", 2100, 0, True)], [Basin("A", 0, 0, 2, 0)],
                          [Reach("R1", points, kind, 0.0015 if kind is ReachType.UNLINED else 0.001)])
    catchment.connect()
    return Traveller(catchment)


@pytest.mark.parametrize(("kind", "native_slope"), [(ReachType.UNLINED, "0.15"), (ReachType.LINED, "0.1")])
@pytest.mark.parametrize("reverse", [False, True])
def test_legacy_slope_accessor_and_reversed_geometry(kind: ReachType, native_slope: str, reverse: bool) -> None:
    text = legacy(reverse=reverse, kind=kind).getVector(RORB())
    assert f"1,{kind.value},2.100,{native_slope},-99\n7\n\n0\n" in text
    row = text.split("C #REACHES\n", 1)[1].splitlines()[1].split()
    assert int(row[-6]) == kind.value
    assert D(row[-3]) == D(native_slope)


def test_legacy_missing_link_does_not_become_outlet(monkeypatch: pytest.MonkeyPatch) -> None:
    traveller = legacy()
    end = traveller.down(traveller.getStart())
    with monkeypatch.context() as patch:
        patch.setattr(traveller, "down", lambda index: end)
        with pytest.raises(ValueError, match="Non-outlet"):
            traveller.getVector(RORB())
    assert traveller.position() == traveller.getStart()
    assert "1,2,2.100,0.15,-99\n7\n\n0\n" in traveller.getVector(RORB())


def test_legacy_reach_accessor_error_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    traveller = legacy()

    def broken(index: int) -> Reach:
        raise RuntimeError("unexpected accessor error")

    with monkeypatch.context() as patch:
        patch.setattr(traveller, "getReach", broken)
        with pytest.raises(RuntimeError, match="unexpected accessor error"):
            traveller.getVector(RORB())
    assert traveller.position() == traveller.getStart()

    get_reach = traveller.getReach

    def nonterminal_only(index: int) -> Reach:
        assert index != traveller.getStart()
        return get_reach(index)

    monkeypatch.setattr(traveller, "getReach", nonterminal_only)
    assert "\n7\n\n0\n" in traveller.getVector(RORB())


@pytest.mark.parametrize(("attribute", "value", "message"), [
    ("type", 9, "reach type"),
    ("slope", float("nan"), "slope"),
    ("slope", -0.001, "slope"),
    ("length", lambda: 0.1, "length"),
    ("length", lambda: float("inf"), "length"),
])
def test_legacy_malformed_reach_is_refused(
    attribute: str, value: object, message: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    traveller = legacy()
    reach = traveller.getReach(traveller.up(traveller.getStart())[0])
    monkeypatch.setattr(reach, attribute, value)
    with pytest.raises(ValueError, match=message):
        traveller.getVector(RORB())
    assert traveller.position() == traveller.getStart()


def graphical_translation(code: int = 18, shift: int = -2) -> CatgModel:
    """Replace R2 routing by a signed shift, as observed in native GE 6.52."""
    model = mixed(CatgProfile.GE_645, translation=False)
    return model.derive(operations=(
        model.operations[0], CatgOperation(code, "b", "r2", translation_increments=shift),
        *model.operations[2:],
    ))


@pytest.mark.parametrize("code", [8, 18])
@pytest.mark.parametrize("shift", [-2, 2])
def test_graphical_translation_replaces_routing(code: int, shift: int) -> None:
    model = graphical_translation(code, shift)
    preview = model.preview()
    assert preview.reach_ordinals == (("r1", 1), ("r3", 2), ("r4", 3))
    assert preview.graphical_reach_ordinals == (("r1", 1), ("r2", 2), ("r3", 3), ("r4", 4))
    assert [c.code for c in preview.controls] == [1, code, 5, 5, 7]
    control = preview.controls[1]
    assert control.length_km is None and control.slope_percent is None
    assert control.translation_increments == shift
    link = preview.reaches[1]
    assert link.length_km == D("2.1") and link.slope_percent == D("0.15")
    assert link.reach_type is ReachType.UNLINED
    assert link.translation_increments == shift and link.translation_print == (code == 18)
    assert [(o.phase, o.node_id, o.reach_id, o.control_ordinal, o.translation_ordinal)
            for o in preview.translation_outputs] == (
        [("after", "c", "r2", 2, 1), ("before", "b", "r2", 2, 1)] if code == 18 else []
    )
    assert [o.physical_label for o in preview.outputs] == ["Outlet"]
    lines = model.render().splitlines()
    row = lines[lines.index("C #REACHES") + 5].split()
    assert [int(row[-7]), int(row[-6]), int(row[-5])] == [shift, 2, int(code == 18)]
    assert (D(row[-4]), D(row[-3])) == (D("2.1"), D("0.15"))
    assert vector(model)[:7] == [
        "0", "1,1,1.700,-99", f"{code},{shift},-99", "5,3,2.400,0.1,-99",
        "5,4,4.200,-99", "7", "Outlet",
    ]
    assert model.derive(nodes=model.nodes[::-1], reaches=model.reaches[::-1]).render() == model.render()
    # A later ordinary edit must not lose the inactive link metadata.
    edited = model.replace_element(replace(model.reaches[1], length_km=D("3.1")))
    assert vector(edited) == vector(model)
    assert edited.preview().reaches[1].length_km == D("3.1")


def test_graphical_translation_refuses_ambiguous_binding_and_edit() -> None:
    model = graphical_translation()
    op = model.operations[1]
    for invalid in (
        model.derive(profile=CatgProfile.GE_002),
        model.derive(operations=(model.operations[0], replace(op, reach_id=None), *model.operations[2:])),
        model.derive(operations=(model.operations[0], replace(op, reach_id="r3"), *model.operations[2:])),
        model.derive(operations=(model.operations[0], replace(op, translation_increments=0), *model.operations[2:])),
        model.derive(operations=(model.operations[0], op, model.operations[2],
                                 CatgOperation(8, "d", "r4", translation_increments=1), model.operations[-1])),
        model.derive(operations=(model.operations[0], op,
                                 CatgOperation(5, "b", "r2"), *model.operations[2:])),
        model.derive(operations=(model.operations[0], op, *model.operations[2:-1],
                                 CatgOperation(7, "d", physical_print="Wrong outlet"))),
    ):
        assert invalid.validate()
    with pytest.raises(ValueError, match="translated link"):
        model.insert_on_reach(
            "r2", CatgNode("mid", "M", 1.5, 1),
            replace(model.reaches[1], downstream="mid", length_km=D(1)),
            replace(model.reaches[1], identifier="new", upstream="mid", length_km=D("1.1")),
        )


@pytest.mark.parametrize("field,value", [
    ("translation_increments", 1), ("translation_increments", None),
    ("translation_increments", True), ("translation_print", False),
    ("translation_print", 1),
])
def test_low_level_graphical_translation_field_mismatch(field, value) -> None:
    model = graphical_translation()
    preview = model.preview()
    links = (preview.reaches[0], replace(preview.reaches[1], **{field: value}), *preview.reaches[2:])
    with pytest.raises(ValueError, match="[Tt]ranslation"):
        render_ordered_catg(model.title, preview.controls, (D(2),), (D(0),),
                            explicit_reach_types=True, nodes=preview.nodes, reaches=links)


def test_native_frozen_input_bytes_unchanged() -> None:
    # Keep the exact previously executed headless input, not a new golden.
    assert sha256(mixed().render().encode("ascii")).hexdigest() == (
        "e3f79214c8f62324843427e067f92601fdbecb93c11c2f78f3a481e6d98eb17a"
    )
    drawing = mixed(CatgProfile.GE_645, translation=False).render().encode("ascii")
    # G deliberately made the graphical title comment match the supplied title.
    # Require the entire historical native-input hash after reversing ONLY
    # this exact comment correction; do not replace the native observation.
    corrected = b"\nC Synthetic mixed reach witness\n"
    assert drawing.count(corrected) == 1
    assert b"\nC REACH\n" not in drawing
    historical = drawing.replace(corrected, b"\nC REACH\n", 1)
    assert sha256(historical).hexdigest() == (
        "1a2d391bd5e1e62e59442dc2385ba1f0f431d91580b9362e8baf9ccf9b310624"
    )
    assert sha256(drawing).hexdigest() == (
        "1912b1acbb2f9719a5947bd57e2d755025b81cc8478de9e0e6e4d9cdd9292060"
    )


def test_graphical_translation_rejects_wrong_directed_link_order() -> None:
    model = graphical_translation()
    preview = model.preview()
    links = (preview.reaches[0], replace(preview.reaches[1], upstream=3), *preview.reaches[2:])
    with pytest.raises(ValueError, match="consistent directed serial link order"):
        render_ordered_catg(model.title, preview.controls, (D(2),), (D(0),),
                            explicit_reach_types=True, nodes=preview.nodes, reaches=links)


def test_graphical_translation_invalid_later_operation_has_structured_failure() -> None:
    model = graphical_translation()
    bad = model.derive(operations=(*model.operations[:-1], cast(CatgOperation, None)))
    assert bad.validate()[0].kind == "invalid"


def test_legacy_numeric_identifiers_render_like_text_without_changing_identity() -> None:
    def render(source: str | int, outlet: str | int, link: str | int) -> str:
        # GIS records can supply integer IDs despite the legacy string annotations.
        basin = Basin(cast(str, source), 0.0, 0.0, 1.25, 0.2)
        terminal = Confluence(cast(str, outlet), 1000.0, 0.0, True)
        reach = Reach(cast(str, link), [(0.0, 0.0), (1000.0, 0.0)])
        model = Catchment([terminal], [basin], [reach])
        model.connect()
        output = Traveller(model).getVector(RORB())
        assert (basin.name, terminal.name, reach.name) == (source, outlet, link)
        return output

    assert render(1, 2, 3) == render("1", "2", "3")
    with pytest.raises(ValueError, match="Graphical node name"):
        render(123, 2, 3)
    with pytest.raises(ValueError, match="Graphical reach name"):
        render(1, 2, 123456789)
