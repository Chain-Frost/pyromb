# Advanced GIS authoring and projected witnesses (#17)

The optional `Builder.catg_from_layers` and `Builder.insert_on_catg_reach`
methods use the same typed CATG compiler as direct authoring. The
[combined review](https://github.com/Chain-Frost/pyromb/pull/31) brings
the GIS adapter from #27 together with the reconciled writer from #30.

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

## Existing layer interface

The ordered-writer baseline is ecd5caa45e5c9204233d9a793e4cae9656bbe778.
VectorLayer exposes only geometry(index), record(index), and length; the
three methods cannot establish actual CRS, source geometry type or whether a
provider has flattened multipart geometries. Legacy callers retain their
existing responsibility for projected metre coordinates and compatible geometry.
Builder.basin uses strict OGR containment and a one-centroid/one-polygon
bijection, with area converted from square metres to square kilometres.
Builder.reach accepts id, t (1–4), and s (m/m); its legacy physical length is
derived from plan geometry. Builder.confluence requires one outlet. The
legacy Catchment.connect validates a connected undirected tree, then orients
it towards the outlet; digitising direction is not physical flow direction.
It cannot represent two diversion paths or a separate directed storage link.

Do not weaken any of these rules for existing callers. In particular, retain
NULL/geometryless, polygon holes/multipart, finite-coordinate, containment,
ambiguous endpoint, cycle and disconnected-network refusals on the legacy
path. The advanced path must perform feature-level geometry and join checks
and then use the accepted CatgModel topology and ordered operations rather
than forcing advanced features through legacy Catchment.connect. This is
still the same four-layer Builder boundary, not another CATG writer.

## Advanced boundary and validation

- Explicit projected CRS identity and linear unit for each participating
  layer; compare CRS identity/equivalence and require metres for plan
  coordinates. A metadata-poor VectorLayer caller must supply verified
  declarations; the interface itself cannot discover them. Provider-native
  metadata, geometry type and ring/part counts must be checked before
  flattening where available. No implicit reprojection or snapping. An
  explicit finite nonnegative endpoint tolerance in metres is required.
  An ID selects an endpoint but does not excuse a geometry mismatch or
  ambiguity within tolerance. Do not auto-select the nearest alternative.
- Require nonblank, stable string physical IDs; exact matching, no numeric
  coercion, case-folding or implicit trimming. Separate subarea IDs from node
  IDs and native display labels. Explicit upstream/downstream IDs and
  independent physical length (km), reach type and slope (m/m) for advanced
  lines. Check both endpoints irrespective of digitising direction. Distinguish
  measured plan geometry, engineering physical length and drawing coordinates;
  never derive hydraulic slope from XY or physical length from drawing.
- Require an explicit basin/source identity join where an advanced source
  is named, and verify the existing strict containment and completeness.
  Geometry-derived area uses m² to km² and preserves provenance; an explicit
  engineering area must follow the accepted typed override/provenance rules.
  FI is dimensionless; no inference of additional loss parameters.
- Supplemental records attach by named physical IDs, not provider row/FID,
  proximity, output ordinal or label. Multiple operations at a node are
  legitimate only with distinct operation/feature identity and explicit
  computational placement. Require complete typed operands (storage/outlet,
  translation, transfer, gauge/diagnostic, profile/drawing) from their owning
  contracts. A joined but unconsumed row, missing reference or ambiguous
  duplicate is an error, not an omission.
- Explicit ordered operations determine source, reach and output order.
  Reordering features or reversing line digitisation must not change effective
  computation. Do not infer diversion/recovery order, branch populations,
  gauge/dummy semantics, asset paths or native profile from geometry.
- Structures on an existing reach require an explicit, validated split:
  original physical ID and endpoints, inserted point(s) on the original line,
  supplied segment geometries, distinct new IDs, directed endpoints, complete
  physical length/slope/type for each segment, exact physical length
  conservation where splitting an existing length, and preservation of all
  unaffected physical IDs. Reject geometry gaps/overlaps, endpoint-only
  insertion, ambiguous self-intersection, off-line points and altered
  unaffected segments. A directed storage edge is not an ordinary routing
  reach; its inlet, outlet and hydraulic parameters are explicit, not inferred
  by the line split. Call the accepted typed editing/validation path and
  require explicit re-binding of dependent controls rather than silently
  moving them.
- The output is a validated ordinary typed CatgModel. Preview/render/export
  use its existing compiler and formatter. Unsupported profiles and fields
  retain their typed refusals. No GIS-specific serializer, new geometry
  dependency, GUI, PAR/STM generator, native execution or consumer repin.

## Reusable projected witnesses

`tests/test_gis_authoring_witness.py` supplies four small EPSG:28350 synthetic
layer collections. `tests/test_gis_catg_builder.py` checks six direct and
OGR authoring combinations using these four sets of layers.

| GIS case | Direct reference | Purpose |
| --- | --- | --- |
| mixed | test_catg_reaches.mixed | All four reach types, slopes, signed translations and ordered taps |
| cross_station | test_catg_mixed_topology.cross_station | Source/polygon and reach input order differ; reversed line; distributed transfer over ISA boundary |
| directed_storage | test_storage_graph.directed and test_catg_mixed_topology.mixed_storage | Two directed storage links and concentrated transfer; legacy ordinary-line graph is deliberately disconnected |
| diversion | test_catg_topology.diversion(0/-1) | Two physical paths and explicit stored hydrograph recovery; legacy tree intentionally refuses parallel reaches |

These are geometry inputs for the already evidenced typed witnesses, not new
native observations. Physical lengths deliberately differ from plan lengths.
The split fixture replaces mixed/r2 (2.100 km) with r2 (0.800 km) and
r2-tail (1.300 km) with individually declared slopes and a known point on
the original line. The storage link identities and source areas are recorded
separately from line geometries. Do not assume that a generic split by itself
creates a valid hydraulic structure.

The five pure fixture checks verify exact source areas, IDs, endpoint bindings
and split length conservation. Four optional OGR tests materialise separate
projected GeoPackages, check provider metadata and attributes/geometry readback,
and exercise existing Builder area calculation and the legacy tree boundary.
The six advanced checks compare the authored CATG bytes, ordered controls,
outputs, interstation areas, ordinals, storages, transfers and translations
with their direct typed counterparts. The split test compares the projected
edit with the direct edit and rejects a changed vertex.

## Acceptance scope

The layer adapter consumes a complete typed draft. It does not read separate
asset tables or infer hydraulic operations from spatial proximity. Provider
metadata and original geometry type checks remain the caller's responsibility.
The six combinations cover the cases above with both diversion flags and
two mixed reach profiles. Direct authoring tests for additional structures,
diagnostics and area-free cases do not establish GIS coverage for every
combination. Native editor and solver qualification remain separate under #18.

## Validation inside Builder

The private `core/gis/_authoring_preflight.py` module supplies these checks
to the public Builder methods.

- Exact named record indexing and complete one-to-one joins; no silent
  coercion, trimming, case-folding, row loss or duplicate identities.
- Finite two-dimensional geometry and explicit named endpoint checks
  against *all* supplied node locations within the caller's metre tolerance.
  The derived upstream-to-downstream coordinate sequence can be reversed
  without moving the original vertices. No nearest-node fallback.
- Explicit projected metre CRS declarations (EPSG or WKT) for all participating
  layers, validated with the existing optional OSR boundary. VectorLayer
  cannot expose source metadata itself; the provider/caller must establish
  the declared CRS and geometry type/ring/part counts before flattening.
- A conservative geometric split: one interior position, exact partition of
  the original vertices with at most the inserted point, rejection of
  ambiguous crossings, retracing at the split, gaps and changed vertices.
  Collinearity is exact on the represented binary coordinates (standard
  library Fraction in this edit-only predicate, not a hydraulic calculation).
  No geometric tolerance-based insertion, re-digitisation or repair.
  This check is not a general line-simplicity validator: preserve original
  geometry safeguards and validate provider geometry in the actual adapter.
  The typed edit path still owns physical operands, length conservation,
  stable IDs and operation re-binding.

## Combined verification on 20 December 2026

[Commit 36103413](https://github.com/Chain-Frost/pyromb/commit/361034135d4ae8507c9121515288092fb3d2b6e4)
passed [fork CI](https://github.com/Chain-Frost/pyromb/actions/runs/50608538878).
Local Linux checks used CPython 3.13.5, GDAL 3.10.3, QGIS 3.40.6 and the
[pinned upstream adapter](explainers/pr4_qgis_validation.md#reproduction).
Source and the isolated installed wheel each passed 324 tests, including
all 82 advanced GIS checks. The selection also included the QGIS attribute
and topology tests, basin containment and fixtures, polygon holes, RORB,
URBS, topology preflight and model validation.

An additional local check opened each of the six GeoPackage combinations
through QGIS and passed the pinned QVectorLayer objects to the same Builder
helper as OGR. All six rendered CATGs matched the direct and OGR bytes in
source and wheel. PyRORB v26.12.20.1 parsed all six and returned the original
bytes. This checks interchange only. No RORB executable was run.

The legacy `scripts/validate_qgis.py` comparison against
`ecd5caa45e5c9204233d9a793e4cae9656bbe778` preserved RORB and URBS output
byte for byte through both providers and both line directions. WBNM still
raised the existing missing `Basin._type` error on both revisions.

All 36 package modules matched across source, sdist, wheel and installation.
The local archive SHA-256 values for the tested commit were

- Wheel `b52f608b1ece3d8cea0873e95d749430298adafe442df5f84b280582a99e87c2`
- Source archive `095ec98f171b7672906ad2b9628923860f1dee5156404b2a5f436a9f8e463a5c`
