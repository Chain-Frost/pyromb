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
