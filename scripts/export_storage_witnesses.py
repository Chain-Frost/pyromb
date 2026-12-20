"""Export bounded synthetic headless CATG witnesses for ROMB1-I."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from pyromb.models.catg import CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea
from pyromb.models.storage import (
    CatgStorage,
    CombinedDischarge,
    ElevationStorageFormula,
    ElevationStorageTable,
    FreeWeirDischarge,
    InitialElevation,
    ParametricDischarge,
    PipeGroup,
    TabulatedDischarge,
    VolumeDrawdown,
    WeirOutlet,
)

D = Decimal


def _single(title: str, storage: CatgStorage, code: int) -> CatgModel:
    return CatgModel(
        title, CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "end") for n in ("alpha", "inlet", "after", "end")),
        reaches=(CatgReach("r1", "r1", "alpha", "inlet", D(1), D(0)),
                 CatgReach("r2", "r2", "after", "end", D("0.5"), D(0))),
        subareas=(CatgSubarea("a", "alpha", D(1), D(0)),),
        operations=(
            CatgOperation(1, "alpha", "r1", "a"),
            CatgOperation(code, "inlet", storage=storage, storage_outlet_id="after"),
            CatgOperation(5, "after", "r2"), CatgOperation(7, "end", physical_print="Outlet"),
        ),
    )


def witness_models() -> dict[str, CatgModel]:
    """Construct synthetic witnesses without native input files or executables."""
    parametric = ParametricDischarge(D("2.25"), D("0.8"))
    tabulated = TabulatedDischarge(((D(0), D(0)), (D(72000), D(20)), (D(720000), D(250))))
    level = ElevationStorageTable(((D(99), D(0)), (D(100), D(5000)), (D(110), D(55000))))
    signed = ElevationStorageTable(((D(50), D(-10000)), (D(51), D(0)), (D(60), D(3000000))))
    weir = FreeWeirDischarge((WeirOutlet(D(101), D(4)),), D("1.7"))
    multiple_weirs = FreeWeirDischarge((*weir.weirs, WeirOutlet(D("101.5"), D(3))), weir.coefficient)
    pipe = PipeGroup(D(30), D("0.5"), D(100), 1, D(1))
    pipe2 = PipeGroup(D(18), D("1.5"), D("100.35"), 2, D("0.75"))
    combined = CombinedDischarge(weir, (pipe,), D("0.5"), D("0.2"))
    multiple = CombinedDischarge(multiple_weirs, (pipe, pipe2), D("0.5"), D("0.2"))
    specs = (
        ("parametric", CatgStorage("s", "Parametric", parametric), 6),
        ("parametric_drawdown", CatgStorage("s", "Parametric deficit", parametric,
                                             initial=VolumeDrawdown(D(99))), 16),
        ("tabulated", CatgStorage("s", "Tabulated", tabulated), 16),
        ("tabulated_initial", CatgStorage("s", "Tabulated level", tabulated, signed,
                                            InitialElevation(D("50.5")), "Synthetic datum"), 16),
        ("free_weir", CatgStorage("s", "Free weir", weir, level, datum="Synthetic datum"), 6),
        ("combined", CatgStorage("s", "Combined outlets", combined, level, datum="Synthetic datum"), 16),
        ("multiple_outlets", CatgStorage("s", "Multiple outlets", multiple, level,
                                           InitialElevation(D("99.5")), "Synthetic datum"), 16),
        ("formula_outlets", CatgStorage("s", "Formula outlets", combined,
                                          ElevationStorageFormula(D(4600), D("1.35"), D("98.75")),
                                          InitialElevation(D("99.15")), "Synthetic datum"), 16),
    )
    models = {name: _single(name, storage, code) for name, storage, code in specs}
    models["mixed_network"] = CatgModel(
        "Mixed storage network", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "end") for n in
                    ("alpha", "beta", "inlet", "join", "after", "end")),
        reaches=(CatgReach("r1", "r1", "alpha", "inlet", D(1), D(0)),
                 CatgReach("r2", "r2", "beta", "join", D(1), D(0)),
                 CatgReach("r3", "r3", "after", "end", D(1), D(0))),
        subareas=(CatgSubarea("a", "alpha", D(1), D(0)), CatgSubarea("b", "beta", D(1), D(0))),
        operations=(
            CatgOperation(1, "alpha", "r1", "a"),
            CatgOperation(16, "inlet", storage=CatgStorage("s1", "First basin", parametric),
                          storage_outlet_id="join"),
            CatgOperation(3, "join"), CatgOperation(1, "beta", "r2", "b"),
            CatgOperation(4, "join"),
            CatgOperation(6, "join", storage=CatgStorage("s2", "Second basin", tabulated),
                          storage_outlet_id="after"),
            CatgOperation(5, "after", "r3"), CatgOperation(7, "end", physical_print="Outlet"),
        ),
    )
    return models


def export_witnesses(destination: Path) -> Path:
    """Write deterministic CATGs and identity/hash manifest; never overwrite."""
    models = witness_models()
    previews = {name: model.preview() for name, model in models.items()}
    destination.mkdir(parents=True, exist_ok=True)
    manifest = destination / "manifest.json"
    paths = {name: destination / f"{name}.catg" for name in models}
    for path in (*paths.values(), manifest):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    entries: list[dict[str, object]] = []
    for name, model in models.items():
        path = model.export(paths[name])
        entries.append({
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "codes": [op.code for op in model.operations],
            "storage_bindings": [asdict(binding) for binding in previews[name].storages],
            "storage_operands": [
                {"id": op.storage.identifier, "discharge_flag": op.storage.discharge_flag,
                 "elevation_flag": op.storage.elevation_flag, "initial_operand": str(op.storage.initial_operand)}
                for op in model.operations if op.storage is not None
            ],
        })
    with manifest.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"profile": "RORB_GE 002", "native_execution": "not_run", "witnesses": entries},
                  stream, indent=2, sort_keys=True)
        stream.write("\n")
    return manifest


def main() -> None:
    """Generate witnesses in a caller-selected, non-clobbering directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(export_witnesses(args.destination))


if __name__ == "__main__":
    main()
