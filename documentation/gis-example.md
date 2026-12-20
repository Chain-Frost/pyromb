# Build a synthetic catchment from GIS layers

Use this example for a first GIS export. The coordinates and catchment are
invented. Nothing here delineates or repairs an actual BC basin.

From the repository root, use a Python environment with the reviewed Pyromb
writer and GDAL's Python bindings including OGR, GEOS and GeoPackage support.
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
them through OGR. The draft declares source order and connectivity.
`Builder.catg_from_layers` fills the draft's temporary zero areas, fractions
and lengths from the data before validation. Polygon IDs match centroid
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
separate. For layer requirements see [GIS authoring](catg_gis_preflight.md).

## Why the archived BC files are negative tests

[The archived pair](../tests/data/bc_basins/README.md) contains 15 polygons
per file. All 15 centroids have unambiguous assignments. That alone cannot
establish that the polygons cover each square metre only once.

An independent OGR overlay in projected metres produced the following
areas on GDAL 3.10.3. Each row uses the unrounded values for subtraction.

| GeoPackage | Sum (m²) | Union (m²) | Repeated area (m²) |
| --- | ---: | ---: | ---: |
| original | 1,630,414,066.303 | 1,630,331,566.641 | 82,499.662 |
| corrected | 1,630,414,071.586 | 1,630,331,571.923 | 82,499.662 |

Filling the 5.283 m² hole in feature 6 raised both totals equally.
The exterior boundaries still cross. Features 2 and 4 alone share
11,983.855 m². Of the 27 positive pairwise intersections, 26 exceed
1 m². The remaining intersection between features 0 and 4 is about
3.7 × 10⁻⁹ m² and may depend on floating-point overlay behaviour.
The 1 m² distinction describes the results only. The writer still rejects
positive-area overlaps.

Summing pair intersections gives 82,503.140 m². The 3.477 m² shared
by features 1, 12 and 13 contributes three pairs but only two extra
copies of the same area. Removing the extra count reconciles the
pairwise result with the sum minus union, about 8.25 ha.

These files alone cannot establish which basin should own the shared
land. Retain both for regression tests. Repair real boundaries against
authoritative delineations before using them in a model.

Reproduce the overlay and test the generated project with
`python -m pytest -q tests/test_gis_example.py`. The tests include a
deliberate overlap that leaves all three centroid assignments unchanged.
