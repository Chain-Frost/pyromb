"""Exercise the same saved GeoPackages that the QGIS provider consumes."""

import runpy
from copy import deepcopy
from pathlib import Path

import pytest

from pyromb.core.gis.geopackage import FIELDS, LayerData, create_template, load_layers, read_layers, read_model
from pyromb.review import review_model

ogr = pytest.importorskip("osgeo.ogr")
ROOT = Path(__file__).resolve().parents[1]
tutorial = runpy.run_path(str(ROOT / "examples/gis_catchment.py"))
legacy = runpy.run_path(str(ROOT / "examples/gis_legacy.py"))


def sql(path, statement):
    ds = ogr.Open(str(path), 1)
    ds.ExecuteSQL(statement)


def test_legacy_fixture_and_fixed_natural_slopes(tmp_path):
    path = tmp_path / "legacy.gpkg"
    legacy["export"](path)
    model = read_model(path)
    assert [op.code for op in model.operations] == [1, 3, 1, 4, 2, 3, 1, 2, 4, 5, 2, 7]
    assert sum(float(area.area_km2) for area in model.subareas) == pytest.approx(0.06)
    assert all(reach.slope_m_per_m == 0 for reach in model.reaches)
    ds = ogr.Open(str(path))
    for layer in ds:
        src = ogr.Open(str(ROOT / "tests/data" / (layer.GetName() + ".shp")))
        assert [f.geometry().ExportToWkb() for f in layer] == [f.geometry().ExportToWkb() for f in src.GetLayer(0)]
    ds = None
    sql(path, "UPDATE reaches SET s=0.1 WHERE id='r1'")
    with pytest.raises(ValueError, match="no slope operand"):
        read_model(path)


def _provider_layers(source, extension):
    names = ("basins", "centroids", "confluences", "reaches")
    data = {}
    for name in names:
        ds = ogr.Open(str(source / f"{name}.{extension}" if extension == "shp" else source))
        layer = ds.GetLayer(0) if extension == "shp" else ds.GetLayerByName(name)
        data[name] = LayerData([], crs=layer.GetSpatialRef().ExportToWkt())
        for feature in layer:
            data[name].rows.append(feature.items())
            shape = feature.GetGeometryRef()
            if name == "basins":
                shape = shape.GetGeometryRef(0)
            data[name].xy.append(shape.GetPoints())
    return data


def test_layers_match_saved_model_and_preserve_inputs(tmp_path):
    path = tmp_path / "authoring.gpkg"
    tutorial["write_layers"](path)
    layers = _provider_layers(path, "gpkg")
    layers["controls"] = LayerData([])
    row = layers["reaches"].rows[0]
    row["upstream_id"] = row["up_id"]
    row["up_id"] = None
    row["downstream_id"] = row.pop("down_id")
    original = deepcopy(layers)
    assert read_layers(layers).render() == read_model(path).render()
    assert layers == original

    row["up_id"] = "conflict"
    with pytest.raises(ValueError, match="conflicting upstream_id and up_id"):
        read_layers(layers)


def test_layers_support_explicit_legacy_natural_slope_adaptation(tmp_path):
    layers = _provider_layers(ROOT / "tests/data", "shp")
    original = deepcopy(layers)
    with pytest.raises(ValueError, match="no slope operand"):
        read_layers(layers)
    path = tmp_path / "legacy.gpkg"
    legacy["export"](path)
    assert read_layers(layers, legacy_natural_slopes=True).render() == read_model(path).render()
    assert layers == original


def test_saved_review_preserves_authoring_assumptions(tmp_path):
    path = tmp_path / "legacy.gpkg"
    legacy["export"](path)
    sql(path, "UPDATE reaches SET up_id=NULL, down_id=NULL, length_km=NULL")
    layers = load_layers(path)
    snapshot = deepcopy(layers)
    review = review_model(read_layers(layers, directory=path.parent))
    assert review == review_model(read_model(path))
    assert review["model_sha256"]
    assert any("directions were inferred" in assumption for assumption in review["assumptions"])
    assert any("Control order was generated" in assumption for assumption in review["assumptions"])
    assert any("routing length was calculated" in assumption for assumption in review["assumptions"])
    assert any("area was calculated from its polygon" in assumption for assumption in review["assumptions"])
    assert layers == snapshot


def test_split_template_rejects_existing_combined_package(tmp_path):
    path = tmp_path / "existing.gpkg"
    create_template(path, 28350)
    original = path.read_bytes()
    with pytest.raises(FileExistsError, match="existing.gpkg"):
        create_template(tmp_path, 28350)
    assert list(tmp_path.iterdir()) == [path]
    assert path.read_bytes() == original


def test_template_types_and_no_clobber(tmp_path):
    path = tmp_path / "advanced.gpkg"
    create_template(path, 28350, advanced=True)
    original = path.read_bytes()
    ds = ogr.Open(str(path))
    assert len(ds) == 7
    for layer in ds:
        assert [f.GetName() for f in layer.schema] == list(FIELDS[layer.GetName()])
        assert all(len(key) <= 10 for key in [f.GetName() for f in layer.schema])
    with pytest.raises(FileExistsError):
        create_template(path, 28350)
    assert path.read_bytes() == original
    with pytest.raises(ValueError, match="projected"):
        create_template(tmp_path / "degrees.gpkg", 4326)
    create_template(tmp_path / "split", 28350)
    with pytest.raises(FileExistsError):
        create_template(tmp_path / "split", 28350, advanced=True)
    assert len(list((tmp_path / "split").glob("*.gpkg"))) == 4


def test_mixed_grouping_and_explicit_order(tmp_path):
    path = tmp_path / "all.gpkg"
    tutorial["write_layers"](path)
    expected = read_model(path).render()
    folder = tmp_path / "mixed"
    folder.mkdir()
    source = ogr.Open(str(path))
    for name, tables in {"areas": ["centroids", "basins"], "points": ["confluences"], "links": ["reaches"]}.items():
        ds = ogr.GetDriverByName("GPKG").CreateDataSource(str(folder / f"{name}.gpkg"))
        for table in tables:
            ds.CopyLayer(source.GetLayerByName(table), table)
        ds = None
    assert read_model(folder).render() == expected
    create_template(tmp_path / "tables", 28350, advanced=True)
    controls = (tmp_path / "tables/controls.gpkg").rename(folder / "other.gpkg")
    sql(
        controls,
        """INSERT INTO controls(seq,kind,node_id,reach_id) VALUES
      (6,'output','O',NULL),(5,'add','C','R3'),(4,'join','C',NULL),
      (3,'start','B','R2'),(2,'store','C',NULL),(1,'start','A','R1')""",
    )
    assert read_model(folder).render() == expected
    layers = _provider_layers(path, "gpkg")
    control_source = ogr.Open(str(controls))
    layers["controls"] = LayerData([feature.items() for feature in control_source.GetLayer(0)])
    assert read_layers(layers).render() == expected
    control_source = None
    sql(controls, "UPDATE controls SET seq=2 WHERE seq=1")
    with pytest.raises(ValueError, match="controls.seq"):
        read_model(folder)
    (folder / "duplicate.gpkg").write_bytes(path.read_bytes())
    with pytest.raises(ValueError, match="Duplicate layer"):
        read_model(folder)


@pytest.mark.parametrize(
    ("statement", "message"),
    [
        ("UPDATE reaches SET up_id=NULL WHERE id='R1'", "up_id"),
        ("UPDATE confluences SET out=0", "exactly one outlet"),
        ("UPDATE centroids SET subarea_id='SB' WHERE id='A'", "duplicate subarea|duplicate subarea ID"),
        ("UPDATE reaches SET length_km=-1 WHERE id='R1'", "positive"),
        ("UPDATE centroids SET fi=1.1", "between 0 and 1"),
    ],
)
def test_bad_edits(tmp_path, statement, message):
    path = tmp_path / "bad.gpkg"
    tutorial["write_layers"](path)
    sql(path, statement)
    with pytest.raises(ValueError, match=message):
        read_model(path)
