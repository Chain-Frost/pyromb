"""Canonical-reader acceptance, using the same synthetic authoring witnesses."""

from dataclasses import replace
from decimal import Decimal

import pytest
from test_catg_reaches import graphical_translation, mixed

from pyromb import CatgProfile
from pyromb.core.attributes.reach import ReachType

pytest.importorskip("pyrorb.rorb_codec")
from pyrorb.integration import parse_run_bytes
from pyrorb.rorb_codec import RorbFormatError, original_bytes, parse_catg
from pyrorb.rorb_model import from_json, to_json

D = Decimal

# Wet pervious authored DESIGN: no native or restricted files.
PAR = (
    b"# BEGIN\nCat file :catchment.catg\nStm file :storm.stm\nLumped kc:T\nVerbosity:3\n"
    b"Lossmodel:1\nNum ISA  :1\nISA 1    :2.5,0.8\nNum burst:1\nISA 1    :0,0\n# END\n"
)
STM = (
    b"Reach and translation witness\nDESIGN\n0.25,68,1,1,1,-99\n0,4\n"
    b"Temporal weights\n10,30,45,15,-99\n20,-99\n"
)


@pytest.mark.parametrize("profile", [CatgProfile.GE_002, CatgProfile.GE_645])
@pytest.mark.parametrize("header", [0, 1, 2, 3, 4])
def test_canonical_reader_all_reach_headers(profile: CatgProfile, header: int) -> None:
    model = mixed(profile, translation=False)
    if header:
        kind = ReachType(header)
        slope = D("0.0015") if kind in (ReachType.UNLINED, ReachType.LINED) else D(0)
        model = model.derive(reach_header=header,
                             reaches=tuple(replace(r, reach_type=kind, slope_m_per_m=slope) for r in model.reaches))
    raw = model.render().encode("ascii")
    document = parse_catg(raw)
    assert original_bytes(document) == raw
    expected = [c for c in model.preview().controls if c.length_km is not None]
    assert [(r.length_km, int(r.reach_type), r.slope_percent) for r in document.model.reaches] == [
        (c.length_km, c.reach_type.value, c.slope_percent) for c in expected
    ]
    assert [c.code for c in document.model.controls] == [c.code for c in model.preview().controls]
    assert [r.label for r in document.model.print_locations] == ["Outlet"]


def test_wet_mixed_translation_round_trip() -> None:
    model = mixed()
    preview = model.preview()
    raw = model.render().encode("ascii")
    parsed = parse_run_bytes(PAR, raw, STM)
    assert original_bytes(parsed.catchment) == raw
    assert from_json(to_json(parsed.model)) == parsed.model
    catg = parsed.catchment.model
    assert [c.code for c in catg.controls] == [c.code for c in preview.controls]
    assert [c.translation_increments for c in catg.controls if c.code in (8, 18)] == [2, -2]
    assert [p.label for p in catg.print_locations] == [o.physical_label for o in preview.outputs]
    assert [(r.length_km, int(r.reach_type), r.slope_percent) for r in catg.reaches] == [
        (D("1.7"), 1, None), (D("2.1"), 2, D("0.15")),
        (D("2.4"), 3, D("0.1")), (D("4.2"), 4, None),
    ]
    assert catg.subareas[0].area_km2 == D(2)


@pytest.mark.parametrize("code", [8, 18])
@pytest.mark.parametrize("shift", [-2, 2])
def test_graphical_translation_contract(code: int, shift: int, released_reader: bool) -> None:
    raw = graphical_translation(code, shift).render().encode("ascii")
    if not released_reader:
        # The frozen consumer rejects a negative field before reaching its flag guard.
        status, message = (
            ("invalid", r"Expected integer in \[0, 1000000\]: '-2'")
            if shift < 0 else ("unsupported", "Graphical reach translations/additional prints")
        )
        with pytest.raises(RorbFormatError, match=message) as error:
            parse_catg(raw)
        assert error.value.status == status
        return

    if shift > 0:
        with pytest.raises(RorbFormatError, match="signed shift") as error:
            parse_catg(raw)
        assert error.value.status == "unsupported"
        return

    document = parse_catg(raw)
    assert original_bytes(document) == raw
    assert [c.code for c in document.model.controls] == [1, code, 5, 5, 7]
    assert document.model.controls[1].translation_increments == -2
    assert len(document.model.reaches) == 3
    prefix = "control_2_graphical_translation_"
    fields = {s.field.removeprefix(prefix): s.source_text for s in document.source_map if s.field.startswith(prefix)}
    assert fields == {
        "reach_id": "2",
        "upstream_node_id": "2",
        "downstream_node_id": "3",
        "shift": "-2",
        "inactive_reach_type": "2",
        "print_flag": "1" if code == 18 else "0",
        "inactive_length_km": "2.100",
        "inactive_slope_percent": "0.150",
    }
