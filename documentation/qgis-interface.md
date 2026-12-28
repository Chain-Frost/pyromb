# Runoff Model Builder in QGIS

The QGIS interface lives in the [Runoff Model Builder repository](https://github.com/Chain-Frost/runoff-model/tree/romb8/integration).
The PyRomb library provides the GIS schema, geometry and engineering checks, control generation and CATG writer.
The original public plugin release may lack the new GeoPackage inputs. Use the coordinated fork builds for testing.

## Installation

1. In the Python environment used by QGIS, install the PyRomb wheel from this revision and its dependencies. Use Python 3.11 or later with GDAL. An existing wheel with the same version number may need to be replaced. In the QGIS Python console, check that `from pyromb.core.gis.geopackage import read_layers` succeeds.
2. Back up your project and previous plugin install. Disable the trial Pyromb GeoPackage plugin if present. Install `runoff_model.zip` from the matching plugin build through **Plugins → Manage and Install Plugins → Install from ZIP**. This replaces the existing Runoff Model Builder plugin under its original identity.
3. Restart QGIS. Enable **Runoff Model Builder** and open the Processing Toolbox.

## Author a catchment

Select Reach, Basin, Centroid and Confluence using any compatible QGIS feature sources. Supply the associated controls, structures and curves as nonspatial tables when applicable. Include the complete ordered schedule when supplying controls. Point the asset directory at the prescribed STM files if used. Live layer inputs use the features available to Processing, including pending edits, filters and requested selections.

Alternatively select one saved model GeoPackage or its split folder. Leave individual selectors empty and save edits before reading from disk. Prescribed assets resolve beside the file or inside the folder.

Both paths use the same model preparation. Validate first, then **Build RORB** to a fresh `.catg` path. An explicit `.cat` for individual layers still contains graphical CATG. Previously the four-layer workflow used a different traversal. The ordered writer can change the title, drawing, formatting and print labels. Review downstream references to print names. URBS keeps its separate vector and catchment files.

See the [editing guide](gis-editing.md) and [hydraulic fields](gis-hydraulics.md).

## Python adapters

Import `LayerData` and `read_layers` from `pyromb.core.gis.geopackage`. Supply a dictionary keyed by the four spatial roles and optional table names in the editing guide. Each spatial value is `LayerData(rows, xy, crs)` with one list of projected XY pairs per row, in matching order. Check geometry type, parts and polygon rings before extracting vertices. Supply tables as `LayerData(rows)`. Use `read_layers(layers, directory=asset_folder).prepare()` for validation and rendering. The saved-file adapter `read_model(path)` delegates to this same function. Only older inputs with unused natural slopes should opt into `legacy_natural_slopes=True`.

## Processing models and scripts

The existing `runoff_model:Build RORB` and `runoff_model:Build URBS` identifiers remain available.
In trial models replace `pyromb_gpkg:export_catg` with `runoff_model:Build RORB`, preserving `GPKG` or `MODEL` and `OUTPUT`.
For `create_template`, `create_split_template`, `load_model` and `validate_model`, change the trial provider prefix to `runoff_model:`.
No GeoPackage conversion is required. Keep one copy of each named model layer in a split model directory.
