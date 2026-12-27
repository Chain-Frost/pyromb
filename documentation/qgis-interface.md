# Pyromb GeoPackage companion for QGIS

The **Pyromb GeoPackage** plugin exposes the CATG GeoPackage workflow in the
QGIS Processing Toolbox. It can coexist with the Runoff Model Builder plugin
and its shapefile workflow. It requires QGIS 3.28 or later with Python 3.11
or later, and a GeoPackage-capable Pyromb installation visible to QGIS.

## Install from ZIP

Install Pyromb and its dependencies into the Python environment that QGIS
uses, including the GDAL Python bindings used to read and write GeoPackages. With the QGIS Python Console, verify that the GeoPackage interface can
be imported.

```python
from pyromb.core.gis import geopackage
```

From the repository checkout, create the installable ZIP. Use a Python command
appropriate for your shell.

```sh
python scripts/build_qgis_plugin.py
```

In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**,
choose `pyromb_gpkg.zip`, and enable **Pyromb GeoPackage** if it is disabled.
Open **Processing → Toolbox** and search for **Pyromb GeoPackage**.

## Create, edit and export a model

1. Run **Create model GeoPackage** to put the model in one `.gpkg` file.
   Alternatively, run **Create split model GeoPackage folder** to use separate
   GeoPackages. Choose an appropriate projected EPSG CRS for the catchment.
   Select **Include advanced model tables** when entering explicit controls,
   structures or curves.
2. Run **Load model layers and forms**. Fill in either **Combined model
   GeoPackage** or **Split model folder**. QGIS adds the layers to the current
   project with distinct map symbols, attribute forms and relations. Save the
   QGIS project to retain this project configuration.
3. Digitise the subarea boundaries, centroids, confluences and reaches. Use
   stable model IDs even when feature order changes. In each centroid form,
   select the corresponding subarea by its ID. Use the centroid or confluence
   model IDs for reach endpoints, and digitise the reach from upstream to
   downstream. Set the outlet flag to Yes on the outlet confluence and to
   No on other confluences. Choose the CATG profile on the outlet. Enter short
   CATG graphical names separately from model IDs when required by the
   profile's fixed-width record fields.
   Enter the engineered reach length in kilometres when specified and use the
   Station, Gauge and Print hydrograph attributes where applicable.
   For explicit storage or transfer controls, use the same reference ID in the
   control and its associated structure or curve records. Clear the automatic
   station, gauge, print, shift and sequence fields on feature layers when
   supplying explicit control rows.
4. Save layer edits, then run **Validate model GeoPackage**. Review any errors
   in the Processing log and correct the source layers. Validation prepares
   the model for CATG export using the same Pyromb implementation as the
   exporter.
5. Run **Export RORB CATG** and choose a new `.catg` file. Both validation and
   export read the saved GeoPackages. The tools flag unsaved edits detected
   in the current project.

Use the split folder as a unit when sharing a split model. The saved QGIS
project is also needed to share customised forms, relations and symbology.

## Headless verification

Run the smoke check with the Python interpreter that can import both QGIS and
Pyromb. Add the checkout's `src` directory to `PYTHONPATH` when testing from
source. The check creates both layouts, edits features through QGIS, checks
the forms and relations, validates the saved edits and compares the two CATG
exports.

```sh
QT_QPA_PLATFORM=offscreen python scripts/check_qgis_gpkg.py
```
