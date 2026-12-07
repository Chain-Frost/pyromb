"""Directed storage binding and bounded graphical field handoff."""
from dataclasses import replace
from decimal import Decimal

import pytest

from pyromb.models.catg import (
    CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach,
    CatgSubarea, CatgValidationError,
)
from pyromb.models.storage import InitialElevation, UnsupportedStorageError
from pyromb.models.storage_graphics import free_weir_graphic_fields
from test_storage_authoring import parametric, tabulated
from test_structure_authoring import outlet_storage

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
