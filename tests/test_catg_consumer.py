"""Optional qualification against the current canonical PyRORB CATG reader."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from pyromb import CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea
from test_catg_authoring import branched, mixed_fi_graphical_witness, native_isa_branch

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


_CONSUMER = Path(__file__).resolve().parents[1] / "consumer"


def test_authored_branched_gauges_match_retained_wet_native_inputs(tmp_path: Path) -> None:
    from pyrorb.engine_execution import run_engine_project
    from pyrorb.integration import parse_run_bytes
    from pyrorb.project_json import EmbeddedRun, Project, write_project
    from pyrorb.regression_metrics import token_interval
    from pyrorb.rorb_documents import RorbSource
    from pyrorb.rorb_out import inspect_output

    fixture = _CONSUMER / "tests/fixtures/rorb/cmd644-gauging/isa-branch"
    if not fixture.is_dir():
        pytest.skip("Optional pinned PyRORB source/retained witness checkout not available")
    authored = native_isa_branch()
    data = authored.render().encode("ascii")
    original = (fixture / "model.catg").read_bytes()
    par, storm = (fixture / "model.par").read_bytes(), (fixture / "event.stm").read_bytes()
    assert parse_catg(data).model == parse_catg(original).model
    run = parse_run_bytes(par, data, storm).model
    assert run == parse_run_bytes(par, original, storm).model
    path = tmp_path / "authored.json"
    write_project(path, Project("authored-wet-branch", "explicit", EmbeddedRun(run)))
    result = run_engine_project(path)
    assert result.status == "computed_unvalidated", result.diagnostics
    assert result.python_diagnostics is not None
    preview = authored.preview()
    source_ordinals = dict(preview.source_ordinals)
    reach_ordinals = dict(preview.reach_ordinals)
    areas = result.python_diagnostics["interstation_areas"]
    assert [tuple(area["source_ids"]) for area in areas] == [
        tuple(f"area_{source_ordinals[i]}" for i in isa.source_ids) for isa in preview.interstation_areas
    ]
    assert [tuple(area["reach_ids"]) for area in areas] == [
        tuple(f"reach_{reach_ordinals[i]}" for i in isa.reach_ids) for isa in preview.interstation_areas
    ]
    report = inspect_output(RorbSource.read(fixture / "native.out")).hydrographs
    assert report is not None
    assert len(report.rows) == 21
    assert len(result.hydrographs) == 3
    for i, graph in enumerate(result.hydrographs):
        assert max(graph.discharge_m3_s) > 0
        for value, row in zip(graph.discharge_m3_s, report.rows, strict=True):
            lower, upper = token_interval(str(row.values[i]))
            assert lower <= Fraction(value) <= upper


def test_mixed_fi_graphical_witness_consumer_readback() -> None:
    model = mixed_fi_graphical_witness()
    preview = model.preview()
    parsed = parse_catg(model.render().encode("ascii"))
    assert [a.impervious_fraction for a in parsed.model.subareas] == [a.impervious_fraction for a in preview.sources]
    assert [a.area_km2 for a in parsed.model.subareas] == [a.area_km2 for a in preview.sources]
    assert [p.label for p in parsed.model.print_locations] == ["M", "O"]
    assert len([span for span in parsed.source_map if span.field.endswith("_graphical_node_id")]) == 2


def test_batch_actual_to_design_reader_preserves_source_and_site_order() -> None:
    model = native_isa_branch()
    actual = model.derive(operations=tuple(
        replace(op, code="7.1", physical_print="") if op.code in ("7.2", 7) else op
        for op in model.operations
    ))
    converted = actual.convert_actual_stations_for_design({
        "first": "Dummy Gauge", "second": "Second Gauge", "out": "Outlet",
    })
    before, after = actual.preview(), converted.preview()
    assert after.interstation_areas == before.interstation_areas
    actual_reader = parse_catg(actual.render().encode("ascii")).model
    design_reader = parse_catg(converted.render().encode("ascii")).model
    assert design_reader == parse_catg(model.render().encode("ascii")).model
    assert actual_reader.subareas == design_reader.subareas
    assert actual_reader.reaches == design_reader.reaches
    assert [p.label for p in actual_reader.print_locations] == ["", "", ""]
    assert [p.label for p in design_reader.print_locations] == ["Dummy Gauge", "Second Gauge", "Outlet"]
    assert tuple(step.print_id for step in actual_reader.controls) == tuple(step.print_id for step in design_reader.controls)


def test_gauge_editor_seeds_match_pinned_reader() -> None:
    import runpy

    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/export_gauge_witnesses.py"))
    for model in module["editor_seed_models"]().values():
        preview = model.preview()
        parsed = parse_catg(model.render().encode("ascii"))
        assert tuple(step.code for step in parsed.model.controls) == tuple(op.code for op in model.operations)
        assert [(area.area_km2, area.impervious_fraction) for area in parsed.model.subareas] == [
            (area.area_km2, area.impervious_fraction) for area in preview.sources
        ]
        assert [p.label for p in parsed.model.print_locations] == [output.physical_label for output in preview.outputs]
        node_ids = dict(preview.node_ordinals)
        assert [span.source_text for span in parsed.source_map
                if span.field.startswith("print_") and span.field.endswith("_graphical_node_id")] == [
            str(node_ids[output.node_id]) for output in preview.outputs
        ]


def test_legacy_reach_annotation_survives_length_edit() -> None:
    from pyromb.models.rorb import OrderedControl, render_ordered_catg
    from pyrorb.rorb_codec import serialize_catg

    label = "Reach A,  Sub-area A, -99, 7"
    original = render_ordered_catg(
        "Legacy", (OrderedControl(1, Decimal("1.250"), label), OrderedControl(7, physical_print="Outlet")),
        (Decimal("1.5"),), (Decimal(0),), explicit_reach_types=False,
    ).encode("ascii")
    model = parse_catg(original).model
    assert model.controls[0].label == model.reaches[0].label == label
    edited = replace(model, reaches=(replace(model.reaches[0], length_km=Decimal("1.251")),))
    output = serialize_catg(edited)
    assert output == original.replace(b"1.250, -99,", b"1.251, -99,")
    assert parse_catg(output).model == edited
