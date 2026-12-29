# Runoff Model Builder in QGIS

The QGIS interface lives in the [Runoff Model Builder repository](https://github.com/Chain-Frost/runoff-model).
The PyRomb library provides the GIS schema, geometry and engineering checks, control generation and CATG writer.

## Installation

Follow the [plugin installation instructions](https://github.com/Chain-Frost/runoff-model#install-the-experimental-fork)
for the experimental fork targeting QGIS 3.40+ and QGIS 4. The plugin bundles
PyRomb. No separate library installation is required. A newer compatible
installation visible to QGIS can take precedence. Record the version and
source shown in Processing feedback with your model.

## Author a catchment

Select Reach, Basin, Centroid and Confluence using any compatible QGIS feature sources. Supply the associated controls, structures and curves as nonspatial tables when applicable. Include the complete ordered schedule when supplying controls. Point the asset directory at the prescribed STM files if used. Live layer inputs use the features available to Processing, including pending edits, filters and requested selections.

Alternatively select one saved model GeoPackage or its split folder. Leave individual selectors empty and save edits before reading from disk. Prescribed assets resolve beside the file or inside the folder.

Both paths use the same model preparation. Run **Validate RORB model**, then **Build RORB** to a fresh `.catg` path. An explicit `.cat` for individual layers still contains graphical CATG. Previously the four-layer workflow used a different traversal. The ordered writer can change the title, drawing, formatting and print labels. Review downstream references to print names. URBS keeps its separate vector and catchment files.

See the [editing guide](gis-editing.md) and [hydraulic fields](gis-hydraulics.md).
For a reviewed export with a JSON manifest and subsequent mapping of PyRORB
results, use the [plugin review workflow](https://github.com/Chain-Frost/runoff-model/blob/main/AGENT_WORKFLOW.md).

## Python adapters

Import `LayerData` and `read_layers` from `pyromb.core.gis.geopackage`. Supply a dictionary keyed by the four spatial roles and optional table names in the editing guide. Each spatial value is `LayerData(rows, xy, crs)` with one list of projected XY pairs per row, in matching order. Check geometry type, parts and polygon rings before extracting vertices. Supply tables as `LayerData(rows)`. Use `read_layers(layers, directory=asset_folder).prepare()` for validation and rendering. The saved-file adapter `read_model(path)` delegates to this same function. Only older inputs with unused natural slopes should opt into `legacy_natural_slopes=True`.

### Review an authoring draft

PyRomb 0.5.0 provides QGIS authoring API 2. Call `review_model(model, previous=None)` from `pyromb.review` with a `CatgModel` and, optionally, a prior report from the same review schema. A report can be saved and loaded as JSON. Review reads the typed draft in memory and writes no files.

| Report field | Meaning |
| --- | --- |
| `schema_version` | Review format version, currently `1`. |
| `model_sha256` | Lowercase SHA-256 of the deterministic ASCII CATG bytes. A draft with a blocking diagnostic has a null digest. |
| `features` | Mapping from each role to stable ID and semantic SHA-256. This includes authored properties and IDs omitted by the CATG format. Numerically equivalent finite Decimal spellings have the same fingerprint. |
| `feature_order` | Stable IDs in draft order for each role. Persist this field with the report to retain order through JSON tools that sort object keys. |
| `changes` | Every role has sorted `added`, `removed` and `modified` ID lists. `order_changed` indicates a change in the relative order of shared IDs. A first review reports the current IDs as additions. |
| `diagnostics` | Records with `code`, `severity`, `message`, `node_ids`, `reach_ids` and `points`. Independent network findings and the first ordered validation error are reported where applicable. Points are XY pairs in draft coordinate units and can be empty. |
| `assumptions` | Detectable inferred values, defaults and geometry-derived inputs. A typed model built outside the GIS adapter can supply additional provenance in `authoring_assumptions`. |

The feature roles are `nodes`, `reaches`, `subareas`, `operations`, `outputs`, `storages`, `transfers`, `transfer_drawings` and `settings`. Physical features and hydraulic operands use their authoring IDs. An output defaults to the physical node ID. Transfer drawings use the transfer ID. Settings use a single `model` key.

Operations use JSON-array strings containing the operand kind, operand ID, and one-based occurrence of that pair. Storage, transfer, output and reach IDs are used where present. Other operations use the operation code as a string and the node ID. For example, the first operation referencing reach `R1` has key `["reach","R1",1]`. Reordering unique operations retains their keys. Repeated operations with the same pair are compared by occurrence. Invalid drafts can yield partial feature snapshots when IDs are missing or duplicated. A previous report with mismatched schema, roles or inconsistent fingerprint or order data raises `ValueError`.

Use `load_layers(path)` from `pyromb.core.gis.geopackage` to obtain the recognized provider snapshots once for both inspection and `read_layers`. If the strict reader rejects a snapshot, `diagnostics_for_layers(layers, tolerance_m=0.01)` from `pyromb.review` can supplement the exception with physical IDs and XY points for topology and geometry errors. Supply the same projected metre-based coordinates and endpoint tolerance as the reader.

## Processing models and scripts

The existing `runoff_model:Build RORB` and `runoff_model:Build URBS` identifiers remain available.
In trial models replace `pyromb_gpkg:export_catg` with `runoff_model:Build RORB`, preserving `GPKG` or `MODEL` and `OUTPUT`.
For `create_template`, `create_split_template`, `load_model` and `validate_model`, change the trial provider prefix to `runoff_model:`.
No GeoPackage conversion is required. Keep one copy of each named model layer in a split model directory.
