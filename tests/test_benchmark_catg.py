"""Check workload construction and benchmark accounting without timing thresholds."""

import hashlib
import json
import runpy
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "benchmark_catg.py"
build = runpy.run_path(str(SCRIPT))["build"]


@pytest.mark.parametrize("graphical", [False, True])
@pytest.mark.parametrize(("shape", "codes", "source_count"), [
    ("chain", [1, 5, 5, 5, 5, 7], 1),
    ("tree", [1, 3, 1, 3, 1, 4, 5, 4, 5, 7], 3),
])
def test_network(shape: str, codes: list[int], source_count: int, graphical: bool) -> None:
    model = build(shape, 5, graphical)
    preview = model.preview()
    assert [op.code for op in preview.controls] == codes
    assert len(model.nodes) == 6
    assert len(model.reaches) == 5
    assert len(preview.nodes) == (6 if graphical else 0)
    assert len(preview.sources) == source_count
    assert sum(area.area_km2 for area in preview.sources) == source_count


def test_report(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--sizes", "3", "--repeats", "2"])
    runpy.run_path(str(SCRIPT), run_name="__main__")
    result = json.loads(capsys.readouterr().out)
    assert result["sample_columns"] == ["build", "validate", "export"]
    assert [row["shape"] for row in result["cases"]] == ["chain", "tree"]
    for row in result["cases"]:
        expected = build(row["shape"], 3, False).render().encode("ascii")
        assert row["bytes"] == len(expected)
        assert row["sha256"] == hashlib.sha256(expected).hexdigest()
        assert row["traced_peak_bytes"] > 0
        assert len(row["samples_ms"]) == 2
        for column, key in enumerate(result["sample_columns"]):
            a, b = (sample[column] for sample in row["samples_ms"])
            assert row["median_ms"][key] == (a + b) / 2


@pytest.mark.parametrize("size", [-1, 0, 4, 1297])
def test_invalid_size(size: int) -> None:
    with pytest.raises(ValueError):
        build("tree", size, True)
