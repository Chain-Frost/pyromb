# Runoff Model Builder in QGIS

The QGIS interface lives in the [Runoff Model Builder repository](https://github.com/Chain-Frost/runoff-model/pull/1).
The PyRomb library provides the GIS schema, geometry and engineering checks, control generation and CATG writer.
The original public plugin release may lack the new GeoPackage inputs. Use the coordinated fork builds for testing.

## Installation

1. In the Python environment used by QGIS, install the PyRomb wheel from this revision and its dependencies. Use Python 3.11 or later with GDAL. An existing wheel with the same version number may need to be replaced. In the QGIS Python console, check that `from pyromb.core.gis.geopackage import read_model` succeeds.
2. Back up your project and previous plugin install. Disable the trial Pyromb GeoPackage plugin if present. Install `runoff_model.zip` from the matching plugin build through **Plugins → Manage and Install Plugins → Install from ZIP**. This replaces the existing Runoff Model Builder plugin under its original identity.
3. Restart QGIS. Enable **Runoff Model Builder** and open the Processing Toolbox.

## Choose one Build RORB workflow

- For the original workflow, supply Reach, Basin, Centroid and Confluence. Leave the package and folder inputs empty. The normal output is a `.cat` file. Build URBS is unchanged.
- For a GeoPackage, leave those four input selectors blank. Select **Combined model GeoPackage** for one file or **Split model folder** for all the GeoPackages in a single directory. Specify a fresh `.catg` file. A directory may contain a mix of grouped layers and individual layer files.

Use **Create model GeoPackage** or **Create split model GeoPackage folder** for a new model. Select **Include advanced model tables** if needed. **Load model layers and forms** adds the project styles, widgets and relationships. Save your edits and the QGIS project, run **Validate model GeoPackage**, then **Build RORB**. See the [editing guide](gis-editing.md) and [hydraulic fields](gis-hydraulics.md).

## Processing models and scripts

The existing `runoff_model:Build RORB` and `runoff_model:Build URBS` identifiers remain available.
In trial models replace `pyromb_gpkg:export_catg` with `runoff_model:Build RORB`, preserving `GPKG` or `MODEL` and `OUTPUT`.
For `create_template`, `create_split_template`, `load_model` and `validate_model`, change the trial provider prefix to `runoff_model:`.
No GeoPackage conversion is required. Keep one copy of each named model layer in a split model directory.
