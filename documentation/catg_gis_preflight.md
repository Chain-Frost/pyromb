# Bind GIS data to an existing CATG model

Use `Builder.catg_from_layers` when a Python draft already defines the
network and computation order. For a saved GeoPackage or QGIS layers
without a draft, start with the [four-layer model](gis-editing.md#four-layer-model)
or the [worked example](gis-example.md). For the original tree-based
`Catchment.connect()` interface, see the [shapefile workflow](original-workflow.md).

## Prepare the source data

Use GDAL with OGR and OSR. Each `VectorLayer` must expose its length,
`record(index)` for named attributes and `geometry(index)` for a list
of finite XY pairs. Check the provider's original geometry type, part
count, rings and coordinate reference system before extracting the pairs.
The flattened data cannot establish those properties. Use single-part
geometry, polygons without holes and equivalent projected coordinate
systems in metres. Reproject before binding if needed.

## Bind projected layers to an ordered CATG draft

Start with a [typed CATG draft](catg_authoring.md) that declares the node,
subarea and reach IDs, source membership, flow direction, operations and
schematic positions. Supply complete layers with these fields:

| Layer | Required fields |
| --- | --- |
| Centroids | `id` (physical node), `subarea_id`, `fi` (fraction) |
| Basin polygons | `id` (subarea) |
| Confluences | `id` (physical node), `out` (0 or 1) |
| Reaches | `id`, `upstream_id`, `downstream_id`, `length_km`, `t` (reach type), `s` (m/m) |

Use exact, nonblank text IDs without leading or trailing spaces. The
direct adapter expects the full field names above. Map the GeoPackage
fields `up_id` and `down_id` to `upstream_id` and `downstream_id` in
`record(index)` if reusing those layers. Every ID must have exactly one
matching record in its role. A node's outlet flag and each reach's
direction must agree with the draft.

For example, after verifying that all four source layers use GDA94 / MGA
zone 50 and contain single-part XY geometries, bind the layers and write
the CATG through the existing checked exporter:

```python
from pyromb import Builder

model = Builder().catg_from_layers(
    draft,
    centroids=source_points,
    basins=basin_polygons,
    confluences=other_nodes,
    reaches=reach_lines,
    crs=dict.fromkeys(("centroids", "basins", "confluences", "reaches"), "EPSG:28350"),
    endpoint_tolerance_m=0.01,
)
model.export("authored.catg")
```

Use the verified EPSG or WKT declaration for each layer. The example uses
a 0.01 m endpoint tolerance. Supply a finite nonnegative value that leaves
exactly one matching node at each endpoint. The builder never snaps to a
nearby node or resolves ambiguous matches by proximity.

Both line digitising directions are accepted when endpoints match unambiguously.
All vector IDs must match the draft, including each centroid's named containing
polygon. The layers supply reach engineering values and source fractions.
Basin area comes from the named polygon unless the draft explicitly marks its
area provenance as `caller-supplied`. Storage, gauge, transfer and translation
operands remain explicit typed operations, and the draft supplies drawing
coordinates independently of projected geometry. Area-free drafts can use empty
centroid and basin layers.

Both `Builder.basin` and `Builder.catg_from_layers` reject overlapping
polygon interiors even when the overlap contains neither centroid or when the
draft supplies engineering areas. Shared edges and vertices are allowed.
The diagnostic identifies the two basin feature indices. Repair the source
boundaries before rebuilding. The builder never clips polygons or deducts
overlap from the declared areas.

## Split a reach

For an engineering split, pass the original line, both proposed segment lines,
and projected positions for the existing and new nodes to
`Builder.insert_on_catg_reach`. Also supply the typed new node and two typed
segments. The method checks that the segment geometries partition the original
line exactly and delegates physical length conservation and the ordered
control edit to `CatgModel.insert_on_reach`.

The split uses zero endpoint tolerance. Preserve every original vertex
and place the new node at one unambiguous interior position. The two
segments must retain the original total engineering length. Supply their
individual slopes, types and directed endpoints. A split creates no
storage link or hydraulic controls. Review dependent operations before
exporting the edited model.

For tested combinations and the scope of past checks, see the
[GIS verification record](development/gis-history.md).
