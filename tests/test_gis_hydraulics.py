import subprocess
import sys
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from shutil import copytree

import pytest

import pyromb
from pyromb.core.gis.hydraulics import hydraulic_kwargs, transfer_drawing, validate_children
from pyromb.models.catg_transfers import CatgPrescribedAsset, CatgStoredHydrograph, CatgTransferTable
from pyromb.models.storage import CombinedDischarge, ElevationStorageTable, VolumeDrawdown


def test_hydraulics_imports_from_vendored_package(tmp_path: Path) -> None:
    copytree(Path(pyromb.__file__).parent, tmp_path / "plugin_vendor" / "pyromb")
    script = """\
import sys

sys.modules["pyromb"] = None
from plugin_vendor.pyromb.core.gis import hydraulics
from plugin_vendor.pyromb.models.storage import CatgStorage

assert hydraulics.CatgStorage is CatgStorage
"""
    subprocess.run([sys.executable, "-c", script], cwd=tmp_path, check=True, timeout=30)


def test_combined_storage_binds_ordered_children(tmp_path: Path) -> None:
    row: dict[str, object] = dict(
        kind="storage", ref_id="S1", station="Reservoir", outlet_id="N3", method="combined",
        hs_method="table", datum="AHD", init_kind="drawdown", init_value=100,
        weir_coef=1.4, entr_loss=0.5, bend_loss=0,
    )
    structures: list[dict[str, object]] = [
        dict(ref_id="S1", role="weir", child_seq=2, crest_m=8, length_m=3),
        dict(ref_id="S1", role="pipe", child_seq=1, length_m=10, slope_pct=1,
             invert_m=5, pipe_count=2, diam_m=1),
        dict(ref_id="S1", role="weir", child_seq=1, crest_m=6, length_m=4),
    ]
    curves: list[dict[str, object]] = [
        dict(ref_id="S1", role="hs", child_seq=2, x=10, y=1000),
        dict(ref_id="S1", role="hs", child_seq=1, x=0, y=0),
    ]
    validate_children([row], structures, curves)
    result = hydraulic_kwargs(row, structures, curves, tmp_path)
    storage = result["storage"]
    assert result["storage_outlet_id"] == "N3"
    assert isinstance(storage.discharge, CombinedDischarge)
    assert storage.discharge.spillways.coefficient == Decimal("1.4")
    assert [weir.crest_m for weir in storage.discharge.spillways.weirs] == [6, 8]
    assert storage.discharge.pipes[0].count == 2
    assert storage.elevation_storage == ElevationStorageTable(((Decimal(0), Decimal(0)), (Decimal(10), Decimal(1000))))
    assert storage.initial == VolumeDrawdown(Decimal(100))


def test_table_diversion_and_stored_recovery(tmp_path: Path) -> None:
    row: dict[str, object] = dict(
        kind="transfer", ref_id="T1", station="Split", method="table", direction=-1, store_id=8, rejoin_id="N5"
    )
    structures: list[dict[str, object]] = [
        dict(ref_id="T1", role="main", child_seq=2, reach_id="R2"),
        dict(ref_id="T1", role="effluent", child_seq=1, reach_id="R3"),
        dict(ref_id="T1", role="main", child_seq=1, reach_id="R1"),
    ]
    curves: list[dict[str, object]] = [
        dict(ref_id="T1", role="qd", child_seq=1, x=0, y=0),
        dict(ref_id="T1", role="qd", child_seq=2, x=1, y=0.2),
    ]
    transfer = hydraulic_kwargs(row, structures, curves, tmp_path)["transfer"]
    assert isinstance(transfer.definition, CatgTransferTable)
    assert transfer.diversion is not None
    assert transfer.diversion.main_reach_ids == ("R1", "R2")
    assert transfer.diversion.effluent_reach_ids == ("R3",)
    recovery = hydraulic_kwargs(
        dict(kind="transfer", ref_id="T2", station="Recovery", method="stored", direction=1, store_id=8),
        structures, curves, tmp_path,
    )["transfer"]
    assert recovery.definition == CatgStoredHydrograph(8)
    assert recovery.store_id == 0


def test_prescribed_binding_checks_sibling_digest(tmp_path: Path) -> None:
    data = b"original test bytes"
    (tmp_path / "explicit.stm").write_bytes(data)
    row: dict[str, object] = dict(
        kind="transfer", ref_id="T1", method="prescribed", station="Inlet", direction=1,
        stm_file="explicit.stm", stm_sha=sha256(data).hexdigest(), series_ord=1, start_inc=0, finish_inc=2,
        draw_ord=1, ext_x=4, ext_y=5, mid_x=8, mid_y=9,
    )
    result = hydraulic_kwargs(row, [], [], tmp_path)
    assert isinstance(result["transfer"].definition, CatgPrescribedAsset)
    drawing = transfer_drawing(row)
    assert drawing is not None
    assert drawing.external == (4, 5)
    assert drawing.midpoint == (8, 9)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        hydraulic_kwargs(dict(row, stm_sha="0" * 64), [], [], tmp_path)


def test_rejects_unbound_or_ambiguous_hydraulic_fields(tmp_path: Path) -> None:
    row: dict[str, object] = dict(kind="storage", ref_id="S1", station="Store", method="parametric", ks=1, ms=2)
    with pytest.raises(ValueError, match="unknown ref_id"):
        validate_children([row], [], [dict(ref_id="S2", role="sq", child_seq=1, x=0, y=0)])
    with pytest.raises(ValueError, match="Duplicate hydraulic"):
        validate_children([row, row], [], [])
    with pytest.raises(ValueError, match="Unexpected populated fields"):
        hydraulic_kwargs(dict(row, weir_coef=1), [], [], tmp_path)
    with pytest.raises(ValueError, match="Unexpected child role"):
        hydraulic_kwargs(row, [], [dict(ref_id="S1", role="sq", child_seq=1, x=0, y=0)], tmp_path)
    with pytest.raises(ValueError, match="unique contiguous child_seq"):
        hydraulic_kwargs(dict(row, method="table"), [], [dict(ref_id="S1", role="sq", child_seq=2)], tmp_path)
    with pytest.raises(ValueError, match="finite number"):
        hydraulic_kwargs(dict(row, ks=float("inf")), [], [], tmp_path)
