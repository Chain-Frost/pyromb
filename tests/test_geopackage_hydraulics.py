"""Exercise hydraulic schemas through saved GeoPackages and the CATG writer."""

import runpy
from decimal import Decimal
from pathlib import Path

import pytest

from pyromb.core.gis.geopackage import read_model
from pyromb.models.catg_transfers import CatgStoredHydrograph, CatgTransferTable
from pyromb.models.storage import ElevationStorageTable, FreeWeirDischarge


@pytest.fixture
def build_example():
    pytest.importorskip("osgeo.ogr")
    script = Path(__file__).resolve().parents[1] / "examples" / "gis_hydraulics.py"
    return runpy.run_path(str(script))["build_example"]


def test_geopackage_storage_render(tmp_path, build_example):
    build_example(tmp_path, "storage")
    model = read_model(tmp_path)
    operation = model.operations[1]
    assert operation.storage_outlet_id == "join"
    assert isinstance(operation.storage.discharge, FreeWeirDischarge)
    assert operation.storage.discharge.weirs[0].length_m == 3
    assert isinstance(operation.storage.elevation_storage, ElevationStorageTable)
    assert operation.storage.elevation_storage.pairs == ((Decimal(0), Decimal(0)), (Decimal(5), Decimal(1000)))
    assert model.preview().storages[0].storage_id == "S1"
    assert "6\nDetention\n3,0,1\n2.0,3.0,1.6,-99\n" in model.render()


def test_geopackage_diversion_render(tmp_path, build_example):
    build_example(tmp_path, "diversion")
    model = read_model(tmp_path)
    split = model.operations[1].transfer
    recovery = model.operations[5].transfer
    assert isinstance(split.definition, CatgTransferTable)
    assert split.diversion.effluent_reach_ids == ("effluent",)
    assert split.diversion.main_reach_ids == ("main",)
    assert split.diversion.rejoin_node_id == "join"
    assert recovery.definition == CatgStoredHydrograph(23)
    assert [item.physical_label for item in model.preview().outputs] == ["Effluent", "Main", "Outlet"]
    result = model.render()
    assert "19,3,0,-1,23\nSplit\n2\n0.0,0.0,10.0,2.0,-99\n" in result
    assert "19,2,0,1,23,-99\n" in result


@pytest.mark.parametrize("example", ["storage", "diversion"])
def test_hydraulic_layout_parity(tmp_path, build_example, example):
    """Keep child tables bound to controls when regrouping the seven layers."""
    from osgeo import ogr

    split = tmp_path / "split"
    build_example(split, example)
    expected = read_model(split).render()
    driver = ogr.GetDriverByName("GPKG")
    spatial = ("basins", "centroids", "confluences", "reaches")
    tables = ("controls", "structures", "curves")

    def combine(path, names):
        target = driver.CreateDataSource(str(path))
        for name in names:
            source = ogr.Open(str(split / f"{name}.gpkg"))
            assert target.CopyLayer(source.GetLayerByName(name), name) is not None

    shared = tmp_path / "shared.gpkg"
    combine(shared, spatial + tables)
    assert read_model(shared).render() == expected

    grouped = tmp_path / "grouped"
    grouped.mkdir()
    combine(grouped / "geometry.gpkg", spatial)
    combine(grouped / "hydraulics.gpkg", tables)
    assert read_model(grouped).render() == expected


def test_inferred_storage_edges_are_directed(tmp_path, build_example):
    from osgeo import ogr

    build_example(tmp_path, "storage")
    expected = read_model(tmp_path).render()
    reaches = ogr.Open(str(tmp_path / "reaches.gpkg"), 1)
    reaches.ExecuteSQL("UPDATE reaches SET up_id=NULL, down_id=NULL")
    reaches = None
    assert read_model(tmp_path).render() == expected
    controls = ogr.Open(str(tmp_path / "controls.gpkg"), 1)
    controls.ExecuteSQL("UPDATE controls SET node_id='join', outlet_id='site' WHERE kind='storage'")
    controls = None
    with pytest.raises(ValueError, match="disconnected"):
        read_model(tmp_path)
