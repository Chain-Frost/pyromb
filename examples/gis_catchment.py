"""Create a synthetic four-layer GeoPackage and build a CATG from the saved layers."""

from __future__ import annotations

import argparse
from pathlib import Path

from osgeo import ogr

from pyromb.core.gis.geopackage import create_template
from pyromb.core.gis.geopackage import read_model as build_model

EPSG = 28350


def write_layers(path: Path) -> None:
    """Use synthetic metre coordinates in GDA94 / MGA zone 50."""
    create_template(path, EPSG)
    dataset = ogr.Open(str(path), 1)

    def layer(name: str, kind: int, fields: dict[str, int], rows: list[tuple[str, tuple]]) -> None:
        target = dataset.GetLayerByName(name)
        assert target.GetGeomType() == kind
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
        "id": text, "up_id": text, "down_id": text, "length_km": real, "t": integer, "s": real,
    }, [
        ("LINESTRING (400500 6501500,401500 6501000)", ("R1", "A", "C", 1.20, 1, 0.0)),
        ("LINESTRING (400500 6500500,401500 6501000)", ("R2", "B", "C", 1.30, 1, 0.0)),
        ("LINESTRING (401500 6501000,402000 6501000)", ("R3", "C", "O", 0.55, 1, 0.0)),
    ])
    dataset = None  # Flush the GeoPackage before reopening.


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
