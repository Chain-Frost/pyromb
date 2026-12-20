"""Prepare GE 6.45 editor seeds or authored GE 6.52 station witnesses.

No native binary or consumer dependency is required. Seeds are not the proposed
edited GE6.52 files; actual editor saves supply the version-specific evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, replace
from decimal import Decimal
from pathlib import Path

from pyromb import CatgImperviousTable, CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea

D = Decimal


def station_seed(*, mixed_fi: bool = False) -> CatgModel:
    """Three distinct physical prints with a pending branch and four sources."""
    nodes = (
        CatgNode("a", "A", 0, 2),
        CatgNode("upper", "U", 1, 2),
        CatgNode("join", "J", 4, 1),
        CatgNode("b", "B", 0, 0),
        CatgNode("c", "C", 1, 0),
        CatgNode("lower", "L", 2, 0),
        CatgNode("out", "O", 5, 1, True),
    )
    reaches = tuple(
        CatgReach(identifier, identifier.upper(), start, finish, D(length), D(0), x, y)
        for identifier, start, finish, length, x, y in (
            ("r1", "a", "upper", 2, 0.5, 2),
            ("r2", "upper", "join", 7, 2.5, 1.5),
            ("r3", "b", "c", 3, 0.5, 0),
            ("r4", "c", "lower", 4, 1.5, 0),
            ("r5", "lower", "join", 5, 3, 0.5),
            ("r6", "join", "out", 6, 4.5, 1),
        )
    )
    fractions = (D(0), D("0.25"), D("0.1"), D(0)) if mixed_fi else (D(0),) * 4
    # Deliberately reverse element order; only computational source order
    # determines the emitted table and native source ordinal.
    sources = tuple(
        CatgSubarea(identifier, node, D(area), fraction)
        for (identifier, node, area), fraction in zip(
            (("alpha", "a", 3), ("beta", "b", 5), ("gamma", "c", 7), ("delta", "join", 11)),
            fractions, strict=True,
        )
    )
    return CatgModel(
        "Synthetic mixed FI stations" if mixed_fi else "Synthetic station selections",
        CatgProfile.GE_645,
        nodes=nodes, reaches=reaches, subareas=sources[::-1],
        operations=(
            CatgOperation(1, "a", "r1", "alpha"),
            CatgOperation(7, "upper", physical_print="U", output_id="upper-gauge"),
            CatgOperation(5, "upper", "r2"), CatgOperation(3, "join"),
            CatgOperation(1, "b", "r3", "beta"),
            CatgOperation(2, "c", "r4", "gamma"),
            CatgOperation(7, "lower", physical_print="L", output_id="lower-gauge"),
            CatgOperation(5, "lower", "r5"), CatgOperation(4, "join"),
            CatgOperation(2, "join", "r6", "delta"),
            CatgOperation(7, "out", physical_print="O", output_id="outlet"),
        ),
        impervious_table=CatgImperviousTable.PER_SOURCE if mixed_fi else CatgImperviousTable.NONE,
    )


def editor_seed_models() -> dict[str, CatgModel]:
    """Seeds use only the already admitted ordinary explicit GE6.45 writer."""
    pervious = station_seed()
    return {
        "gauges_pervious": pervious,
        "gauges_mixed_fi": station_seed(mixed_fi=True),
        "raw_and_unprinted": pervious.derive(
            title="Synthetic raw and terminal selections",
            operations=tuple(op for op in pervious.operations if op.output_id != "lower-gauge"),
        ),
    }


def editor_cases() -> tuple[dict[str, object], ...]:
    """Finite editor-only changes; all cases preserve the physical graph."""
    all_stations = {"upper-gauge": "7.1", "lower-gauge": "7.1", "outlet": "7.1"}
    design_stations = {"upper-gauge": "7.2", "lower-gauge": "7.2", "outlet": 7}
    local_isa = (
        {"boundary": "upper-gauge", "sources": ["alpha"], "reaches": ["r1"]},
        {"boundary": "lower-gauge", "sources": ["beta", "gamma"], "reaches": ["r3", "r4"]},
        {"boundary": "outlet", "sources": ["delta"], "reaches": ["r2", "r5", "r6"]},
    )
    return (
        {
            "id": "actual_three", "seed": "gauges_pervious.catg",
            "change": "Select actual at U, L and O; preserve physical graph and source areas.",
            "expected_station_controls": all_stations, "expected_local_isa": local_isa,
            "capture": "Capture native header, node flags, attached labels and absence of following 7.1 records.",
        },
        {
            "id": "actual_to_design", "seed": "gauges_pervious.catg",
            "after": "actual_three",
            "change": "On a separate copy of the accepted actual save, deliberately "
                       "select dummy at U/L and ordinary at O.",
            "expected_station_controls": design_stations,
            "native_labels": {"upper-gauge": "Upper Gauge", "lower-gauge": "Lower Gauge", "outlet": "Outlet"},
            "expected_local_isa": local_isa,
            "capture": "Capture native control and graphical labels independently; "
                       "no parameter or observation adoption.",
        },
        {
            "id": "mixed_fi_stations", "seed": "gauges_mixed_fi.catg",
            "change": "Select dummy U/L and ordinary O without changing the four FI "
                       "values; preserve refusal if unavailable.",
            "expected_station_controls": design_stations,
            "expected_local_isa": local_isa,
            "capture": "Capture actual impervious table flag, fractions, graphical "
                       "source fields and any native limitation.",
        },
        {
            "id": "raw_source_selection", "seed": "raw_and_unprinted.catg",
            "change": "Request raw rainfall-excess CSV for sources A and C only, retaining ordinary U and O.",
            "expected_raw_source_ids": ["alpha", "gamma"],
            "expected_station_controls": {"upper-gauge": 7, "outlet": 7},
            "capture": "Capture source excess flags and ordinary print flags "
                       "independently; retain original source order.",
        },
        {
            "id": "unprinted_terminal", "seed": "raw_and_unprinted.catg",
            "change": "Remove the ordinary print at O only; retain U, all sources, R6 and the physical outlet.",
            "expected_station_controls": {"upper-gauge": 7},
            "unprinted_outlet_node": "out",
            "capture": "Capture native terminal excess field and preserved routing; "
                       "do not invent flag 7 or a terminal print.",
        },
    )


def station_models() -> dict[str, CatgModel]:
    """Author the three GE 6.52 T F station layouts in editor branch order."""
    seed = station_seed()
    ops = seed.operations
    editor_order = (*ops[4:8], ops[3], *ops[:3], *ops[8:])
    actual = seed.derive(
        profile=CatgProfile.GE_652_TF,
        operations=tuple(replace(op, code="7.1", physical_print="") if op.output_id else op for op in editor_order),
    )
    design = actual.convert_actual_stations_for_design(
        {"upper-gauge": "Upper Gauge", "lower-gauge": "Lower Gauge", "outlet": "Outlet"}
    )
    mixed = station_seed(mixed_fi=True)
    return {
        "actual_three": actual,
        "actual_to_design": design,
        "mixed_fi_stations": design.derive(
            title=mixed.title, subareas=mixed.subareas, impervious_table=mixed.impervious_table,
        ),
    }


def export_editor_seeds(destination: Path, *, stations: bool = False) -> Path:
    """Exclusively create a fresh directory with deterministic CATGs and manifest."""
    models = station_models() if stations else editor_seed_models()
    previews = {name: model.preview() for name, model in models.items()}
    payloads = {name: model.render().encode("ascii") for name, model in models.items()}
    destination.mkdir(parents=True, exist_ok=False)
    entries = []
    for name, model in models.items():
        path = destination / f"{name}.catg"
        with path.open("xb") as stream:
            stream.write(payloads[name])
        preview = previews[name]
        entries.append({
            "file": path.name,
            "sha256": hashlib.sha256(payloads[name]).hexdigest(),
            "codes": [op.code for op in model.operations],
            "nodes": dict(preview.node_ordinals),
            "reaches": dict(preview.reach_ordinals),
            "sources": [
                {"id": area.identifier, "node": area.node_id, "ordinal": ordinal,
                 "area_km2": str(area.area_km2), "fi": str(area.impervious_fraction)}
                for ordinal, area in enumerate(preview.sources, 1)
            ],
            "outputs": [asdict(output) for output in preview.outputs],
        })
        if stations:
            entries[-1]["local_isa"] = [asdict(area) for area in preview.interstation_areas]
    manifest = destination / "editor_manifest.json"
    with manifest.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({
            "seed_profile": "RORB_GE 6.52 T F, natural stations" if stations
                            else "RORB_GE 6.45 T F, explicit ordinary natural reaches",
            "native_execution": "not_run",
            "purpose": "Authored station qualification" if stations
                            else "Editor-only evidence seeds, not authored advanced-profile acceptance",
            "seeds": entries,
            **({} if stations else {"cases": editor_cases()}),
        }, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new directory, must not already exist")
    parser.add_argument("--stations", action="store_true", help="author GE 6.52 station models directly")
    args = parser.parse_args(argv)
    print(export_editor_seeds(args.destination, stations=args.stations))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
