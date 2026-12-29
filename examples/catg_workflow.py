"""Author two CATGs, fit a synthetic event, check a holdout and route one design storm."""

from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path

from pyrorb.arr_patterns import parse_pattern_csv
from pyrorb.arr_storm import storm_from_bom
from pyrorb.calibration import Target, axis
from pyrorb.engine_execution import run_engine_project
from pyrorb.engine_types import EngineSelection
from pyrorb.integration import parse_run_bytes
from pyrorb.multi_event import Candidate, Event, EventLoss, search, validate
from pyrorb.project_json import EmbeddedRun, Project, write_project
from pyrorb.rorb_codec import original_bytes, serialize_cmd_par, serialize_direct_design_stm, write_new
from pyrorb.rorb_model import DirectDepthStorm, LossValue, ParameterSet, RoutingValue

from pyromb import CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea

try:
    from pyrorb.bom_ifd import parse_bom_ifd_csv
except ModuleNotFoundError as exc:
    if exc.name != "pyrorb.bom_ifd":
        raise
    # Current PyRORB delegates BoM parsing to Ryan Hydrology.
    from ryan_hydrology.bom_ifd import parse_bom_ifd_csv

D = Decimal
ENGINE = EngineSelection.for_engine("python-cmd")


def catchment() -> CatgModel:
    """Build a single pervious source draining to one named outlet."""
    return CatgModel(
        "Synthetic catchment",
        CatgProfile.GE_645,
        nodes=(CatgNode("top", "A", 0, 0), CatgNode("end", "B", 3, 0, outlet=True)),
        reaches=(CatgReach("river", "R1", "top", "end", D("3"), D(0), 1.5, 0),),
        subareas=(CatgSubarea("basin", "top", D("2"), D(0)),),
        operations=(CatgOperation.start("top", "river", "basin"), CatgOperation.print_at("end", "Outlet")),
    )


def prepare_design(root: Path) -> DirectDepthStorm:
    """Combine one synthetic IFD cell with one explicit point pattern."""
    ifd = b"""IFD Design Rainfall Depth (mm)
Issued:,1 January 2026
Location Label:,SYNTHETIC ONLY
Requested coordinate:,Latitude,-30,Longitude,150
Nearest grid cell:,Latitude,30 (S),Longitude,150 (E)

,,Annual Exceedance Probability (AEP)
Duration,Duration in min,1%
1 hour,60,42
"""
    increments = b"EventID,Duration,TimeStep,Region,AEP,Increments\n0001,60,30,Example,rare,30,70\n"
    write_new(root / "synthetic-ifd.csv", ifd)
    write_new(root / "synthetic-pattern.csv", increments)
    source = parse_bom_ifd_csv(ifd)
    patterns = parse_pattern_csv(increments, kind="point")
    (pattern,) = patterns.patterns
    gross = storm_from_bom(source, source.probability("1%"), patterns, pattern)
    return DirectDepthStorm("Synthetic design", D(gross.timestep_min) / 60, 24, gross.increments_mm)


def project(root: Path, name: str, catg: Path, storm: DirectDepthStorm, kc: float) -> Path:
    """Read back the exported triplet and embed its effective inputs in a portable project."""
    parameters = ParameterSet(
        catg.name,
        f"{name}.stm",
        lumped_kc=True,
        verbosity=3,
        loss_model=1,
        num_isa=1,
        num_bursts=1,
        routing=(RoutingValue(1, D(str(kc)), D(1)),),
        losses=(LossValue(1, 1, D(1), D("0.1")),),
    )
    par = serialize_cmd_par(parameters)
    stm = serialize_direct_design_stm(storm)
    write_new(root / f"{name}.par", par)
    write_new(root / parameters.storm_reference, stm)
    raw = catg.read_bytes()
    parsed = parse_run_bytes(par, raw, stm)
    if original_bytes(parsed.catchment) != raw or parsed.model.storm.interval_depths_mm != storm.interval_depths_mm:
        raise ValueError("CATG bytes or storm increments changed on import")
    path = root / f"{name}.json"
    write_project(path, Project(name, "explicit", EmbeddedRun(parsed.model), engine=ENGINE))
    return path


def calibrate(root: Path, base: Path) -> Candidate:
    """Select Kc on one synthetic hydrograph and freeze it before scoring the second."""
    hours = axis(0, 2.5, step=0.5)
    fit_storm = DirectDepthStorm("Training", D("0.5"), 5, (D(12), D(8)))
    check_storm = DirectDepthStorm("Holdout", D("0.5"), 5, (D(12), D(18)))
    # Independent linear-reservoir control values, rounded to six decimal places.
    fit_target = Target("training", "print_1", hours, (0, 4.055556, 8.351852, 5.728395, 1.909465, 0.636488))
    check_target = Target("holdout", "print_1", hours, (0, 4.055556, 12.055556, 10.666667, 3.555556, 1.185185))
    fit_event = Event(project(root, "training", base, fit_storm, 1.0), fit_target, 1.0)
    trials = tuple(Candidate(f"kc-{kc}", kc, 1.0, (EventLoss("training", 1, 0.1),)) for kc in (0.5, 0.75, 1.0))
    fit = search((fit_event,), trials, objective="rmse_m3_s", budget=len(trials))
    write_new(root / "calibration.json", fit.to_json().encode())
    ranked = fit.ranked()
    if len(ranked) != len(trials) or ranked[0].objective_value == ranked[1].objective_value:
        raise ValueError("Expected all trials to succeed and a unique lowest RMSE")
    best = ranked[0].candidate
    check_event = Event(project(root, "holdout", base, check_storm, best.kc), check_target, 1.0)
    check = validate(fit, best.candidate_id, (check_event,), (EventLoss("holdout", 1, 0.1),))
    write_new(root / "validation.json", check.to_json().encode())
    checked = check.selected(best.candidate_id)
    print(f"Kc {best.kc}, training RMSE {ranked[0].objective_value}, holdout RMSE {checked.objective_value} m³/s")
    return best


def run(destination: Path) -> None:
    """Write all inputs and results into a new directory."""
    root = destination.absolute()
    root.mkdir(parents=True, exist_ok=False)
    model = catchment()
    base = model.export(root / "base.catg")
    edited = model.replace_element(CatgSubarea("basin", "top", D("2.5"), D(0)))
    changed = edited.export(root / "edited.catg")
    selected = calibrate(root, base)
    design = prepare_design(root)
    for name, path in (("base", base), ("edited", changed)):
        result = run_engine_project(project(root, name, path, design, selected.kc))
        write_new(root / f"{name}-result.json", result.to_json().encode())
        if result.status != "computed_unvalidated":
            raise RuntimeError(result.diagnostics)
        (outlet,) = result.hydrographs
        print(f"{name} outlet peak {max(outlet.discharge_m3_s):.6f} m³/s ({result.status})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new output directory")
    run(parser.parse_args().destination)
