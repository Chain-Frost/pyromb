"""Non-GIS construction, edits, stack validation and ordered-writer parity."""

from dataclasses import replace
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Literal, cast

import pytest
from test_catg_topology import diversion
from test_catg_transfers import FORMULA, transfer_model

from pyromb.models.catg import (
    CatgModel,
    CatgNode,
    CatgOperation,
    CatgProfile,
    CatgReach,
    CatgSubarea,
    CatgUnits,
    CatgValidationError,
)
from pyromb.models.catg_transfers import CatgTransfer
from pyromb.models.rorb import render_ordered_catg

D = Decimal


def branched() -> CatgModel:
    return CatgModel(
        "Branched model", CatgProfile.GE_645,
        nodes=(CatgNode("outlet", "O", 8, 0, True), CatgNode("join", "J", 5, 0),
               CatgNode("beta", "B", 5, 4), CatgNode("alpha", "A", 0, 0)),
        reaches=(CatgReach("trunk", "R3", "join", "outlet", D("2.500"), D(0), 6, 0),
                 CatgReach("east", "R2", "beta", "join", D("4.000"), D(0), 5, 2),
                 CatgReach("west", "R1", "alpha", "join", D("5.000"), D(0), 2, 0)),
        subareas=(CatgSubarea("source-b", "beta", D("2.50"), D("0.3")),
                  CatgSubarea("source-a", "alpha", D("1.25"), D("0.2"))),
        operations=(CatgOperation(1, "alpha", "west", "source-a"), CatgOperation(3, "join"),
                    CatgOperation(1, "beta", "east", "source-b"), CatgOperation(4, "join"),
                    CatgOperation(5, "join", "trunk"), CatgOperation(7, "outlet", physical_print="Outlet")),
    )


def test_branched_preview_export_and_writer_contract(tmp_path: Path) -> None:
    model = branched()
    assert model.validate() == ()
    preview = model.preview()
    assert preview.source_ordinals == (("source-a", 1), ("source-b", 2))
    assert preview.reach_ordinals == (("west", 1), ("east", 2), ("trunk", 3))
    assert preview.node_ordinals == (("alpha", 1), ("beta", 2), ("join", 3), ("outlet", 4))
    assert [(c.code, c.length_km) for c in preview.controls] == [
        (1, D("5.000")), (3, None), (1, D("4.000")), (4, None), (5, D("2.500")), (7, None)
    ]
    assert preview.outputs[0].control_ordinal == 6
    assert preview.outputs[0].node_id == "outlet"
    assert preview.outputs[0].graphical_flag == 70
    assert [(n.identifier, n.downstream) for n in preview.nodes] == [(1, 3), (2, 3), (3, 4), (4, 0)]
    assert model.render() == render_ordered_catg(
        model.title, preview.controls, (D("1.25"), D("2.50")), (D("0.2"), D("0.3")),
        explicit_reach_types=True, nodes=preview.nodes, reaches=preview.reaches,
    )
    vector = model.render().split("C END RORB_GE\n", 1)[1]
    assert "0\n1,1,5.000,-99\n3\n1,1,4.000,-99\n4\n5,1,2.500,-99\n7\nOutlet\n0\n" in vector
    path = model.export(tmp_path / "original.catg")
    original = path.read_bytes()
    assert original == model.render().encode("ascii")
    assert b"\r" not in original
    reversed_inputs = model.derive(nodes=model.nodes[::-1], reaches=model.reaches[::-1],
                                   subareas=model.subareas[::-1])
    assert reversed_inputs.render().encode("ascii") == original
    with pytest.raises(FileExistsError):
        model.export(path)
    assert path.read_bytes() == original


def _split(model: CatgModel, reach_id: str, *, retain: str = "upstream") -> CatgModel:
    reach = next(r for r in model.reaches if r.identifier == reach_id)
    return model.insert_on_reach(
        reach_id, CatgNode("mid", "M"),
        replace(reach, identifier=reach_id if retain == "upstream" else "head", downstream="mid", length_km=D("0.2")),
        replace(reach, identifier=reach_id if retain == "downstream" else "end", upstream="mid",
                length_km=reach.length_km - D("0.2")),
    )


@pytest.mark.parametrize("retain", ["upstream", "downstream", "neither"])
@pytest.mark.parametrize("code", [9, 19])
def test_split_requires_explicit_distributed_membership(retain: str, code: int) -> None:
    model = transfer_model(CatgTransfer("loss", 0, "Loss", FORMULA, 1, ("r2",)), code)
    original = model.render()
    with pytest.raises(CatgValidationError, match="distributed transfer 'loss'") as failure:
        _split(model, "r2", retain=retain)
    assert failure.value.diagnostic.kind == "unsupported"
    assert model.render() == original
    # The next unbound reach can still be split without changing the transfer.
    assert _split(model, "r3", retain=retain).preview().transfers == model.preview().transfers


def test_explicit_transfer_rebinding_covers_both_segments() -> None:
    loss = CatgTransfer("loss", 0, "Loss", FORMULA, 1, ("r2",))
    model = transfer_model(loss)
    first, original, last = model.reaches
    source, transfer, route, *rest = model.operations
    edited = model.derive(
        nodes=(*model.nodes, CatgNode("mid", "M")),
        reaches=(
            first,
            replace(original, identifier="head", downstream="mid", length_km=D("0.2")),
            replace(original, identifier="tail", upstream="mid", length_km=D("0.5")),
            last,
        ),
        operations=(
            source,
            replace(transfer, transfer=replace(loss, reach_count=2, reach_ids=("head", "tail"))),
            replace(route, reach_id="head"),
            CatgOperation(5, "mid", "tail"),
            *rest,
        ),
    )
    assert edited.preview().transfers[0].diagnostic_sites == (
        ("head", "downstream"), ("head", "transfer"), ("tail", "downstream"), ("tail", "transfer"),
    )
    assert "\n19,1,2,0,0\nLoss\n" in edited.render()


@pytest.mark.parametrize("code", [11, 12, 15])
def test_split_cannot_move_reach_diagnostics(code: int) -> None:
    model = transfer_model(CatgTransfer("point", 1, "Site", FORMULA))
    if code == 12:
        model = model.add_element(CatgSubarea("local", "b", D("1"), D(0)))
    target = "r1" if code == 11 else "r2"
    model = model.derive(operations=tuple(
        replace(op, code=code, subarea_id="local" if code == 12 else op.subarea_id)
        if op.reach_id == target else op for op in model.operations
    ))
    taps = model.preview().diagnostic_taps
    with pytest.raises(CatgValidationError, match=f"code {code} diagnostic"):
        _split(model, target)
    assert _split(model, "r3").preview().diagnostic_taps == taps


@pytest.mark.parametrize("branch", ["main", "effluent"])
def test_split_requires_explicit_diversion_paths(branch: str) -> None:
    model = diversion()
    with pytest.raises(CatgValidationError, match="diversion 'split'"):
        _split(model, branch)
    assert _split(model, "tail").preview().transfers == model.preview().transfers


def test_edit_and_explicit_split(tmp_path: Path) -> None:
    model = branched()
    inserted = model.insert_on_reach(
        "trunk", CatgNode("mid", "M", 6, 0),
        CatgReach("trunk", "R3", "join", "mid", D("1.000"), D(0), 5.5, 0),
        CatgReach("tail", "R4", "mid", "outlet", D("1.500"), D(0), 7, 0),
    )
    assert inserted.preview().reach_ordinals == (("west", 1), ("east", 2), ("trunk", 3), ("tail", 4))
    assert inserted.preview().source_ordinals == model.preview().source_ordinals
    assert [c.code for c in inserted.preview().controls] == [1, 3, 1, 4, 5, 5, 7]
    assert len(model.reaches) == 3
    edited = inserted.replace_element(CatgSubarea("source-a", "alpha", D("1.5"), D("0.2")))
    assert edited.preview().sources[0].area_km2 == D("1.5")
    before = model.export(tmp_path / "before.catg")
    after = edited.export(tmp_path / "after.catg")
    assert before.read_bytes() != after.read_bytes()
    assert model.preview().sources[0].area_km2 == D("1.25")
    removed = model.remove_element("reaches", "trunk")
    assert removed.validate()[0].kind == "invalid"
    assert removed.add_element(model.reaches[0]).render() == model.render()
    with pytest.raises(CatgValidationError, match="Duplicate identifier"):
        model.add_element(model.nodes[0])
    with pytest.raises(CatgValidationError, match="sum exactly"):
        model.insert_on_reach(
            "trunk", CatgNode("mid", "M", 6, 0),
            CatgReach("trunk", "R3", "join", "mid", D("1.000"), D(0), 5.5, 0),
            CatgReach("tail", "R4", "mid", "outlet", D("1.000"), D(0), 7, 0),
        )


@pytest.mark.parametrize(
    ("edit", "kind", "message"),
    [
        (lambda m: m.derive(units=CatgUnits(length=cast(Literal["km"], "m"))), "invalid", "convert other units"),
        (lambda m: m.derive(profile=cast(CatgProfile, "6.52")), "unsupported", "Unsupported native profile"),
        (lambda m: m.derive(operations=(replace(m.operations[0], reach_id="missing"), *m.operations[1:])),
         "invalid", "unused reach"),
        (lambda m: m.derive(operations=(m.operations[0], m.operations[2], *m.operations[3:])),
         "invalid", "empty running hydrograph"),
        (lambda m: m.derive(operations=(*m.operations[:3], replace(m.operations[3], node_id="outlet"),
                                        *m.operations[4:])), "invalid", "running hydrograph"),
        (lambda m: m.derive(operations=(*m.operations[:3], *m.operations[4:])),
         "invalid", "empty native computation stack"),
        (lambda m: m.replace_element(replace(m.reaches[0], downstream="join")),
         "invalid", "Self-loop"),
        (lambda m: m.replace_element(replace(m.reaches[0], downstream="alpha")),
         "invalid", "cycle"),
        (lambda m: m.replace_element(replace(m.reaches[0], length_km=D("-1"))),
         "invalid", "positive Decimal"),
        (lambda m: m.replace_element(replace(m.reaches[0], length_km=D("NaN"))),
         "invalid", "positive Decimal"),
        (lambda m: m.replace_element(replace(m.reaches[0], slope_m_per_m=D("0.01"))),
         "unsupported", "natural reaches"),
        (lambda m: m.replace_element(replace(m.reaches[0], length_km=D("1e100000"))),
         "unsupported", "field width"),
        (lambda m: m.replace_element(replace(m.reaches[0], length_km=D("2.5001"))),
         "unsupported", "3-decimal"),
        (lambda m: m.replace_element(replace(m.subareas[0], impervious_fraction=D("1.1"))),
         "invalid", "[0, 1]"),
        (lambda m: m.derive(operations=(*m.operations[:-1], CatgOperation(7, "outlet", physical_print="C"))),
         "invalid", "terminator or native comment"),
        (lambda m: m.derive(operations=(*m.operations[:-1], CatgOperation(11, "outlet"))),
         "unsupported", "Unsupported native code"),
        (lambda m: m.replace_element(replace(m.nodes[0], x=float("inf"))),
         "invalid", "finite real numbers"),
    ],
)
def test_validation_refuses_invalid_or_unsupported_inputs(edit, kind, message, tmp_path: Path) -> None:
    invalid = edit(branched())
    diagnostic, = invalid.validate()
    assert diagnostic.kind == kind
    assert message in diagnostic.message
    assert diagnostic.location
    target = tmp_path / "not-created.catg"
    with pytest.raises(CatgValidationError) as error:
        invalid.export(target)
    assert error.value.diagnostic == diagnostic
    assert not target.exists()


def test_code_two_source_order_at_join() -> None:
    model = branched().add_element(CatgSubarea("local", "join", D("0.5"), D("0.1")))
    model = model.derive(operations=(*model.operations[:4], CatgOperation(2, "join", "trunk", "local"),
                                    model.operations[-1]))
    preview = model.preview()
    assert preview.source_ordinals == (("source-a", 1), ("source-b", 2), ("local", 3))
    assert [c.code for c in preview.controls] == [1, 3, 1, 4, 2, 7]
    assert [node.source for node in preview.nodes] == [True, True, True, False]
    assert "2,1,2.500,-99" in model.render()


def test_legacy_headless_profile_and_multiple_prints() -> None:
    model = branched()
    model = model.derive(profile=CatgProfile.GE_002,
                         subareas=tuple(replace(a, impervious_fraction=D(0)) for a in model.subareas),
                         operations=(*model.operations[:4], CatgOperation(7, "join", physical_print="Interior"),
                                     *model.operations[4:]))
    assert model.preview().node_ordinals == ()
    assert [o.node_id for o in model.preview().outputs] == ["join", "outlet"]
    assert [o.graphical_flag for o in model.preview().outputs] == [None, None]
    assert "C RORB_GE 002\nC #NODES\nC 0\n" in model.render()
    assert "7\nInterior\n5, 2.500, -99, \n7\nOutlet\n0\n" in model.render()


def test_invalid_export_does_not_clobber_existing_file(tmp_path: Path) -> None:
    path = tmp_path / "model.catg"
    path.write_bytes(b"original")
    with pytest.raises(CatgValidationError):
        branched().derive(operations=()).export(path, overwrite=True)
    assert path.read_bytes() == b"original"


def test_distinct_source_binding_and_geometry_independence() -> None:
    model = branched()
    wrong = model.derive(operations=(replace(model.operations[0], subarea_id="source-b"),
                                     *model.operations[1:]))
    assert "belonging" in wrong.validate()[0].message
    scaled = model.derive(
        nodes=tuple(replace(n, x=cast(float, n.x) * 17 + 25, y=cast(float, n.y) * 17 - 90) for n in model.nodes),
        reaches=tuple(replace(r, x=cast(float, r.x) * 17 + 25, y=cast(float, r.y) * 17 - 90) for r in model.reaches),
    )
    assert scaled.preview().controls == model.preview().controls
    assert scaled.preview().source_ordinals == model.preview().source_ordinals
    assert scaled.render() == model.render()


def test_nested_branch_wrong_join_is_refused() -> None:
    model = branched().add_element(CatgNode("far", "F", 2, 3))
    model = model.add_element(CatgReach("far-route", "R5", "far", "beta", D("1.000"), D(0), 3, 3))
    model = model.add_element(CatgSubarea("source-far", "far", D(1), D(0)))
    ops = (model.operations[0], model.operations[1], CatgOperation(1, "far", "far-route", "source-far"),
           CatgOperation(3, "beta"), CatgOperation(1, "beta", "east", "source-b"),
           CatgOperation(4, "join"), *model.operations[4:])
    assert "same physical node" in model.derive(operations=ops).validate()[0].message


def test_headless_construction_needs_no_schematic() -> None:
    model = branched().derive(
        profile=CatgProfile.GE_002,
        nodes=tuple(replace(n, x=None, y=None, display_name="") for n in branched().nodes),
        reaches=tuple(replace(r, x=None, y=None, display_name="") for r in branched().reaches),
        subareas=tuple(replace(a, impervious_fraction=D(0)) for a in branched().subareas),
    )
    assert model.validate() == ()
    assert model.preview().nodes == ()
    assert model.preview().reaches == ()
    assert model.derive(profile=CatgProfile.GE_645).validate()[0].kind == "invalid"


def test_caller_decimal_context_cannot_change_export_or_split() -> None:
    model = branched()
    expected = model.render()
    with localcontext(Context(prec=1)):
        assert model.render() == expected
        edited = model.insert_on_reach(
            "trunk", CatgNode("mid", "M", 6, 0),
            CatgReach("trunk", "R3", "join", "mid", D("1.001"), D(0), 5.5, 0),
            CatgReach("tail", "R4", "mid", "outlet", D("1.499"), D(0), 7, 0),
        )
        assert edited.validate() == ()
        with pytest.raises(CatgValidationError, match="sum exactly"):
            model.insert_on_reach(
                "trunk", CatgNode("mid", "M", 6, 0),
                CatgReach("trunk", "R3", "join", "mid", D("1.001"), D(0), 5.5, 0),
                CatgReach("tail", "R4", "mid", "outlet", D("1.498"), D(0), 7, 0),
            )


def test_non_boolean_overwrite_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "model.catg"
    path.write_bytes(b"original")
    with pytest.raises(CatgValidationError, match="explicit boolean"):
        branched().export(path, overwrite=cast(bool, "false"))
    assert path.read_bytes() == b"original"


def test_headless_gauges_keep_pending_branch_and_local_membership() -> None:
    model = branched().derive(
        profile=CatgProfile.GE_002,
        subareas=tuple(replace(a, impervious_fraction=D(0)) for a in branched().subareas),
    ).add_element(CatgSubarea("local", "join", D("0.5"), D(0)))
    model = model.derive(operations=(
        *model.operations[:3],
        CatgOperation("7.1", "join", output_id="east-station"),
        model.operations[3],
        CatgOperation(2, "join", "trunk", "local"),
        CatgOperation(7, "outlet", physical_print="Outlet", output_id="terminal"),
    ))
    preview = model.preview()
    assert [output.code for output in preview.outputs] == ["7.1", 7]
    assert preview.outputs[0].source_ids == ("source-b",)
    assert preview.outputs[0].reach_ids == ("east",)
    assert preview.outputs[1].source_ids == ("source-a", "source-b", "local")
    assert [(a.boundary_output_id, a.source_ids, a.reach_ids) for a in preview.interstation_areas] == [
        ("east-station", ("source-b",), ("east",)),
        ("terminal", ("source-a", "local"), ("west", "trunk")),
    ]
    assert "\n7.1\n4\n2," in model.render()
    converted = model.convert_actual_to_dummy("east-station", "East Gauge")
    assert converted.preview().interstation_areas == preview.interstation_areas
    assert converted.preview().outputs[0].output_id == "east-station"
    assert "\n7.2\nEast Gauge\n4\n2," in converted.render()
    assert model.preview().outputs[0].code == "7.1"
    with pytest.raises(CatgValidationError, match="actual station"):
        model.convert_actual_to_dummy("missing", "East Gauge")
    with pytest.raises(CatgValidationError, match="numeric"):
        model.convert_actual_to_dummy("east-station", "123")
    with pytest.raises(CatgValidationError, match="Duplicate physical output ID"):
        model.derive(operations=(*model.operations[:-1],
                                replace(model.operations[-1], output_id="east-station"))).preview()
    with pytest.raises(CatgValidationError, match="7.1 names belong to STM"):
        model.derive(operations=(*model.operations[:3], replace(model.operations[3], physical_print="Gauge"),
                                *model.operations[4:])).preview()


def test_terminal_actual_station_has_no_following_record() -> None:
    model = branched().derive(
        profile=CatgProfile.GE_002,
        subareas=tuple(replace(a, impervious_fraction=D(0)) for a in branched().subareas),
        operations=(*branched().operations[:-1], CatgOperation("7.1", "outlet")),
    )
    assert "\n7.1\n0\n" in model.render()
    with pytest.raises(CatgValidationError, match="Terminal actual station"):
        model.convert_actual_to_dummy("outlet", "Dummy")


def test_diagnostic_controls_are_not_ordinary_prints() -> None:
    model = branched().derive(
        profile=CatgProfile.GE_002,
        subareas=tuple(replace(a, impervious_fraction=D(0)) for a in branched().subareas),
    )
    model = model.derive(operations=(
        replace(model.operations[0], code=11), *model.operations[1:3],
        replace(model.operations[3], code=14), replace(model.operations[4], code=15), model.operations[5],
    ))
    preview = model.preview()
    assert [c.code for c in preview.controls] == [11, 3, 1, 14, 15, 7]
    assert len(preview.outputs) == 1
    assert [tap.role for tap in preview.diagnostic_taps] == [
        "source_upstream", "source_excess", "reach_downstream", "reach_upstream",
        "confluence_running", "confluence_stored", "reach_downstream", "reach_upstream",
    ]
    assert preview.diagnostic_taps[0].source_ids == ()
    assert preview.diagnostic_taps[4].source_ids == ("source-b",)
    assert preview.diagnostic_taps[5].source_ids == ("source-a",)
    assert "\n14\n15," in model.render()
    with pytest.raises(CatgValidationError, match="first source"):
        model.derive(operations=(*model.operations[:2], replace(model.operations[2], code=11),
                                *model.operations[3:])).preview()


def test_bounded_graphical_multiple_prints() -> None:
    model = branched()
    model = model.derive(operations=(
        *model.operations[:4], CatgOperation(7, "join", physical_print="J", output_id="interior"),
        model.operations[4], replace(model.operations[5], physical_print="O"),
    ))
    preview = model.preview()
    assert [n.print_flag for n in preview.nodes] == [0, 0, 70, 70]
    assert [o.physical_label for o in preview.outputs] == ["J", "O"]
    assert "\n7\nJ\n5," in model.render()
    assert len(preview.interstation_areas) == 1
    with pytest.raises(CatgValidationError, match="unique reach lengths"):
        model.replace_element(replace(model.reaches[0], length_km=model.reaches[1].length_km)).preview()
    with pytest.raises(CatgValidationError, match="matching labels"):
        model.derive(operations=(*model.operations[:4], replace(model.operations[4], physical_print="Interior"),
                                *model.operations[5:])).preview()


def test_explicit_impervious_tables_and_area_provenance() -> None:
    from pyromb import CatgAreaProvenance, CatgImperviousTable

    model = branched().replace_element(replace(
        branched().subareas[0], area_provenance=CatgAreaProvenance("geometry-derived", "survey layer: basin B"),
    ))
    preview = model.preview()
    assert preview.impervious_table == "per-source"
    assert preview.sources[1].area_provenance == CatgAreaProvenance("geometry-derived", "survey layer: basin B")
    assert model.render() == branched().render()  # provenance is not a native field
    with pytest.raises(CatgValidationError, match="cannot discard nonzero"):
        model.derive(impervious_table=CatgImperviousTable.NONE).preview()
    pervious = model.derive(subareas=tuple(replace(a, impervious_fraction=D(0)) for a in model.subareas))
    omitted = pervious.derive(impervious_table=CatgImperviousTable.NONE)
    assert omitted.preview().impervious_table == "none"
    assert omitted.render().endswith("0, -99\n")
    assert pervious.derive(impervious_table=CatgImperviousTable.PER_SOURCE).render() == pervious.render()
    assert model.derive(impervious_table=CatgImperviousTable.PER_SOURCE).render() == model.render()
    headless = pervious.derive(profile=CatgProfile.GE_002, impervious_table=CatgImperviousTable.PER_SOURCE)
    assert headless.validate()[0].kind == "unsupported"
    with pytest.raises(CatgValidationError, match="geometry reference"):
        model.replace_element(replace(model.subareas[0], area_provenance=CatgAreaProvenance(
            "geometry-derived",
        ))).preview()
    with pytest.raises(CatgValidationError, match="annotated GE 6.52"):
        model.replace_element(replace(model.subareas[0], raw_excess=True)).preview()
    with pytest.raises(CatgValidationError, match="boolean"):
        model.replace_element(replace(model.subareas[0], raw_excess=cast(bool, 1))).preview()


def native_isa_branch() -> CatgModel:
    """Public synthetic topology matching PyRORB's retained wet isa-branch witness."""
    return CatgModel(
        "PYR4 H synthetic chain", CatgProfile.GE_002,
        nodes=tuple(CatgNode(name, "", outlet=name == "out") for name in
                    ("a", "b", "join", "c", "d", "second", "tail", "out")),
        reaches=tuple(CatgReach(identifier, "", start, finish, D(length), D(0))
                      for identifier, start, finish, length in (
                          ("r1", "a", "b", 2), ("r2", "b", "join", 3),
                          ("r3", "c", "join", 6), ("r4", "d", "join", 2),
                          ("r5", "join", "second", 4), ("r6", "second", "tail", 7),
                          ("r7", "tail", "out", 2),
                      )),
        subareas=tuple(CatgSubarea(identifier, node, D(area), D(0)) for identifier, node, area in (
            ("e", "second", 4), ("d", "d", 2), ("c", "c", 7), ("b", "b", 5), ("a", "a", 3),
        )),
        operations=(
            CatgOperation(1, "a", "r1", "a"), CatgOperation(2, "b", "r2", "b"),
            CatgOperation("7.2", "join", physical_print="Dummy Gauge", output_id="first"),
            CatgOperation(3, "join"), CatgOperation(1, "c", "r3", "c"),
            CatgOperation(3, "join"), CatgOperation(1, "d", "r4", "d"),
            CatgOperation(4, "join"), CatgOperation(4, "join"), CatgOperation(5, "join", "r5"),
            CatgOperation("7.2", "second", physical_print="Second Gauge", output_id="second"),
            CatgOperation(2, "second", "r6", "e"), CatgOperation(5, "tail", "r7"),
            CatgOperation(7, "out", physical_print="Outlet", output_id="out"),
        ),
    )


def test_native_branched_three_isa_authoring() -> None:
    model = native_isa_branch()
    preview = model.preview()
    assert preview.source_ordinals == (("a", 1), ("b", 2), ("c", 3), ("d", 4), ("e", 5))
    assert [o.source_ids for o in preview.outputs] == [
        ("a", "b"), ("a", "b", "c", "d"), ("a", "b", "c", "d", "e"),
    ]
    assert [(isa.source_ids, isa.reach_ids) for isa in preview.interstation_areas] == [
        (("a", "b"), ("r1", "r2")), (("c", "d"), ("r3", "r4", "r5")), (("e",), ("r6", "r7")),
    ]
    assert model.derive(subareas=model.subareas[::-1]).render() == model.render()


def mixed_fi_graphical_witness() -> CatgModel:
    """Synthetic modern ordinary prints with distinct pervious/impervious sources."""
    model = branched().insert_on_reach(
        "trunk", CatgNode("mid", "M", 6, 0),
        CatgReach("trunk", "R3", "join", "mid", D("1.000"), D(0), 5.5, 0),
        CatgReach("tail", "R4", "mid", "outlet", D("1.500"), D(0), 7, 0),
    ).add_element(CatgSubarea("local", "join", D("0.5"), D(0)))
    return model.derive(operations=(
        *model.operations[:4], CatgOperation(2, "join", "trunk", "local"),
        CatgOperation(7, "mid", physical_print="M", output_id="mid-flow"),
        model.operations[5], replace(model.operations[6], physical_print="O", output_id="out-flow"),
    ))


def test_mixed_fi_graphical_witness() -> None:
    model = mixed_fi_graphical_witness()
    preview = model.preview()
    assert [a.impervious_fraction for a in preview.sources] == [D("0.2"), D("0.3"), D(0)]
    assert [n.print_flag for n in preview.nodes] == [0, 0, 0, 70, 70]
    assert [output.output_id for output in preview.outputs] == ["mid-flow", "out-flow"]
    assert model.derive(subareas=model.subareas[::-1]).render() == model.render()


def test_batch_actual_station_conversion_preserves_pending_branches_and_terminal() -> None:
    model = branched().derive(
        profile=CatgProfile.GE_002,
        subareas=tuple(replace(a, impervious_fraction=D(0)) for a in branched().subareas),
    ).add_element(CatgSubarea("local", "join", D("0.5"), D(0)))
    model = model.derive(operations=(
        *model.operations[:3], CatgOperation("7.1", "join", output_id="east-station"),
        model.operations[3], CatgOperation(2, "join", "trunk", "local"),
        CatgOperation("7.1", "outlet", output_id="terminal"),
    ))
    before = model.preview()
    original = model.render()
    edited = model.convert_actual_stations_for_design({"terminal": "Final Outlet", "east-station": "East Gauge"})
    after = edited.preview()
    assert model.render() == original
    assert [o.code for o in before.outputs] == ["7.1", "7.1"]
    assert [o.code for o in after.outputs] == ["7.2", 7]
    assert [o.physical_label for o in after.outputs] == ["East Gauge", "Final Outlet"]
    assert after.interstation_areas == before.interstation_areas
    assert after.source_ordinals == before.source_ordinals
    assert after.reach_ordinals == before.reach_ordinals
    assert [o.output_id for o in after.outputs] == ["east-station", "terminal"]
    assert "\n7.2\nEast Gauge\n4\n2," in edited.render()
    assert "\n7\nFinal Outlet\n0\n" in edited.render()
    for names in (
        {}, {"east-station": "East Gauge"}, {"east-station": "East Gauge", "terminal": "Final Outlet", "extra": "X"},
    ):
        with pytest.raises(CatgValidationError, match="exactly one native name"):
            model.convert_actual_stations_for_design(names)
    for label in ("", "123", "C reserved", "A,B", "X" * 29, "  Outlet", "é"):
        with pytest.raises(CatgValidationError, match="Station name"):
            model.convert_actual_stations_for_design({"east-station": "East Gauge", "terminal": label})
    with pytest.raises(CatgValidationError, match="Duplicate native print label"):
        model.convert_actual_stations_for_design({"east-station": "Same", "terminal": "Same"})
    with pytest.raises(CatgValidationError, match="No actual stations"):
        edited.convert_actual_stations_for_design({})


@pytest.mark.parametrize(("code", "expected"), [(None, 0), (7, 70), ("7.1", 71), ("7.2", 72)])
def test_native_graphical_output_flags_are_not_diagnostic_controls(code, expected) -> None:
    from pyromb.models.output_selection import graphical_output_fields, graphical_print_flag

    assert graphical_print_flag(code) == expected
    assert graphical_output_fields(code, source=False, outlet=False).print_flag == expected


@pytest.mark.parametrize("code", [7.1, 7.2, "7", 11, 12, 14, 15, 16, 18, 19, True])
def test_invalid_native_graphical_print_code(code) -> None:
    from pyromb.models.output_selection import graphical_print_flag

    with pytest.raises(ValueError, match="not an ordinary or station print"):
        graphical_print_flag(code)


def test_graphical_raw_excess_and_unprinted_terminal_fields() -> None:
    from pyromb.models.output_selection import GraphicalOutputFields, graphical_output_fields

    assert graphical_output_fields(None, source=True, outlet=False, raw_excess=True) == GraphicalOutputFields(0, 1)
    assert graphical_output_fields(None, source=False, outlet=True, terminal_excess=7) == GraphicalOutputFields(0, 7)
    assert graphical_output_fields(7, source=False, outlet=True, terminal_excess=7) == GraphicalOutputFields(70, 7)
    assert graphical_output_fields(7, source=False, outlet=True) == GraphicalOutputFields(70, 0)
    assert graphical_output_fields(None, source=False, outlet=True) == GraphicalOutputFields(0, 0)
    with pytest.raises(ValueError, match="requires a source"):
        graphical_output_fields(None, source=False, outlet=False, raw_excess=True)
    with pytest.raises(ValueError, match="requires the physical outlet"):
        graphical_output_fields(None, source=False, outlet=False, terminal_excess=7)
    with pytest.raises(ValueError, match="non-source"):
        graphical_output_fields(7, source=True, outlet=False, raw_excess=True)
    with pytest.raises(ValueError, match="Terminal dummy"):
        graphical_output_fields("7.2", source=False, outlet=True)


def test_gauge_editor_seeds_are_deterministic_and_exclusive(tmp_path: Path) -> None:
    import hashlib
    import json
    import runpy

    module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/export_gauge_witnesses.py"))
    exporter = module["export_editor_seeds"]
    first = exporter(tmp_path / "first")
    second = exporter(tmp_path / "second")
    assert first.read_bytes() == second.read_bytes()
    manifest = json.loads(first.read_text(encoding="utf-8"))
    assert manifest["native_execution"] == "not_run"
    assert len(manifest["seeds"]) == 3
    assert len(manifest["cases"]) == 5
    for seed in manifest["seeds"]:
        data = (first.parent / seed["file"]).read_bytes()
        assert data == (second.parent / seed["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == seed["sha256"]
        assert [s["id"] for s in seed["sources"]] == ["alpha", "beta", "gamma", "delta"]
        assert [s["area_km2"] for s in seed["sources"]] == ["3", "5", "7", "11"]
    pervious, mixed, raw = manifest["seeds"]
    assert [s["fi"] for s in mixed["sources"]] == ["0", "0.25", "0.1", "0"]
    assert [o["output_id"] for o in pervious["outputs"]] == ["upper-gauge", "lower-gauge", "outlet"]
    assert pervious["outputs"][1]["source_ids"] == ["beta", "gamma"]
    assert [o["output_id"] for o in raw["outputs"]] == ["upper-gauge", "outlet"]
    before = first.read_bytes()
    with pytest.raises(FileExistsError):
        exporter(first.parent)
    assert first.read_bytes() == before


def test_inserting_unhashable_node_id_reports_validation_error() -> None:
    model = branched()
    node = CatgNode(cast(str, []), "M", 6, 2)
    with pytest.raises(CatgValidationError, match="insert.node_id"):
        model.insert_on_reach("trunk", node, model.reaches[0], model.reaches[1])


def test_named_operations_and_prepared_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import FrozenInstanceError
    from unittest.mock import Mock

    from pyromb import PreparedCatg
    from pyromb.models import catg

    original = branched()
    named = original.derive(operations=(
        CatgOperation.start("alpha", "west", "source-a"),
        CatgOperation.store("join"),
        CatgOperation.start("beta", "east", "source-b"),
        CatgOperation.join("join"),
        CatgOperation.route("join", "trunk"),
        CatgOperation.print_at("outlet", "Outlet"),
    ))
    assert named == original
    expected = original.render()
    expected_preview = original.preview()
    writer = Mock(wraps=catg.render_ordered_catg)
    monkeypatch.setattr(catg, "render_ordered_catg", writer)
    prepared = named.prepare()
    assert isinstance(prepared, PreparedCatg)
    assert prepared.preview == expected_preview
    assert prepared.text == expected
    with pytest.raises(FrozenInstanceError):
        setattr(prepared, "text", "")
    path = prepared.export(tmp_path / "first.catg")
    assert prepared.export(tmp_path / "second.catg").read_bytes() == path.read_bytes() == expected.encode("ascii")
    with pytest.raises(FileExistsError):
        prepared.export(path)
    with pytest.raises(CatgValidationError, match="explicit boolean"):
        prepared.export(path, overwrite=cast(bool, 1))
    assert prepared.export(path, overwrite=True).read_bytes() == expected.encode("ascii")
    writer.assert_called_once()


def test_named_operands_keep_native_identity() -> None:
    from pyromb.models.storage import CatgStorage, ParametricDischarge

    op = CatgOperation
    storage = CatgStorage("s", "Basin", ParametricDischarge(D(1), D(1)))
    transfer = CatgTransfer("loss", 0, "Loss", FORMULA)
    assert op.add_source("n", "r", "a") == op(2, "n", "r", "a")
    assert op.route_storage("n", storage, outlet_id="o") == op(6, "n", storage=storage, storage_outlet_id="o")
    assert op.apply_transfer("n", transfer) == op(9, "n", transfer=transfer)
    assert op.actual_gauge("n", output_id="g") == op("7.1", "n", output_id="g")
    assert op.dummy_gauge("n", "Gauge") == op("7.2", "n", physical_print="Gauge")
    assert op.translate("n", -4, reach_id="r") == op(8, "n", "r", translation_increments=-4)
    model = branched()
    with pytest.raises(CatgValidationError, match="physical_print"):
        model.derive(operations=(*model.operations[:-1], op.print_at("outlet", ""))).prepare()


def test_printable_backslash_is_not_a_tab_in_a_native_comment() -> None:
    model = branched()
    label = r"C\town"
    ordinary = model.derive(operations=(*model.operations[:-1], CatgOperation.print_at("outlet", label)))
    assert label in ordinary.render().splitlines()
