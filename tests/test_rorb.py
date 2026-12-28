from unittest.mock import Mock

import pytest

import pyromb
from pyromb.core.attributes.basin import Basin
from pyromb.core.attributes.confluence import Confluence
from pyromb.core.attributes.reach import Reach
from pyromb.core.gis import connected
from pyromb.models import catg


@pytest.mark.rorb
def test_rorb(vectors) -> None:
    model = pyromb.RORB()
    builder = pyromb.Builder()
    tr = builder.reach(vectors.reaches)
    tc = builder.confluence(vectors.confluences)
    tb = builder.basin(vectors.centroids, vectors.basins)

    catchment = pyromb.Catchment(tc, tb, tr)
    catchment.connect()
    traveller = pyromb.Traveller(catchment)

    control_str = traveller.getVector(model)

    assert control_str
    assert control_str.startswith("REACH")


def branched_catchment() -> pyromb.Catchment:
    catchment = pyromb.Catchment(
        [Confluence("J", 5000, 0), Confluence("O", 7500, 0, True)],
        [Basin("A", 0, 0, 1.25, 0.2), Basin("B", 5000, 4000, 2.5, 0.3)],
        [Reach("R2", [(5000, 4000), (5000, 0)]),
         Reach("R1", [(0, 0), (5000, 0)]),
         Reach("R3", [(5000, 0), (7500, 0)])],
    )
    catchment.connect()
    return catchment


def test_rorb_compiles_and_renders_in_connected_branch_order(monkeypatch: pytest.MonkeyPatch) -> None:
    compile_operations = Mock(wraps=connected.auto_operations)
    render = Mock(wraps=catg.render_ordered_catg)
    monkeypatch.setattr(connected, "auto_operations", compile_operations)
    monkeypatch.setattr(catg, "render_ordered_catg", render)

    output = pyromb.Traveller(branched_catchment()).getVector(pyromb.RORB())

    compile_operations.assert_called_once()
    render.assert_called_once()
    drawing, records = output.split("C END RORB_GE\n", 1)
    reach_rows = drawing.split("C #REACHES\n", 1)[1].splitlines()[1:10:3]
    assert [row.split()[2:5] for row in reach_rows] == [
        ["R2", "1", "3"], ["R1", "2", "3"], ["R3", "3", "4"],
    ]
    lines = records.splitlines()
    assert lines[:10] == ["C", "0", "1,1,4.000,-99", "3", "1,1,5.000,-99", "4", "5,1,2.500,-99", "7", "", "0"]
    assert lines[12].split() == ["2.50000,", "1.25000,"]
    assert lines[16].split() == ["0.30000,", "0.20000,"]


def test_rorb_reuses_writer_with_fresh_traveller(monkeypatch: pytest.MonkeyPatch) -> None:
    catchment = branched_catchment()
    writer = pyromb.RORB()
    traveller = pyromb.Traveller(catchment)

    with monkeypatch.context() as patch:
        def failed_render(*args: object, **kwargs: object) -> str:
            raise ValueError("render failure")

        patch.setattr(catg, "render_ordered_catg", failed_render)
        with pytest.raises(ValueError, match="render failure"):
            traveller.getVector(writer)
        assert traveller.position() == traveller.getStart()

    output = traveller.getVector(writer)
    assert traveller.position() == traveller.down(traveller.getStart())
    with pytest.raises(ValueError, match="fresh Traveller"):
        traveller.getVector(writer)
    assert pyromb.Traveller(catchment).getVector(writer) == output

    partial = pyromb.Traveller(catchment)
    position = partial.next()
    with pytest.raises(ValueError, match="fresh Traveller"):
        partial.getVector(writer)
    assert partial.position() == position


def test_connected_tables_and_graphics_round_from_original_values() -> None:
    basin = Basin("A", 0, 0, 1.2345649, 0.1234549)
    catchment = pyromb.Catchment(
        [Confluence("O", 1000, 0, True)], [basin], [Reach("R", [(0, 0), (1000, 0)])],
    )
    catchment.connect()
    drawing, vector = pyromb.Traveller(catchment).getVector(pyromb.RORB()).split("C END RORB_GE")
    assert "1.234565" in drawing and "0.123455" in drawing
    assert "1.23456," in vector and "0.12345," in vector
