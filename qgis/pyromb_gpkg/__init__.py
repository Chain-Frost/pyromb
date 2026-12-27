def classFactory(iface):  # QGIS plugin entry point
    from .processing_provider import Plugin

    return Plugin()
