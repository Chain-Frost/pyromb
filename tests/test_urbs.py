import csv
from io import StringIO

import pytest

import pyromb
from pyromb.core.attributes.basin import Basin
from pyromb.core.attributes.confluence import Confluence
from pyromb.core.attributes.reach import Reach
from pyromb.models.urbs import UrbsCatWriter


@pytest.mark.urbs
def test_urbs(vectors) -> None:
    model = pyromb.URBS()
    builder = pyromb.Builder()
    tr = builder.reach(vectors.reaches)
    tc = builder.confluence(vectors.confluences)
    tb = builder.basin(vectors.centroids, vectors.basins)

    catchment = pyromb.Catchment(tc, tb, tr)
    catchment.connect()
    traveller = pyromb.Traveller(catchment)

    urbs_vector = traveller.getVector(model)
    vec_content, cat_content = model.splitVector(urbs_vector)
    
    assert vec_content
    assert vec_content.startswith("URBS_Model")

    assert cat_content
    assert cat_content.startswith("Index,Name,Area,Imperviousness,IL,CL")


def _basin_rows(vec: str, cat: str) -> dict[int, tuple[str, float, float]]:
    rows = list(csv.DictReader(StringIO(cat)))
    by_index = {
        int(row["Index"]): (row["Name"], float(row["Area"]), float(row["Imperviousness"]))
        for row in rows
    }
    rain_indices = [
        int(line.split("#", 1)[1].split()[0])
        for line in vec.splitlines()
        if line.startswith(("RAIN #", "ADD RAIN #"))
    ]
    assert len(rows) == len(by_index) == len(rain_indices)
    assert set(by_index) == set(rain_indices)
    return by_index


@pytest.mark.urbs
@pytest.mark.parametrize(
    "reverse_nodes,reverse_reaches,expected",
    [
        (False, False, ["b1", "b2", "b4", "b3", "b5", "b6"]),
        (True, False, ["b1", "b2", "b4", "b3", "b5", "b6"]),
        (True, True, ["b3", "b5", "b2", "b1", "b4", "b6"]),
    ],
)
def test_six_basin_rain_commands_match_catchment_rows(
    vectors, reverse_nodes: bool, reverse_reaches: bool, expected: list[str],
) -> None:
    builder = pyromb.Builder()
    nodes = builder.confluence(vectors.confluences)
    basins = builder.basin(vectors.centroids, vectors.basins)
    reaches = builder.reach(vectors.reaches)
    if reverse_nodes:
        nodes.reverse()
        basins.reverse()
    if reverse_reaches:
        reaches.reverse()
    catchment = pyromb.Catchment(nodes, basins, reaches)
    catchment.connect()

    model = pyromb.URBS("example")
    vec, cat = model.splitVector(pyromb.Traveller(catchment).getVector(model))
    fractions = {"b2": 0.5, "b4": 0.2}
    expected_rows = {i: (name, 0.01, fractions.get(name, 0.0)) for i, name in enumerate(expected, 1)}
    assert _basin_rows(vec, cat) == expected_rows
    assert [row["Name"] for row in csv.DictReader(StringIO(cat))] == [basin.name for basin in basins]
    assert "ROUTE THRU #" in vec


def _chain(first_index: object, second_index: object) -> pyromb.Catchment:
    upper = Basin("Upper", 0, 0, 1.25, 0.2)
    lower = Basin("Lower", 1000, 0, 3.5, 0.7)
    setattr(upper, "index", first_index)
    setattr(lower, "index", second_index)
    catchment = pyromb.Catchment(
        [Confluence("Outlet", 3000, 0, True)],
        [lower, upper],
        [Reach("R1", [(0, 0), (1000, 0)]), Reach("R2", [(1000, 0), (3000, 0)])],
    )
    catchment.connect()
    return catchment


@pytest.mark.urbs
@pytest.mark.parametrize(
    "first_index,second_index,upper,lower",
    [(42, 7, 42, 7), (None, 1, 2, 1), (2, None, 2, 1)],
)
def test_explicit_indices_are_reserved(first_index: int | None, second_index: int | None, upper: int, lower: int) -> None:
    model = pyromb.URBS()
    vec, cat = model.splitVector(pyromb.Traveller(_chain(first_index, second_index)).getVector(model))
    assert _basin_rows(vec, cat) == {upper: ("Upper", 1.25, 0.2), lower: ("Lower", 3.5, 0.7)}
    assert f"RAIN #{upper} L=1.000" in vec.splitlines()[-4]
    assert f"ADD RAIN #{lower} L=2.000" in vec.splitlines()[-3]


@pytest.mark.urbs
@pytest.mark.parametrize("invalid", [7, 0, -1, True, 2.5, "3"])
def test_invalid_explicit_indices_are_rejected(invalid: object) -> None:
    with pytest.raises(ValueError, match="index"):
        pyromb.Traveller(_chain(invalid, 7)).getVector(pyromb.URBS())


@pytest.mark.urbs
def test_direct_catchment_writer_keeps_optional_mapping() -> None:
    traveller = pyromb.Traveller(_chain(None, None))
    writer = UrbsCatWriter()
    default = list(csv.DictReader(StringIO(writer.build_cat_file(traveller))))
    mapped = list(csv.DictReader(StringIO(writer.build_cat_file(traveller, {1: 15, 2: 30}))))
    assert [(row["Index"], row["Name"]) for row in default] == [("1", "Lower"), ("2", "Upper")]
    assert [(row["Index"], row["Name"]) for row in mapped] == [("15", "Lower"), ("30", "Upper")]
