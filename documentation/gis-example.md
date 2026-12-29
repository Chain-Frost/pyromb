# Build a synthetic catchment from GIS layers

Use this example for a first GIS export. The three synthetic basins
form a small network with one outlet.

From the repository root, use a Python environment with PyRomb installed
and GDAL's Python bindings including OGR, GEOS and GeoPackage support.
PyRORB is optional for readback. Choose a new output directory.

```sh
python examples/gis_catchment.py scratch/tutorial
```

Open `scratch/tutorial/synthetic.gpkg` in QGIS and load all four layers.
The two western squares share an edge. Both drain into the larger eastern
rectangle. The three polygons tile a 2 km by 2 km square in EPSG:28350.
The `centroids` layer contains the three sources. Source C also receives the
two branches. The `confluences` layer contains only the outlet O. The
`reaches` layer declares physical flow direction and engineering length.

| Basin | Source | Area (km²) | Impervious fraction | Reach | Downstream | Length (km) |
| --- | --- | ---: | ---: | --- | --- | ---: |
| SA | A | 1 | 0 | R1 | C | 1.20 |
| SB | B | 1 | 0.25 | R2 | C | 1.30 |
| SC | C | 2 | 0.10 | R3 | O | 0.55 |

The [example](../examples/gis_catchment.py) writes the layers and reopens
them through OGR. The [GeoPackage reader](gis-editing.md) builds the control order from the directed reaches.
The existing builder supplies areas, fractions and lengths before validation. Polygon IDs match centroid
`subarea_id` values even when layer row order differs. The reach lengths
are explicit inputs, independent of the straight lines on the map.

The second output, `synthetic.catg`, uses GE 6.45. Its controls generate A,
store its hydrograph, generate B, combine the branches, add C and route
to O, then print the outlet hydrograph. For optional readback run

```python
from pathlib import Path
from pyrorb.rorb_codec import parse_catg

model = parse_catg(Path("scratch/tutorial/synthetic.catg").read_bytes()).model
assert [control.code for control in model.controls] == [1, 3, 1, 4, 2, 7]
assert sum(area.area_km2 for area in model.subareas) == 4
```

This exercise checks geometry, authoring and readback. Native execution is
separate. To edit and re-export the model, follow the
[QGIS exercises](gis-editing.md#worked-examples).
