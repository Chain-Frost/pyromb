"""Export bounded headless CATG witnesses or graphical editor acquisition seeds."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, replace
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


def export_witnesses(destination: Path, *, graphical: bool = False) -> Path:
    """Write deterministic CATGs and identity/hash manifest; never overwrite."""
    models = graphical_models() if graphical else witness_models()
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
        json.dump({"profile": "RORB_GE 6.52 T F" if graphical else "RORB_GE 002",
                   "native_execution": "not_run", "witnesses": entries},
                  stream, indent=2, sort_keys=True)
        stream.write("\n")
    return manifest


def _editor_cases() -> dict[str, CatgModel]:
    """Cover the missing GE storage layouts with the existing typed operands."""
    witnesses = witness_models()
    cases = {
        name: witnesses[name]
        for name in (
            "parametric", "tabulated", "tabulated_initial", "free_weir",
            "multiple_outlets", "formula_outlets", "mixed_network",
        )
    }
    # Exact public computational operands already exercised in PyRORB
    # #374/#384/#393. These are editor acquisition targets, not new wet cases.
    signed = ElevationStorageTable(((D(50), D(-10000)), (D(51), D(0)), (D(60), D(3000000))))
    formula = ElevationStorageFormula(D(3780), D("2.3"), D(65))
    specs = (
        ("parametric_hs_table", CatgStorage(
            "s", "Parametric H-S table", ParametricDischarge(D(4), D(1)),
            signed, VolumeDrawdown(D(10000)), "Synthetic datum")),
        ("parametric_hs_formula", CatgStorage(
            "s", "Power elevation", ParametricDischarge(D(4), D("0.8")),
            formula, datum="Synthetic datum")),
        ("tabulated_hs_formula", CatgStorage(
            "s", "Table power elevation", TabulatedDischarge(
                ((D(0), D(0)), (D(12000), D(3)), (D(200000), D(60)))),
            formula, datum="Synthetic datum")),
        ("free_weir_hs_formula", CatgStorage(
            "s", "Weir formula", FreeWeirDischarge((WeirOutlet(D(100), D(6)),), D("1.7")),
            ElevationStorageFormula(D(5100), D("1.75"), D("98.4")),
            InitialElevation(D("99.15")), "Synthetic datum")),
    )
    cases.update({name: _single(name, storage, 16) for name, storage in specs})
    return cases


def _editor_seed(target: CatgModel, *, title: str) -> CatgModel:
    """Use the ordinary 6.45 writer for an editing-only scaffold.

    Temporary S1/S2 reaches reserve the exact intended storage endpoints
    and must be replaced in the editor, not routed as part of a storage model.
    """
    layout = {
        "alpha": ("A", 0, 0), "beta": ("B", 4, 4),
        "inlet": ("I", 2, 0), "join": ("J", 4, 0),
        "after": ("D", 6, 0), "end": ("O", 8, 0),
    }
    nodes = tuple(
        replace(node, display_name=layout[node.identifier][0],
                x=layout[node.identifier][1], y=layout[node.identifier][2])
        for node in target.nodes
    )

    def midpoint(upstream: str, downstream: str) -> tuple[float, float]:
        _, x0, y0 = layout[upstream]
        _, x1, y1 = layout[downstream]
        return (x0 + x1) / 2, (y0 + y1) / 2

    reaches: list[CatgReach] = []
    for reach in target.reaches:
        x, y = midpoint(reach.upstream, reach.downstream)
        reaches.append(replace(reach, x=x, y=y))
    operations: list[CatgOperation] = []
    slot = 0
    for operation in target.operations:
        if operation.storage is None:
            operations.append(operation)
            continue
        slot += 1
        downstream = operation.storage_outlet_id
        if downstream is None:
            raise ValueError("Editor witness requires distinct storage endpoints")
        upstream = operation.node_id
        x, y = midpoint(upstream, downstream)
        identifier = f"editor-slot-{slot}"
        reaches.append(CatgReach(identifier, f"S{slot}", upstream, downstream,
                                 D(1), D(0), x, y))
        operations.append(CatgOperation(5, upstream, reach_id=identifier))
    return target.derive(title=title, profile=CatgProfile.GE_645, nodes=nodes,
                         reaches=tuple(reaches), operations=tuple(operations))


def graphical_models() -> dict[str, CatgModel]:
    """Place the fixed-storage controls directly on the editor witness geometry."""
    models: dict[str, CatgModel] = {}
    for case, target in _editor_cases().items():
        seed = _editor_seed(target, title=target.title)
        operations = target.operations
        if case == "tabulated_hs_formula":
            # The original requested label was too long. Explicitly select
            # the observed 20-character editor spelling for this witness.
            op = operations[1]
            if op.storage is None:
                raise ValueError("Missing tabulated storage")
            operations = (operations[0], replace(op, storage=replace(op.storage, name="Table power elevatio")),
                          *operations[2:])
        models[case] = target.derive(
            profile=CatgProfile.GE_652_TF, nodes=seed.nodes, operations=operations,
            reaches=seed.reaches[:len(target.reaches)],
        )
    return models


def export_editor_seeds(destination: Path) -> Path:
    """Export two geometry seeds and eleven bounded native edit specifications."""
    cases = _editor_cases()
    seeds = {
        "single": _editor_seed(cases["parametric"], title="Storage editor seed single"),
        "branched": _editor_seed(cases["mixed_network"], title="Storage editor seed branched"),
    }
    previews = {name: seed.preview() for name, seed in seeds.items()}
    plans: list[dict[str, object]] = []
    for name, target in cases.items():
        target_preview = target.preview()
        seed_key = "branched" if name == "mixed_network" else "single"
        seed = seeds[seed_key]
        preview = previews[seed_key]
        node_ordinals = dict(preview.node_ordinals)
        reach_ordinals = dict(preview.reach_ordinals)
        node_names = {node.identifier: node.display_name for node in seed.nodes}
        edits = []
        for binding in target_preview.storages:
            operation = target.operations[binding.control_ordinal - 1]
            storage, downstream = operation.storage, binding.outlet_node_id
            if storage is None or downstream is None:
                raise ValueError("Editor witness lost its typed storage binding")
            slot_id = f"editor-slot-{binding.ordinal}"
            slot = next(reach for reach in seed.reaches if reach.identifier == slot_id)
            if (slot.upstream, slot.downstream) != (binding.node_id, downstream):
                raise ValueError("Editor seed and target storage endpoints disagree")
            edits.append({
                "storage_id": storage.identifier,
                "storage_name": storage.name,
                "computational_storage_ordinal": binding.ordinal,
                "control_ordinal": binding.control_ordinal,
                "code": binding.code,
                "seed_reach_id": slot_id,
                "seed_reach_name": slot.display_name,
                "seed_reach_ordinal": reach_ordinals[slot_id],
                "inlet_node_id": binding.node_id,
                "outlet_node_id": downstream,
                "inlet_display_name": node_names[binding.node_id],
                "outlet_display_name": node_names[downstream],
                "seed_inlet_node_ordinal": node_ordinals[binding.node_id],
                "seed_outlet_node_ordinal": node_ordinals[downstream],
                "discharge_flag": storage.discharge_flag,
                "elevation_flag": storage.elevation_flag,
                "initial_operand": str(storage.initial_operand),
                "datum": storage.datum,
                "expected_operand_records": list(storage.records()),
            })
        plans.append({
            "case": name,
            "seed": seed_key,
            "intended_codes": [op.code for op in target.operations],
            "intended_reach_lengths_km": [
                str(c.length_km) for c in target_preview.controls if c.length_km is not None
            ],
            "storage_edits": edits,
            "native_editor_status": "not_run",
        })

    destination.mkdir(parents=True, exist_ok=True)
    paths = {name: destination / f"seed_{name}.catg" for name in seeds}
    manifest = destination / "editor_manifest.json"
    for path in (*paths.values(), manifest):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    seed_records: list[dict[str, object]] = []
    for name, seed in seeds.items():
        path = seed.export(paths[name])
        preview = previews[name]
        seed_records.append({
            "id": name,
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "codes": [op.code for op in seed.operations],
            "reach_lengths_km": [str(r.length_km) for r in preview.reaches],
            "node_ordinals": dict(preview.node_ordinals),
            "reach_ordinals": dict(preview.reach_ordinals),
        })
    with manifest.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({
            "purpose": "editor_geometry_seed_only",
            "seed_profile": "RORB_GE 6.45",
            "target_profile": "RORB_GE 6.52 T/F",
            "native_execution": "not_run",
            "seeds": seed_records,
            "cases": plans,
            "instructions": (
                "Open a fresh copy of the named seed for each case; replace each S1/S2 "
                "temporary reach with the specified directed storage, not an additional reach. "
                "The temporary 1 km reaches are schematic acquisition aids, not hydraulic inputs. "
                "Do not run the seed or treat it as storage acceptance. Record actual native "
                "ordinals, fields, continuation rows, annotations, input echoes, and output order. "
                "Retain native save and reopen/resave bytes and any rejected or rewritten operands."
            ),
        }, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return manifest


def main() -> None:
    """Generate the selected witness set in a non-clobbering directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    kind = parser.add_mutually_exclusive_group()
    kind.add_argument("--graphical", action="store_true", help="Export the directed GE 6.52 storage witnesses")
    kind.add_argument("--editor-seeds", action="store_true", help="Export geometry and target specifications")
    args = parser.parse_args()
    print(export_editor_seeds(args.destination) if args.editor_seeds
          else export_witnesses(args.destination, graphical=args.graphical))


if __name__ == "__main__":
    main()
