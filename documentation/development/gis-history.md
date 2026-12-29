# GIS adapter verification and basin regression evidence

The [combined review](https://github.com/Chain-Frost/pyromb/pull/31) brought
the GIS adapter from #27 together with the reconciled writer from #30
for [issue #17](https://github.com/Chain-Frost/pyromb/issues/17).
The verification results describe the revisions and environments recorded
below. For current usage see the [projected layer guide](../catg_gis_preflight.md)
and [original four-layer workflow](../original-workflow.md).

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
combination. Native editor and solver qualification remain separate under [#18](https://github.com/Chain-Frost/pyromb/issues/18).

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
[pinned upstream adapter](../explainers/pr4_qgis_validation.md#reproduction).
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

## Why the archived BC files are negative tests

[The archived pair](../../tests/data/bc_basins/README.md) contains 15 polygons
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
