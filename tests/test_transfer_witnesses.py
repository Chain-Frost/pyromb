"""Qualification-only readback against exact retained public native input witnesses."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

pytest.importorskip("pyrorb.integration")
from pyrorb.integration import parse_run_bytes
from pyrorb.rorb_codec import original_bytes
from pyrorb.rorb_model import from_json, to_json
from pyromb import CatgPrescribedAsset

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from export_transfer_witnesses import load_donors, prepare


def test_native_witness_inputs_and_semantics(tmp_path: Path) -> None:
    raw_directory = os.environ.get("PYROMB_NATIVE_DONOR_DIR")
    if raw_directory is None:
        pytest.skip("Explicit pinned public donor directory not supplied")
    directory = Path(raw_directory)
    witnesses = prepare(directory)
    assert len(witnesses) == 13
    cross = witnesses["isa-cross-boundary-inflow"].model.preview()
    assert cross.transfers[0].transfer.reach_ids == ("r2", "r3")
    assert [area.source_ids for area in cross.interstation_areas] == [("s1", "s2"), ("s3",)]
    assert [area.reach_ids for area in cross.interstation_areas] == [("r1", "r2"), ("r3", "r4")]
    for name, witness in witnesses.items():
        authored_bytes = witness.model.render().encode("ascii")
        actual = parse_run_bytes(witness.parameter_bytes, authored_bytes, witness.storm_bytes)
        original = parse_run_bytes(witness.parameter_bytes, witness.donor_catg, witness.storm_bytes)
        assert actual.model == original.model, name
        assert original_bytes(actual.catchment) == authored_bytes
        assert original_bytes(actual.storm) == witness.storm_bytes
        assert from_json(to_json(actual.model)) == actual.model
        assets = [binding.transfer.definition for binding in witness.model.preview().transfers
                  if isinstance(binding.transfer.definition, CatgPrescribedAsset)]
        series = actual.model.storm.prescribed_hydrographs
        assert len(assets) == len(series)
        for ordinal, (binding, hydrograph) in enumerate(zip(assets, series, strict=True), 1):
            assert (binding.series_ordinal, binding.label, binding.start_increment, binding.finish_increment) == (
                ordinal, hydrograph.label, hydrograph.start_increment, hydrograph.finish_increment)
            assert binding.sha256 == hashlib.sha256(witness.storm_bytes).hexdigest()
    cmd = [sys.executable, str(ROOT / "scripts/export_transfer_witnesses.py")]
    destinations = (tmp_path / "first", tmp_path / "second")
    for destination in destinations:
        subprocess.run([*cmd, str(destination), "--fixture-dir", str(directory)],
                       check=True, capture_output=True)
    files = {path.relative_to(destinations[0]): path.read_bytes()
             for path in destinations[0].rglob("*") if path.is_file()}
    assert files == {path.relative_to(destinations[1]): path.read_bytes()
                     for path in destinations[1].rglob("*") if path.is_file()}
    manifest = json.loads(files[Path("manifest.json")])
    assert manifest["native_execution"] == "not_run"
    for entry in manifest["witnesses"]:
        for filename, sha in entry["files"].items():
            assert hashlib.sha256(files[Path(entry["id"]) / filename]).hexdigest() == sha
    refused = subprocess.run([*cmd, str(destinations[0]), "--fixture-dir", str(directory)],
                             capture_output=True)
    assert refused.returncode != 0
    assert files == {path.relative_to(destinations[0]): path.read_bytes()
                     for path in destinations[0].rglob("*") if path.is_file()}


def test_authored_transfer_execution_against_retained_reports(tmp_path: Path) -> None:
    """Use only the two offline engines and the existing PyRORB print budget."""
    raw_directory = os.environ.get("PYROMB_NATIVE_DONOR_DIR")
    if raw_directory is None:
        pytest.skip("Explicit pinned public donor directory not supplied")

    from math import isfinite

    from pyrorb.engine_execution import run_engine_project
    from pyrorb.engine_types import EngineSelection
    from pyrorb.parity_metrics import assess_printed_parity
    from pyrorb.project_json import EmbeddedRun, Project, write_project

    directory = Path(raw_directory)
    donors = load_donors(directory)
    for name, witness in prepare(directory).items():
        case = donors[witness.donor_file][witness.donor_case]
        run = parse_run_bytes(witness.parameter_bytes, witness.model.render().encode("ascii"),
                              witness.storm_bytes).model
        path = tmp_path / f"{name}.json"
        write_project(path, Project(name, "explicit", EmbeddedRun(run)))
        result = run_engine_project(path, selection=EngineSelection.for_engine("python-cmd"))
        assert result.status == "computed_unvalidated", (name, result.diagnostics)
        graphs = [item.discharge_m3_s for item in result.hydrographs]
        flows = [item.flow_m3_s for item in result.diagnostic_flows]
        dt = Decimal("0.25") if "rows" in case else Decimal("0.5")
        if "rows" in case:
            # The diversion report interleaves the first print and recovery diagnostics.
            values = flows + graphs
            if name.startswith("diversion-"):
                values = flows[:2] + graphs[:1] + flows[2:] + graphs[1:]
            rows = [row.split() for row in case["rows"]]
            increments, clock, *columns = zip(*rows, strict=True)
            assert list(map(int, increments)) == list(range(1, len(rows) + 1))
            pairs = zip(values, columns, strict=True)
        elif "series" in case:
            clock = case["native_clock"]
            by_id = {item.print_id: item.discharge_m3_s for item in result.hydrographs}
            by_id.update((item.series_id, item.flow_m3_s) for item in result.diagnostic_flows)
            assert by_id.keys() == case["series"].keys()
            pairs = ((by_id[key], tokens.split()) for key, tokens in case["series"].items())
        elif "hydrographs" in case:
            clock = case["native_clock"]
            assert result.control_order == tuple(case["order"])
            network = {f"p{i}": values for i, values in enumerate(graphs, 1)}
            storage_keys = {"storage_inflow": "s1i", "storage_outflow": "s1o"}
            for item in result.diagnostic_flows:
                network[storage_keys[item.quantity_kind]] = item.flow_m3_s
            assert network.keys() == case["hydrographs"].keys()
            pairs = ((network[key], tokens.split()) for key, tokens in case["hydrographs"].items())
        else:
            # The reservoir donor retains only the outflow and one-based peak increment.
            clock = [dt * i for i in range(1, 50)]
            inlet, outlet = graphs
            assert flows == [outlet, inlet]
            assert outlet.index(max(outlet)) + 1 == case["peak_increment"]
            pairs = [(outlet, case["outflow"].split())]

        assert tuple(map(Decimal, result.physical_time_hours)) == tuple(Decimal(t) - dt for t in clock)
        for index, (discharge, tokens) in enumerate(pairs):
            comparison = assess_printed_parity(discharge, tokens, dt_hours=float(dt))
            assert comparison.within_print_budget, (name, index, comparison)
            assert comparison.predicted_peak_index == comparison.native_peak_index, (name, index)
            delta = abs(comparison.predicted_integral_m3 - comparison.native_integral_m3)
            assert delta <= comparison.integral_rounding_bound_m3, (name, index, delta)

        independent = run_engine_project(path, selection=EngineSelection.for_engine("python"))
        # The historical reader refuses every transfer. Explicitly opt into
        # an ENG6-capable PyRORB build for the 13 current-reader witnesses.
        # This verifies execution, complete identity and time alignment, not
        # equal independent/CMD arithmetic or new native observations.
        if os.environ.get("PYROMB_CURRENT_TRANSFER_ENGINE") == "1":
            assert independent.status == "computed_unvalidated", (name, independent.diagnostics)
            assert independent.physical_time_hours == result.physical_time_hours, name
            assert independent.control_order == result.control_order, name
            assert [(graph.print_id, graph.label) for graph in independent.hydrographs] == [
                (graph.print_id, graph.label) for graph in result.hydrographs
            ], name
            assert [
                (flow.series_id, flow.quantity_kind, flow.control_index_one_based,
                 flow.subarea_id, flow.reach_id, flow.branch_subarea_ids)
                for flow in independent.diagnostic_flows
            ] == [
                (flow.series_id, flow.quantity_kind, flow.control_index_one_based,
                 flow.subarea_id, flow.reach_id, flow.branch_subarea_ids)
                for flow in result.diagnostic_flows
            ], name
            series = [graph.discharge_m3_s for graph in independent.hydrographs]
            series += [flow.flow_m3_s for flow in independent.diagnostic_flows]
            for values in series:
                assert len(values) == len(clock), name
                assert all(isfinite(q) and q >= 0 for q in values), name
        else:
            assert independent.status == "unsupported_feature", (name, independent.diagnostics)
            assert [item.code for item in independent.diagnostics] == ["unsupported_s2_profile"], name
