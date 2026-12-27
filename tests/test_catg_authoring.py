"""Non-GIS construction, edits, stack validation and ordered-writer parity."""

from dataclasses import replace
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Literal, cast

import pytest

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
        (lambda m: m.derive(title="C END RORB_GE"), "invalid", "reserved graphical record"),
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


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("length_km", D("10000000000"), "field width"),
        ("area_km2", D("1e25"), "field width"),
        ("node", "a", "Duplicate graphical node"),
        ("reach", "r2", "Duplicate graphical reach"),
        ("reach", "R X", "whitespace"),
    ],
)
def test_ambiguous_graphical_records_are_refused(field, value, message) -> None:
    model = branched()
    if field == "length_km":
        draft = model.replace_element(replace(model.reaches[0], length_km=value))
    elif field == "area_km2":
        draft = model.replace_element(replace(model.subareas[0], area_km2=value))
    elif field == "node":
        draft = model.replace_element(replace(model.nodes[0], display_name=value))
    else:
        draft = model.replace_element(replace(model.reaches[0], display_name=value))
    assert message in draft.validate()[0].message


def test_overflowing_schematic_extent_is_a_diagnostic() -> None:
    model = branched()
    nodes = (replace(model.nodes[0], x=10**308), replace(model.nodes[1], x=-(10**308)), *model.nodes[2:])
    assert model.derive(nodes=nodes).validate()[0].location == "drawing"


@pytest.mark.parametrize("duplicate_node", [True, False])
def test_headless_prints_require_distinct_nodes_and_labels(duplicate_node: bool) -> None:
    model = branched()
    ops = model.operations
    if duplicate_node:
        ops = (*ops, CatgOperation(7, "outlet", physical_print="Other"))
    else:
        ops = (*ops[:4], CatgOperation(7, "join", physical_print="Outlet"), *ops[4:])
    draft = model.derive(profile=CatgProfile.GE_002, operations=ops,
                         subareas=tuple(replace(a, impervious_fraction=D(0)) for a in model.subareas))
    assert "distinct physical node and label" in draft.validate()[0].message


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
    op = CatgOperation
    assert op.add_source("n", "r", "a") == op(2, "n", "r", "a")
    model = branched()
    with pytest.raises(CatgValidationError, match="physical_print"):
        model.derive(operations=(*model.operations[:-1], op.print_at("outlet", ""))).prepare()


def test_printable_backslash_is_not_a_tab_in_a_native_comment() -> None:
    model = branched()
    label = r"C\town"
    ordinary = model.derive(operations=(*model.operations[:-1], CatgOperation.print_at("outlet", label)))
    assert label in ordinary.render().splitlines()
