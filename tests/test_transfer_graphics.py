"""ROMB1-F semantic field handoff against immutable native editor witnesses."""

from dataclasses import replace
from decimal import Decimal as D
from hashlib import sha256
import os
from pathlib import Path

import pytest

from pyromb import CatgPrescribedAsset, CatgTransfer, CatgTransferFormula, CatgTransferTable
from pyromb.models.catg_transfers import CatgTransferBinding
from pyromb.models.ge_format import CatgProfile, graphical_transfer_section
from pyromb.models.transfer_graphics import CatgTransferDrawing, transfer_graphic_fields

# Actual external-series identity from the public evidence receipt; no claim
# that the editor bound or executed this asset. Location label is not STM label.
ASSET = CatgPrescribedAsset("storm.stm", "b9ddc6f0c533867c2c2ceee0adc8306183eb3df8b17924be02a70d5815e5c8ee",
                            1, "External", 2, 5)
FORMULA = CatgTransferFormula(D("0.125"), D("0.250"), D("0.375"), D("1.000"))
NODE = (28.971, 23.676)
POINT = CatgTransferDrawing("point", 1, (31.091, 23.735), (28.196, 23.735))
LATERAL = CatgTransferDrawing("lateral", 2, (30.193, 30.215), (29.582, 26.945))


def binding(transfer: CatgTransfer, control_ordinal: int, code: int) -> CatgTransferBinding:
    sites = tuple((site, role) for site in transfer.reach_ids or ("J1",)
                  for role in ("downstream", "transfer")) if code == 19 else ()
    return CatgTransferBinding(control_ordinal, "J1", transfer, sites, ("source",))


def point(direction: int, control_ordinal: int = 2) -> CatgTransferBinding:
    label = "Point in J1" if direction == 1 else "Point out J1"
    return binding(CatgTransfer("point", direction, label, ASSET), control_ordinal, 19)


def lateral(direction: int, control_ordinal: int = 3) -> CatgTransferBinding:
    label = "Lateral in J1" if direction == 1 else "Lateral out J1"
    return binding(CatgTransfer("lateral", direction, label, FORMULA, 2, ("r2", "r3")),
                   control_ordinal, 9 if direction == 1 else 19)


def test_transfer_geometry_order_and_distinct_diagnostic_provenance():
    normal = transfer_graphic_fields(point(1), POINT, node_ordinal=2, node_xy=NODE, code=19)
    reversed_point = transfer_graphic_fields(point(0, 3), POINT, node_ordinal=2, node_xy=NODE, code=19)
    assert normal.graphical_ordinal == reversed_point.graphical_ordinal == 1
    assert (normal.control_ordinal, reversed_point.control_ordinal) == (2, 3)
    assert normal.points == reversed_point.points[::-1]
    assert (dict(normal.header)["upstream"], dict(normal.header)["downstream"]) == (0, 2)
    assert (dict(reversed_point.header)["upstream"], dict(reversed_point.header)["downstream"]) == (2, 0)
    out = lateral(0)
    displayed = transfer_graphic_fields(out, LATERAL, node_ordinal=2, node_xy=NODE, code=19)
    assert len(out.diagnostic_sites) == 4
    assert displayed.editor_diagnostic_roles == ("downstream", "transfer")
    incoming = transfer_graphic_fields(lateral(1, 2), LATERAL, node_ordinal=2, node_xy=NODE, code=9)
    assert incoming.graphical_ordinal == 2 and incoming.control_ordinal == 2
    assert not incoming.editor_diagnostic_roles


@pytest.mark.parametrize("invalid", [
    lambda: replace(point(1).transfer, store_id=23),
    lambda: replace(point(1).transfer, definition=CatgTransferTable(((D(0), D(0)), (D(1), D(1))))),
    lambda: replace(lateral(0).transfer, reach_count=-1),
    lambda: replace(lateral(0).transfer, reach_count=0, reach_ids=(), definition=CatgTransferFormula(D(0), D(0), D(0), D(0))),
])
def test_uncharacterised_graphical_operands_refused(invalid):
    transfer = invalid()
    with pytest.raises(ValueError, match="Uncharacterised"):
        transfer_graphic_fields(binding(transfer, 2, 19), replace(POINT, transfer_id=transfer.identifier),
                                node_ordinal=2, node_xy=NODE, code=19)


def test_invalid_binding_and_geometry():
    with pytest.raises(ValueError, match="transfer ID"):
        transfer_graphic_fields(point(1), LATERAL, node_ordinal=2, node_xy=NODE, code=19)
    with pytest.raises(ValueError, match="internal node"):
        transfer_graphic_fields(point(1), POINT, node_ordinal=0, node_xy=NODE, code=19)
    with pytest.raises(ValueError, match="diagnostic"):
        transfer_graphic_fields(replace(point(1), diagnostic_sites=()), POINT, node_ordinal=2, node_xy=NODE, code=19)
    with pytest.raises(ValueError, match="finite"):
        replace(POINT, midpoint=(float("nan"), 0))


def test_shared_section_rejects_invalid_references_and_fields() -> None:
    first = transfer_graphic_fields(point(1), POINT, node_ordinal=2, node_xy=NODE, code=19)
    second = transfer_graphic_fields(lateral(0), LATERAL, node_ordinal=2, node_xy=NODE, code=19)
    kwargs = {"profile": CatgProfile.GE_652_TF, "node_positions": {2: NODE}}
    section = graphical_transfer_section((second, first), **kwargs)
    assert section == graphical_transfer_section((first, second), **kwargs)
    assert section.splitlines()[:2] == ["C #INFLOW/OUTFLOW", "C      2"]
    with pytest.raises(ValueError, match="ordinals"):
        graphical_transfer_section((first, replace(second, graphical_ordinal=1)), **kwargs)
    with pytest.raises(ValueError, match="Duplicate physical transfer"):
        graphical_transfer_section((first, replace(second, control_ordinal=first.control_ordinal)), **kwargs)
    with pytest.raises(ValueError, match="physical node"):
        graphical_transfer_section((first,), profile=CatgProfile.GE_652_TF, node_positions={})
    with pytest.raises(ValueError, match="endpoint"):
        graphical_transfer_section((replace(first, points=(first.points[0], first.points[1], (0, 0))),), **kwargs)
    with pytest.raises(ValueError, match="GE 6.52 T F"):
        graphical_transfer_section((first,), profile=CatgProfile.GE_652_TT, node_positions={2: NODE})
    wrong_precision = replace(second, header=tuple(
        (name, D("0.1251") if name == "a" else value) for name, value in second.header
    ))
    with pytest.raises(ValueError, match="3-decimal"):
        graphical_transfer_section((first, wrong_precision), **kwargs)


@pytest.mark.parametrize(("filename", "sha", "pairs"), [
    ("point-in", "b674f18a35f529b162649dccfdf75dbb5f249e7e85e3cf465d6458279ef58f60",
     ((point(1), POINT, 19),)),
    ("distributed", "cb669c8dbca71087eede724afe449afb87084353754596311477cfd3066ddf02",
     ((point(1), POINT, 19), (lateral(0), LATERAL, 19))),
    ("reversed", "0412ecc5c832dbb6e430904b6cad60e3d17ea07d90ffd48da58a5d8db94d2fea",
     ((point(0, 3), POINT, 19), (lateral(1, 2), LATERAL, 9))),
])
def test_native_witness_fields_and_hashes(filename, sha, pairs):
    root = os.environ.get("PYROMB_GRAPHICAL_TRANSFER_EVIDENCE")
    if root is None:
        pytest.skip("Explicit pinned public graphical evidence directory not supplied")
    raw = (Path(root) / f"{filename}.catg").read_bytes()
    reopened = (Path(root) / f"{filename}-reopened.catg").read_bytes()
    assert sha256(raw).hexdigest() == sha
    assert reopened == raw
    lines = raw.decode("ascii").splitlines()
    start = lines.index("C #INFLOW/OUTFLOW") + 1
    assert int(lines[start][1:].strip()) == len(pairs)
    fields = tuple(transfer_graphic_fields(item, drawing, node_ordinal=2, node_xy=NODE, code=code)
                   for item, drawing, code in pairs)
    rendered = graphical_transfer_section(fields, profile=CatgProfile.GE_652_TF, node_positions={2: NODE})
    assert rendered.splitlines() == lines[start - 1:start + 1 + 3*len(pairs)]
    # Graphical ordinal 1 is point and 2 is lateral even after reversal.
    controls = [line for line in lines[lines.index("C END RORB_GE")+1:]
                if line.split(",", 1)[0].strip() in ("9", "19")]
    ordered = sorted(pairs, key=lambda pair: pair[0].control_ordinal)
    assert [tuple(int(token.strip()) for token in line.split(",")[:5]) for line in controls] == [
        (code, item.transfer.flag, item.transfer.reach_count, item.transfer.direction, 0)
        for item, _, code in ordered
    ]
