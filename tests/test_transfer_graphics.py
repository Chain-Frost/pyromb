"""ROMB1-F semantic field handoff against immutable native editor witnesses."""

from dataclasses import replace
from decimal import Decimal as D
from hashlib import sha256
import os
from pathlib import Path

import pytest

from pyromb import (
    CatgModel, CatgNode, CatgOperation, CatgPrescribedAsset, CatgReach, CatgSubarea,
    CatgTransfer, CatgTransferDrawing, CatgTransferFormula, CatgTransferTable, CatgValidationError,
)
from pyromb.models.catg_transfers import CatgTransferBinding
from pyromb.models.ge_format import CatgProfile, graphical_transfer_section
from pyromb.models.transfer_graphics import transfer_graphic_fields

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


def graphical_case(case: str) -> CatgModel:
    """Build a single-source three-reach chain with independent drawing order."""
    nodes = tuple(CatgNode(name, name, x, y, outlet=name == "O")
                  for name, x, y in (("A", 0., 0.), ("J1", 5., 4.), ("J2", 10., 2.), ("O", 17., 8.)))
    reaches = tuple(CatgReach(f"r{i}", f"R{i}", a.identifier, b.identifier, D(length), D(0),
                              float(i * 5 - 2), float(i * 2))
                    for i, (a, b, length) in enumerate(zip(nodes[:-1], nodes[1:], ("1.25", "2.5", "4.75"), strict=True), 1))
    ops = {
        "point-in": (CatgOperation(19, "J1", transfer=point(1).transfer),),
        "distributed": (CatgOperation(19, "J1", transfer=point(1).transfer),
                        CatgOperation(19, "J1", transfer=lateral(0).transfer)),
        "reversed": (CatgOperation(9, "J1", transfer=lateral(1).transfer),
                     CatgOperation(19, "J1", transfer=point(0).transfer)),
    }[case]
    return CatgModel(
        "Transfers", CatgProfile.GE_652_TF, nodes, reaches, (CatgSubarea("source", "A", D(2), D(0)),),
        (CatgOperation(1, "A", "r1", "source"), *ops, CatgOperation(5, "J1", "r2"),
         CatgOperation(5, "J2", "r3"), CatgOperation(7, "O", physical_print="Outlet")),
        transfer_drawings=(POINT,) if case == "point-in" else (LATERAL, POINT),
    )


@pytest.mark.parametrize("case", ["point-in", "distributed", "reversed"])
def test_render_transfer(case: str, tmp_path: Path) -> None:
    model = graphical_case(case)
    data = model.render().encode("ascii")
    assert model.export(tmp_path / "case.catg").read_bytes() == data
    assert model.derive(transfer_drawings=model.transfer_drawings[::-1]).render() == data.decode("ascii")
    count = 1 if case == "point-in" else 2
    assert f"C #INFLOW/OUTFLOW\nC      {count}\nC      1 Point".encode("ascii") in data
    # External points are outside the network extent. Scale them in the same frame.
    section = data.split(b"C #INFLOW/OUTFLOW\n")[1].splitlines()
    assert max(float(x) for x in section[2].split()[1:]) == 92.5
    assert next(b.transfer.definition for b in model.preview().transfers if b.transfer.flag == 0) == ASSET


@pytest.mark.parametrize("drawings", [
    (), (POINT,), (POINT, POINT), (POINT, replace(LATERAL, transfer_id="unused")),
    (LATERAL, replace(POINT, graphical_ordinal=2)),
    (replace(POINT, graphical_ordinal=2), replace(LATERAL, graphical_ordinal=1)),
])
def test_transfer_drawing_identity_refusal(drawings: tuple[CatgTransferDrawing, ...]) -> None:
    with pytest.raises(CatgValidationError, match="drawing per transfer ID|transfer order"):
        graphical_case("distributed").derive(transfer_drawings=drawings).render()


def test_graphical_transfer_rejects_unsupported_edits(tmp_path: Path) -> None:
    base = graphical_case("distributed")
    point_op, lateral_op = base.operations[1:3]
    assert lateral_op.transfer is not None
    for change in (
        replace(lateral_op, node_id="J2"),
        replace(lateral_op, code=9),
        replace(lateral_op, transfer=replace(lateral_op.transfer, reach_ids=("r3", "r2"))),
        replace(lateral_op, transfer=replace(lateral_op.transfer, definition=replace(FORMULA, c=D("0.3751")))),
    ):
        invalid = base.derive(operations=(base.operations[0], point_op, change, *base.operations[3:]))
        with pytest.raises(CatgValidationError):
            invalid.export(tmp_path / "refused.catg")
        assert not (tmp_path / "refused.catg").exists()
    with pytest.raises(CatgValidationError, match="serial natural reaches"):
        base.derive(subareas=(replace(base.subareas[0], raw_excess=True),)).render()
    with pytest.raises(CatgValidationError, match="GE 6.52"):
        base.derive(profile=CatgProfile.GE_645).render()
    with pytest.raises(CatgValidationError, match="matching transfer"):
        base.derive(operations=(base.operations[0], *base.operations[3:])).render()


def test_combined_graphical_sections_refused_before_export(tmp_path: Path) -> None:
    from test_storage_authoring import parametric

    model = graphical_case("point-in")
    first, transfer, _, last, outlet = model.operations
    storage = CatgOperation(6, "J1", storage=parametric(), storage_outlet_id="J2")
    mixed = model.derive(
        reaches=(model.reaches[0], model.reaches[2]),
        operations=(first, transfer, storage, last, outlet),
    )
    path = tmp_path / "mixed.catg"
    with pytest.raises(CatgValidationError, match="Combined graphical storage and transfers"):
        mixed.export(path)
    assert not path.exists()
