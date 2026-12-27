"""Create editable synthetic GeoPackages for fixed storage and diversion."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Literal

from osgeo import ogr

from pyromb.core.gis.geopackage import create_template, read_model

_Example = Literal["storage", "diversion"]


def _append(package: Path, table: str, *, wkt: str | None = None, **fields: str | int | float) -> None:
    source = ogr.Open(str(package / f"{table}.gpkg"), 1)
    layer = source.GetLayerByName(table)
    feature = ogr.Feature(layer.GetLayerDefn())
    for key, value in fields.items():
        feature.SetField(key, value)
    if wkt is not None:
        feature.SetGeometry(ogr.CreateGeometryFromWkt(wkt))
    if layer.CreateFeature(feature) != 0 or layer.SyncToDisk() != 0:
        raise OSError(f"Unable to write {table} to {package}")


def build_example(directory: Path, example: _Example) -> None:
    """Create a synthetic example with one projected GeoPackage per layer."""
    create_template(directory, 7855, advanced=True)
    coordinates = {
        "source": "300000 5800000", "site": "300600 5800000",
        "join": "301100 5800000", "outlet": "301600 5800000",
    }
    _append(directory, "basins", id="B1", wkt=(
        "POLYGON ((299500 5799500, 300500 5799500, 300500 5800500, 299500 5800500, 299500 5799500))"
    ))
    _append(directory, "centroids", id="source", subarea_id="B1", fi=0, wkt=f"POINT ({coordinates['source']})")
    for node_id in ("site", "join", "outlet"):
        settings = {"profile": "002", "title": f"GIS {example} example"} if node_id == "outlet" else {}
        _append(directory, "confluences", id=node_id, out=int(node_id == "outlet"),
                wkt=f"POINT ({coordinates[node_id]})", **settings)

    def reach(reach_id: str, upstream: str, downstream: str, mid: str | None = None) -> None:
        vertices = [coordinates[upstream], coordinates[downstream]]
        if mid is not None:
            vertices.insert(1, mid)
        _append(directory, "reaches", id=reach_id, up_id=upstream, down_id=downstream,
                t=1, s=0, wkt=f"LINESTRING ({', '.join(vertices)})")

    def control(sequence: int, kind: str, node_id: str, **fields: str | int | float) -> None:
        _append(directory, "controls", seq=sequence, kind=kind, node_id=node_id, **fields)

    reach("head", "source", "site")
    reach("tail", "join", "outlet")
    control(1, "start", "source", reach_id="head")

    if example == "storage":
        control(2, "storage", "site", ref_id="S1", station="Detention", method="weir",
                outlet_id="join", hs_method="table", datum="Synthetic datum", weir_coef=1.6)
        _append(directory, "structures", ref_id="S1", role="weir", child_seq=1, crest_m=2, length_m=3)
        _append(directory, "curves", ref_id="S1", role="hs", child_seq=2, x=5, y=1000)
        _append(directory, "curves", ref_id="S1", role="hs", child_seq=1, x=0, y=0)
        control(3, "route", "join", reach_id="tail")
        control(4, "output", "outlet", station="Outlet")
        return

    reach("main", "site", "join")
    reach("effluent", "site", "join", "300850 5800200")
    control(2, "transfer", "site", ref_id="T1", station="Split", code="19", method="table",
            direction=-1, store_id=23, rejoin_id="join")
    _append(directory, "curves", ref_id="T1", role="qd", child_seq=1, x=0, y=0)
    _append(directory, "curves", ref_id="T1", role="qd", child_seq=2, x=10, y=2)
    _append(directory, "structures", ref_id="T1", role="main", child_seq=1, reach_id="main")
    _append(directory, "structures", ref_id="T1", role="effluent", child_seq=1, reach_id="effluent")
    control(3, "route", "site", reach_id="effluent")
    control(4, "output", "join", station="Effluent", ref_id="effluent-output")
    control(5, "store", "join")
    control(6, "transfer", "site", ref_id="T2", station="Recovery", code="19",
            method="stored", direction=1, store_id=23)
    control(7, "route", "site", reach_id="main")
    control(8, "output", "join", station="Main", ref_id="main-output")
    control(9, "join", "join")
    control(10, "route", "join", reach_id="tail")
    control(11, "output", "outlet", station="Outlet")


def main() -> None:
    """Generate and render the two examples in separate output directories."""
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    for example in ("storage", "diversion"):
        folder = args.directory / example
        build_example(folder, example)
        rendered = read_model(folder).render()
        with (folder / "catchment.catg").open("x", encoding="ascii", newline="\n") as stream:
            stream.write(rendered)


if __name__ == "__main__":
    main()
