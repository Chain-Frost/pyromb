"""Measure direct PyRomb construction, validation and file export on synthetic networks."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import platform
import tempfile
import tracemalloc
from decimal import Decimal
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import pyromb
from pyromb import CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea

_DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def build(shape: str, size: int, graphical: bool) -> CatgModel:
    """Use the same odd reach count for a serial path and a binary drainage tree."""
    if shape not in ("chain", "tree") or size < 1 or size % 2 == 0:
        raise ValueError("Use chain or tree and a positive odd number of reaches")
    if graphical and size >= len(_DIGITS) ** 2:
        raise ValueError("Two-character GE 6.45 labels allow up to 1295 reaches in this generator")

    nodes: list[CatgNode] = []
    reaches: list[CatgReach] = []
    sources: list[CatgSubarea] = []
    ops: list[CatgOperation] = []
    zero, one = Decimal(0), Decimal(1)

    def node(x: float, y: float) -> CatgNode:
        i = len(nodes)
        label = _DIGITS[i // 36] + _DIGITS[i % 36] if graphical else ""
        point = CatgNode(f"n{i}", label, x, y, outlet=i == 0)
        nodes.append(point)
        return point

    def route(start: CatgNode, end: CatgNode, source: bool) -> None:
        key = f"R{len(reaches)}"
        assert start.x is not None and start.y is not None and end.x is not None and end.y is not None
        reaches.append(CatgReach(key, key, start.identifier, end.identifier, one, zero,
                                 (start.x + end.x) / 2, (start.y + end.y) / 2))
        if source:
            area = CatgSubarea(f"A{len(sources)}", start.identifier, one, zero)
            sources.append(area)
            ops.append(CatgOperation(1, start.identifier, key, area.identifier))
        else:
            ops.append(CatgOperation(5, start.identifier, key))

    def branch(end: CatgNode, first: int, stop: int, depth: int) -> None:
        start = node(-depth, (first + stop) / 2)
        if stop - first > 1:
            middle = (first + stop) // 2
            branch(start, first, middle, depth + 1)
            ops.append(CatgOperation(3, start.identifier))
            branch(start, middle, stop, depth + 1)
            ops.append(CatgOperation(4, start.identifier))
        route(start, end, stop - first == 1)

    leaves = (size + 1) // 2 if shape == "tree" else 1
    outlet = node(0, leaves / 2)
    if shape == "tree":
        branch(outlet, 0, leaves, 1)
    else:
        start = node(-size, 0)
        for i in range(size):
            end = node(i + 1 - size, 0) if i + 1 < size else outlet
            route(start, end, i == 0)
            start = end
    ops.append(CatgOperation(7, outlet.identifier, physical_print="Outlet"))
    return CatgModel(f"Synthetic {shape} {size}", CatgProfile.GE_645 if graphical else CatgProfile.GE_002,
                     nodes=tuple(nodes), reaches=tuple(reaches), subareas=tuple(sources), operations=tuple(ops))


def _sample(shape: str, size: int, graphical: bool, path: Path) -> tuple[CatgModel, tuple[float, float, float]]:
    start = perf_counter_ns()
    model = build(shape, size, graphical)
    built = perf_counter_ns()
    errors = model.validate()
    checked = perf_counter_ns()
    if errors:
        raise ValueError(errors)
    model.export(path)
    written = perf_counter_ns()
    return model, ((built - start) / 1e6, (checked - built) / 1e6, (written - checked) / 1e6)


def benchmark(shape: str, size: int, graphical: bool, repeats: int) -> dict[str, object]:
    """Warm once, time untraced calls, then measure peak traced allocation separately."""
    if repeats < 1:
        raise ValueError("At least one timed run is required")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        warm, _ = _sample(shape, size, graphical, root / "warm.catg")
        preview = warm.preview()
        output, = preview.outputs
        expected_sources = 1 if shape == "chain" else (size + 1) // 2
        if (len(output.source_ids) != expected_sources or len(output.reach_ids) != size
                or output.source_ids != tuple(a.identifier for a in warm.subareas)
                or output.reach_ids != tuple(r.identifier for r in warm.reaches)):
            raise ValueError("Unexpected source or reach membership at the outlet")
        expected = warm.render().encode("ascii")
        if (root / "warm.catg").read_bytes() != expected:
            raise ValueError("Exported bytes differ from render()")
        del warm, preview, output

        samples = []
        for i in range(repeats):
            gc.collect()
            path = root / f"{i}.catg"
            model, elapsed = _sample(shape, size, graphical, path)
            if path.read_bytes() != expected:
                raise ValueError("Timed output differs from warm-up")
            samples.append(elapsed)
            del model
        gc.collect()
        tracemalloc.start()
        try:
            _sample(shape, size, graphical, root / "memory.catg")
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        if (root / "memory.catg").read_bytes() != expected:
            raise ValueError("Traced output differs from warm-up")
        return {
            "shape": shape, "reaches": size, "sources": expected_sources,
            "bytes": len(expected), "sha256": hashlib.sha256(expected).hexdigest(),
            "traced_peak_bytes": peak, "samples_ms": samples,
            "median_ms": dict(zip(("build", "validate", "export"), map(median, zip(*samples)), strict=True)),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[63, 255, 1023], help="odd reach counts")
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--graphical", action="store_true", help="use GE 6.45 instead of GE 002")
    args = parser.parse_args()
    print(json.dumps({
        "python": platform.python_version(), "platform": platform.platform(), "pyromb": pyromb.__file__,
        "profile": "GE 6.45" if args.graphical else "GE 002", "repeats": args.repeats,
        "sample_columns": ["build", "validate", "export"],
        "cases": [benchmark(shape, size, args.graphical, args.repeats)
                  for size in args.sizes for shape in ("chain", "tree")],
    }, indent=2))


if __name__ == "__main__":
    main()
