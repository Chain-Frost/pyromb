"""Qualification-only readback against exact retained public native input witnesses."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("pyrorb.integration")
from pyrorb.integration import parse_run_bytes
from pyrorb.rorb_codec import original_bytes
from pyrorb.rorb_model import from_json, to_json
from pyromb import CatgPrescribedAsset

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from export_transfer_witnesses import prepare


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
