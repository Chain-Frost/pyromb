"""Optional canonical-reader semantic checks for authored fixed-storage files."""
from dataclasses import replace
from decimal import Decimal

import pytest

from test_storage_authoring import headless, parametric, tabulated, with_storage
from test_structure_authoring import outlet_storage
from test_storage_graph import directed

pytest.importorskip("pyrorb.rorb_codec")
from pyrorb.rorb_codec import parse_catg  # noqa: E402
from pyromb.models.catg import CatgOperation
from pyromb.models.storage import (
    CombinedDischarge, ElevationStorageFormula, ElevationStorageTable, FreeWeirDischarge, InitialElevation,
    ParametricDischarge, TabulatedDischarge, VolumeDrawdown,
)


@pytest.mark.parametrize("code", [6, 16])
@pytest.mark.parametrize("factory", [parametric, tabulated])
def test_fixed_storage_semantic_readback(code, factory):
    authored = factory()
    model = with_storage(authored, code=code)
    parsed = parse_catg(model.render().encode("ascii")).model
    assert [int(c.code) for c in parsed.controls] == [c.code for c in model.preview().controls]
    (actual,) = parsed.storages
    assert actual.label == authored.name
    assert parsed.controls[-2].storage_id == actual.identifier
    assert actual.identifier == "storage_1"
    if isinstance(authored.discharge, TabulatedDischarge):
        assert actual.storage_discharge == authored.discharge.pairs
    elif isinstance(authored.discharge, ParametricDischarge):
        assert (actual.ks, actual.ms) == (authored.discharge.ks, authored.discharge.ms)
    assert parsed.subareas[0].area_km2 == Decimal("1.25")


def test_mixed_storage_initial_state_and_elevation_readback():
    D = Decimal
    a = replace(parametric(), elevation_storage=ElevationStorageFormula(D("3780"), D("2.3"), D(65)),
                datum="AHD")
    b = replace(tabulated(), elevation_storage=ElevationStorageTable(
        ((D(50), D(-100)), (D(51), D(0)), (D(60), D(10000)))),
        initial=InitialElevation(D("50.5")), datum="AHD")
    draft = headless()
    model = draft.derive(operations=(*draft.operations[:4], CatgOperation(6, "join", storage=a),
        draft.operations[4], CatgOperation(16, "outlet", storage=b), draft.operations[-1]))
    actual = parse_catg(model.render().encode("ascii")).model
    assert [int(c.code) for c in actual.controls] == [c.code for c in model.preview().controls]
    assert tuple(x.label for x in actual.storages) == (a.name, b.name)
    assert actual.controls[4].storage_id == actual.storages[0].identifier
    assert actual.controls[6].storage_id == actual.storages[1].identifier
    assert actual.storages[1].storage_discharge == b.discharge.pairs
    assert actual.storages[1].elevation_storage.pairs == b.elevation_storage.pairs
    assert actual.storages[1].drawdown.elevation_m == b.initial.elevation_m
    assert actual.storages[0].elevation_storage.a == a.elevation_storage.a
    assert actual.storages[0].elevation_storage.b == a.elevation_storage.b
    assert actual.storages[0].elevation_storage.zero_storage_elevation_m == a.elevation_storage.zero_storage_elevation_m


def test_signed_drawdown_prefix_is_not_table_terminator():
    model = with_storage(replace(parametric(), initial=VolumeDrawdown(Decimal(99))))
    actual = parse_catg(model.render().encode("ascii")).model.storages[0]
    assert actual.drawdown.volume_m3 == Decimal(99)


@pytest.mark.parametrize("combined,multiple", [(False, False), (False, True), (True, False), (True, True)])
@pytest.mark.parametrize("code", [6, 16])
def test_outlet_semantic_readback(combined, multiple, code):
    authored = outlet_storage(combined=combined, multiple=multiple)
    draft = with_storage(authored, code=code)
    model = parse_catg(draft.render().encode("ascii")).model
    (actual,) = model.storages
    assert model.controls[-2].storage_id == actual.identifier
    assert int(model.controls[-2].code) == code
    assert actual.label == authored.name
    assert actual.elevation_storage.pairs == authored.elevation_storage.pairs
    discharge = authored.discharge
    spillways = discharge.spillways if isinstance(discharge, CombinedDischarge) else discharge
    assert isinstance(spillways, FreeWeirDischarge)
    weirs = (actual.weir, *actual.additional_weirs)
    assert tuple((w.crest_m, w.length_m, w.coefficient) for w in weirs) == tuple(
        (w.crest_m, w.length_m, spillways.coefficient) for w in spillways.weirs)
    if isinstance(discharge, CombinedDischarge):
        pipes = (actual.pipe, *actual.additional_pipes)
        assert tuple((p.length_m, p.slope_percent, p.invert_m, p.count, p.diameter_m, p.entrance_loss, p.bend_loss)
                     for p in pipes) == tuple((p.length_m, p.slope_percent, p.invert_m, p.count, p.diameter_m,
                                              discharge.entrance_loss, discharge.bend_loss) for p in discharge.pipes)
    else:
        assert actual.pipe is None and not actual.additional_pipes


def test_combined_formula_and_initial_elevation_readback():
    D = Decimal
    authored = replace(outlet_storage(combined=True, multiple=True),
                       elevation_storage=ElevationStorageFormula(D(4600), D("1.35"), D("98.75")),
                       initial=InitialElevation(D("99.15")))
    actual = parse_catg(with_storage(authored).render().encode("ascii")).model.storages[0]
    assert actual.drawdown.elevation_m == D("99.15")
    assert actual.elevation_storage.a == D(4600)
    assert actual.elevation_storage.b == D("1.35")
    assert actual.elevation_storage.zero_storage_elevation_m == D("98.75")


def test_directed_storage_computational_readback():
    draft = directed()
    actual = parse_catg(draft.render().encode("ascii")).model
    assert [int(c.code) for c in actual.controls] == [1, 16, 3, 1, 4, 6, 5, 7]
    assert actual.controls[1].storage_id == actual.storages[0].identifier
    assert actual.controls[5].storage_id == actual.storages[1].identifier
    assert len(actual.reaches) == 3
    # Headless native source has no graphical node ordinals; only the
    # authored preview retains both explicit physical endpoints.
    assert draft.preview().storages[0].outlet_node_id == "join"


def test_editor_geometry_seeds_reader_admission(tmp_path):
    import json
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "export_storage_witnesses.py"
    subprocess.run([sys.executable, str(script), "--editor-seeds", str(tmp_path)],
                   check=True, capture_output=True)
    manifest = json.loads((tmp_path / "editor_manifest.json").read_text(encoding="utf-8"))
    for seed in manifest["seeds"]:
        doc = parse_catg((tmp_path / seed["file"]).read_bytes())
        assert doc.dialect == "rorb_ge_645"
        assert [int(c.code) for c in doc.model.controls] == seed["codes"]
        assert [r.length_km for r in doc.model.reaches] == [Decimal(x) for x in seed["reach_lengths_km"]]
        assert not doc.model.storages
        assert [p.label for p in doc.model.print_locations] == ["Outlet"]



def test_graphical_storage_readback(released_reader):
    import runpy
    from pathlib import Path

    from pyrorb.rorb_codec import RorbFormatError, original_bytes

    script = Path(__file__).resolve().parents[1] / "scripts" / "export_storage_witnesses.py"
    models = runpy.run_path(str(script))["graphical_models"]()
    for model in models.values():
        raw = model.render().encode("ascii")
        if not released_reader:
            with pytest.raises(RorbFormatError, match="#STORAGES") as error:
                parse_catg(raw)
            assert error.value.status == "unsupported"
            continue
        document = parse_catg(raw)
        assert original_bytes(document) == raw
        preview = model.preview()
        parsed = document.model
        assert [int(c.code) for c in parsed.controls] == [op.code for op in model.operations]
        assert [r.length_km for r in parsed.reaches] == [r.length_km for r in model.reaches]
        assert [a.area_km2 for a in parsed.subareas] == [a.area_km2 for a in model.subareas]
        assert [p.label for p in parsed.print_locations] == ["Outlet"]
        fields = {span.field: span.source_text for span in document.source_map}
        nodes = dict(preview.node_ordinals)
        for edge, actual in zip(preview.storages, parsed.storages, strict=True):
            authored = model.operations[edge.control_ordinal - 1].storage
            assert actual.label == authored.name
            assert parsed.controls[edge.control_ordinal - 1].storage_id == actual.identifier
            prefix = f"storage_{edge.ordinal}_graphical_"
            assert fields[prefix + "id"] == str(edge.ordinal)
            assert fields[prefix + "inlet_node_id"] == str(nodes[edge.node_id])
            assert fields[prefix + "outlet_node_id"] == str(nodes[edge.outlet_node_id])
            assert fields[prefix + "discharge_flag"] == str(authored.discharge_flag)
            assert fields[prefix + "print_flag"] == str(int(edge.code == 16))
