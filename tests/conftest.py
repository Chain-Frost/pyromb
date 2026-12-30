import os
from collections import namedtuple
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

import pytest

from pyromb import VectorLayer


_RELEASED_READERS = {"26.12.20.1", "26.12.21.1"}


@pytest.fixture(scope="session")
def released_reader() -> bool:
    """Choose the expected contract independently of the parser result."""
    override = os.environ.get("PYROMB_PYRORB_READER")
    if override is not None:
        if override != "pinned" and override not in _RELEASED_READERS:
            pytest.fail(f"PYROMB_PYRORB_READER must be pinned or one of {sorted(_RELEASED_READERS)}")
        return override in _RELEASED_READERS
    try:
        package = distribution("pyrorb")
    except PackageNotFoundError:
        return False
    reader = pytest.importorskip("pyrorb")
    # A source checkout can shadow a different installed distribution.
    return package.version in _RELEASED_READERS and Path(reader.__file__).resolve() == Path(
        package.locate_file("pyrorb/__init__.py")
    ).resolve()


class Vector(VectorLayer):
    """Read the tracked fixtures using QGIS's bundled OGR."""

    def __init__(self, path: str) -> None:
        from osgeo import ogr

        self.dataset = ogr.Open(path)
        if self.dataset is None:
            raise ValueError("Could not open test fixture")
        self.features = list(self.dataset.GetLayer())

    def geometry(self, i: int) -> list[tuple[float, float]]:
        from osgeo import ogr

        geometry = self.features[i].GetGeometryRef()
        if geometry is None:
            return []
        if geometry.GetGeometryType() == ogr.wkbPolygon:
            # Match QVectorLayer.vertices(): retain each ring's closing vertex.
            return [
                (point[0], point[1])
                for index in range(geometry.GetGeometryCount())
                for point in geometry.GetGeometryRef(index).GetPoints()
            ]
        elif geometry.GetGeometryType() not in (ogr.wkbPoint, ogr.wkbLineString):
            raise ValueError("Unsupported test fixture geometry")
        return [(p[0], p[1]) for p in geometry.GetPoints()]

    def record(self, i: int) -> dict[str, object]:
        return self.features[i].items()

    def __len__(self) -> int:
        return len(self.features)


@pytest.fixture
def vectors() -> tuple[Vector,...]:
    """
    Returns:
        namedtuple['basin','centroid','confluence','reach']: The vectors to build the catchment.
    """
    root = os.path.dirname(os.path.abspath(__file__))
    basin_vector = Vector(os.path.join(root,'./data', 'basins.shp'))
    centroid_vector = Vector(os.path.join(root, './data', 'centroids.shp'))
    confluence_vector = Vector(os.path.join(root, './data', 'confluences.shp'))
    reach_vector = Vector(os.path.join(root, './data', 'reaches.shp'))

    nt = namedtuple('vectors', ['basins', 'centroids', 'confluences', 'reaches'])

    return nt(basin_vector, centroid_vector, confluence_vector, reach_vector)
