"""Directed storage binding and bounded graphical field handoff."""
import hashlib
import runpy
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_storage_authoring import parametric, tabulated
from test_structure_authoring import outlet_storage

from pyromb.models.catg import (
    CatgModel,
    CatgNode,
    CatgOperation,
    CatgProfile,
    CatgReach,
    CatgSubarea,
    CatgValidationError,
)
from pyromb.models.rorb import render_ordered_catg
from pyromb.models.storage import (
    CatgStorage,
    InitialElevation,
    ParametricDischarge,
    TabulatedDischarge,
    UnsupportedStorageError,
)
from pyromb.models.storage_graphics import free_weir_graphic_fields, storage_annotated_rows, storage_graphic_rows

D = Decimal


def directed() -> CatgModel:
    return CatgModel(
        "Directed basin network", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "end") for n in
                    ("alpha", "beta", "inlet", "join", "after", "end")),
        reaches=(CatgReach("r1", "r1", "alpha", "inlet", D(1), D(0)),
                 CatgReach("r2", "r2", "beta", "join", D(1), D(0)),
                 CatgReach("r3", "r3", "after", "end", D(1), D(0))),
        subareas=(CatgSubarea("a", "alpha", D(1), D(0)), CatgSubarea("b", "beta", D(1), D(0))),
        operations=(
            CatgOperation(1, "alpha", "r1", "a"),
            CatgOperation(16, "inlet", storage=parametric(), storage_outlet_id="join"),
            CatgOperation(3, "join"), CatgOperation(1, "beta", "r2", "b"),
            CatgOperation(4, "join"),
            CatgOperation(6, "join", storage=tabulated(), storage_outlet_id="after"),
            CatgOperation(5, "after", "r3"), CatgOperation(7, "end", physical_print="Outlet"),
        ),
    )


def test_directed_storage_graph_and_preview():
    model = directed()
    preview = model.preview()
    assert [(s.storage_id, s.node_id, s.outlet_node_id, s.control_ordinal) for s in preview.storages] == [
        ("basin-a", "inlet", "join", 2), ("basin-b", "join", "after", 6)]
    assert preview.reach_ordinals == (("r1", 1), ("r2", 2), ("r3", 3))
    assert preview.outputs[0].control_ordinal == 8
    assert model.render() == model.render()


@pytest.mark.parametrize("target", ["missing", "inlet", "alpha", "end"])
def test_directed_storage_rejects_unknown_loop_or_broken_path(target):
    draft = directed()
    model = draft.derive(operations=(draft.operations[0],
        replace(draft.operations[1], storage_outlet_id=target), *draft.operations[2:]))
    with pytest.raises(CatgValidationError):
        model.render()


def test_storage_edge_cannot_be_a_second_downstream_reach():
    draft = directed()
    model = draft.derive(operations=(draft.operations[0], replace(draft.operations[1], node_id="alpha"),
                                    *draft.operations[2:]))
    with pytest.raises(CatgValidationError, match="only downstream edge"):
        model.render()


def test_graphical_payload_matches_evidenced_field_order():
    storage = replace(outlet_storage(multiple=True), initial=InitialElevation(D("99.5")))
    fields = free_weir_graphic_fields(storage, ordinal=1, inlet_node_ordinal=2, outlet_node_ordinal=3,
                                      x=1.5, y=0, code=16)
    assert tuple(v for _, v in fields.header) == (1, "Hydraulic basin", 2, 3, 1.5, 0, 1, 3, D("99.5"), 2, 1, 0, 0, 0, 0)
    assert fields.continuations == (
        (D(101), D(4)), (D("101.5"), D(3)), (D("1.7"), 0, 0, 0),
        (0, 0, 1, 0, 0, 0, 0), (3,), (D(99), D(100), D(110)), (D(0), D(5000), D(55000)))
    no_print = free_weir_graphic_fields(storage, ordinal=1, inlet_node_ordinal=2, outlet_node_ordinal=3,
                                       x=1.5, y=0, code=6)
    assert dict(no_print.header)["print_flag"] == 0
    with pytest.raises(UnsupportedStorageError):
        free_weir_graphic_fields(storage, ordinal=2, inlet_node_ordinal=2, outlet_node_ordinal=3,
                                 x=1.5, y=0, code=16)
    with pytest.raises(UnsupportedStorageError):
        free_weir_graphic_fields(outlet_storage(combined=True), ordinal=1, inlet_node_ordinal=2,
                                 outlet_node_ordinal=3, x=1.5, y=0, code=16)
    with pytest.raises(ValueError):
        free_weir_graphic_fields(storage, ordinal=1, inlet_node_ordinal=2, outlet_node_ordinal=2,
                                 x=1.5, y=0, code=16)


def test_witness_exporter_is_reproducible_and_no_clobber(tmp_path):
    import hashlib
    import json
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "export_storage_witnesses.py"
    first, second = tmp_path / "first", tmp_path / "second"
    for destination in (first, second):
        subprocess.run([sys.executable, str(script), str(destination)], check=True, capture_output=True)
    manifest = first / "manifest.json"
    assert manifest.read_bytes() == (second / manifest.name).read_bytes()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert data["native_execution"] == "not_run"
    assert len(data["witnesses"]) == 9
    for entry in data["witnesses"]:
        raw = (first / entry["file"]).read_bytes()
        assert raw == (second / entry["file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
        assert entry["storage_bindings"]
    saved = {path.name: path.read_bytes() for path in first.iterdir()}
    result = subprocess.run([sys.executable, str(script), str(first)], capture_output=True)
    assert result.returncode != 0
    assert saved == {path.name: path.read_bytes() for path in first.iterdir()}


def test_editor_seeds_cover_storage_profiles_and_preserve_headless_witnesses(tmp_path):
    import hashlib
    import json
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "export_storage_witnesses.py"
    first, second = tmp_path / "first", tmp_path / "second"
    command = [sys.executable, str(script), "--editor-seeds"]
    for destination in (first, second):
        subprocess.run([*command, str(destination)], check=True, capture_output=True)
    files = {p.name: p.read_bytes() for p in first.iterdir()}
    assert files == {p.name: p.read_bytes() for p in second.iterdir()}
    assert set(files) == {"seed_single.catg", "seed_branched.catg", "editor_manifest.json"}
    manifest = json.loads(files["editor_manifest.json"])
    assert manifest["purpose"] == "editor_geometry_seed_only"
    assert manifest["native_execution"] == "not_run"
    seeds = {seed["id"]: seed for seed in manifest["seeds"]}
    for seed in seeds.values():
        raw = files[seed["file"]]
        assert hashlib.sha256(raw).hexdigest() == seed["sha256"]
        assert b"C RORB_GE 6.45" in raw
        assert b"C #STORAGES\nC      0\n" in raw
    assert len(manifest["cases"]) == 11
    pairs = set()
    codes = set()
    for case in manifest["cases"]:
        assert case["native_editor_status"] == "not_run"
        seed = seeds[case["seed"]]
        intended = list(seed["codes"])
        for edit in case["storage_edits"]:
            assert intended[edit["control_ordinal"] - 1] == 5
            intended[edit["control_ordinal"] - 1] = edit["code"]
            assert seed["node_ordinals"][edit["inlet_node_id"]] == edit["seed_inlet_node_ordinal"]
            assert seed["node_ordinals"][edit["outlet_node_id"]] == edit["seed_outlet_node_ordinal"]
            assert seed["reach_ordinals"][edit["seed_reach_id"]] == edit["seed_reach_ordinal"]
            assert edit["expected_operand_records"][0] == edit["storage_name"]
            pairs.add((edit["discharge_flag"], edit["elevation_flag"]))
            codes.add(edit["code"])
        assert intended == case["intended_codes"]
    assert pairs == {(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2),
                     (2, 1), (2, 2), (3, 1), (3, 2)}
    assert codes == {6, 16}
    mixed = next(case for case in manifest["cases"] if case["case"] == "mixed_network")
    assert [edit["seed_reach_name"] for edit in mixed["storage_edits"]] == ["S1", "S2"]
    assert [edit["control_ordinal"] for edit in mixed["storage_edits"]] == [2, 6]
    assert subprocess.run([*command, str(first)], capture_output=True).returncode != 0
    assert files == {p.name: p.read_bytes() for p in first.iterdir()}

    headless = tmp_path / "headless"
    subprocess.run([sys.executable, str(script), str(headless)], check=True, capture_output=True)
    # Exact manifest from the accepted #22 native CMD receipt. Do not mutate
    # any of the frozen computational inputs when preparing editor seeds.
    assert hashlib.sha256((headless / "manifest.json").read_bytes()).hexdigest() == (
        "8fd3bb19519f7d0106480ffa2c133889c0f2ab4800d880e65b68b2adef2d6bfb"
    )


def test_graphical_exporter_and_boundaries(tmp_path):
    """Exercise public authoring and refusal paths without a reader or executable."""
    tools = runpy.run_path(str(_SCRIPT))
    models = tools["graphical_models"]()
    assert len(models) == 11
    destination = tmp_path / "graphical"
    tools["export_witnesses"](destination, graphical=True)
    for case, model in models.items():
        raw = (destination / f"{case}.catg").read_bytes()
        assert raw == model.render().encode("ascii")
        count = 2 if case == "mixed_network" else 1
        assert f"C #STORAGES\nC{count:7}\n" in model.render()
        assert len(model.preview().reach_ordinals) == len(model.nodes) - 1 - count
    with pytest.raises(FileExistsError):
        tools["export_witnesses"](destination, graphical=True)
    model = models["mixed_network"]
    assert dict(model.preview().node_ordinals) == {
        "alpha": 1, "beta": 2, "inlet": 3, "join": 4, "after": 5, "end": 6,
    }
    first, storage, *rest = model.operations
    for change in (
        replace(storage, code=6),
        replace(storage, storage=replace(storage.storage, name="x" * 21)),
        replace(storage, storage=replace(storage.storage, name="second basin")),
        replace(storage, label="unsupported"),
        replace(storage, storage_outlet_id=None),
    ):
        with pytest.raises(CatgValidationError):
            model.derive(operations=(first, change, *rest)).render()
    for profile in (CatgProfile.GE_645, CatgProfile.GE_652_TT):
        with pytest.raises(CatgValidationError):
            model.derive(profile=profile).render()


# 73213d4c8c34f9b558557020a7e9431a353efe26, documentation/evidence/romb1-e-storage-ge652-exact/*-native.catg.
# For each storage in native order, take its #STORAGES declaration including all continuations, then the
# computational name through the end of the elevation relationship. Keep spaces, join rows with LF, no final LF.
_NATIVE = {
    "parametric": "4bf0660236c8c602bd82d5ea77b80e01e6471340da005259003b43dfd7efd1dc",
    "tabulated": "028a68050472160338cafa5bbb83e6ec659f9f108340df68719a8a376e649de5",
    "tabulated_initial": "442776b35d24052bd1c5724bf8d76560c2273c4c4efbd8fc04dbd5a617417f2a",
    "free_weir": "a1ad23e5c33464c68754d5a461cd1a17df1627889bb3dd7ccb760a6ee487ecae",
    "multiple_outlets": "4f00da52e00b061dbb90f4e767b4e1d9a81f7c48a45c6e2ea08fae412cfa25a8",
    "formula_outlets": "3babef8bd80f78b09127797a25038d31cd5dd9d1db23d0bd69d42a7922419d3b",
    "mixed_network": "200371d4c26585dbfb689a7737b272fad4db34ff31edfc9b1c3e35e8908f4b39",
    "parametric_hs_table": "3b614d312b251550e356ea7568fe8c16b2eceaed02e23a0023e5b5e07f2fc91d",
    "parametric_hs_formula": "39ab3cf925b27c66cd9e7d696871cc9dcebd896b563b8b7cbbd0a1c4c42128a2",
    "tabulated_hs_formula": "cd56f73b6436b853f6a9b7a683b88c23acf176590613d4d0a988b9206b03095c",
    "free_weir_hs_formula": "8ae01fae57902bbb11350625468fcbe587177e95e3c5ee8aa904d887374eff4d",
}
_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_storage_witnesses.py"


@pytest.fixture(scope="module")
def editor_cases():
    return runpy.run_path(str(_SCRIPT))["_editor_cases"]()


@pytest.mark.parametrize("case", _NATIVE)
def test_native_storage_rows(case, editor_cases):
    model = editor_cases[case]
    operations = [op for op in model.operations if op.storage is not None]
    positions = (
        ((3, 4, 36.328, 15.888), (4, 5, 58.730, 15.888))
        if case == "mixed_network" else ((2, 3, 47.430, 22.339),)
    )
    rows = []
    for ordinal, (op, (up, down, x, y)) in enumerate(zip(operations, positions, strict=True), 1):
        storage = op.storage
        if case == "tabulated_hs_formula":
            # GE shortened this name. Callers must explicitly choose the representable spelling.
            with pytest.raises(ValueError, match="width"):
                storage_graphic_rows(storage, ordinal, up, down, x=x, y=y, code=op.code)
            with pytest.raises(ValueError, match="width"):
                storage_annotated_rows(storage)
            storage = replace(storage, name="Table power elevatio")
        graphical = storage_graphic_rows(storage, ordinal, up, down, x=x, y=y, code=op.code)
        assert len(graphical[0]) == 125
        rows.extend(graphical)
        rows.extend(storage_annotated_rows(storage))
    assert hashlib.sha256("\n".join(rows).encode("ascii")).hexdigest() == _NATIVE[case]


@pytest.mark.parametrize("override", [
    {"ordinal": 3}, {"ordinal": True}, {"upstream": 3}, {"downstream": 0},
    {"downstream": 100000}, {"x": float("inf")}, {"y": float("nan")}, {"code": 7},
])
def test_invalid_storage_bindings(override):
    args = dict(ordinal=1, upstream=2, downstream=3, x=20., y=21., code=16)
    storage = CatgStorage("s", "Basin", ParametricDischarge(Decimal(2), Decimal(1)))
    with pytest.raises(ValueError):
        storage_graphic_rows(storage, **(args | override))


@pytest.mark.parametrize("discharge", [
    ParametricDischarge(Decimal("1.0001"), Decimal(1)),
    ParametricDischarge(Decimal("1e3000"), Decimal(1)),
    TabulatedDischarge(((Decimal(0), Decimal(0)), (Decimal(1), Decimal("0.001")))),
    TabulatedDischarge(tuple((Decimal(i), Decimal(i)) for i in range(4))),
])
def test_no_rounding_or_unevidenced_continuations(discharge):
    storage = CatgStorage("s", "Basin", discharge)
    with pytest.raises(ValueError):
        storage_graphic_rows(storage, 1, 2, 3, x=20, y=21, code=16)


def test_no_excess_outlets_or_coefficient_rounding(editor_cases):
    storage = editor_cases["multiple_outlets"].operations[1].storage
    outlets = storage.discharge
    for changed in (
        replace(outlets, pipes=(*outlets.pipes, outlets.pipes[-1])),
        replace(outlets, spillways=replace(
            outlets.spillways, weirs=(*outlets.spillways.weirs, outlets.spillways.weirs[-1]))),
    ):
        with pytest.raises(ValueError, match="two"):
            storage_graphic_rows(replace(storage, discharge=changed), 1, 2, 3, x=20, y=21, code=16)
    weir = replace(outlets.spillways, coefficient=Decimal("1.707"))
    with pytest.raises(ValueError, match="decimal"):
        storage_annotated_rows(replace(storage, discharge=weir))


def test_ordered_graphical_storage_rejects_invalid_operands_and_duplicate_ids():
    """The public ordered API must enforce identities even without CatgModel validation."""
    model = runpy.run_path(str(_SCRIPT))["graphical_models"]()["mixed_network"]
    preview = model.preview()
    first, storage, *rest = preview.controls

    def render(payload):
        return render_ordered_catg(
            model.title, (first, replace(storage, storage=payload), *rest),
            tuple(area.area_km2 for area in preview.sources),
            tuple(area.impervious_fraction for area in preview.sources),
            explicit_reach_types=False, nodes=preview.nodes, reaches=preview.reaches,
            impervious_table=preview.impervious_table, profile=model.profile,
        )

    assert render(storage.storage) == model.render()
    with pytest.raises(ValueError, match="typed operands"):
        render("invalid")
    with pytest.raises(ValueError, match="Duplicate storage identifier"):
        render(replace(storage.storage, identifier=preview.controls[5].storage.identifier))
