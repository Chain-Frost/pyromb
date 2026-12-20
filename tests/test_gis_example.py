"""Exercise the clean tutorial and reproduce the archived BC area audit."""

import math
import runpy
from decimal import Decimal
from itertools import combinations
from pathlib import Path

import pytest

from pyromb import CatgAreaProvenance

ogr = pytest.importorskip("osgeo.ogr")
example = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples" / "gis_catchment.py"))


def polygons(dataset):
    return {f.GetFID(): f.GetGeometryRef().Clone() for f in dataset.GetLayerByName("basins")}


def coverage(shapes):
    collection = ogr.Geometry(ogr.wkbMultiPolygon)
    for shape in shapes:
        collection.AddGeometry(shape)
    return collection.UnionCascaded().GetArea()


@pytest.mark.parametrize("variant", ["original", "corrected"])
def test_bc_overlap_is_independent_of_the_hole(variant: str) -> None:
    path = Path(__file__).parent / "data" / "bc_basins" / f"{variant}.gpkg"
    basins = polygons(ogr.Open(str(path), 0))
    repeated = math.fsum(p.GetArea() for p in basins.values()) - coverage(basins.values())
    assert repeated == pytest.approx(82499.662243, rel=0, abs=0.001)
    areas = {}
    for i, j in combinations(basins, 2):
        part = basins[i].Intersection(basins[j])
        if part.GetDimension() == 2:
            areas[i, j] = part.GetArea()
    # One additional intersection is at floating-point precision on GDAL 3.10.3.
    assert sum(area > 1 for area in areas.values()) == 26
    triple = basins[1].Intersection(basins[12]).Intersection(basins[13])
    assert triple.GetArea() == pytest.approx(3.477441, rel=0, abs=0.0001)
    assert math.fsum(areas.values()) - triple.GetArea() == pytest.approx(repeated, rel=0, abs=0.001)


def test_synthetic_project(tmp_path: Path) -> None:
    folder = tmp_path / "tutorial"
    example["export"](folder)
    path = folder / "synthetic.gpkg"
    dataset = ogr.Open(str(path), 0)
    assert {layer.GetName(): len(layer) for layer in dataset} == {
        "centroids": 3, "basins": 3, "confluences": 1, "reaches": 3,
    }
    assert all(layer.GetSpatialRef().GetAuthorityCode(None) == "28350" for layer in dataset)
    shapes = polygons(dataset).values()
    assert coverage(shapes) == math.fsum(p.GetArea() for p in shapes) == 4_000_000
    assert all(a.Touches(b) for a, b in combinations(shapes, 2))
    model = example["build_model"](path)
    sources = model.preview().sources
    assert [a.identifier for a in sources] == ["SA", "SB", "SC"]
    assert [a.area_km2 for a in sources] == [1, 1, 2]
    assert [a.impervious_fraction for a in sources] == [0, Decimal("0.25"), Decimal("0.1")]
    assert all(a.area_provenance == CatgAreaProvenance("geometry-derived", a.identifier) for a in sources)
    assert [r.length_km for r in model.reaches] == [Decimal("1.2"), Decimal("1.3"), Decimal("0.55")]
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    assert before["synthetic.catg"] == model.render().encode("ascii")
    with pytest.raises(FileExistsError):
        example["export"](folder)
    assert before == {p.name: p.read_bytes() for p in folder.iterdir()}


def test_synthetic_project_reader(tmp_path: Path) -> None:
    reader = pytest.importorskip("pyrorb.rorb_codec")
    folder = tmp_path / "tutorial"
    example["export"](folder)
    data = (folder / "synthetic.catg").read_bytes()
    parsed = reader.parse_catg(data)
    assert reader.original_bytes(parsed) == data
    assert [c.code for c in parsed.model.controls] == [1, 3, 1, 4, 2, 7]
    assert [a.area_km2 for a in parsed.model.subareas] == [1, 1, 2]
    assert [a.impervious_fraction for a in parsed.model.subareas] == [0, Decimal("0.25"), Decimal("0.1")]


def test_edited_project_rejects_overlapping_interiors(tmp_path: Path) -> None:
    path = tmp_path / "changed.gpkg"
    example["write_layers"](path)
    dataset = ogr.Open(str(path), 1)
    layer = dataset.GetLayerByName("basins")
    layer.SetAttributeFilter("id = 'SA'")
    feature = layer.GetNextFeature()
    feature.SetGeometry(ogr.CreateGeometryFromWkt(
        "POLYGON ((400000 6501000,401010 6501000,401010 6502000,400000 6502000,400000 6501000))"
    ))
    assert layer.SetFeature(feature) == 0
    dataset = None
    with pytest.raises(ValueError, match="overlap in area"):
        example["build_model"](path)
