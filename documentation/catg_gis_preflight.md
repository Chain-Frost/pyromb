# Projected GIS layers and reach editing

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

Both line digitising directions are accepted when endpoints match unambiguously.
All vector IDs must match the draft, including each centroid's named containing
polygon. The layers supply reach engineering values and source fractions.
Basin area comes from the named polygon unless the draft explicitly marks its
area provenance as `caller-supplied`. Storage, gauge, transfer and translation
operands remain explicit typed operations, and the draft supplies drawing
coordinates independently of projected geometry. Area-free drafts can use empty
centroid and basin layers.

Both `Builder.basin` and `Builder.catg_from_layers` reject overlapping
polygon interiors even when the overlap contains neither centroid or the
draft supplies engineering areas. Shared edges and vertices are allowed.
The diagnostic identifies the two basin feature indices. Repair the source
boundaries before rebuilding. The builder never clips polygons or deducts
overlap from the declared areas.

For an engineering split, pass the original line, both proposed segment lines,
and projected positions for the existing and new nodes to
`Builder.insert_on_catg_reach`. Also supply the typed new node and two typed
segments. The method checks that the segment geometries partition the original
line exactly and delegates physical length conservation and the ordered
control edit to `CatgModel.insert_on_reach`.


Verify the actual provider CRS and geometry type before passing flattened
coordinates. The vector interface cannot detect a false CRS declaration.
Use projected metres for geometry, kilometres for physical reach lengths
and m/m for slopes. Rebind dependent controls explicitly before editing
a reach with diagnostics or distributed transfers.
