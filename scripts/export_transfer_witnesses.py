"""Prepare bounded native transfer witnesses from explicit pinned public donors.

No native executable is invoked. Only CATG is newly authored; original wet
PAR/STM bytes are preserved. Area-free PAR uses the pinned consumer test's
explicit parameter contract. All output is written to a new directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal as D
from pathlib import Path
from typing import Literal

from pyromb import (
    CatgDiversionPaths, CatgModel, CatgNode, CatgOperation, CatgPrescribedAsset,
    CatgProfile, CatgReach, CatgStoredHydrograph, CatgSubarea, CatgTransfer,
    CatgTransferFormula, CatgTransferTable,
)
from pyromb.core.attributes.reach import ReachType
from pyromb.models.storage import CatgStorage, ParametricDischarge

PYRORB_SHA = "32f97b36962e9e739c6bbe3f1013079b7d8448da"
DONOR_BLOBS = {
    "cmd-channel-io-prescribed.json": "a79642148932575fa116ef631923adbdcb108e69",
    "cmd-channel-io-formula.json": "ddfa1fda2c381c0e9db0917d012c190104749dae",
    "cmd-channel-io-table.json": "a2b69872e9db3bed7037e9192225a289b6f21fb3",
    "cmd-channel-io-distributed.json": "c42c0b65781dfecd5ae3914784bde3fc2f5f41e4",
    "cmd-channel-io-diversion.json": "057985b6cb033363deb318182bd402e19fc575f7",
    "cmd-area-free-network.json": "3753da82fd22486698e4adfe56ffe59c3c409320",
    "cmd-interstation-controls.json": "0b35fe360632da69997ac0d60dd07834f5c520f9",
    "cmd-prescribed-storage.json": "68ce483dea8c801e969688fbdd9862196538b93f",
}
WET_TITLE = "PYR4-F authored wet discriminator"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True, slots=True)
class Witness:
    donor_file: str
    donor_case: str
    model: CatgModel
    parameter_bytes: bytes
    storm_bytes: bytes
    donor_catg: bytes
    report_sha256: str
    catg_name: str = "catchment.catg"
    storm_name: str = "storm.stm"


def load_donors(directory: Path) -> dict[str, dict]:
    result = {}
    for filename, expected in DONOR_BLOBS.items():
        raw = (directory / filename).read_bytes()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
        if blob != expected:
            raise ValueError(f"Pinned donor blob mismatch: {filename}")
        result[filename] = json.loads(raw)
    return result


def wet_model(transfer: CatgTransfer, *, code: Literal[9, 19] = 19,
              distributed: bool = False) -> CatgModel:
    nodes = ("a", "b", "c", "out") if distributed else ("a", "b", "out")
    reaches = (
        CatgReach("r1", "Source reach", "a", "b", D("0.65"), D(0)),
        CatgReach("r2", "Downstream reach", "b", "c" if distributed else "out", D("0.7"), D(0)),
        *((CatgReach("r3", "Last reach", "c", "out", D("1.4"), D(0)),) if distributed else ()),
    )
    return CatgModel(
        WET_TITLE, CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in nodes),
        reaches=reaches, subareas=(CatgSubarea("s", "a", D("2.75"), D(0)),),
        operations=(CatgOperation(1, "a", "r1", "s", label="Source reach"),
                    CatgOperation(code, "b", transfer=transfer),
                    CatgOperation(5, "b", "r2", label="Downstream reach"),
                    *((CatgOperation(5, "c", "r3", label="Last reach"),) if distributed else ()),
                    CatgOperation(7, "out", physical_print="Outlet")),
    )


def diversion_model(direction: Literal[-1, 0]) -> CatgModel:
    split = CatgTransfer(
        "split", direction, "Split", CatgTransferFormula(D(0), D(0), D("0.25"), D(1)),
        store_id=23, diversion=CatgDiversionPaths(("main",), ("effluent",), "join"),
    )
    first, second = ("main", "effluent") if direction == 0 else ("effluent", "main")
    return CatgModel(
        WET_TITLE, CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in ("a", "split", "join", "out")),
        reaches=(CatgReach("r1", "Source reach", "a", "split", D("0.65"), D(0)),
                 CatgReach("main", "Main reach", "split", "join", D("0.7"), D(0)),
                 CatgReach("effluent", "Effluent reach", "split", "join", D("1.4"), D(0)),
                 CatgReach("tail", "After rejoin", "join", "out", D("0.5"), D(0))),
        subareas=(CatgSubarea("s", "a", D("2.75"), D(0)),),
        operations=(CatgOperation(1, "a", "r1", "s", label="Source reach"),
                    CatgOperation(19, "split", transfer=split),
                    CatgOperation(5, "split", first, label=f"{first.title()} reach"),
                    CatgOperation(7, "join", physical_print=first.title(), output_id=first),
                    CatgOperation(3, "join"),
                    CatgOperation(19, "split", transfer=CatgTransfer("recover", 1, "Recovery", CatgStoredHydrograph(23))),
                    CatgOperation(5, "split", second, label=f"{second.title()} reach"),
                    CatgOperation(7, "join", physical_print=second.title(), output_id=second),
                    CatgOperation(4, "join"),
                    CatgOperation(5, "join", "tail", label="After rejoin"),
                    CatgOperation(7, "out", physical_print="Outlet")),
    )


def asset(data: bytes, filename: str, ordinal: int, label: str, first: int, last: int) -> CatgPrescribedAsset:
    return CatgPrescribedAsset(filename, digest(data), ordinal, label, first, last)


def channel_model(stm: bytes) -> CatgModel:
    inlet = CatgTransfer("inlet", 1, "Inlet", asset(stm, "flow.stm", 1, "Inlet", 0, 11))
    return CatgModel(
        "area-free-nonlinear", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in ("in", "mid", "out")),
        reaches=(CatgReach("r1", "R1", "in", "mid", D(4), D(0)),
                 CatgReach("r2", "R2", "mid", "out", D(7), D(0))),
        operations=(CatgOperation(9, "in", transfer=inlet),
                    CatgOperation(7, "in", physical_print="Inlet tap"),
                    CatgOperation(5, "in", "r1"), CatgOperation(7, "mid", physical_print="Reach one"),
                    CatgOperation(5, "mid", "r2"), CatgOperation(7, "out", physical_print="Terminal tap")),
    )


def branches_model(stm: bytes) -> CatgModel:
    a = CatgTransfer("a", 1, "Inlet", asset(stm, "flow.stm", 1, "Inlet", 0, 11))
    b = CatgTransfer("b", 1, "Branch B forcing", asset(stm, "flow.stm", 2, "Branch B forcing", 1, 7))
    return CatgModel(
        "area-free-branches", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in ("a", "b", "join", "out")),
        reaches=(CatgReach("r1", "R1", "a", "join", D(3), D(0)),
                 CatgReach("r2", "R2", "join", "out", D(4), D(0))),
        operations=(CatgOperation(9, "a", transfer=a),
                    CatgOperation(7, "a", physical_print="Branch input A"),
                    CatgOperation(5, "a", "r1"),
                    CatgOperation(7, "join", physical_print="Branch reach A", output_id="a-routed"),
                    CatgOperation(3, "join"), CatgOperation(9, "b", transfer=b),
                    CatgOperation(7, "b", physical_print="Branch input B"),
                    CatgOperation(16, "b", storage=CatgStorage("basin", "Branch storage B",
                                                              ParametricDischarge(D(2), D(1))),
                                  storage_outlet_id="join"),
                    CatgOperation(7, "join", physical_print="Branch outlet B", output_id="b-routed"),
                    CatgOperation(4, "join"),
                    CatgOperation(7, "join", physical_print="Joined branches", output_id="joined"),
                    CatgOperation(5, "join", "r2"), CatgOperation(7, "out", physical_print="Terminal tap")),
    )


def cross_isa_model(stm: bytes) -> CatgModel:
    lateral = CatgTransfer("external", 1, "External",
                          asset(stm, "event.stm", 1, "External", 2, 5), 2, ("r2", "r3"))
    return CatgModel(
        "PYR4 H synthetic chain", CatgProfile.GE_002,
        nodes=tuple(CatgNode(n, n, outlet=n == "out") for n in ("a", "b", "c", "d", "out")),
        reaches=(
            CatgReach("r1", "R1", "a", "b", D(2), D(0)),
            CatgReach("r2", "R2", "b", "c", D(3), D("0.0015"), reach_type=ReachType.UNLINED),
            CatgReach("r3", "R3", "c", "d", D(6), D(0)),
            CatgReach("r4", "R4", "d", "out", D(4), D("0.002"), reach_type=ReachType.LINED),
        ),
        subareas=(CatgSubarea("s1", "a", D(3), D(0)), CatgSubarea("s2", "b", D(5), D(0)),
                  CatgSubarea("s3", "c", D(7), D(0))),
        operations=(CatgOperation(1, "a", "r1", "s1"),
                    CatgOperation(19, "b", transfer=lateral),
                    CatgOperation(2, "b", "r2", "s2"),
                    CatgOperation("7.2", "c", physical_print="Dummy Gauge"),
                    CatgOperation(2, "c", "r3", "s3"),
                    CatgOperation(5, "d", "r4"),
                    CatgOperation(7, "out", physical_print="Outlet")),
        reach_header=0,
    )


def prescribed_reservoir(stm: bytes) -> CatgModel:
    inlet = CatgTransfer("inlet", 1, "Prescribed inlet",
                        asset(stm, "storm.stm", 1, "Prescribed inlet", 0, 11))
    return CatgModel(
        "Prescribed storage precision nonlinear", CatgProfile.GE_002,
        nodes=(CatgNode("in", "Inlet"), CatgNode("out", "Outlet", outlet=True)),
        operations=(CatgOperation(9, "in", transfer=inlet),
                    CatgOperation(7, "in", physical_print="Upstream witness"),
                    CatgOperation(16, "in",
                                  storage=CatgStorage("basin", "Storage witness", ParametricDischarge(D(4), D("0.8"))),
                                  storage_outlet_id="out"),
                    CatgOperation(7, "out", physical_print="Downstream witness")),
    )


def prepare(fixture_dir: Path) -> dict[str, Witness]:
    donors = load_donors(fixture_dir)
    witnesses = {}

    def wet(filename: str, case_id: str, model: CatgModel) -> None:
        case = donors[filename][case_id]
        data = {name: raw.encode("ascii") for name, raw in case["inputs"].items()}
        if any(digest(raw) != case["sha256"][name] for name, raw in data.items()):
            raise ValueError(f"Original input digest mismatch: {filename}/{case_id}")
        witnesses[case_id] = Witness(filename, case_id, model, data["run.par"], data["storm.stm"],
                                     data["catchment.catg"], case["report_sha256"])

    prescribed = "cmd-channel-io-prescribed.json"
    for case_id, direction, code in (("inflow", 1, 19), ("valid-out", 0, 19), ("silent-9", 1, 9)):
        stm = donors[prescribed][case_id]["inputs"]["storm.stm"].encode("ascii")
        binding = asset(stm, "storm.stm", 1, "External", 2, 5)
        wet(prescribed, case_id, wet_model(CatgTransfer("external", direction, "External", binding), code=code))
    filename = "cmd-channel-io-formula.json"
    wet(filename, "formula", wet_model(CatgTransfer("formula", 0, "Formula",
                                                   CatgTransferFormula(D("0.5"), D(2), D(2), D(1)))))
    filename = "cmd-channel-io-table.json"
    wet(filename, "table-valid-in", wet_model(CatgTransfer("table", 1, "Table",
        CatgTransferTable(((D(2), D(0)), (D(4), D(1)), (D(40), D(50)))))))
    filename = "cmd-channel-io-distributed.json"
    for case_id, count in (("lateral-prescribed", -1), ("lateral-count-exceeds-remaining", 4)):
        stm = donors[filename][case_id]["inputs"]["storm.stm"].encode("ascii")
        binding = asset(stm, "storm.stm", 1, "External", 2, 5)
        wet(filename, case_id, wet_model(CatgTransfer("lateral", 1, "External", binding,
                                                     count, ("r2", "r3")), distributed=True))
    filename = "cmd-channel-io-diversion.json"
    for direction in (0, -1):
        wet(filename, f"diversion-{direction}", diversion_model(direction))
    filename = "cmd-area-free-network.json"
    for case_id, factory in (("area-free-nonlinear", channel_model), ("area-free-branches", branches_model)):
        case = donors[filename][case_id]
        stm = case["storm"].encode("ascii")
        # The public consumer's test_area_free_channel_routing.py uses this
        # parameter template, substituting the donor's exact m.
        par = ("# BEGIN\nCat file :channel.catg\nStm file :flow.stm\nLumped kc:T\n"
               "Verbosity:3\nLossmodel:1\nNum ISA  :1\nISA 1    :0.5," + case["m"] +
               "\nNum burst:1\nISA 1    :0,0\n# END\n").encode("ascii")
        witnesses[case_id] = Witness(filename, case_id, factory(stm), par, stm,
                                     case["catchment"].encode("ascii"), case["report_sha256"],
                                     "channel.catg", "flow.stm")
    filename = "cmd-interstation-controls.json"
    case_id = "isa-cross-boundary-inflow"
    case = donors[filename][case_id]
    stm = case["storm"].encode("ascii")
    witnesses[case_id] = Witness(filename, case_id, cross_isa_model(stm),
                                 case["parameters"].encode("ascii"), stm, case["catchment"].encode("ascii"),
                                 case["report_sha256"], "model.catg", "event.stm")
    filename = "cmd-prescribed-storage.json"
    case_id = "nonlinear"
    case = donors[filename][case_id]
    stm = case["storm"].encode("ascii")
    # Exact parameter template used by pinned test_cmd_prescribed_storage.py.
    par = (b"# BEGIN\nCat file :catchment.catg\nStm file :storm.stm\nLumped kc:T\n"
           b"Verbosity:3\nLossmodel:1\nNum ISA  :1\nISA 1    :0.5,1\n"
           b"Num burst:1\nISA 1    :0,0\n# END\n")
    witnesses["area-free-reservoir"] = Witness(filename, case_id, prescribed_reservoir(stm), par,
                                               stm, case["catchment"].encode("ascii"), case["report_sha256"])
    return witnesses


def export(destination: Path, fixture_dir: Path) -> Path:
    witnesses = prepare(fixture_dir)
    # Validate and render the entire population before creating any output.
    payloads = {}
    for name, witness in witnesses.items():
        catg = witness.model.render().encode("ascii")
        bindings = witness.model.preview().transfers
        references = [binding.transfer.definition for binding in bindings
                      if isinstance(binding.transfer.definition, CatgPrescribedAsset)]
        if any((reference.filename, reference.sha256) != (witness.storm_name, digest(witness.storm_bytes))
               for reference in references):
            raise ValueError(f"Declared STM asset mismatch: {name}")
        payloads[name] = {witness.catg_name: catg, witness.storm_name: witness.storm_bytes,
                          "run.par": witness.parameter_bytes}
    destination.mkdir(parents=False, exist_ok=False)
    entries = []
    for name, witness in witnesses.items():
        folder = destination / name
        folder.mkdir()
        for filename, data in payloads[name].items():
            with (folder / filename).open("xb") as stream:
                stream.write(data)
        entries.append({
            "id": name, "donor_file": witness.donor_file, "donor_case": witness.donor_case,
            "donor_catg_sha256": digest(witness.donor_catg),
            "historical_report_sha256": witness.report_sha256,
            "files": {filename: digest(data) for filename, data in payloads[name].items()},
            "native_execution": "not_run",
        })
    manifest = destination / "manifest.json"
    with manifest.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"pyrorb_revision": PYRORB_SHA, "native_execution": "not_run", "witnesses": entries},
                  stream, indent=2, sort_keys=True)
        stream.write("\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--fixture-dir", type=Path, required=True)
    args = parser.parse_args()
    print(export(args.destination, args.fixture_dir))


if __name__ == "__main__":
    main()
