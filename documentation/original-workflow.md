# Build RORB, URBS and WBNM inputs from four shapefiles

Use the same connected catchment for each writer. The example builds a RORB
CATG, a WBNM template and a pair of URBS strings for inspection. **The URBS
indices disagree on this example.** Check the [URBS limitation](#urbs)
before using any generated files.

For QGIS editing, templates and additional RORB controls, follow the
[GIS editing guide](gis-editing.md).

## Prepare the layers

Keep each shapefile with its sidecars, including the DBF, SHX and PRJ.
Verify that all four layers share a projected CRS in metres. The original
Builder interface receives coordinates without checking the CRS.

| File | Geometry | Required attributes |
| --- | --- | --- |
| `basins.shp` | Single polygons without holes or overlapping interiors | None. Geometry determines area in km². |
| `centroids.shp` | One point strictly inside each basin | `id` for the basin name, `fi` for impervious fraction from 0 to 1 |
| `confluences.shp` | Junction and outlet points | `id`, numeric `out` set to 1 at the single outlet and 0 elsewhere |
| `reaches.shp` | Single lines joining two nodes | `id`, integer `t` (1 natural, 2 unlined, 3 lined, 4 drowned), non-negative slope `s` in m/m |

Use unique IDs across centroids, confluences and reaches. Snap each reach
endpoint to exactly one centroid or confluence. Split lines at junctions.
The default connection tolerance is 0.000001 map units. Each non-outlet
node needs one downstream path to the outlet.

## Try the six-basin example

Run this Python block from the repository root with PyRomb and the GDAL
Python bindings installed. It reads the [sample layers](../tests/data)
and creates a new output directory. Choose another directory for a repeat run.

```python
from pathlib import Path

from osgeo import ogr

from pyromb import RORB, URBS, WBNM, Builder, Catchment, Traveller
from pyromb.core.gis.geopackage import LayerData


ogr.UseExceptions()

def read_layer(name: str) -> LayerData:
    source = ogr.Open(f"tests/data/{name}.shp")
    if source is None:
        raise ValueError(f"Cannot open {name}")
    layer = LayerData([])
    for feature in source.GetLayer():
        shape = feature.GetGeometryRef()
        if name == "basins":
            if shape.GetGeometryType() != ogr.wkbPolygon or shape.GetGeometryCount() != 1:
                raise ValueError("Expected a single polygon without holes")
            shape = shape.GetGeometryRef(0)
        layer.rows.append(feature.items())
        layer.xy.append([(x, y) for x, y, *_ in shape.GetPoints()])
    return layer


builder = Builder()
catchment = Catchment(
    builder.confluence(read_layer("confluences")),
    builder.basin(read_layer("centroids"), read_layer("basins")),
    builder.reach(read_layer("reaches")),
)
catchment.connect()

rorb = Traveller(catchment).getVector(RORB())
urbs = URBS("example")
vec, cat = urbs.splitVector(Traveller(catchment).getVector(urbs))
wbnm = Traveller(catchment).getVector(WBNM())

out = Path("scratch/four-layers")
out.mkdir(parents=True, exist_ok=False)
(out / "example.catg").write_bytes(rorb.encode("ascii"))
(out / "example.wbn").write_bytes(wbnm.encode("ascii"))
print(vec, cat, sep="\n")
```

Use a fresh `Traveller` for each export. Check the six basin areas against
the source polygons (0.01 km² each here) and confirm that the network drains
to `c1`. File generation alone cannot establish solver acceptance.

## RORB

Open `example.catg` as text and check the reach lengths, subarea order,
impervious fractions and outlet print. The [connected-catchment adapter](catg_authoring.md#connected-catchments)
uses automatic routing. Use the typed API for explicit operations. The
[worked routing example](catg-workflow.md) uses a separate synthetic model.

## URBS

`URBS("example")` names `example.cat` in the control header. Use
`splitVector` to separate the command text (`.vec`) from the CSV catchment
data (`.cat`). Inspect the `RAIN`, `ADD RAIN`, `STORE`, `GET` and `ROUTE`
sequence, lengths in kilometres, slopes in m/m, default routing parameters
and initial and continuing losses.

The six-basin example uses the same basin index in each rain command and
its CSV row. CSV rows follow input order. Unnumbered basins receive the
lowest available positive index in rain-command order. Explicit positive
indices are reserved before numbering. Verify each command against the
intended basin name, area and impervious fraction. Review any
`! Error generating command` comments. The example prints the pair for
inspection and leaves it unsaved. URBS application acceptance remains open.

## WBNM

`example.wbn` is a runfile template. Check the topology block against the
expected downstream connections. Both `b1` and `b2` feed `b4`, and `b3`
feeds `b5`. Both `b4` and `b5` feed `b6`, which drains to `SINK`.
Confluences are skipped when identifying the next subarea. Reserve
`SINK` for the terminal and keep names within 12 printable characters.

The surface block writes areas in hectares (1 ha per example basin) and
rounds the impervious fraction to two decimal places. Review intermediate
outlet coordinates, which the writer estimates from
centroid positions and basin areas. Check the routing and surface defaults
and complete the storm and applicable structure blocks before use.
