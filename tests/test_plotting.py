"""Headless network plots preserve feature identities and source geometry."""

from io import BytesIO

import pytest
from matplotlib.figure import Figure
from test_catg_authoring import branched
from test_catg_topology import diversion
from test_topology_preflight import catchment

from pyromb.core.attributes.reach import Reach
from pyromb.network import Edge, Network, NodeView, inspect_network
from pyromb.plotting import plot_geometry, plot_incidence, plot_operations, plot_schematic


def test_figures_without_pyplot_or_edits():
    model = branched()
    before = model.render()
    figure = Figure()
    ax = figure.subplots()
    result = plot_geometry(
        model,
        ax=ax,
        show_details=True,
        show_ordinals=True,
        polygons={"source-b": [(4, 3), (5, 6), (6, 3)]},
        colour_by="impervious_fraction",
    )
    assert figure is result
    assert ax.get_aspect() == 1
    assert len(ax.patches) == 1
    labels = [t.get_text() for t in ax.texts]
    assert any("east [2]" in label and "4.000 km" in label for label in labels)
    assert any("source-b" in label and "30.0%" in label for label in labels)
    for fmt, signature in (("png", b"\x89PNG"), ("pdf", b"%PDF"), ("svg", b"<?xml")):
        buf = BytesIO()
        figure.savefig(buf, format=fmt)
        assert buf.getvalue().startswith(signature)
    assert model.render() == before


def test_schematic_and_stack():
    model = branched()
    for view in (model, model.derive(nodes=model.nodes[::-1])):
        ax = plot_schematic(view).axes[0]
        assert {t.get_text(): t.xy for t in ax.texts if t.get_text() in ("join", "outlet")} == {
            "join": (0, 1),
            "outlet": (0, 0),
        }
    operations = plot_operations(model).axes[0]
    assert any("op2 · code 3 · stack 1" in t.get_text() for t in operations.texts)
    assert any("op4 · code 4 · stack 0" in t.get_text() for t in operations.texts)
    assert sum(not t.get_text() for t in operations.texts) == 5
    operations.figure.savefig(BytesIO(), format="svg")


def test_before_connection_and_legacy_zero_index():
    model = catchment(edges=[Reach("r", [(10.1, 0), (0, 0)])])
    ax = plot_geometry(inspect_network(model)).axes[0]
    assert any("unsnapped" in t.get_text() and "0.1" in t.get_text() for t in ax.texts)
    assert not any(getattr(t, "arrow_patch", None) for t in ax.texts)
    ds, _ = catchment().connect()
    assert plot_incidence(ds).axes[0].lines[0].get_ydata().tolist() == [1]


def test_headless_and_cyclic():
    net = Network((NodeView("a", None), NodeView("b", None, True)), (Edge("e", "a", "b"),))
    with pytest.raises(ValueError, match="coordinates"):
        plot_geometry(net)
    assert len(plot_schematic(net).axes[0].lines) == 1
    with pytest.raises(ValueError, match="cyclic"):
        plot_schematic(Network(net.nodes, (*net.edges, Edge("f", "b", "a"))))


def test_inspection_document():
    doc = {
        "schema": "catg-network/1",
        "status": "parsed",
        "nodes": [dict(id="N1", x=1, y=0), dict(id="N2", x=2, y=0), dict(id="N3", x=3, y=0, outlet=True)],
        "reaches": [dict(id="R1", upstream="N1", downstream="N2", points=[[1.5, 1]], reach_type=2, slope_percent=2)],
        "storages": [dict(id="S", upstream="N2", downstream="N3", weir_count=1, pipe_groups=1)],
        "operations": [dict(id="op1", code="1", stack_depth=0, inputs=[], line=5)],
    }
    ax = plot_geometry(doc, show_details=True).axes[0]
    assert list(ax.lines[0].get_xdata()) == [1, 1.5, 2]
    assert any("0.02 m/m" in t.get_text() for t in ax.texts)
    assert {"Pipe", "Weir", "Storage"} <= {t.get_text() for t in ax.get_legend().texts}
    assert "L5" in plot_operations(doc).axes[0].texts[0].get_text()
    with pytest.raises(ValueError, match="parsed"):
        plot_geometry({**doc, "status": "partial"})


def test_parallel_links_remain_distinct():
    model = diversion()
    lines = plot_schematic(model).axes[0].lines
    assert list(lines[1].get_xdata()) != list(lines[2].get_xdata())
    view = plot_operations(model)
    assert sum("code 19" in artist.get_text() for artist in view.axes[0].texts) == 2


def test_invalid_type_keeps_draft_geometry():
    from dataclasses import replace

    model = branched()
    draft = model.derive(reaches=(replace(model.reaches[0], reach_type=9), *model.reaches[1:]))
    view = inspect_network(draft)
    assert view.edges[0].reach_type == "unknown"
    assert draft.validate()[0].message in view.diagnostics[-1].message
    assert list(plot_geometry(draft).axes[0].lines[0].get_xdata()) == [5, 6, 8]
