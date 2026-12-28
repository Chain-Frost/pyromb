# PyRomb review package

## ROMB6 integration

The fork review series runs through #56, #49, #50, #51, #52, #53 and #55. The [GeoPackage interface](gis-editing.md) follows #55. Keep the WBNM change (#54), native validation (#37) and fork-only CI separate. The new adapter delegates geometry and CATG checks to the existing builder. Verify combined and split exports and review the [Runoff Model Builder changes](https://github.com/Chain-Frost/runoff-model/pull/1) separately. The PyRomb change supplies the library and field guide. The plugin change supplies Processing, forms and install packaging. No upstream submission is authorised.

## Historical ROMB4 package

Six proposed changes are ready for review on the Chain-Frost fork. Nothing in this package has been submitted upstream. Keep submission on hold until owner approval.

## Order and dependencies

Keep [upstream PR 16](https://github.com/norman-tom/pyromb/pull/16) at `a323d5709f7ce14c6adf46f01e0224b60668340c`, followed by the [ordered writer](https://github.com/phantom-branch/pyromb/pull/3) at `ecd5caa45e5c9204233d9a793e4cae9656bbe778`. Both are prerequisites for changes 1–5. Apply those five commits in sequence. Change 6 can go first or last. It applies directly to upstream main at `fcb4f8d4841b215af7460b8c7e439a905d6fe1ee`.

Each comparison below starts at the commit’s actual parent. If a parent is squashed or upstream moves, transplant only the next commit onto the accepted base, review the resulting diff and rerun the checks. Avoid submitting cumulative diffs against main.

| Change | Fork branch | Incremental diff | Files | Source | Wheel |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | [`review/romb4-foundation`](https://github.com/Chain-Frost/pyromb/tree/673914fc495964af504ae1c11c3cda2c1f6f856e) | [ecd5caa4 → 673914fc](https://github.com/Chain-Frost/pyromb/compare/ecd5caa45e5c9204233d9a793e4cae9656bbe778...673914fc495964af504ae1c11c3cda2c1f6f856e) | 9 | 322 | 322 |
| 2 | [`review/romb4-reaches-v2`](https://github.com/Chain-Frost/pyromb/tree/03a9009b923e873f7372e9820ba5ef6112c5d238) | [673914fc → 03a9009b](https://github.com/Chain-Frost/pyromb/compare/673914fc495964af504ae1c11c3cda2c1f6f856e...03a9009b923e873f7372e9820ba5ef6112c5d238) | 21 | 540 | 540 |
| 3 | [`review/romb4-storage-v2`](https://github.com/Chain-Frost/pyromb/tree/1dac88b852e95319e066f0ef59cb5c7fa9e270b0) | [03a9009b → 1dac88b8](https://github.com/Chain-Frost/pyromb/compare/03a9009b923e873f7372e9820ba5ef6112c5d238...1dac88b852e95319e066f0ef59cb5c7fa9e270b0) | 14 | 640 | 640 |
| 4 | [`review/romb4-transfers-v2`](https://github.com/Chain-Frost/pyromb/tree/100c7d6437da5797acb3615db7d5770a47592ae4) | [1dac88b8 → 100c7d64](https://github.com/Chain-Frost/pyromb/compare/1dac88b852e95319e066f0ef59cb5c7fa9e270b0...100c7d6437da5797acb3615db7d5770a47592ae4) | 19 | 744 | 744 |
| 5 | [`review/romb4-gis-v2`](https://github.com/Chain-Frost/pyromb/tree/677690963d23bd86b3e88350a6441594bce6f35d) | [100c7d64 → 67769096](https://github.com/Chain-Frost/pyromb/compare/100c7d6437da5797acb3615db7d5770a47592ae4...677690963d23bd86b3e88350a6441594bce6f35d) | 16 | 851 | 851 |
| 6 | [`review/romb4-wbnm`](https://github.com/Chain-Frost/pyromb/tree/34fc78cd5389a50aaf1d3b4f1bbf2bc9ccaa4946) | [fcb4f8d4 → 34fc78cd](https://github.com/Chain-Frost/pyromb/compare/fcb4f8d4841b215af7460b8c7e439a905d6fe1ee...34fc78cd5389a50aaf1d3b4f1bbf2bc9ccaa4946) | 2 | 13 | 13 |

The counts are cumulative within each candidate. Do not add them. The [previous package](https://github.com/Chain-Frost/pyromb/blob/50cacaf7705e97e85b1483837d69aa3bd680860c/documentation/upstream-review.md) and all earlier branches remain available. ROMB3 authoring and geometry are now part of the five CATG changes. Do not apply the two former follow-ups again. The [first ROMB4 series](https://github.com/Chain-Frost/pyromb/blob/38d6eec6ff41644173ee1eaf093fe8a46fe3da3a/documentation/upstream-review.md) remains available. Use the v2 branches for changes 2–5. Changes 1 and 6 retain their original commits and verification results.

## Proposed titles and bodies

### 1. Prepare and export typed CATG models without GIS

Build and edit a model with stable identifiers, explicit lengths, source areas and ordered operations. Named constructors cover ordinary controls. The direct constructor remains available. Use `model.prepare()` to inspect the bindings and export the same text repeatedly without rerunning validation.

Builds on the ordered writer. Review the graph and stack checks, shared operand rules, downstream ID checks and legacy source tables. Check that direct writer calls still reject malformed records and that exports refuse to overwrite existing files by default.

### 2. Bind reach translations, gauges and diagnostic outputs to GE profiles

Add physical reach types, signed translations, actual and dummy gauges, interstation areas and diagnostic outputs. Check the reach and station identities separately from drawing coordinates and fixed-width formatting. The drawing title now follows the model title.

The ordered writer preserves embedded commas in legacy reach annotations after the `-99` terminator. The round-trip test edits only the length and checks that the rest of the record survives byte for byte. Physical print labels still reject commas. Graphical profiles retain their existing restrictions.

Depends on change 1. Review the distinction between translated links and routed reaches. Check that actual station names remain in the STM and that unsupported graphical combinations fail before export.

### 3. Author directed storage and outlet structures

Add initial conditions, formula and tabulated storage, free weirs and supported combined outlets. A hydrograph stack save and routing through physical storage have separate constructors. Bind graphical structure ordinals to the corresponding computational operations.

Depends on change 2. Review the multi-storage case and invalid operand combinations. This change concerns file construction. It does not qualify the solver or expand pipe-only and storage-design support.

### 4. Resolve transfers and diversions in computational order

Add concentrated and distributed transfers, prescribed assets, hydrograph reuse, diversion paths and supported area-free networks. Resolve distributed reach populations using the ordered routing controls. Require explicit rebinding when an edit changes membership.

Depends on change 3. Check reversed graphical order, intermediate prints, disjoint populations, overlap rejection and the first failure reported for invalid inputs.

### 5. Construct CATG models from indexed GIS layers and reuse validated topology

Bind projected polygons, centroids, junctions and reaches to a typed model. Validate area provenance before deriving values. Filter geometry candidates using envelopes, then apply exact containment and endpoint tests in provider order. Reuse validated edges to construct the legacy incidence matrices.

Depends on change 4. Check shared polygon boundaries, overlapping interiors, reversed digitisation, unsigned coordinates and ambiguous endpoints. Call `Catchment.connect()` before constructing a `Traveller`. Iterative traversal retains the confluence pauses needed by the legacy writer.

### 6. Fix WBNM subarea construction and downstream traversal

Correct basin attribute access and outlet detection. Isolate repeated exports and reject empty traversals, reserved SINK names, control characters and overflowing fixed-width fields.

Independent of the five CATG changes. Check the single-basin and six-basin mappings. The tests cover template generation only.

## Verification record

The two tips combine without conflicts into tree `37f8a90bed8149bc98059f691d7d99cbd4daff9f`. The combined suite passed **862 tests from source and 862 from the installed wheel**, with no skips. One GDAL warning about future exception defaults appeared in each GIS run.

Compared with [fork main after #46](https://github.com/Chain-Frost/pyromb/commit/3e13a69ff3465ebd02709e5d4dcc08df1d2bf6cd), 39 of 41 source files were byte-identical. The two differences were the package docstring and a trailing blank line in the RORB writer. All executable Python syntax matched after excluding the docstring. The fork-only sdist inclusion rule, workflow, examples and research records stay outside the series. Runtime dependencies and inherited reporting are unchanged. Change 2 includes [#46](https://github.com/Chain-Frost/pyromb/pull/46). Later fork work remains outside this baseline.

The combined source and wheel matched fork main for 15 CATG files and their previews. These covered GE 002 and 6.45 chains and trees with 63, 255 and 1,023 reaches, plus distributed transfer chains with 255, 1,023 and 4,095 reaches. The [legacy probe](../tests/legacy_writer_probe.py) matched RORB and URBS output hashes and both incidence matrices. The worked authoring example ran at every CATG stage.

### Reproducing the checks

Build each revision separately with `python -m build` to produce an sdist and then a wheel from that sdist. Install the wheel outside the checkout. Run the same tests twice from a clean directory, first with the source package on the import path, then with the installed package. Verify the imported path each time.

- Changes 2–5 and the combined tree used Linux CPython 3.13.5, QGIS 3.40.6, GDAL 3.10.3 and the [PyRORB checkout](https://github.com/Chain-Frost/pyrorb/tree/0ebb3e7c938711fcfd38d02c071aeb3feca0c518) at `0ebb3e7c938711fcfd38d02c071aeb3feca0c518`. Run the candidate tests and `consumer/tests/test_rorb_ge_authoring.py` under the same headless QgsApplication. Use the [fork harness](../scripts/check_gis_integration.py) and [workflow](../.github/workflows/catg-foundation.yml) for the adapter, graphical evidence and environment variables. Stage the consumer under `consumer/` after building so its fixture directory is available to the wet-branch check. Set `PYROMB_PYRORB_READER=26.12.20.1` to select the workflow’s released-reader expectations for that source checkout.
- The unchanged foundation used the same GIS setup with PyRORB at `bbd2cbe38a517e5b96c93509e69477f3750eabb9`.
- Change 6 used Linux CPython 3.12.16 and pyshp 3.2.0. Run pytest on its standalone tests directory. No CATG checkout is required.

### Local wheel SHA-256

| Candidate | SHA-256 |
| --- | --- |
| 1 | `122ab4c1d7514184857dde27dd5e2ef00947e19d2d9a12691309e21f9ce2499f` |
| 2 | `4de1b10315864b46d2dad2096306fab1a5190689ede4a96d5ca9d1a7ecb80ceb` |
| 3 | `2536b6d88026c4924f904a9385427834a2d83fcbcc5ad377de0c262204d55749` |
| 4 | `92d8d11eea91f986d3114fc07e4fd2a354456e90f990afa6866a99fb26706e69` |
| 5 | `45941ab2d76ecc27ba8791e20c445cc69cbce2b449ab1dc3c31731ce0a13bf26` |
| 6 | `9c0c3b6b386e7968d22d6e3e696241f8834e8f5b4ce6a8a139046cb39a060b00` |
| Combined | `8b5cb4482a024635e129818d90a5ee119139e95c0b4b4bd244aa3d3a9cc4b299` |

No distribution was uploaded. These checks reused retained evidence offline. No native executable was run. [Native qualification](https://github.com/Chain-Frost/pyromb/pull/37) and the [Windows handoff](https://github.com/Chain-Frost/pyrorb/issues/451) remain separate.
