from pathlib import Path

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterCrs,
    QgsProcessingParameterFile,
    QgsProcessingParameterFileDestination,
    QgsProcessingParameterFolderDestination,
    QgsProcessingProvider,
    QgsProviderRegistry,
    QgsVectorLayer,
)

from .project_setup import layer_sources, load_layers


def backend():
    try:
        from pyromb.core.gis import geopackage
    except ImportError as error:
        raise QgsProcessingException(
            "Install the GeoPackage-capable pyromb and its dependencies in the Python environment used by QGIS. "
            f"{error}"
        ) from error
    return geopackage


class Algorithm(QgsProcessingAlgorithm):
    def group(self):
        return "GeoPackage catchments"

    def groupId(self):
        return "catchments"

    def createInstance(self):
        return type(self)()

    def add_model_parameters(self):
        self.addParameter(
            QgsProcessingParameterFile("GPKG", "Combined model GeoPackage", extension="gpkg", optional=True)
        )
        self.addParameter(
            QgsProcessingParameterFile(
                "MODEL", "Split model folder", behavior=QgsProcessingParameterFile.Folder, optional=True
            )
        )

    def input_path(self, parameters, context):
        gpkg = self.parameterAsFile(parameters, "GPKG", context)
        folder = self.parameterAsFile(parameters, "MODEL", context)
        if bool(gpkg) == bool(folder):
            raise QgsProcessingException("Choose either a combined model GeoPackage or a split model folder.")
        return Path(gpkg or folder).resolve()

    def saved_input_path(self, parameters, context):
        path = self.input_path(parameters, context)
        project = context.project()
        if project is not None:
            sources = set(layer_sources(path).values())
            for layer in project.mapLayers().values():
                if not isinstance(layer, QgsVectorLayer) or not layer.isModified() or layer.providerType() != "ogr":
                    continue
                uri = QgsProviderRegistry.instance().decodeUri("ogr", layer.source())
                source = uri.get("path")
                if source and Path(source).resolve() in sources:
                    raise QgsProcessingException(f"Save edits to {layer.name()} before preparing the model.")
        return path

    def processAlgorithm(self, parameters, context, feedback):
        try:
            return self.run_task(parameters, context, feedback)
        except QgsProcessingException:
            raise
        except Exception as error:
            raise QgsProcessingException(str(error)) from error


class Create(Algorithm):
    split = False

    def name(self):
        return "create_template"

    def displayName(self):
        return "Create model GeoPackage"

    def shortHelpString(self):
        return "Create an empty combined GeoPackage in a projected EPSG coordinate reference system."

    def initAlgorithm(self, configuration=None):
        self.addParameter(
            QgsProcessingParameterCrs("CRS", "Projected EPSG CRS", QgsCoordinateReferenceSystem("EPSG:28355"))
        )
        self.addParameter(QgsProcessingParameterBoolean("ADVANCED", "Include advanced model tables", False))
        self.addParameter(self.output_parameter())

    def output_parameter(self):
        return QgsProcessingParameterFileDestination("OUTPUT", "Model GeoPackage", "GeoPackage (*.gpkg)")

    def run_task(self, parameters, context, feedback):
        crs = self.parameterAsCrs(parameters, "CRS", context)
        authority, _, code = crs.authid().partition(":")
        if authority != "EPSG" or not code.isdecimal() or crs.isGeographic():
            raise QgsProcessingException("Choose a projected EPSG coordinate reference system.")
        path = Path(self.parameterAsFileOutput(parameters, "OUTPUT", context))
        if self.split and path.suffix.lower() == ".gpkg":
            raise QgsProcessingException("Use a folder name without the .gpkg extension for a split model.")
        if not self.split and path.suffix.lower() != ".gpkg":
            raise QgsProcessingException("Choose a combined model filename ending in .gpkg.")
        backend().create_template(path, int(code), advanced=self.parameterAsBool(parameters, "ADVANCED", context))
        return {"OUTPUT": str(path)}


class CreateSplit(Create):
    split = True

    def name(self):
        return "create_split_template"

    def displayName(self):
        return "Create split model GeoPackage folder"

    def shortHelpString(self):
        return "Create an empty model folder with one GeoPackage per layer in a projected EPSG CRS."

    def output_parameter(self):
        return QgsProcessingParameterFolderDestination("OUTPUT", "Split model folder")


class Load(Algorithm):
    def name(self):
        return "load_model"

    def displayName(self):
        return "Load model layers and forms"

    def shortHelpString(self):
        return "Add the GeoPackage layers, styles and related records to the current project."

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.FlagNoThreading

    def initAlgorithm(self, configuration=None):
        self.add_model_parameters()

    def run_task(self, parameters, context, feedback):
        project = context.project()
        if project is None:
            raise QgsProcessingException("Open a QGIS project before loading model layers.")
        load_layers(project, self.input_path(parameters, context))
        return {}


class Validate(Algorithm):
    def name(self):
        return "validate_model"

    def displayName(self):
        return "Validate model GeoPackage"

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.FlagNoThreading

    def shortHelpString(self):
        return "Validate the saved GeoPackage attributes and prepare the RORB catchment model."

    def initAlgorithm(self, configuration=None):
        self.add_model_parameters()

    def run_task(self, parameters, context, feedback):
        backend().read_model(self.saved_input_path(parameters, context)).prepare()
        feedback.pushInfo("GeoPackage model passed CATG preparation.")
        return {}


class Export(Algorithm):
    def name(self):
        return "export_catg"

    def displayName(self):
        return "Export RORB CATG"

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.FlagNoThreading

    def shortHelpString(self):
        return "Export the saved GeoPackage model to a RORB CATG file."

    def initAlgorithm(self, configuration=None):
        self.add_model_parameters()
        self.addParameter(QgsProcessingParameterFileDestination("OUTPUT", "RORB CATG file", "RORB CATG (*.catg)"))

    def run_task(self, parameters, context, feedback):
        source = self.saved_input_path(parameters, context)
        path = Path(self.parameterAsFileOutput(parameters, "OUTPUT", context))
        if path.suffix.lower() != ".catg":
            raise QgsProcessingException("Choose a CATG output filename ending in .catg.")
        backend().read_model(source).export(path)
        return {"OUTPUT": str(path)}


class Provider(QgsProcessingProvider):
    def id(self):
        return "pyromb_gpkg"

    def name(self):
        return "Pyromb GeoPackage"

    def loadAlgorithms(self):
        for algorithm in (Create(), CreateSplit(), Load(), Validate(), Export()):
            self.addAlgorithm(algorithm)


class Plugin:
    def __init__(self):
        self.provider = Provider()

    def initGui(self):
        QgsApplication.processingRegistry().addProvider(self.provider)

    def unload(self):
        QgsApplication.processingRegistry().removeProvider(self.provider)
