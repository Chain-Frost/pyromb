# PyRomb review package

Six proposed changes are ready for review on the Chain-Frost fork. Nothing in this package has been submitted upstream. Keep submission on hold until owner approval.

## Order and dependencies

Keep [upstream PR 16](https://github.com/norman-tom/pyromb/pull/16) at `a323d5709f7ce14c6adf46f01e0224b60668340c`, followed by the [ordered writer](https://github.com/phantom-branch/pyromb/pull/3) at `ecd5caa45e5c9204233d9a793e4cae9656bbe778`. Both are prerequisites for changes 1–5. Apply those five commits in sequence. Change 6 can go first or last. It applies directly to upstream main at `fcb4f8d4841b215af7460b8c7e439a905d6fe1ee`.

Each comparison below starts at the commit’s actual parent. If a parent is squashed or upstream moves, transplant only the next commit onto the accepted base, review the resulting diff and rerun the checks. Avoid submitting cumulative diffs against main.

| Change | Fork branch | Incremental diff | Files | Source | Wheel |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | [`review/romb4-foundation`](https://github.com/Chain-Frost/pyromb/tree/673914fc495964af504ae1c11c3cda2c1f6f856e) | [ecd5caa4 → 673914fc](https://github.com/Chain-Frost/pyromb/compare/ecd5caa45e5c9204233d9a793e4cae9656bbe778...673914fc495964af504ae1c11c3cda2c1f6f856e) | 9 | 322 | 322 |
| 2 | [`review/romb4-reaches`](https://github.com/Chain-Frost/pyromb/tree/0bc222ce271795daef67bae5f50042d2bb69e52c) | [673914fc → 0bc222ce](https://github.com/Chain-Frost/pyromb/compare/673914fc495964af504ae1c11c3cda2c1f6f856e...0bc222ce271795daef67bae5f50042d2bb69e52c) | 21 | 530 | 530 |
| 3 | [`review/romb4-storage`](https://github.com/Chain-Frost/pyromb/tree/88cffdb24d20a21073a25340a8171965013cabbc) | [0bc222ce → 88cffdb2](https://github.com/Chain-Frost/pyromb/compare/0bc222ce271795daef67bae5f50042d2bb69e52c...88cffdb24d20a21073a25340a8171965013cabbc) | 14 | 630 | 630 |
| 4 | [`review/romb4-transfers`](https://github.com/Chain-Frost/pyromb/tree/caf927466dad4c7357e3f330f88d11a1e52effe9) | [88cffdb2 → caf92746](https://github.com/Chain-Frost/pyromb/compare/88cffdb24d20a21073a25340a8171965013cabbc...caf927466dad4c7357e3f330f88d11a1e52effe9) | 19 | 734 | 734 |
| 5 | [`review/romb4-gis`](https://github.com/Chain-Frost/pyromb/tree/07cd064b5b593cf8d6d8b076585a1b305db0d6c1) | [caf92746 → 07cd064b](https://github.com/Chain-Frost/pyromb/compare/caf927466dad4c7357e3f330f88d11a1e52effe9...07cd064b5b593cf8d6d8b076585a1b305db0d6c1) | 16 | 841 | 841 |
| 6 | [`review/romb4-wbnm`](https://github.com/Chain-Frost/pyromb/tree/34fc78cd5389a50aaf1d3b4f1bbf2bc9ccaa4946) | [fcb4f8d4 → 34fc78cd](https://github.com/Chain-Frost/pyromb/compare/fcb4f8d4841b215af7460b8c7e439a905d6fe1ee...34fc78cd5389a50aaf1d3b4f1bbf2bc9ccaa4946) | 2 | 13 | 13 |

The counts are cumulative within each candidate. Do not add them. The [previous package](https://github.com/Chain-Frost/pyromb/blob/50cacaf7705e97e85b1483837d69aa3bd680860c/documentation/upstream-review.md) and all earlier branches remain available. ROMB3 authoring and geometry are now part of the five CATG changes. Do not apply the two former follow-ups again. The independent WBNM commit is unchanged and has been retested.

## Proposed titles and bodies

### 1. Prepare and export typed CATG models without GIS

Build and edit a model with stable identifiers, explicit lengths, source areas and ordered operations. Named constructors cover ordinary controls. The direct constructor remains available. Use `model.prepare()` to inspect the bindings and export the same text repeatedly without rerunning validation.

Builds on the ordered writer. Review the graph and stack checks, shared operand rules, downstream ID checks and legacy source tables. Check that direct writer calls still reject malformed records and that exports refuse to overwrite existing files by default.

### 2. Bind reach translations, gauges and diagnostic outputs to GE profiles

Add physical reach types, signed translations, actual and dummy gauges, interstation areas and diagnostic outputs. Check the reach and station identities separately from drawing coordinates and fixed-width formatting. The drawing title now follows the model title.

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

The two tips combine without conflicts into tree `ffbe3cd68f9a387d3adca6e790d48ae7561f4ab1`. The combined suite passed **852 tests from source and 852 from the installed wheel**, with no skips. One GDAL warning about future exception defaults appeared in each GIS run.

Compared with [fork main after #45](https://github.com/Chain-Frost/pyromb/commit/50cacaf7705e97e85b1483837d69aa3bd680860c), 39 of 41 source files were byte-identical. The two differences were the package docstring and a trailing blank line in the RORB writer. All executable Python syntax matched after excluding the docstring. The fork-only sdist inclusion rule, workflow, examples and research records stay outside the series. Runtime dependencies and inherited reporting are unchanged. Changes outside the pinned baseline, including [#46](https://github.com/Chain-Frost/pyromb/pull/46), require a separate comparison before inclusion.

The combined source and wheel matched fork main for 15 CATG files and their previews. These covered GE 002 and 6.45 chains and trees with 63, 255 and 1,023 reaches, plus distributed transfer chains with 255, 1,023 and 4,095 reaches. The [legacy probe](../tests/legacy_writer_probe.py) matched RORB and URBS output hashes and both incidence matrices. The worked authoring example ran at every CATG stage.

### Reproducing the checks

Build each revision separately with `python -m build` to produce an sdist and then a wheel from that sdist. Install the wheel outside the checkout. Run the same tests twice from a clean directory, first with the source package on the import path, then with the installed package. Verify the imported path each time.

- Changes 1–5 and the combined tree used Linux CPython 3.13.5, QGIS 3.40.6, GDAL 3.10.3 and the [PyRORB checkout](https://github.com/Chain-Frost/pyrorb/tree/bbd2cbe38a517e5b96c93509e69477f3750eabb9) at `bbd2cbe38a517e5b96c93509e69477f3750eabb9`. Run the candidate tests and `consumer/tests/test_rorb_ge_authoring.py` under the same headless QgsApplication. Use the [fork harness](../scripts/check_gis_integration.py) and [workflow](../.github/workflows/catg-foundation.yml) for the adapter, graphical evidence and environment variables. Stage the consumer under `consumer/` after building so its fixture directory is available to the wet-branch check. Set `PYROMB_PYRORB_READER=26.12.20.1` to select the workflow’s released-reader expectations for that source checkout.
- Change 6 used Linux CPython 3.12.16 and pyshp 3.2.0. Run pytest on its standalone tests directory. No CATG checkout is required.

### Local wheel SHA-256

| Candidate | SHA-256 |
| --- | --- |
| 1 | `122ab4c1d7514184857dde27dd5e2ef00947e19d2d9a12691309e21f9ce2499f` |
| 2 | `d4660906cc92094b17886e18ae7f21f55730d198544770a5e4844bab8fcd8b0f` |
| 3 | `b88da5d80ebe74bb8cbf5fb5f017cce36270906a421978c918ba3f2316ab2046` |
| 4 | `cbdad459fca7a9ccd7252440575975c675e7e57364d3acd022b1290e12d51d79` |
| 5 | `b045c63d6e2dcbf1700d91b801cb19e5125cf5abd0fd7ee3dade5829ba68bd22` |
| 6 | `9c0c3b6b386e7968d22d6e3e696241f8834e8f5b4ce6a8a139046cb39a060b00` |
| Combined | `e612379809abc1d09012d091f693cc9d0a14e7f85776d979df64fcaff1e59e02` |

No distribution was uploaded. These checks reused retained evidence offline. No native executable was run. [Native qualification](https://github.com/Chain-Frost/pyromb/pull/37) and the [Windows handoff](https://github.com/Chain-Frost/pyrorb/issues/451) remain separate.
