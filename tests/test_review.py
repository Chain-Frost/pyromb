"""Review snapshots preserve authored identities independently of the CATG bytes."""

import hashlib
import json
from dataclasses import replace
from decimal import Decimal, localcontext
from pathlib import Path

import pytest
from test_catg_authoring import branched
from test_catg_topology import diversion
from test_storage_graph import directed

from pyromb.core.gis.geopackage import LayerData
from pyromb.models.catg import CatgAreaProvenance, CatgOperation, CatgValidationError
from pyromb.review import diagnostics_for_layers, review_model


def test_review_uses_exact_rendered_bytes_and_roundtrips_previous(tmp_path: Path) -> None:
    model = branched()
    path = model.export(tmp_path / "model.catg")
    original = path.read_bytes()
    report = review_model(model)
    assert report["model_sha256"] == hashlib.sha256(original).hexdigest()
    assert report["diagnostics"] == []
    assert report["changes"]["nodes"]["added"] == ["alpha", "beta", "join", "outlet"]
    assert report["feature_order"]["nodes"] == ["outlet", "join", "beta", "alpha"]
    assert report == json.loads(json.dumps(report, sort_keys=True, allow_nan=False))

    previous = json.loads(json.dumps(report, sort_keys=True))
    unchanged = review_model(model, previous)
    empty_changes = {"added": [], "removed": [], "modified": [], "order_changed": False}
    assert all(change == empty_changes for change in unchanged["changes"].values())
    with pytest.raises(FileExistsError):
        model.export(path)
    assert path.read_bytes() == original


def test_review_tracks_renamed_unrendered_id_and_order_changes() -> None:
    original = branched()
    baseline = review_model(original)
    edited = original.derive(
        subareas=(replace(original.subareas[1], identifier="upstream-a"), original.subareas[0]),
        operations=(replace(original.operations[0], subarea_id="upstream-a"), *original.operations[1:]),
        nodes=original.nodes[::-1],
    )
    result = review_model(edited, baseline)
    assert result["model_sha256"] == baseline["model_sha256"]
    assert result["changes"]["subareas"] == {
        "added": ["upstream-a"], "removed": ["source-a"], "modified": [], "order_changed": False,
    }
    assert result["changes"]["nodes"] == {"added": [], "removed": [], "modified": [], "order_changed": True}
    assert result["changes"]["operations"]["modified"] == ['["reach","west",1]']
    assert result["feature_order"]["subareas"] == ["upstream-a", "source-b"]

    ops = original.operations
    reversed_branches = original.derive(operations=(ops[2], ops[1], ops[0], *ops[3:]))
    reordered = review_model(reversed_branches, baseline)
    assert reordered["model_sha256"] != baseline["model_sha256"]
    assert reordered["changes"]["operations"] == {
        "added": [], "removed": [], "modified": [], "order_changed": True,
    }


def test_fingerprints_include_settings_and_provenance_and_normalize_numbers() -> None:
    model = branched()
    baseline = review_model(model)
    assert "Reach header defaults to 0 according to the CATG profile." in baseline["assumptions"]
    edited = model.derive(
        title="Another title",
        nodes=(replace(model.nodes[0], x=8.0), *model.nodes[1:]),
        subareas=(
            replace(model.subareas[0], area_km2=Decimal("2.5000")),
            replace(model.subareas[1], area_provenance=CatgAreaProvenance("geometry-derived", "source-a")),
        ),
    )
    with localcontext() as context:
        context.prec = 1
        report = review_model(edited, baseline)
    assert report["changes"]["settings"]["modified"] == ["model"]
    assert report["changes"]["nodes"]["modified"] == []
    assert report["changes"]["subareas"]["modified"] == ["source-a"]
    assert "Subarea 'source-a': area was calculated from its polygon." in report["assumptions"]


def test_review_tracks_nonrendered_storage_transfer_and_output_ids() -> None:
    storage_model = directed()
    storage_review = review_model(storage_model)
    assert storage_review["diagnostics"] == []
    assert storage_review["feature_order"]["storages"] == ["basin-a", "basin-b"]

    transfer_model = diversion()
    before = review_model(transfer_model)
    assert before["diagnostics"] == []
    transfer_op = next(op for op in transfer_model.operations if op.transfer is not None)
    assert transfer_op.transfer is not None
    output_op = transfer_model.operations[-1]
    edited = transfer_model.derive(operations=tuple(
        replace(op, transfer=replace(transfer_op.transfer, identifier="new-transfer"))
        if op is transfer_op else replace(op, output_id="new-output") if op is output_op else op
        for op in transfer_model.operations
    ))
    after = review_model(edited, before)
    assert before["model_sha256"] == after["model_sha256"]
    assert after["changes"]["transfers"]["removed"] == [transfer_op.transfer.identifier]
    assert after["changes"]["transfers"]["added"] == ["new-transfer"]
    assert after["changes"]["outputs"]["added"] == ["new-output"]


def test_review_collects_spatial_errors_and_preserves_refusal(tmp_path: Path) -> None:
    original = branched()
    model = original.derive(
        reaches=(original.reaches[0], original.reaches[1], replace(original.reaches[2], upstream="absent")),
    )
    report = review_model(model, review_model(original))
    assert report["model_sha256"] is None
    assert report["changes"]["reaches"]["modified"] == ["west"]
    codes = {finding["code"] for finding in report["diagnostics"]}
    assert {"missing_endpoint", "unreachable", "invalid"} <= codes
    unreachable = next(finding for finding in report["diagnostics"] if finding["code"] == "unreachable")
    assert unreachable["node_ids"] == ["alpha"]
    assert unreachable["points"] == [[0, 0]]
    path = tmp_path / "invalid.catg"
    with pytest.raises(CatgValidationError):
        model.export(path)
    assert not path.exists()

    first = replace(original.reaches[0], additional_midpoints=(("bad",),))
    invalid_geometry = review_model(original.derive(reaches=(first, *original.reaches[1:])))
    assert invalid_geometry["model_sha256"] is None
    diagnostic = invalid_geometry["diagnostics"][-1]
    assert diagnostic["reach_ids"] == ["trunk"]
    assert diagnostic["points"] == [[5, 0], [6, 0], [8, 0]]
    json.dumps(invalid_geometry, allow_nan=False)


def test_operation_diagnostic_associates_node_and_reach() -> None:
    base = branched()
    latest = review_model(base.derive(operations=(CatgOperation.route("alpha", "west"), *base.operations[1:])))
    assert latest["model_sha256"] is None
    error = latest["diagnostics"][-1]
    assert error["node_ids"] == ["alpha"]
    assert error["reach_ids"] == ["west"]
    assert error["points"] == [[0, 0], [2, 0], [5, 0]]


def test_review_rejects_incompatible_and_malformed_baselines() -> None:
    model = branched()
    with pytest.raises(ValueError, match="unsupported schema_version"):
        review_model(model, {"schema_version": 2})
    baseline = review_model(model)
    baseline["feature_order"]["nodes"] = ["outlet", "alpha", "join", "alpha"]
    with pytest.raises(ValueError, match="invalid nodes"):
        review_model(model, baseline)


def test_raw_layer_diagnostics_for_inferred_and_explicit_links() -> None:
    layers = {
        "centroids": LayerData([{"id": "source"}], [[(0, 0)]]),
        "confluences": LayerData([{"id": "outlet", "out": 1}, {"id": "join", "out": 0}], [[(2, 0)], [(1, 0)]]),
        "reaches": LayerData([{"id": "link"}], [[(0, 0), (0.5, 0)]]),
    }
    findings = diagnostics_for_layers(layers)
    unsnapped = next(item for item in findings if item["code"] == "unsnapped")
    assert unsnapped["reach_ids"] == ["link"]
    assert unsnapped["points"][0] == [0.5, 0]
    assert any(item["code"] == "disconnected" and item["node_ids"] == ["source"] for item in findings)

    layers["reaches"] = LayerData([{"id": "link", "up_id": "source", "down_id": "join"}], [[(0, 0), (1, 0)]])
    assert any(item["code"] == "unreachable" for item in diagnostics_for_layers(layers))
    layers["controls"] = LayerData([{"kind": "storage", "ref_id": "store", "node_id": "join", "outlet_id": "outlet"}])
    assert diagnostics_for_layers(layers) == []
    layers["reaches"].xy[0][-1] = (0.5, 0)
    mismatch = next(item for item in diagnostics_for_layers(layers) if item["code"] == "endpoint")
    assert mismatch["node_ids"] == ["source", "join"]
    assert mismatch["reach_ids"] == ["link"]
    assert mismatch["points"] == [[0, 0], [0.5, 0]]
