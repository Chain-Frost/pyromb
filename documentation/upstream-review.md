# PyRomb review package

The original six proposals and two follow-ups are on the Chain-Frost fork. Hold submission until owner approval. Each linked diff compares one commit to its actual parent.

## Order and dependencies

Preserve [existing PR 16](https://github.com/norman-tom/pyromb/pull/16) at `a323d5709f7ce14c6adf46f01e0224b60668340c`. Its successor is the [ordered writer](https://github.com/phantom-branch/pyromb/pull/3) at `ecd5caa45e5c9204233d9a793e4cae9656bbe778`. The ordered writer must be available before change 1. These two prerequisites are outside the six proposals.

Apply 1 through 5 in sequence. A maintainer can host each preceding branch as the next base or merge one change at a time. If a parent is squashed or the target moves, transplant only the next commit onto the accepted base, inspect the incremental diff and rerun the tests. Avoid sending five cumulative diffs against main. Change 6 can go first, directly against upstream main at `fcb4f8d4841b215af7460b8c7e439a905d6fe1ee`. It has no CATG prerequisite.

| Change | Fork branch | Incremental diff | Files | Tests per environment |
| --- | --- | --- | ---: | ---: |
| 1 | [review/typed-catg-foundation](https://github.com/Chain-Frost/pyromb/tree/73d8ace973a11a68f38f6d4ca6310ad51e88d6e5) | [ecd5caa4 → 73d8ace9](https://github.com/Chain-Frost/pyromb/compare/ecd5caa45e5c9204233d9a793e4cae9656bbe778...73d8ace973a11a68f38f6d4ca6310ad51e88d6e5) | 6 | 319 |
| 2 | [review/romb2-reaches-outputs-v2](https://github.com/Chain-Frost/pyromb/tree/5d945d85300add295f0c8bab46d820214032c953) | [73d8ace9 → 5d945d85](https://github.com/Chain-Frost/pyromb/compare/73d8ace973a11a68f38f6d4ca6310ad51e88d6e5...5d945d85300add295f0c8bab46d820214032c953) | 20 | 525 |
| 3 | [review/romb2-storage-v2](https://github.com/Chain-Frost/pyromb/tree/f2771e46ef2d9144ed17777949c2808a88762e4b) | [5d945d85 → f2771e46](https://github.com/Chain-Frost/pyromb/compare/5d945d85300add295f0c8bab46d820214032c953...f2771e46ef2d9144ed17777949c2808a88762e4b) | 12 | 625 |
| 4 | [review/romb2-transfers-v2](https://github.com/Chain-Frost/pyromb/tree/06e522ff99d91d0007f7dd5694b307ced2b4472b) | [f2771e46 → 06e522ff](https://github.com/Chain-Frost/pyromb/compare/f2771e46ef2d9144ed17777949c2808a88762e4b...06e522ff99d91d0007f7dd5694b307ced2b4472b) | 17 | 725 |
| 5 | [review/romb2-gis-v2](https://github.com/Chain-Frost/pyromb/tree/d57882d8b9e068958632d98d414731d5f35bff44) | [06e522ff → d57882d8](https://github.com/Chain-Frost/pyromb/compare/06e522ff99d91d0007f7dd5694b307ced2b4472b...d57882d8b9e068958632d98d414731d5f35bff44) | 13 | 821 |
| 6 | [review/wbnm-subarea-v2](https://github.com/Chain-Frost/pyromb/tree/34fc78cd5389a50aaf1d3b4f1bbf2bc9ccaa4946) | [fcb4f8d4 → 34fc78cd](https://github.com/Chain-Frost/pyromb/compare/fcb4f8d4841b215af7460b8c7e439a905d6fe1ee...34fc78cd5389a50aaf1d3b4f1bbf2bc9ccaa4946) | 2 | 13 |

## ROMB3 follow-ups on the fork

Apply these two commits after change 5. Change 6 remains independent. Keeping the follow-ups separate preserves the five previously tested CATG revisions. The first follow-up includes the downstream ID lookup from fork PR #44. Neither commit touches the WBNM writer, reporting, dependencies or native evidence.

1. [Authoring and ordered writer](https://github.com/Chain-Frost/pyromb/compare/d57882d8b9e068958632d98d414731d5f35bff44...f0c3cf2fa290333e3edfa1a48e859f719df3c400) on `review/romb3-authoring`. Check the shared rules at both entry points, signed translations, distributed reach membership, diagnostic order and the named operation constructors. A prepared snapshot exports the same text that was inspected.
2. [Geometry and traversal](https://github.com/Chain-Frost/pyromb/compare/f0c3cf2fa290333e3edfa1a48e859f719df3c400...291e5223dc54d0ec5f2e2d4986b59833c9acf900) on `review/romb3-geometry`. Check that candidate filtering preserves provider order and the exact distance and containment predicates. Legacy incidence matrices retain their input order. Construct a Traveller only after calling Catchment.connect(). See [GIS measurements](gis-performance.md).

The integrated fork includes the separate WBNM work. On Linux, the source and wheel each passed 778 tests with 64 optional skips in the local GIS environment. In separate byte comparisons against `838fc7d`, all 15 generated CATGs and previews matched, including distributed transfers. The legacy RORB and URBS probe also matched. These are software checks. Native qualification remains separate in fork PR #37.

## Independent audit

The original review commits were `73d8ace`, `a144850`, `8fe380e`, `75792c0`, `ae1acbb` and `9761b36`. The first was retained. The others have new refs so existing reviews remain accessible. The fork examples and performance report stay out of the proposed changes.

| Area | Finding and disposition |
| --- | --- |
| Typed authoring | No new defect confirmed in change 1. Review graph invariants separately from field formatting. Keep the public ordered entry point independently validated because callers can bypass the typed model. |
| Reach edits and graphics | Change 2 had lost validation before a set lookup. A list-valued ID now gives a contextual validation error. The low-level writer rejects nonzero area or imperviousness at a non-source. Review this largest change in three passes covering field widths, routed versus translated links, then station and diagnostic identity. |
| Reader compatibility | Ten checks incorrectly expected older reader refusals with the installed 26.12.21.1 release. The fixture recognises both tested releases and checks the import path. A shadowing checkout still requires its own contract. No parser or runtime dependency changed. |
| Storage | No new storage defect confirmed. Review table domains and initial conditions separately from structure ordinals. Keep unsupported combinations explicit. A rendered storage record alone cannot establish solver support. |
| Transfers | Numeric-label detection could set the caller's Decimal flags or reject a valid label when a trap was disabled. It now uses an isolated context. Portable STM names now exclude Unicode characters accidentally matched by case-insensitive ASCII ranges. |
| GIS | A misspelled caller-supplied origin silently changed 345.2 km² to 2 km². The adapter now validates provenance before deriving an area, using the same rule as the typed model. Both archived BC layers remain negative fixtures. |
| WBNM | The original fix removed obsolete attribute access. New checks prevent a consumed traversal or an empty catchment producing a misleading template and reject ambiguous terminal and field values. |

The ROMB3 follow-ups address repeated graphical ID scans and GIS endpoint and polygon comparisons. Preserve source ordering, byte output and rejection behaviour. See the [measurements](catg-performance.md), [GIS investigation](gis-example.md) and [routing example](catg-workflow.md).

## Proposed titles and bodies

### 1. Add typed CATG construction, editing and export without GIS

Build a catchment from explicit nodes, reaches, subareas and ordered operations. Validate topology and the hydrograph stack before preview or export. Stable IDs allow a caller to edit a reach without deriving physical length from drawing coordinates.

Builds on the ordered writer. Please check the branched example, invalid graph diagnostics and refusal to overwrite existing files. Source and installed tests each passed 319 cases including consumer checks. GIS remains optional.

### 2. Support reach translation, station outputs and checked GE formatting

Add explicit reach types, translations, gauge and diagnostic bindings, and fixed-width drawing checks. Separate shifts from physical routing lengths. Reject malformed edit IDs and runoff fields on non-source nodes before writing.

Depends on change 1. Please review the graphical field boundaries, then the directed reach order and station labels. Source and installed tests each passed 525 cases. Reader checks distinguish recognised profiles from explicit refusals.

### 3. Author storage, initial conditions and outlet structures

Represent storage as directed connections with explicit initial conditions, parametric or tabulated data and supported outlet structures. Bind the graphical records to the corresponding computational operations. Reject incompatible operands and inconsistent graph connections.

Depends on change 2. Please review the multi-storage ordering and the distinction between structure data and routing controls. Source and installed tests each passed 625 cases. No new solver qualification is claimed.

### 4. Bind transfers, diversions and prescribed inputs to ordered reaches

Represent concentrated and distributed transfers, diversion paths and prescribed hydrograph assets. Allow supported networks without rainfall sources. Require explicit rebinding when a reach edit would change a transfer path. Keep label checks independent of the caller's decimal settings and constrain portable asset names.

Depends on change 3. Review the reversed graphical ordering and negative cases for missing or extra operands. Source and installed tests each passed 725 cases. File references and record checks do not imply execution support for every combination.

### 5. Build typed CATG models from projected GIS layers

Bind polygon, centroid, junction and reach records to the typed model. Preserve explicitly supplied engineering areas, validate their origin before deriving geometry values and reject overlapping interiors even when all centroids are unambiguous. Adjacent polygons may share boundaries.

Depends on change 4. Please check layer ordering, units and the two archived overlap cases. Source and installed tests each passed 821 cases with OGR, QGIS and PyRORB available. The archived boundaries are unchanged.

### 6. Fix WBNM subarea construction and downstream traversal

Remove the obsolete Basin attribute lookup, use the outlet predicate correctly and isolate repeated exports. Reject empty traversals, the reserved SINK label, control characters and fields wider than twelve characters. Valid names and numbers retain their alignment.

Independent of all CATG work. Please check the single-basin and six-basin downstream mappings. All 13 standalone tests passed from source and the installed wheel. This verifies template generation only. No WBNM executable was available.

## Verification record

The counts above are cumulative within each candidate and must not be added. Each suite ran outside the checkout on Linux CPython 3.13.5, once against source and once against a wheel built from its sdist. Changes 1–5 include 26 PyRORB consumer checks from `58014c71fe483dce8f8e2b4318b2a171abcbbd7c`, with PyRORB 26.12.21.1 installed, GDAL 3.10.3 and QGIS 3.40.6. Change 6 uses only the standalone suite on its own baseline.

For changes 1–5 use the fork's [GIS test harness](../scripts/check_gis_integration.py) from a scratch checkout of each candidate after building. Place the harness under scripts and the consumer checkout under consumer. Set the fixture, adapter and evidence paths as in the [fork workflow](../.github/workflows/catg-foundation.yml). Use the installed reader with its version override unset. Run the harness from an empty directory with both PYTHONPATH and the first argument set to the same absolute writer source or installation directory. For change 6 use pytest on its tests directory with pyshp installed. No native program is needed.

| Change | Local wheel SHA-256 |
| --- | --- |
| 1 | `1ce508f754bcba98dea36a2fb947e1594829970b1bf3c2167e7876b2f77ffda2` |
| 2 | `96080e462226603a83e6b29a9f7ad4617632152db5e87dd6bef956b88ea17606` |
| 3 | `6eabc1aa047387344269dae72ca1a5965bd021de788782c4bddb4b86f870fb8e` |
| 4 | `1eeb14c6b541fbc3b0c9bb226d14a54a9d20e471beb01f7142c0da786c405cce` |
| 5 | `1915a22abbf7f6b32ec5fdf95e346b0fcc1994b6c8220362fb9ae30877979263` |
| 6 | `06377c41d7810794360d5e369fc4f93d02a92ffbfe712c4e00978f1d647c37c7` |

No distribution was uploaded. Existing evidence is reused only for offline comparisons. Keep [native validation](https://github.com/Chain-Frost/pyromb/pull/37) and the [Windows handoff](https://github.com/Chain-Frost/pyrorb/issues/451) separate. Neither the native target nor its acceptance criteria change here.
