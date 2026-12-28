"""Python Runoff Model Builder (pyromb) is a library built to support building
RORB, WBNM, and URBS control vector files through a consistent Python interface. 
"""

from .core.catchment import Catchment
from .core.gis.builder import Builder
from .core.gis.vector_layer import VectorLayer
from .core.traveller import Traveller
from .models import RORB, URBS, WBNM
from .models.catg import (
    CatgDiagnostic,
    CatgModel,
    CatgNode,
    CatgOperation,
    CatgOutput,
    CatgPreview,
    PreparedCatg,
    CatgProfile,
    CatgReach,
    CatgSubarea,
    CatgUnits,
    CatgImperviousTable,
    CatgAreaProvenance,
    CatgInterstationArea,
    CatgDiagnosticTap,
    CatgTranslationOutput,
    CatgValidationError,
)

from .models.transfer_graphics import CatgTransferDrawing
from .models.catg_transfers import (
    CatgDiversionPaths, CatgPrescribedAsset, CatgStoredHydrograph,
    CatgTransfer, CatgTransferBinding, CatgTransferFormula,
    CatgTransferTable, stage_prescribed_asset,
)

__all__ = [
    "Catchment",
    "Builder",
    "Traveller",
    "VectorLayer",
    "RORB",
    "WBNM",
    "URBS",
    "CatgDiagnostic",
    "CatgModel",
    "CatgNode",
    "CatgOperation",
    "CatgOutput",
    "CatgPreview",
    "PreparedCatg",
    "CatgProfile",
    "CatgReach",
    "CatgSubarea",
    "CatgUnits",
    "CatgImperviousTable",
    "CatgAreaProvenance",
    "CatgInterstationArea",
    "CatgDiagnosticTap",
    "CatgTranslationOutput",
    "CatgValidationError",
    "CatgDiversionPaths",
    "CatgStoredHydrograph",
    "CatgPrescribedAsset",
    "CatgTransfer",
    "CatgTransferDrawing",
    "CatgTransferBinding",
    "CatgTransferFormula",
    "CatgTransferTable",
    "stage_prescribed_asset",
]

__version__ = "0.5.0"

# Increment for incompatible changes to the plugin's layer, CATG or URBS API.
QGIS_AUTHORING_API = 2
