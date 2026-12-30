# Contributing to PyRomb

Use a clean Python 3.11–3.14 environment from the repository root. Install
the library and run the tests for the workflow you changed.

```sh
python -m pip install . pytest build
python -m pytest -q tests/test_catg_authoring.py tests/test_network.py tests/test_plotting.py tests/test_review.py tests/test_documentation.py
python -m build
```

Install the built wheel in a separate environment and repeat the checks from
outside the checkout with absolute test paths. Confirm the import path with
`python -c "import pyromb; print(pyromb.__file__)"`. The [fork CI](../../.github/workflows/catg-foundation.yml)
also exercises historical readers and compares original writer bytes.
The [routing example](../catg-workflow.md) needs PyRORB. Use the
[GIS examples](../gis-editing.md#worked-examples) with compatible GDAL bindings. Run `python -m pytest -q tests/test_wbnm.py` there as the branched example reads shapefiles.
Record any skips and the reader revision alongside results.

## Review boundaries

The [fork review series](../upstream-review.md) separates the ordered writer,
typed model, reaches and gauges, storage, transfers, projected GIS, network
figures and GeoPackage interface. Keep each example with its prerequisites.

| Material | Prerequisite for reuse |
| --- | --- |
| Direct authoring and reference sections | Match the relevant writer and profile to the stage under review. |
| Layer templates and hydraulic tables | GeoPackage support after the network and plotting changes. |
| Connected export, draft comparisons and routing tutorial | Check for `core/gis/connected.py`, `review.py` and `examples/catg_workflow.py`. All three are absent from [the GeoPackage draft at 11aa4ac](https://github.com/Chain-Frost/pyromb/tree/11aa4ac58d27250d042c5abfa7310da653f4463f). |
| Original four-layer example | Requires the independent WBNM changes and the GeoPackage layer adapter. |
| Plugin installation | Match the [plugin build](https://github.com/Chain-Frost/runoff-model) and its bundled library. |

Keep fork-specific links, evidence, automation and maintainer instructions
out of upstream patches. Recheck links and run examples on each target tree
before reusing these guides.

## Historical URBS comparisons

The Runoff Model Builder Processing smoke check compares current and
restricted-provider exports byte for byte. Its optional
`RUNOFF_MODEL_ORIGINAL` comparison also checks the original plugin's bytes.
The basin-index correction for #67 changes the first column of `legacy.cat`,
so that historical comparison flags the corrected CSV. Compare `legacy.vec`
and the remaining CSV fields against the original export, and check that
each rain command has the intended basin name, area and impervious fraction
under the corrected index. The fork's legacy probe compares those unchanged
bytes and verifies the complete corrected output between source and wheel.

## Benchmarks and records

- [CATG performance](../catg-performance.md) and [GIS lookup](../gis-performance.md)
- [Typed authoring history](authoring-history.md) and [GIS validation and basin overlap](gis-history.md)
- [Gauge observations and editor plans](gauges-history.md)
- [Earlier QGIS checks](../explainers/) and [storage observations](../evidence/romb1-e-storage-ge652/)
- [Retained reach results](../romb1-i-native-reaches.md) and [original CSV](../romb1-i-mixed-cmd.csv)

The [30 December Windows report](../rorb-native-validation.md) links the editor
save and reopen receipts and the [CMD 6.44 series comparison](../cmd-comparison.md).
These records describe frozen revisions and bounded tests.

Historical records describe the stated revisions. Retain hashes, failures
and original output bytes when reorganising them.
