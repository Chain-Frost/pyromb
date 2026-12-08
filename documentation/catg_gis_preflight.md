# Advanced GIS authoring: pre-implementation boundary and witnesses (#17)

The optional `Builder.catg_from_layers` and `Builder.insert_on_catg_reach`
methods use the typed CATG implementation agreed in PR #20 at
`4d7ee1fe6e6a338be80fa78e8e07f02fb1883fe8`.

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

For an engineering split, pass the original line, both proposed segment lines,
and projected positions for the existing and new nodes to
`Builder.insert_on_catg_reach`. Also supply the typed new node and two typed
segments. The method checks that the segment geometries partition the original
line exactly and delegates physical length conservation and the ordered
control edit to `CatgModel.insert_on_reach`.

## Existing boundary, retained without change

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

tests/test_gis_authoring_witness.py supplies four small EPSG:28350 synthetic
layer collections, intentionally independent of provisional production class
signatures. The attribute names are test-only, not a public schema.
The direct reference factories at candidate #25
87d584aa1c50a36c2b636dedf62c4f076fda90bc are:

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
They do **not** establish that the future advanced adapter works. Run with
the repository's existing Vector test adapter; no native hydrology run is
necessary for fixture preparation.

## Acceptance scope

The projected witness tests compare direct and GIS-derived models with
the same accepted profile and explicit operands.
Check physical values/provenance, control sequence and all source/reach/output,
ISA, diagnostic, transfer and storage bindings. Compare exact CATG bytes for
headless witnesses and for graphical witnesses using the same explicit
schematic data; otherwise compare the computational records separately from
display geometry. Reuse direct fixtures for actual/dummy output, FI, free
weirs and combined outlet payloads, area-free cases and supported graphical
metadata; add GIS cases for these when the contract is accepted. Pipe-only
and fractional design controls are deferred under #26, not H acceptance gates.

Negative cases: absent or duplicate IDs, unresolved or unused supplemental
records, mismatched endpoints, ambiguous tolerances, missing/incompatible CRS
or units, invalid or unsupported geometry, incomplete engineering attributes,
unsafe split or ID collision, unsupported or lost operations, invalid explicit
diversion/recovery order. Keep the four-layer path byte-compatible for valid
RORB/URBS input; reuse unchanged PR16 native GIS acceptance rather than
rerunning unrelated fixtures. For new adapter paths run focused OGR and,
where actually exercised, QGIS tests and pinned canonical reader round-trip;
record exact revision and installed-wheel results. ROMB1-I owns combined
native editor and interoperability acceptance.

## Dependency-independent internal validation increment

The private core/gis/_authoring_preflight.py module implements the checks
that do not require provisional CATG feature signatures. It is deliberately
not yet called by Builder and is not a new public API or schema.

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

The combined isolated module/fixture test run on Python 3.13.5 passed 56
checks with 11 skips (seven new OSR tests and four existing OGR fixture tests;
Python GDAL bindings unavailable). Locally exercised the exact module and
test blobs outside a full repository checkout; this is not a full source or
wheel receipt. Add both GIS test files to the existing integrated CI
selection once the dependency checkpoint is frozen. Run focused native GIS
checks only for the new paths. No legacy Builder, Catchment, VectorLayer or
CATG compiler code changed. The final public mapping, validation of actual
provider metadata, engineering split/edit and semantic equivalence remain
dependent on the accepted B–G composite and are still open under #17.
