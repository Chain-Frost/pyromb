# Build RORB, URBS and WBNM inputs from four shapefiles

Use the same connected catchment for each writer. The example builds a RORB
CATG, a WBNM template and a pair of URBS files. [Check the basin identities](#urbs)
before using the URBS files.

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
(out / "example.vec").write_bytes(vec.encode("ascii"))
(out / "example.cat").write_bytes(cat.encode("ascii"))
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

Match each rain command to the CSV row with the same `Index`. Rows retain
basin input order. The original layers produce the following command order.

| Command | Basin | Area (km²) | Impervious fraction |
| --- | --- | ---: | ---: |
| `RAIN #1` | b1 | 0.01 | 0.0 |
| `RAIN #2` | b2 | 0.01 | 0.5 |
| `ADD RAIN #3` | b4 | 0.01 | 0.2 |
| `RAIN #4` | b3 | 0.01 | 0.0 |
| `ADD RAIN #5` | b5 | 0.01 | 0.0 |
| `ADD RAIN #6` | b6 | 0.01 | 0.0 |

The writer assigns the lowest unused positive integer in traversal order.
Changing reach order can change that order. For Python basins with an
explicit `basin.index`, the writer reserves that number before traversal.
Explicit indices must be unique positive integers and can have gaps.
Each headwater must be a basin. A headwater confluence can cause repeated
rainfall and the writer rejects it.

The reach from `c2` to `b6` produces `ROUTE L=0.050 Sc=0.010000`.
The optional `THRU #i` clause inherits properties from a nominated basin
(see D. G. Carroll, [URBS v4.40 manual](https://www.scribd.com/document/93746264/URBSManualV440),
ROUTE command). The network supplies length and slope for this reach but
does not designate a basin for inheritance. Check any additional routing
parameters required by your model.

**Earlier exports.** [Issue #67](https://github.com/Chain-Frost/pyromb/issues/67)
recorded rain numbers 1–6 against CSV indices 2–7. The old `THRU #1`
also came from the junction position. Regenerate both files together.
Subtracting one from the old indices would still exchange `b3` and `b4`.
The checks cover file generation only. Native URBS acceptance remains unverified.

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
