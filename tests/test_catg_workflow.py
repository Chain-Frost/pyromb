"""Check the optional PyRORB workflow against both the source tree and installed writer."""

import hashlib
import json
import runpy
from decimal import Decimal
from pathlib import Path

import pytest

pytest.importorskip("pyrorb.multi_event", reason="Requires PyRORB with holdout calibration")
EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "catg_workflow.py"


def test_synthetic_fit_holdout_and_design(tmp_path: Path) -> None:
    from pyrorb.integration import parse_run_bytes
    from pyrorb.project_json import load_project

    root = tmp_path / "run"
    runpy.run_path(str(EXAMPLE))["run"](root)
    fit_bytes = (root / "calibration.json").read_bytes()
    fit = json.loads(fit_bytes)
    check = json.loads((root / "validation.json").read_bytes())
    assert check["calibration_sha256"] == hashlib.sha256(fit_bytes).hexdigest()
    assert fit["catchment_sha256"] == check["catchment_sha256"]
    assert fit["forcing_sha256"] != check["forcing_sha256"]
    assert [row["candidate"]["kc"] for row in fit["results"]] == [0.5, 0.75, 1.0]
    best = min(fit["results"], key=lambda row: row["objective_value"])
    (frozen,) = check["results"]
    assert best["candidate"]["kc"] == frozen["candidate"]["kc"] == 0.5
    assert max(best["objective_value"], frozen["objective_value"]) < 1e-6

    flows = []
    for name, area in (("base", Decimal(2)), ("edited", Decimal("2.5"))):
        triplet = parse_run_bytes(*(root.joinpath(f"{name}.{ext}").read_bytes() for ext in ("par", "catg", "stm")))
        assert triplet.model == load_project(root / f"{name}.json").run
        assert triplet.model.catchment.subareas[0].area_km2 == area
        assert triplet.model.parameters.routing[0].kc == Decimal("0.5")
        assert triplet.model.storm.interval_depths_mm == (Decimal("12.6"), Decimal("29.4"))
        result = json.loads((root / f"{name}-result.json").read_bytes())
        assert result["status"] == "computed_unvalidated"
        assert result["effective_selection"]["engine"] == "python-cmd"
        assert list(map(float, result["physical_time_hours"])) == [i / 2 for i in range(25)]
        (outlet,) = result["hydrographs"]
        assert outlet["print_id"] == "print_1"
        flows.append(outlet["discharge_m3_s"])
    assert max(flows[0]) == pytest.approx(16.574074)
    assert flows[1] == pytest.approx([q * 1.25 for q in flows[0]])


def test_workflow_refuses_existing_directory(tmp_path: Path) -> None:
    original = tmp_path / "base.catg"
    original.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        runpy.run_path(str(EXAMPLE))["run"](tmp_path)
    assert original.read_bytes() == b"existing"
    assert list(tmp_path.iterdir()) == [original]
