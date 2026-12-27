"""Exercise the GeoPackage plugin through the real headless QGIS Processing registry."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsFeature,
    QgsGeometry,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProject,
    QgsWkbTypes,
)
from qgis.testing import start_app

ROOT = Path(__file__).resolve().parents[1]


def run(name, options, project):
    from processing import run as processing_run

    context = QgsProcessingContext()
    context.setProject(project)
    return processing_run(f"pyromb_gpkg:{name}", options, context=context)


def add_feature(layer, wkt, fields):
    feature = QgsFeature(layer.fields())
    geometry = QgsGeometry.fromWkt(wkt)
    if QgsWkbTypes.isMultiType(layer.wkbType()):
        geometry.convertToMultiType()
    feature.setGeometry(geometry)
    for field, value in fields.items():
        feature[field] = value
    assert layer.startEditing()
    assert layer.addFeature(feature)
    assert layer.commitChanges(), layer.commitErrors()


def check_model(project, source, split, output):
    algorithm = "create_split_template" if split else "create_template"
    model_input = {"MODEL" if split else "GPKG": str(source)}
    kwargs = {"CRS": "EPSG:28355", "ADVANCED": True, "OUTPUT": str(source)}
    assert run(algorithm, kwargs, project)["OUTPUT"] == str(source)

    run("load_model", model_input, project)
    layers = {layer.name(): layer for layer in project.mapLayers().values()}
    assert {"Subarea centroids", "Subarea boundaries", "Confluences", "Routing reaches"} <= layers.keys()
    centroids = layers["Subarea centroids"]
    basins = layers["Subarea boundaries"]
    confluences = layers["Confluences"]
    reaches = layers["Routing reaches"]
    assert centroids.crs().authid() == "EPSG:28355"
    assert centroids.editorWidgetSetup(centroids.fields().indexFromName("subarea_id")).type() == "RelationReference"
    assert confluences.editorWidgetSetup(confluences.fields().indexFromName("profile")).type() == "ValueMap"
    gauge = confluences.editorWidgetSetup(confluences.fields().indexFromName("gauge"))
    assert {"Dummy": 2} in gauge.config()["map"]
    assert reaches.renderer().symbol().color().name() == "#1d6396"
    assert all(relation.isValid() for relation in project.relationManager().relations().values())
    assert len(project.relationManager().relations()) == 3
    curves = layers["Curve points"]
    assert curves.editorWidgetSetup(curves.fields().indexFromName("ref_id")).type() == "ValueRelation"
    run("load_model", model_input, project)
    assert len(project.mapLayers()) == len(layers)

    try:
        run("validate_model", model_input, project)
    except QgsProcessingException:
        pass
    else:
        raise AssertionError("An empty template passed model validation")

    add_feature(centroids, "POINT(500000 6000000)", {"id": "a", "subarea_id": "A", "fi": 0.2})
    add_feature(
        basins, "POLYGON((499500 5999500,500500 5999500,500500 6000500,499500 6000500,499500 5999500))", {"id": "A"}
    )
    add_feature(confluences, "POINT(501000 6000000)", {"id": "out", "name": "O", "out": 1, "profile": "6.45"})
    add_feature(
        reaches,
        "LINESTRING(500000 6000000,501000 6000000)",
        {"id": "r1", "up_id": "a", "down_id": "out", "length_km": 1, "t": 1, "s": 0, "shift": 0, "seq": 1},
    )

    assert reaches.startEditing()
    feature = next(reaches.getFeatures())
    assert reaches.changeAttributeValue(feature.id(), reaches.fields().indexFromName("length_km"), 2)
    try:
        run("validate_model", model_input, project)
    except QgsProcessingException as error:
        assert "Save edits" in str(error), str(error)
    else:
        raise AssertionError("Model with unsaved edits passed validation")
    finally:
        reaches.rollBack()

    run("validate_model", model_input, project)
    assert run("export_catg", {**model_input, "OUTPUT": str(output)}, project)["OUTPUT"] == str(output)
    catg = output.read_bytes()
    assert b"C END RORB_GE" in catg
    project_path = output.with_suffix(".qgz")
    assert project.write(str(project_path))
    project.clear()
    assert project.read(str(project_path))
    assert len(project.mapLayers()) == len(layers)
    assert all(relation.isValid() for relation in project.relationManager().relations().values())
    project.clear()
    return catg


def main():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    start_app()
    sys.path[:0] = [str(ROOT / "qgis"), str(Path(QgsApplication.pkgDataPath()) / "python" / "plugins")]
    from processing.core.Processing import Processing
    from pyromb_gpkg import classFactory

    Processing.initialize()
    plugin = classFactory(None)
    plugin.initGui()
    project = QgsProject.instance()
    try:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            combined = check_model(project, root / "combined.gpkg", False, root / "combined.catg")
            split = check_model(project, root / "split", True, root / "split.catg")
            assert split == combined
    finally:
        project.clear()
        plugin.unload()
    print(f"GeoPackage Processing smoke passed in QGIS {Qgis.QGIS_VERSION}")


if __name__ == "__main__":
    main()
