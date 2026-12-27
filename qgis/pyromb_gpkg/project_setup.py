import sqlite3
from contextlib import closing

from qgis.core import (
    QgsAttributeEditorContainer,
    QgsAttributeEditorField,
    QgsAttributeEditorRelation,
    QgsEditorWidgetSetup,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsProcessingException,
    QgsRelation,
    QgsSingleSymbolRenderer,
    QgsValueMapFieldFormatter,
    QgsVectorLayer,
)

SPATIAL = {
    "centroids": "Subarea centroids",
    "basins": "Subarea boundaries",
    "confluences": "Confluences",
    "reaches": "Routing reaches",
}
OPTIONAL = {"controls": "CATG controls", "structures": "Structures", "curves": "Curve points"}
ALIASES = {
    "id": "Model ID",
    "name": "CATG graphical name",
    "area_km2": "Specified subarea (km²)",
    "subarea_id": "Subarea ID",
    "fi": "Fraction impervious",
    "station": "Station",
    "gauge": "Gauge",
    "print_out": "Print hydrograph",
    "out": "Outlet",
    "up_id": "Upstream node ID",
    "down_id": "Downstream node ID",
    "length_km": "Reach length (km)",
    "t": "Reach type",
    "s": "Reach slope (m/m)",
    "shift": "Translation (increments)",
    "seq": "Sequence",
    "kind": "Control kind",
    "ref_id": "Reference ID",
    "profile": "CATG profile",
    "header": "CATG header",
}
PROFILES = ("6.45", "002", "6.52/T F", "6.52/T T", "6.45/F F")
CONTROL_KINDS = ("storage", "transfer", "route", "output", "translate", "store", "join", "start", "add")


CHOICES = {
    "gauge": {"None": 0, "Actual (STM)": 1, "Dummy": 2},
    "t": {"Natural": 1, "Unlined": 2, "Lined": 3, "Drowned": 4},
    "direction": {"Inflow": 1, "Withdrawal": 0, "Effluent first": -1},
    "method": {v: v for v in ("parametric", "table", "weir", "combined", "formula", "prescribed", "stored")},
    "hs_method": {"Tabulated": "table", "Formula": "formula"},
    "init_kind": {"Elevation (m)": "elevation", "Drawdown (m³)": "drawdown"},
    "fi_table": {v: v for v in ("profile-default", "none", "per-source")},
    "header": {"Mixed": 0, "Natural": 1, "Unlined": 2, "Lined": 3, "Drowned": 4},
}
CONTROL_TABS = {
    "Storage": "hs_method datum outlet_id init_kind init_value ks ms hs_a hs_b hs_h0 weir_coef entr_loss bend_loss",
    "Transfer": "store_id direction reach_cnt rejoin_id a b c d stm_file stm_sha series_ord start_inc finish_inc",
    "Transfer drawing": "draw_ord ext_x ext_y mid_x mid_y",
}


def symbol_for(table):
    if table == "basins":
        return QgsFillSymbol.createSimple({"color": "217,233,215,65", "outline_color": "62,104,79,255"})
    if table == "reaches":
        return QgsLineSymbol.createSimple({"line_color": "29,99,150,255", "line_width": "0.55"})
    if table == "centroids":
        return QgsMarkerSymbol.createSimple({"name": "circle", "color": "211,111,29,255", "size": "2.8"})
    if table == "confluences":
        return QgsMarkerSymbol.createSimple({"name": "diamond", "color": "29,99,150,255", "size": "3"})
    return None


def configure_layer(layer, table):
    display = '"id"'
    if table == "controls":
        display = """ "seq" || ' / ' || "kind" """
    if table in {"structures", "curves"}:
        display = """ "ref_id" || ' / ' || "role" || ' / ' || "child_seq" """
    layer.setDisplayExpression(display)
    symbol = symbol_for(table)
    if symbol is not None:
        layer.setRenderer(QgsSingleSymbolRenderer(symbol))

    config = layer.editFormConfig()
    config.clearTabs()
    config.setLayout(config.TabLayout)
    tab = QgsAttributeEditorContainer("Attributes", config.invisibleRootContainer())
    config.invisibleRootContainer().addChildElement(tab)
    field_tabs = {}
    if table == "controls":
        for title, fields in CONTROL_TABS.items():
            page = QgsAttributeEditorContainer(title, config.invisibleRootContainer())
            config.invisibleRootContainer().addChildElement(page)
            field_tabs.update(dict.fromkeys(fields.split(), page))
    for index, field in enumerate(layer.fields()):
        name = field.name()
        if name == "fid":
            config.setReadOnly(index, True)
            layer.setEditorWidgetSetup(index, QgsEditorWidgetSetup("Hidden", {}))
            continue
        if name in ALIASES:
            layer.setFieldAlias(index, ALIASES[name])
        if name == "out":
            layer.setEditorWidgetSetup(
                index, QgsEditorWidgetSetup("CheckBox", {"CheckedState": "1", "UncheckedState": "0"})
            )
        options = CHOICES.get(name)
        if name == "role":
            roles = ("hs", "sq", "qd") if table == "curves" else ("weir", "pipe", "distrib", "main", "effluent")
            options = {v: v for v in roles}
        if options:
            items = [{"Unset": QgsValueMapFieldFormatter.NULL_VALUE}, *({k: v} for k, v in options.items())]
            layer.setEditorWidgetSetup(index, QgsEditorWidgetSetup("ValueMap", {"map": items}))
        if name in {"print_out", "raw_excess", "no_print"}:
            layer.setEditorWidgetSetup(
                index,
                QgsEditorWidgetSetup(
                    "ValueMap",
                    {
                        "map": [{"Unset": QgsValueMapFieldFormatter.NULL_VALUE}, {"No": 0}, {"Yes": 1}],
                    },
                ),
            )
        if table == "controls" and name == "kind":
            choices = [{kind.capitalize(): kind} for kind in CONTROL_KINDS]
            layer.setEditorWidgetSetup(index, QgsEditorWidgetSetup("ValueMap", {"map": choices}))
        if table == "confluences" and name == "profile":
            choices = [{"Default": QgsValueMapFieldFormatter.NULL_VALUE}, *({p: p} for p in PROFILES)]
            layer.setEditorWidgetSetup(index, QgsEditorWidgetSetup("ValueMap", {"map": choices}))
        parent = field_tabs.get(name, tab)
        parent.addChildElement(QgsAttributeEditorField(name, index, parent))
    layer.setEditFormConfig(config)


def add_relation(project, layers, child, field, parent, key, name):
    if child not in layers or parent not in layers:
        return
    referencing = layers[child]
    referenced = layers[parent]
    index = referencing.fields().indexFromName(field)
    if index < 0 or referenced.fields().indexFromName(key) < 0:
        return
    relation = QgsRelation()
    relation.setId(f"pyromb_{child}_{field}_{referencing.id()}")
    relation.setName(name)
    relation.setReferencingLayer(referencing.id())
    relation.setReferencedLayer(referenced.id())
    relation.addFieldPair(field, key)
    if not relation.isValid():
        raise QgsProcessingException(f"Could not configure relation {name}.")
    project.relationManager().addRelation(relation)

    referencing.setEditorWidgetSetup(
        index,
        QgsEditorWidgetSetup(
            "RelationReference",
            {
                "Relation": relation.id(),
                "AllowNULL": True,
                "ShowForm": True,
            },
        ),
    )
    config = referenced.editFormConfig()
    tab = QgsAttributeEditorContainer(name, config.invisibleRootContainer())
    config.invisibleRootContainer().addChildElement(tab)
    tab.addChildElement(QgsAttributeEditorRelation(relation.id(), tab))
    referenced.setEditFormConfig(config)


def layer_sources(path):
    if path.is_dir():
        packages = sorted(package for package in path.iterdir() if package.suffix.lower() == ".gpkg")
    elif path.is_file():
        packages = [path]
    else:
        raise QgsProcessingException(f"Model GeoPackage or folder does not exist: {path}")

    result = {}
    for package in packages:
        package = package.resolve()
        try:
            with closing(sqlite3.connect(package.as_uri() + "?mode=ro", uri=True)) as database:
                tables = {row[0] for row in database.execute("SELECT table_name FROM gpkg_contents")}
        except sqlite3.Error as error:
            raise QgsProcessingException(f"Could not read GeoPackage {package}: {error}") from error
        for table in sorted(tables & (SPATIAL.keys() | OPTIONAL.keys())):
            if table in result:
                raise QgsProcessingException(f"Duplicate model layer {table} in {result[table]} and {package}.")
            result[table] = package

    missing = SPATIAL.keys() - result.keys()
    if missing:
        raise QgsProcessingException(f"Missing GeoPackage layers: {', '.join(sorted(missing))}")
    return result


def load_layers(project, path):
    sources = layer_sources(path)
    existing_layers = {layer.source(): layer for layer in project.mapLayers().values()}

    layers = {}
    new_layers = {}
    for table, label in (SPATIAL | OPTIONAL).items():
        source = sources.get(table)
        if source is None:
            continue
        uri = f"{source}|layername={table}"
        existing = existing_layers.get(uri)
        if existing is not None:
            layers[table] = existing
            continue
        layer = QgsVectorLayer(uri, label, "ogr")
        if not layer.isValid():
            raise QgsProcessingException(f"QGIS could not open layer {table}.")
        configure_layer(layer, table)
        layers[table] = new_layers[table] = layer

    if new_layers:
        group = project.layerTreeRoot().addGroup(path.stem)
        for layer in new_layers.values():
            project.addMapLayer(layer, False)
            group.addLayer(layer)
        for table in {"structures", "curves"} & layers.keys():
            if "controls" in layers and (table in new_layers or "controls" in new_layers):
                child = layers[table]
                child.setEditorWidgetSetup(
                    child.fields().indexFromName("ref_id"),
                    QgsEditorWidgetSetup(
                        "ValueRelation",
                        {
                            "Layer": layers["controls"].id(),
                            "Key": "ref_id",
                            "Value": "ref_id",
                            "FilterExpression": """ "kind" IN ('storage', 'transfer') """,
                            "AllowNull": True,
                        },
                    ),
                )
        for child, field, parent, key, name in RELATIONS:
            if child in new_layers or parent in new_layers:
                add_relation(project, layers, child, field, parent, key, name)
    return layers


RELATIONS = (
    ("centroids", "subarea_id", "basins", "id", "Subarea centroids"),
    ("controls", "reach_id", "reaches", "id", "Reach controls"),
    ("structures", "reach_id", "reaches", "id", "Reach structures"),
)
