# PyRomb · Runoff Model Builder

PyRomb builds rainfall–runoff model inputs from a catchment network. Use
Python or QGIS to prepare a RORB CATG, inspect the network and check the
order of operations before routing. This is the Chain-Frost fork of
[Tom Norman’s PyRomb](https://github.com/norman-tom/pyromb).

## Choose a workflow

| Starting point | First step |
| --- | --- |
| QGIS project or GeoPackage | [Set up Runoff Model Builder](documentation/qgis-interface.md) and [edit the four layers](documentation/gis-editing.md). |
| New model in Python | [Build, edit and export a two-branch CATG](documentation/catg_authoring.md#example). |
| Connected Python catchment | [Export through Traveller](documentation/catg_authoring.md#connected-catchments). |
| Original shapefiles | [Create a RORB file or WBNM template and inspect URBS output](documentation/original-workflow.md). |

**URBS limitation.** The six-basin example produces inconsistent identifiers
in the command and catchment files. [Check the affected output](documentation/original-workflow.md#urbs)
before using this writer.

## Install the Python library

From a checkout of this fork, use a fresh Python 3.11–3.14 environment.

```sh
python -m pip install .
python -c "from pyromb import CatgModel"
```

Direct CATG authoring works without GIS software. For file-based GIS examples,
use an environment with GDAL Python bindings and the GeoPackage driver.
The [QGIS plugin](https://github.com/Chain-Frost/runoff-model) bundles PyRomb.

## Try a catchment

With GDAL available, run this from the repository root using a new directory.

```sh
python examples/gis_catchment.py scratch/tutorial
```

Open `synthetic.gpkg` in QGIS and compare `synthetic.catg` with the
[expected areas and reach lengths](documentation/gis-example.md).
For a Python-only example, [route a synthetic design storm with PyRORB](documentation/catg-workflow.md).

See the [documentation and capability matrix](documentation/README.md) for
hydraulic controls, plotting, file formats and limits on validation.
