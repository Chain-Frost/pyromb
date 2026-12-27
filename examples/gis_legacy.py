"""Rebuild the legacy six-basin diagram in the current editable GeoPackage template."""

import argparse
from pathlib import Path

from osgeo import ogr

from pyromb.core.gis.geopackage import create_template, read_model


def export(path: Path) -> None:
    """Copy the synthetic fixture, preserving its geometry and correcting unused slopes."""
    root = Path(__file__).resolve().parents[1] / "tests" / "data"
    create_template(path, 7855)
    output = ogr.Open(str(path), 1)
    for layer in output:
        name = layer.GetName()
        source = ogr.Open(str(root / f"{name}.shp"), 0)
        for old in source.GetLayer(0):
            feature = ogr.Feature(layer.GetLayerDefn())
            feature.SetGeometry(old.GetGeometryRef())
            for field, value in old.items().items():
                if name == "reaches" and field == "s" and old["t"] == 1:
                    value = 0
                feature.SetField(field, value)
            if layer.CreateFeature(feature) != 0:
                raise OSError(f"Cannot create {name} {old['id']}")
    output = None
    read_model(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="New .gpkg file")
    ogr.UseExceptions()
    export(parser.parse_args().path)
