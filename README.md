# PyRomb · Runoff Model Builder

PyRomb builds RORB, URBS and WBNM model inputs from a catchment network.
For RORB, you can author a graphical CATG from GIS layers, a saved GeoPackage
or typed Python inputs. The library is maintained in this fork of Tom Norman’s
Runoff Model Builder.

## Choose an authoring workflow

| Start with | Guide |
| --- | --- |
| GIS layers or a GeoPackage in QGIS | [Install the Runoff Model Builder plugin](https://github.com/Chain-Frost/pyromb/blob/main/documentation/qgis-interface.md) and [edit the catchment](https://github.com/Chain-Frost/pyromb/blob/main/documentation/gis-editing.md). |
| An existing connected Python catchment | [Write CATG with the connected-catchment adapter](https://github.com/Chain-Frost/pyromb/blob/main/documentation/catg_authoring.md#connected-catchments). |
| A new model from Python | [Build a typed CATG draft](https://github.com/Chain-Frost/pyromb/blob/main/documentation/catg_authoring.md) or [bind projected GIS layers](https://github.com/Chain-Frost/pyromb/blob/main/documentation/catg_gis_preflight.md). |
| The original four-shapefile workflow for RORB, URBS or WBNM | [Original input layout and example](https://github.com/Chain-Frost/pyromb/blob/2301af8bb07933f0687414cf87ca9ca0f95af224/README.md#setting-up-the-original-four-shapefile-example). |

## Install the Python library

Use Python 3.11–3.14. To install this fork from a checkout, run:

```sh
python -m pip install .
```

The typed CATG writer runs without QGIS or GDAL. Reading GIS files and using
the QGIS plugin require compatible GDAL/OGR bindings. The coordinated
[plugin build](https://github.com/Chain-Frost/runoff-model) bundles PyRomb
and can use a newer installed version when its authoring API matches. Follow
the [QGIS installation guide](https://github.com/Chain-Frost/pyromb/blob/main/documentation/qgis-interface.md#installation)
for the matching versions. The [original public plugin installation](https://github.com/Chain-Frost/pyromb/blob/2301af8bb07933f0687414cf87ca9ca0f95af224/README.md#manual-installation-for-the-original-qgis-plugin)
uses a separate PyRomb installation.

## Validate, export and route

1. Use the [four-layer editing guide](https://github.com/Chain-Frost/pyromb/blob/main/documentation/gis-editing.md#four-layer-model)
   for layer geometry, IDs and topology. Use the [hydraulic fields guide](https://github.com/Chain-Frost/pyromb/blob/main/documentation/gis-hydraulics.md)
   for storage, transfers and related controls.
2. Check [network diagnostics](https://github.com/Chain-Frost/pyromb/blob/main/documentation/network.md),
   [draft changes and assumptions](https://github.com/Chain-Frost/pyromb/blob/main/documentation/qgis-interface.md#review-an-authoring-draft)
   and [catchment figures](https://github.com/Chain-Frost/pyromb/blob/main/documentation/plotting.md)
   before exporting to a fresh CATG file. Keep its associated assets with the model.
3. [Inspect the CATG in PyRORB](https://github.com/Chain-Frost/pyrorb/blob/main/docs/CATG_NETWORK.md)
   and [import the supported PAR with its catchment and rainfall dependencies](https://github.com/Chain-Frost/pyrorb/blob/main/docs/PAR_PROJECTS.md).
   The [worked example](https://github.com/Chain-Frost/pyromb/blob/main/documentation/catg-workflow.md)
   follows a synthetic CATG through editing, fitting and design-storm routing.
   Check the [PyRORB engine guide](https://github.com/Chain-Frost/pyrorb/blob/main/docs/ENGINES.md)
   for the supported routing features and how to interpret results.

The [GeoPackage example](https://github.com/Chain-Frost/pyromb/blob/main/documentation/gis-example.md)
builds and exports a sample catchment. For standalone testing, see the
[CATG foundation workflow](https://github.com/Chain-Frost/pyromb/blob/main/.github/workflows/catg-foundation.yml).

## Reference and verification

- [CATG format and profile contracts](https://github.com/Chain-Frost/pyromb/blob/main/documentation/ge-format-contract.md)
- [Performance checks](https://github.com/Chain-Frost/pyromb/blob/main/documentation/catg-performance.md) and [fork integration and verification record](https://github.com/Chain-Frost/pyromb/blob/main/documentation/upstream-review.md)
- [Original README at the last revision before reorganisation](https://github.com/Chain-Frost/pyromb/blob/2301af8bb07933f0687414cf87ca9ca0f95af224/README.md), including Builder validation details, original plugin setup, URBS/RORB comparison notes and earlier test results
