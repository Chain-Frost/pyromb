"""Create a synthetic four-layer GeoPackage and build a CATG from the saved layers."""

from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path

from osgeo import ogr, osr

from pyromb import Builder, CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea, VectorLayer

D = Decimal
EPSG = 28350


def write_layers(path: Path) -> None:
    """Use synthetic metre coordinates in GDA94 / MGA zone 50."""
    if path.exists():
        raise FileExistsError(path)
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(EPSG)
    dataset = ogr.GetDriverByName("GPKG").CreateDataSource(str(path))

    def layer(name: str, kind: int, fields: dict[str, int], rows: list[tuple[str, tuple]]) -> None:
        target = dataset.CreateLayer(name, crs, kind)
        for field, field_type in fields.items():
            target.CreateField(ogr.FieldDefn(field, field_type))
        for wkt, values in rows:
            feature = ogr.Feature(target.GetLayerDefn())
            feature.SetGeometry(ogr.CreateGeometryFromWkt(wkt))
            for field, value in zip(fields, values, strict=True):
                feature.SetField(field, value)
            target.CreateFeature(feature)

    text, real, integer = ogr.OFTString, ogr.OFTReal, ogr.OFTInteger
    # Deliberately vary row order. Polygon membership follows subarea_id.
    layer("basins", ogr.wkbPolygon, {"id": text}, [
        ("POLYGON ((401000 6500000,402000 6500000,402000 6502000,401000 6502000,401000 6500000))", ("SC",)),
        ("POLYGON ((400000 6501000,401000 6501000,401000 6502000,400000 6502000,400000 6501000))", ("SA",)),
        ("POLYGON ((400000 6500000,401000 6500000,401000 6501000,400000 6501000,400000 6500000))", ("SB",)),
    ])
    layer("centroids", ogr.wkbPoint, {"id": text, "subarea_id": text, "fi": real}, [
        ("POINT (400500 6500500)", ("B", "SB", 0.25)),
        ("POINT (401500 6501000)", ("C", "SC", 0.10)),
        ("POINT (400500 6501500)", ("A", "SA", 0.0)),
    ])
    layer("confluences", ogr.wkbPoint, {"id": text, "out": integer}, [
        ("POINT (402000 6501000)", ("O", 1)),
    ])
    layer("reaches", ogr.wkbLineString, {
        "id": text, "upstream_id": text, "downstream_id": text, "length_km": real, "t": integer, "s": real,
    }, [
        ("LINESTRING (400500 6501500,401500 6501000)", ("R1", "A", "C", 1.20, 1, 0.0)),
        ("LINESTRING (400500 6500500,401500 6501000)", ("R2", "B", "C", 1.30, 1, 0.0)),
        ("LINESTRING (401500 6501000,402000 6501000)", ("R3", "C", "O", 0.55, 1, 0.0)),
    ])
    dataset = None  # Flush the GeoPackage before reopening.


class ExampleLayer(VectorLayer):
    """Expose the example's named XY layers after checking provider metadata."""

    def __init__(self, dataset: ogr.DataSource, name: str, kind: int) -> None:
        layer = dataset.GetLayerByName(name)
        expected = osr.SpatialReference()
        expected.ImportFromEPSG(EPSG)
        if layer is None or layer.GetSpatialRef() is None or not layer.GetSpatialRef().IsSame(expected):
            raise ValueError(f"Expected layer {name} in EPSG:{EPSG}")
        self.rows = []
        for feature in layer:
            shape = feature.GetGeometryRef()
            if shape is None or shape.GetGeometryType() != kind or shape.IsEmpty():
                raise ValueError(f"Unexpected geometry in {name}")
            if kind == ogr.wkbPolygon:
                if shape.GetGeometryCount() != 1:
                    raise ValueError("The example requires one exterior ring and no holes")
                shape = shape.GetGeometryRef(0)
            self.rows.append((shape.GetPoints(), feature.items()))

    def geometry(self, i: int) -> list[tuple[float, float]]:
        return self.rows[i][0]

    def record(self, i: int) -> dict[str, object]:
        return self.rows[i][1]

    def __len__(self) -> int:
        return len(self.rows)


def build_model(path: Path) -> CatgModel:
    """Bind layer values to the explicitly ordered two-branch network."""
    dataset = ogr.Open(str(path), 0)
    if dataset is None:
        raise ValueError(f"Cannot open {path}")
    # Builder supplies areas, FI, reach lengths, types and slopes from the layers.
    draft = CatgModel(
        "Synthetic GIS tutorial", CatgProfile.GE_645,
        nodes=(CatgNode("A", "A", 0, 2), CatgNode("B", "B", 0, 0),
               CatgNode("C", "C", 2, 1), CatgNode("O", "O", 3, 1, outlet=True)),
        reaches=(CatgReach("R1", "R1", "A", "C", D(0), D(0), 1, 1.5),
                 CatgReach("R2", "R2", "B", "C", D(0), D(0), 1, 0.5),
                 CatgReach("R3", "R3", "C", "O", D(0), D(0), 2.5, 1)),
        subareas=tuple(CatgSubarea("S" + key, key, D(0), D(0)) for key in "ABC"),
        operations=(CatgOperation(1, "A", "R1", "SA"), CatgOperation(3, "C"),
                    CatgOperation(1, "B", "R2", "SB"), CatgOperation(4, "C"),
                    CatgOperation(2, "C", "R3", "SC"), CatgOperation(7, "O", physical_print="Outlet")),
    )
    return Builder().catg_from_layers(
        draft,
        basins=ExampleLayer(dataset, "basins", ogr.wkbPolygon),
        centroids=ExampleLayer(dataset, "centroids", ogr.wkbPoint),
        confluences=ExampleLayer(dataset, "confluences", ogr.wkbPoint),
        reaches=ExampleLayer(dataset, "reaches", ogr.wkbLineString),
        crs=dict.fromkeys(("basins", "centroids", "confluences", "reaches"), f"EPSG:{EPSG}"),
        endpoint_tolerance_m=0,
    )


def export(directory: Path) -> None:
    """Create a fresh tutorial directory. Leave existing work untouched."""
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "synthetic.gpkg"
    write_layers(path)
    build_model(path).export(directory / "synthetic.catg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New output directory")
    ogr.UseExceptions()
    export(parser.parse_args().directory)
