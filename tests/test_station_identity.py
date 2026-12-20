"""Dummy gauges and the terminal output share the native site-name namespace."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from test_catg_authoring import native_isa_branch

from pyromb import CatgValidationError
from pyromb.models.rorb import OrderedControl, render_ordered_catg


@pytest.mark.parametrize(
    ("output_id", "label", "reason"),
    [
        ("first", "OUTLET", "ignoring case"),
        ("first", "Second gauge", "ignoring case"),
        ("second", "catchment OUTLET", "reserved"),
        ("first", "D  G", "single spaces"),
        ("out", "Downstream  junction", "single spaces"),
        ("out", "x" * 29, "1–28"),
    ],
)
def test_invalid_site_names_fail_before_export(output_id: str, label: str, reason: str, tmp_path: Path) -> None:
    model = native_isa_branch()
    edited = model.derive(operations=tuple(
        replace(op, physical_print=label) if op.output_id == output_id else op for op in model.operations
    ))
    assert reason in edited.validate()[0].message
    destination = tmp_path / "invalid.catg"
    with pytest.raises(CatgValidationError, match=reason):
        edited.export(destination)
    assert not destination.exists()


def test_design_conversion_preserves_valid_names_and_refuses_aliases() -> None:
    model = native_isa_branch()
    actual = model.derive(operations=tuple(
        replace(op, code="7.1", physical_print="") if op.output_id else op for op in model.operations
    ))
    labels = {"first": "Upper Gauge", "second": "L" * 28, "out": "Catchment Outlet"}
    design = actual.convert_actual_stations_for_design(labels)
    assert [output.physical_label for output in design.preview().outputs] == list(labels.values())
    with pytest.raises(CatgValidationError, match="ignoring case"):
        actual.convert_actual_stations_for_design({**labels, "out": "UPPER GAUGE"})


def test_ordered_dummy_checks_ordinary_names_without_restricting_ordinary_only_models() -> None:
    records = (
        OrderedControl(1, Decimal(1)),
        OrderedControl("7.2", physical_print="Gauge"),
        OrderedControl(2, Decimal(2)),
        OrderedControl(7, physical_print="GAUGE"),
    )
    areas = (Decimal(1), Decimal(2))
    fractions = (Decimal(0), Decimal(0))
    with pytest.raises(ValueError, match="ignoring case"):
        render_ordered_catg("Model", records, areas, fractions, explicit_reach_types=False)
    ordinary = (records[0], OrderedControl(7, physical_print="Mid  point"), *records[2:])
    assert "Mid  point" in render_ordered_catg("Model", ordinary, areas, fractions, explicit_reach_types=False)
