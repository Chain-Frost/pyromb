"""Optional qualification against the current canonical PyRORB CATG reader."""

from dataclasses import replace
from decimal import Decimal

import pytest

from pyromb import CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea
from test_catg_authoring import branched

pytest.importorskip("pyrorb.rorb_codec")
from pyrorb.rorb_codec import parse_catg  # noqa: E402


@pytest.mark.parametrize("profile", [CatgProfile.GE_645, CatgProfile.GE_002])
def test_direct_authored_and_edited_catg_semantics(profile: CatgProfile) -> None:
    model = branched().derive(profile=profile)
    if profile is CatgProfile.GE_002:
        model = model.derive(subareas=tuple(replace(a, impervious_fraction=Decimal(0)) for a in model.subareas))
    edited = model.insert_on_reach(
        "trunk", CatgNode("mid", "M", 6, 0),
        CatgReach("trunk", "R3", "join", "mid", Decimal("1.000"), Decimal(0), 5.5, 0),
        CatgReach("tail", "R4", "mid", "outlet", Decimal("1.500"), Decimal(0), 7, 0),
    ).replace_element(CatgSubarea("source-a", "alpha", Decimal("1.75"),
                                 model.preview().sources[0].impervious_fraction))
    for draft in (model, edited):
        preview = draft.preview()
        parsed = parse_catg(draft.render().encode("ascii"))
        assert parsed.dialect == ("rorb_ge_645" if profile is CatgProfile.GE_645 else "rorb_ge_002")
        actual = parsed.model
        assert actual.title == draft.title
        assert [int(c.code) for c in actual.controls] == [c.code for c in preview.controls]
        assert [(a.area_km2, a.impervious_fraction) for a in actual.subareas] == [
            (a.area_km2, a.impervious_fraction) for a in preview.sources
        ]
        assert [r.length_km for r in actual.reaches] == [
            c.length_km for c in preview.controls if c.length_km is not None
        ]
        assert [p.label for p in actual.print_locations] == [o.physical_label for o in preview.outputs]
        assert all(int(r.reach_type) == 1 and r.slope_percent is None for r in actual.reaches)
        for step, operation in zip(actual.controls, draft.operations, strict=True):
            if operation.reach_id is not None:
                assert step.reach_id == f"reach_{dict(preview.reach_ordinals)[operation.reach_id]}"
            if operation.subarea_id is not None:
                assert step.subarea_id == f"area_{dict(preview.source_ordinals)[operation.subarea_id]}"


def test_code_two_source_at_join_round_trip() -> None:
    model = branched().add_element(CatgSubarea("local", "join", Decimal("0.5"), Decimal("0.1")))
    model = model.derive(operations=(*model.operations[:4], CatgOperation(2, "join", "trunk", "local"),
                                    model.operations[-1]))
    parsed = parse_catg(model.render().encode("ascii")).model
    assert [step.code for step in parsed.controls] == [1, 3, 1, 4, 2, 7]
    assert parsed.controls[4].subarea_id == "area_3"
    assert parsed.subareas[2].area_km2 == Decimal("0.5")
    assert parsed.subareas[2].impervious_fraction == Decimal("0.1")


def test_gauging_and_diagnostic_consumer_readback() -> None:
    from pyromb import CatgOperation

    model = branched().derive(
        profile=CatgProfile.GE_002,
        subareas=tuple(replace(a, impervious_fraction=Decimal(0)) for a in branched().subareas),
    ).add_element(CatgSubarea("local", "join", Decimal("0.5"), Decimal(0)))
    model = model.derive(operations=(
        *model.operations[:3], CatgOperation("7.1", "join", output_id="east"),
        model.operations[3], CatgOperation(2, "join", "trunk", "local"),
        model.operations[-1],
    ))
    for candidate in (model, model.convert_actual_to_dummy("east", "East Gauge")):
        parsed = parse_catg(candidate.render().encode("ascii")).model
        assert [c.code for c in parsed.controls] == [o.code for o in candidate.operations]
        assert [p.label for p in parsed.print_locations] == [o.physical_label for o in candidate.preview().outputs]
        assert [a.area_km2 for a in parsed.subareas] == [a.area_km2 for a in candidate.preview().sources]
    diagnostics = model.derive(operations=(
        *model.operations[:2], model.operations[2], replace(model.operations[4], code=14),
        replace(model.operations[5], code=12), model.operations[-1],
    ))
    parsed = parse_catg(diagnostics.render().encode("ascii")).model
    assert [c.code for c in parsed.controls] == [1, 3, 1, 14, 12, 7]
    assert len(parsed.print_locations) == 1


def test_graphical_multiple_print_readback() -> None:
    model = branched()
    model = model.derive(operations=(
        *model.operations[:4], CatgOperation(7, "join", physical_print="J"),
        model.operations[4], replace(model.operations[-1], physical_print="O"),
    ))
    parsed = parse_catg(model.render().encode("ascii"))
    assert [p.label for p in parsed.model.print_locations] == ["J", "O"]
    assert len([span for span in parsed.source_map if span.field.endswith("_graphical_node_id")]) == 2


def test_explicit_zero_fi_table_consumer_readback() -> None:
    from pyromb import CatgImperviousTable

    model = branched().derive(subareas=tuple(replace(a, impervious_fraction=Decimal(0)) for a in branched().subareas))
    absent = model.derive(impervious_table=CatgImperviousTable.NONE)
    explicit = model.derive(impervious_table=CatgImperviousTable.PER_SOURCE)
    assert absent.render() != explicit.render()
    assert parse_catg(absent.render().encode("ascii")).model == parse_catg(explicit.render().encode("ascii")).model
