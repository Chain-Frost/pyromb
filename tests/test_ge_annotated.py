"""Bounded annotated-profile authoring and independent canonical reader checks."""

import runpy
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_catg_authoring import branched

from pyromb.models.catg import CatgModel, CatgOperation, CatgProfile, CatgSubarea, CatgValidationError
from pyromb.models.rorb import render_ordered_catg

D = Decimal
_PROFILES = (CatgProfile.GE_645_FF, CatgProfile.GE_652_TF, CatgProfile.GE_652_TT)


def model_for(profile: CatgProfile) -> CatgModel:
    base = branched()
    # The source IDs, display labels and control order are intentionally distinct;
    # equal physical lengths must not be used to bind the graphical reaches.
    areas = tuple(
        replace(area, impervious_fraction=D(0), raw_excess=profile is CatgProfile.GE_652_TF and i == 1)
        for i, area in enumerate(base.subareas)
    )
    reaches = tuple(
        replace(reach, length_km=D("2.500"),
                display_name=reach.display_name if profile is CatgProfile.GE_652_TF else "",
                additional_midpoints=tuple((6.0 + j * 0.3, 9.0 - j * 0.5)
                                           for j in range(profile.max_midpoints - 1)) if i == 0 else ())
        for i, reach in enumerate(base.reaches)
    )
    return replace(
        base, profile=profile, subareas=areas, reaches=reaches,
        operations=(*base.operations[:4], CatgOperation(7, "join", physical_print="Mid station"),
                    *base.operations[4:]),
        background_reference=r"Z:\Authored Test\map.wmf" if profile is CatgProfile.GE_652_TT else None,
    )


@pytest.mark.parametrize("profile", _PROFILES)
def test_annotated_authoring(profile: CatgProfile, tmp_path: Path) -> None:
    model = model_for(profile)
    result = model.render()
    assert model.render() == result
    preview = model.preview()
    assert preview.reach_header == 1
    assert tuple(c.length_km for c in preview.controls if c.length_km is not None) == (D("2.500"),) * 3
    assert preview.node_ordinals == (("alpha", 1), ("beta", 2), ("join", 3), ("outlet", 4))
    assert "\nC RORB_GE " + profile.version + "\n" in result
    assert "Reach 1 node 1 Sub-area A, Reach " in result
    assert "Reach 2 node 2 Sub-area B, Reach " in result
    assert "Reach 3 Reach " in result
    assert "\nC Mid station\n" in result and "\nC Outlet\n" in result
    assert "1.25000," in result and "2.50000," in result
    reach_start = result.splitlines().index("C #REACHES") + 2
    lines = result.splitlines()
    # Reach 3 is the trunk, whose extra drawing points may extend beyond the nodes.
    assert lines[reach_start + 6].split()[-2] == str(profile.max_midpoints)
    assert len(lines[reach_start + 7].split()[1:]) == profile.max_midpoints
    assert len(lines[reach_start + 8].split()[1:]) == profile.max_midpoints
    path = model.export(tmp_path / "model.catg")
    assert path.read_bytes() == result.encode("ascii")
    with pytest.raises(FileExistsError):
        model.export(path)


@pytest.mark.parametrize("profile", _PROFILES)
def test_annotated_canonical_binding(profile: CatgProfile) -> None:
    codec = pytest.importorskip("pyrorb.rorb_codec")
    model = model_for(profile)
    data = model.render().encode("ascii")
    parsed = codec.parse_catg(data)
    expected_dialect = "rorb_ge_645_ff" if profile is CatgProfile.GE_645_FF else "rorb_ge_652"
    assert parsed.dialect == expected_dialect
    assert codec.original_bytes(parsed) == data
    actual = parsed.model
    assert [a.label for a in actual.subareas] == ["A", "B"]
    assert [a.area_km2 for a in actual.subareas] == [D("1.25"), D("2.5")]
    assert [a.impervious_fraction for a in actual.subareas] == [D(0), D(0)]
    assert [r.length_km for r in actual.reaches] == [D("2.5")] * 3
    assert [p.label for p in actual.print_locations] == ["Mid station", "Outlet"]
    assert [step.code for step in actual.controls] == [1, 3, 1, 4, 7, 5, 7]
    spans = {span.field: span.source_text for span in parsed.source_map}
    assert [spans[f"reach_{i}_graphical_reach_id"] for i in (1, 2, 3)] == ["1", "2", "3"]
    assert [spans[f"area_{i}_graphical_node_id"] for i in (1, 2)] == ["1", "2"]
    assert [spans[f"print_{i}_graphical_node_id"] for i in (1, 2)] == ["3", "4"]
    assert actual.raw_excess_subarea_ids == (("area_1",) if profile is CatgProfile.GE_652_TF else ())


@pytest.mark.parametrize(
    ("profile", "edit", "message"),
    [
        (CatgProfile.GE_652_TT, lambda m: replace(m, background_reference=None), "WMF"),
        (CatgProfile.GE_652_TT, lambda m: replace(m, background_reference=r"..\map.wmf"), "absolute Windows"),
        (CatgProfile.GE_645_FF, lambda m: replace(m, background_reference=r"C:\map.wmf"), "requires"),
        (
            CatgProfile.GE_645_FF,
            lambda m: replace(m, reaches=(replace(m.reaches[0], display_name="R3"), *m.reaches[1:])),
            "blank",
        ),
        (
            CatgProfile.GE_645_FF,
            lambda m: replace(
                m, reaches=(replace(m.reaches[0], additional_midpoints=((0, 1), (1, 0))), *m.reaches[1:])
            ),
            "midpoint",
        ),
        (
            CatgProfile.GE_645_FF,
            lambda m: replace(m, subareas=(replace(m.subareas[0], area_km2=D("1.000001")), *m.subareas[1:])),
            "5-decimal",
        ),
        (
            CatgProfile.GE_645_FF,
            lambda m: replace(m, subareas=(replace(m.subareas[0], raw_excess=True), *m.subareas[1:])),
            "annotated GE 6.52",
        ),
        (
            CatgProfile.GE_652_TF,
            lambda m: replace(m, subareas=tuple(replace(a, raw_excess=False) for a in m.subareas)),
            "explicitly selected raw excess",
        ),
        (CatgProfile.GE_645_FF, lambda m: replace(m, reach_header=0), "implicit natural"),
    ],
)
def test_annotated_refuses_loss_or_unqualified_profile(
    profile: CatgProfile, edit: Callable[[CatgModel], CatgModel], message: str, tmp_path: Path,
) -> None:
    model = edit(model_for(profile))
    path = tmp_path / "not-created.catg"
    with pytest.raises(CatgValidationError, match=message):
        model.export(path)
    assert not path.exists()


@pytest.mark.parametrize("profile", _PROFILES)
def test_annotated_code_two_source_binding(profile: CatgProfile) -> None:
    codec = pytest.importorskip("pyrorb.rorb_codec")
    model = model_for(profile).add_element(CatgSubarea("join-source", "join", D("0.75"), D(0)))
    model = replace(model, operations=(*model.operations[:4], CatgOperation(2, "join", "trunk", "join-source"),
                                       model.operations[-1]))
    parsed = codec.parse_catg(model.render().encode("ascii"))
    assert [a.label for a in parsed.model.subareas] == ["A", "B", "J"]
    assert [a.area_km2 for a in parsed.model.subareas] == [D("1.25"), D("2.5"), D("0.75")]
    assert [step.code for step in parsed.model.controls] == [1, 3, 1, 4, 2, 7]
    assert "Reach 3 node 3 Sub-area J," in model.render()


@pytest.mark.parametrize("profile", [CatgProfile.GE_652_TF, CatgProfile.GE_652_TT])
def test_explicit_unprinted_outlet_and_no_invented_site(profile: CatgProfile, tmp_path: Path) -> None:
    base = model_for(profile)
    base = replace(base, subareas=tuple(replace(a, raw_excess=False) for a in base.subareas),
                   nodes=tuple(replace(n, terminal_excess=7) if n.outlet and profile is CatgProfile.GE_652_TF else n
                               for n in base.nodes))
    model = replace(base, operations=base.operations[:-1], unprinted_outlet=True)
    preview = model.preview()
    assert preview.unprinted_outlet_node_id == "outlet"
    assert len(preview.outputs) == 1 and preview.outputs[0].node_id == "join"
    assert preview.nodes[-1].print_flag == 0
    assert preview.nodes[-1].terminal_excess == (7 if profile is CatgProfile.GE_652_TF else 0)
    isa, = preview.interstation_areas
    assert isa.boundary_output_id is None and isa.boundary_node_id == "outlet"
    assert isa.source_ids == ("source-a", "source-b") and isa.reach_ids == ("west", "east", "trunk")
    assert "\n7\nMid station\n5," in model.render()
    assert "\nOutlet\n" not in model.render()
    assert model.export(tmp_path / "no-terminal.catg").read_bytes() == model.render().encode("ascii")
    for bad in (replace(model, unprinted_outlet=False), replace(base, unprinted_outlet=True),
                replace(model, operations=tuple(op for op in model.operations if op.code != 7))):
        with pytest.raises(CatgValidationError):
            bad.preview()


@pytest.mark.parametrize("profile", [CatgProfile.GE_652_TF, CatgProfile.GE_652_TT])
def test_unprinted_outlet_pinned_consumer(profile: CatgProfile) -> None:
    codec = pytest.importorskip("pyrorb.rorb_codec")
    base = model_for(profile)
    base = replace(base, subareas=tuple(replace(a, raw_excess=False) for a in base.subareas),
                   nodes=tuple(replace(n, terminal_excess=7) if n.outlet and profile is CatgProfile.GE_652_TF else n
                               for n in base.nodes))
    model = replace(base, operations=base.operations[:-1], unprinted_outlet=True)
    full = codec.parse_catg(base.render().encode("ascii")).model
    parsed = codec.parse_catg(model.render().encode("ascii"))
    assert parsed.model.controls == full.controls[:-1]
    assert parsed.model.reaches == full.reaches and parsed.model.subareas == full.subareas
    assert parsed.model.print_locations == full.print_locations[:1]
    assert parsed.model.unprinted_outlet_node == dict(model.preview().node_ordinals)["outlet"]
    spans = {span.field: span.source_text for span in parsed.source_map}
    assert spans["physical_outlet_node_id"] == "4"
    assert spans["graphical_excess_flag"] == ("7" if profile is CatgProfile.GE_652_TF else "0")


def test_raw_and_unprinted_cross_product_is_explicitly_refused() -> None:
    model = model_for(CatgProfile.GE_652_TF)
    with pytest.raises(CatgValidationError, match="Combined raw-excess"):
        replace(model, operations=model.operations[:-1], unprinted_outlet=True).preview()
    with pytest.raises(CatgValidationError, match="Terminal excess 7"):
        tt = model_for(CatgProfile.GE_652_TT)
        replace(tt, nodes=tuple(replace(n, terminal_excess=7) if n.outlet else n for n in tt.nodes)).preview()


@pytest.mark.parametrize("drawing_label", ["Drawing gauge", None])
def test_terminal_actual_graphical_source_binding(drawing_label: str | None, released_reader: bool) -> None:
    import os

    base = model_for(CatgProfile.GE_652_TT)
    ordinary = replace(base, operations=tuple(op for op in base.operations if op.node_id != "join" or op.code != 7))
    model = replace(ordinary, operations=(*ordinary.operations[:-1], CatgOperation(
        "7.1", "outlet", output_id="gauge", graphical_station_label=drawing_label,
    )))
    preview = model.preview()
    assert preview.outputs[0].code == "7.1" and preview.outputs[0].physical_label == ""
    assert preview.outputs[0].graphical_station_label == drawing_label
    assert preview.outputs[0].graphical_flag == preview.nodes[-1].print_flag == 71
    data = model.render()
    assert "\n7.1\n0\n" in data
    if drawing_label:
        assert f"\nC {drawing_label}\n" in data
        assert f"\n{drawing_label}\n" not in data
    converted = model.convert_actual_stations_for_design({"gauge": "Design Outlet"})
    assert converted.preview().outputs[0].graphical_flag == 70
    assert converted.preview().outputs[0].graphical_station_label is None
    assert converted.preview().interstation_areas == preview.interstation_areas
    with pytest.raises(CatgValidationError, match="single terminal actual"):
        replace(base, operations=(*base.operations[:-1], model.operations[-1])).preview()
    codec = pytest.importorskip("pyrorb.rorb_codec")
    if released_reader or os.environ.get("PYROMB_GAUGE_READER_415") == "1":
        parsed = codec.parse_catg(data.encode("ascii"))
        assert codec.original_bytes(parsed) == data.encode("ascii")
        assert parsed.model.print_locations[0].label == ""
        assert parsed.model.controls[-1].code == "7.1"
        assert [s.source_text for s in parsed.source_map if s.field == "print_1_graphical_node_id"] == ["4"]
        assert [s.source_text for s in parsed.source_map if s.field == "graphical_print_label"] == (
            [drawing_label] if drawing_label is not None else []
        )
    else:
        # The frozen current consumer predates #415. Keep its refusal explicit.
        with pytest.raises(codec.RorbFormatError, match="Uncharacterised numerical control code 7.1"):
            codec.parse_catg(data.encode("ascii"))
    assert codec.parse_catg(converted.render().encode("ascii")).model.print_locations[0].label == "Design Outlet"


@pytest.mark.parametrize("profile", [CatgProfile.GE_652_TF, CatgProfile.GE_652_TT])
def test_authored_unprinted_outlet_preserves_wet_routing(profile: CatgProfile, tmp_path: Path) -> None:
    import os

    codec = pytest.importorskip("pyrorb.rorb_codec")
    from pyrorb.engine_execution import run_engine_project
    from pyrorb.engine_types import EngineSelection
    from pyrorb.project_json import EmbeddedRun, Project, write_project
    from pyrorb.rorb_model import RunModel, from_json

    donor = os.environ.get("PYROMB_NATIVE_DONOR_DIR")
    if donor is None:
        pytest.skip("Pinned PyRORB consumer checkout is required for the synthetic storm")
    example = Path(donor).parents[1] / "examples" / "synthetic-run.json"
    template = from_json(example.read_text(encoding="utf-8"))
    assert isinstance(template, RunModel)
    base = model_for(profile)
    base = replace(base, subareas=tuple(replace(a, raw_excess=False) for a in base.subareas),
                   nodes=tuple(replace(n, terminal_excess=7) if n.outlet and profile is CatgProfile.GE_652_TF else n
                               for n in base.nodes))
    omitted = replace(base, operations=base.operations[:-1], unprinted_outlet=True)
    results = []
    for label, authored in (("full", base), ("omitted", omitted)):
        catchment = codec.parse_catg(authored.render().encode("ascii")).model
        storm = replace(template.storm, timestep_hours=D("0.1"), calculation_increments=120,
                        subarea_ids=tuple(a.identifier for a in catchment.subareas),
                        depths_mm=(D(20), D(37)))
        project = tmp_path / f"{label}.json"
        write_project(project, Project(label, "explicit", EmbeddedRun(RunModel(template.parameters, catchment, storm))))
        result = run_engine_project(project, selection=EngineSelection.for_engine("python-cmd"))
        assert result.status == "computed_unvalidated", result.diagnostics
        assert result.native_parity_status == "not_assessed"
        assert len(result.physical_time_hours) == 121
        results.append(result)
    printed, unprinted = results
    assert unprinted.requested_print_ids == ("print_1",)
    assert unprinted.hydrographs == printed.hydrographs[:1]
    assert max(unprinted.hydrographs[0].discharge_m3_s) > 0
    assert printed.hydrographs[0].discharge_m3_s != printed.hydrographs[1].discharge_m3_s
    assert unprinted.physical_time_hours == printed.physical_time_hours
    assert unprinted.python_diagnostics is not None
    assert unprinted.python_diagnostics["unprinted_outlet_m3_s"] == printed.hydrographs[1].discharge_m3_s
    assert unprinted.python_diagnostics["unprinted_outlet_node"] == 4


def test_authored_raw_excess_selection_follows_computational_source_order() -> None:
    codec = pytest.importorskip("pyrorb.rorb_codec")
    base = model_for(CatgProfile.GE_652_TF)
    selected = replace(base, subareas=tuple(replace(a, raw_excess=True) for a in reversed(base.subareas)))
    parsed = codec.parse_catg(selected.render().encode("ascii"))
    assert parsed.model.raw_excess_subarea_ids == ("area_1", "area_2")
    assert [s.field for s in parsed.source_map if s.field.endswith("_raw_excess_flag")] == [
        "area_1_raw_excess_flag", "area_2_raw_excess_flag",
    ]
    ordinary = replace(base, subareas=tuple(replace(a, raw_excess=False) for a in base.subareas),
                       nodes=tuple(replace(n, terminal_excess=7) if n.outlet else n for n in base.nodes))
    plain = codec.parse_catg(ordinary.render().encode("ascii")).model
    assert parsed.model.controls == plain.controls
    assert parsed.model.print_locations == plain.print_locations
    assert not plain.raw_excess_subarea_ids



def test_explicit_terminal_excess_without_raw_selection() -> None:
    model = model_for(CatgProfile.GE_652_TF)
    model = replace(model,
                    subareas=tuple(replace(a, raw_excess=False) for a in model.subareas),
                    nodes=tuple(replace(n, terminal_excess=7) if n.outlet else n for n in model.nodes))
    data = model.render()
    nodes_start = data.splitlines().index("C #NODES") + 2
    terminal = data.splitlines()[nodes_start + 6].split()
    assert terminal[-3:] == ["70", "7", "0"]
    with pytest.raises(CatgValidationError, match="two ordinary prints"):
        replace(model, operations=tuple(op for op in model.operations
                                        if op.physical_print != "Mid station")).preview()
    with pytest.raises(CatgValidationError, match="physical outlet"):
        replace(model, nodes=tuple(replace(n, terminal_excess=7) if n.identifier == "join" else n
                                   for n in model.nodes)).preview()


def test_terminal_excess_canonical_readback() -> None:
    codec = pytest.importorskip("pyrorb.rorb_codec")
    model = model_for(CatgProfile.GE_652_TF)
    model = replace(model,
                    subareas=tuple(replace(a, raw_excess=False) for a in model.subareas),
                    nodes=tuple(replace(n, terminal_excess=7) if n.outlet else n for n in model.nodes))
    parsed = codec.parse_catg(model.render().encode("ascii"))
    assert parsed.model.raw_excess_subarea_ids == ()
    assert [p.label for p in parsed.model.print_locations] == ["Mid station", "Outlet"]
    assert [span.source_text for span in parsed.source_map if span.field == "graphical_excess_flag"] == ["7"]


def mixed_stations() -> CatgModel:
    script = Path(__file__).resolve().parents[1] / "scripts/export_gauge_witnesses.py"
    return runpy.run_path(str(script))["station_models"]()["mixed_fi_stations"]


def test_annotated_station_fi_table_and_export(tmp_path: Path) -> None:
    from pyromb import CatgImperviousTable

    model = mixed_stations()
    preview = model.preview()
    assert [a.identifier for a in preview.sources] == ["beta", "gamma", "alpha", "delta"]
    assert preview.impervious_table == "per-source"
    data = model.render()
    assert data.split("C Impervious Fraction Data\n")[1].split() == [
        "1", "0.25000,", "0.10000,", "0.00000,", "0.00000,", "-99",
    ]
    assert model.derive(impervious_table=CatgImperviousTable.PROFILE_DEFAULT).render() == data
    with pytest.raises(CatgValidationError, match="cannot discard"):
        model.derive(impervious_table=CatgImperviousTable.NONE).preview()
    path = model.export(tmp_path / "mixed.catg")
    for value in ("-0.01", "1.1", "0.123456"):
        invalid = replace(model.subareas[0], impervious_fraction=D(value))
        with pytest.raises(CatgValidationError):
            model.derive(subareas=(invalid, *model.subareas[1:])).export(path, overwrite=True)
        assert path.read_bytes() == data.encode("ascii")
    ops = tuple(replace(op, code="7.1", physical_print="") if op.output_id else op for op in model.operations)
    with pytest.raises(CatgValidationError, match="zero impervious"):
        model.derive(operations=ops).preview()


@pytest.mark.parametrize("editor_order", [True, False])
def test_station_fraction_binding(editor_order: bool, released_reader: bool) -> None:
    if not released_reader:
        pytest.skip("Annotated FI readback requires PyRORB 26.12.20.1")
    from pyrorb.rorb_codec import original_bytes, parse_catg

    model = mixed_stations()
    if not editor_order:
        ops = model.operations
        model = model.derive(operations=(*ops[5:8], ops[4], *ops[:4], *ops[8:]))
    data = model.render().encode("ascii")
    parsed = parse_catg(data)
    assert original_bytes(parsed) == data
    areas = parsed.model.subareas
    assert [a.label for a in areas] == list("BCAJ" if editor_order else "ABCJ")
    assert {a.label: (a.area_km2, a.impervious_fraction) for a in areas} == {
        "A": (3, 0), "B": (5, D("0.25")), "C": (7, D("0.1")), "J": (11, 0),
    }
    assert [D(s.source_text) for s in parsed.source_map if s.field.endswith("_graphical_impervious_fraction")] == [
        a.impervious_fraction for a in areas
    ]


LABELS = {"upper-gauge": "Upper Gauge", "lower-gauge": "Lower Gauge", "outlet": "Outlet"}


def actual_stations(*, editor_order: bool = False) -> CatgModel:
    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/export_gauge_witnesses.py"))
    if editor_order:
        models: dict[str, CatgModel] = module["station_models"]()
        return models["actual_three"]
    seed: CatgModel = module["station_seed"]()
    return seed.derive(
        profile=CatgProfile.GE_652_TF,
        operations=tuple(replace(op, code="7.1", physical_print="") if op.output_id else op for op in seed.operations),
    )


@pytest.mark.parametrize("editor_order", [False, True])
def test_station_conversion_preserves_local_areas_and_records(editor_order: bool) -> None:
    actual = actual_stations(editor_order=editor_order)
    design = actual.convert_actual_stations_for_design(LABELS)
    before, after = actual.preview(), design.preview()
    assert before.interstation_areas == after.interstation_areas
    assert {a.boundary_output_id: (a.source_ids, set(a.reach_ids)) for a in before.interstation_areas} == {
        "upper-gauge": (("alpha",), {"r1"}),
        "lower-gauge": (("beta", "gamma"), {"r3", "r4"}),
        "outlet": (("delta",), {"r2", "r5", "r6"}),
    }
    assert before.node_ordinals == after.node_ordinals
    assert before.reach_ordinals == after.reach_ordinals
    assert before.source_ordinals == after.source_ordinals
    assert [n.print_flag for n in before.nodes if n.print_flag] == [71, 71, 71]
    assert [n.print_flag for n in after.nodes if n.print_flag] == [72, 72, 70]
    assert all(n.physical_print_label is None for n in before.nodes)
    names = ["Lower Gauge", "Upper Gauge", "Outlet"] if editor_order else list(LABELS.values())
    assert [n.physical_print_label for n in after.nodes if n.print_flag] == names
    lines = actual.render().splitlines()
    assert [lines[i + 1].split(",")[0] for i, line in enumerate(lines) if line == "7.1"] == ["5", "5", "0"]
    lines = design.render().splitlines()
    assert [lines[i + 1] for i, line in enumerate(lines) if line in ("7.2", "7")] == names


@pytest.mark.parametrize("editor_order", [False, True])
def test_graphical_station_reader_bindings(editor_order: bool, released_reader: bool) -> None:
    if not released_reader:
        pytest.skip("Graphical multi-gauge binding requires the released PyRORB reader")
    codec = pytest.importorskip("pyrorb.rorb_codec")
    actual = actual_stations(editor_order=editor_order)
    design = actual.convert_actual_stations_for_design(LABELS)
    for model in (actual, design):
        preview = model.preview()
        data = model.render().encode("ascii")
        parsed = codec.parse_catg(data)
        assert codec.original_bytes(parsed) == data
        assert [c.code for c in parsed.model.controls] == [op.code for op in model.operations]
        assert [p.label for p in parsed.model.print_locations] == [o.physical_label for o in preview.outputs]
        assert [a.area_km2 for a in parsed.model.subareas] == [a.area_km2 for a in preview.sources]
        ordinals = dict(preview.node_ordinals)
        bindings = [
            s.source_text for s in parsed.source_map
            if s.field.startswith("print_") and s.field.endswith("_graphical_node_id")
        ]
        assert bindings == [str(ordinals[o.node_id]) for o in preview.outputs]
        for field in ("graphical_print_label", "print_location"):
            assert [s.source_text for s in parsed.source_map if s.field == field] == [
                o.physical_label for o in preview.outputs if o.physical_label
            ]


def test_refuse_unwitnessed_graphical_station_combinations() -> None:
    actual = actual_stations()
    with pytest.raises(CatgValidationError, match="three actual"):
        actual.convert_actual_to_dummy("upper-gauge", "Upper Gauge")
    with pytest.raises(CatgValidationError, match="three actual"):
        actual.derive(operations=tuple(op for op in actual.operations if op.output_id != "upper-gauge")).preview()
    with pytest.raises(CatgValidationError, match="without excess"):
        actual.derive(subareas=(replace(actual.subareas[0], raw_excess=True), *actual.subareas[1:])).preview()
    with pytest.raises(CatgValidationError, match="without excess"):
        actual.derive(nodes=tuple(replace(n, terminal_excess=7) if n.outlet else n for n in actual.nodes)).preview()
    with pytest.raises(CatgValidationError, match="Duplicate native print label"):
        actual.convert_actual_stations_for_design({**LABELS, "lower-gauge": "Upper Gauge"})


@pytest.mark.parametrize("design", [False, True])
@pytest.mark.parametrize("wrong_flag", [False, True])
def test_ordered_writer_rejects_mismatched_station_fields(design: bool, wrong_flag: bool) -> None:
    actual = actual_stations()
    model = actual.convert_actual_stations_for_design(LABELS) if design else actual
    preview = model.preview()
    upper = next(n for n in preview.nodes if n.name == "U")
    invalid = replace(upper, print_flag=71 if design else 72) if wrong_flag else replace(
        upper, physical_print_label="Other",
    )
    nodes = tuple(invalid if n is upper else n for n in preview.nodes)
    message = "does not bind|distinct named" if wrong_flag else "does not match|blank graphical labels"
    with pytest.raises(ValueError, match=message):
        render_ordered_catg(
            model.title, preview.controls, tuple(a.area_km2 for a in preview.sources),
            tuple(a.impervious_fraction for a in preview.sources), explicit_reach_types=False,
            nodes=nodes, reaches=preview.reaches, profile=model.profile,
            reach_header=preview.reach_header, impervious_table=preview.impervious_table,
        )


def test_derived_background_can_be_preserved_replaced_and_cleared() -> None:
    original = model_for(CatgProfile.GE_652_TT)
    original = original.derive(reaches=model_for(CatgProfile.GE_645_FF).reaches)
    assert original.derive().background_reference == original.background_reference
    updated = original.derive(background_reference=r"C:\New\map.wmf")
    assert updated.background_reference == r"C:\New\map.wmf"
    cleared = updated.derive(profile=CatgProfile.GE_645_FF, background_reference=None)
    assert cleared.background_reference is None
    assert ".wmf" not in cleared.render()
    assert original.background_reference is not None
    with pytest.raises(CatgValidationError, match="WMF"):
        original.derive(background_reference=None).render()
