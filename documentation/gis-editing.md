# Editing a RORB catchment in QGIS

Use [Runoff Model Builder](qgis-interface.md) with four matching QGIS vector layers, or create a GeoPackage template. Configure forms if desired, enable vertex snapping, edit, validate and run **Build RORB** to a new `.catg` file. Save the project to retain forms. All spatial inputs must use equivalent projected coordinate systems in metres.

## Choose a layout

- **Individual layers** can use different providers. Map each role explicitly, including any associated controls, structures and curves. Selections and filters must describe a complete model.
- **One file** is simplest to share. Select the combined GeoPackage as the input.
- **One file per layer** lets teams replace individual layers. Use **Create split model GeoPackage folder**. Select the folder as input.
- **Mixed** works too. For example, keep four spatial layers in one file and three nonspatial tables in another. Choose their common folder. Only its immediate GeoPackages are scanned. Keep backups elsewhere. Duplicate model layer names are rejected.

Automatic package discovery uses the exact lower-case layer names below. For explicitly mapped roles, layer names may differ. All new attribute names fit ten characters. Leave unused attributes NULL. Use text IDs without surrounding spaces. Do not use feature numbers as references.

## Four-layer model

| Layer | What to draw | What to enter |
| --- | --- | --- |
| `basins` | Single-part polygons without holes or overlapping interiors. Shared edges are fine. | Optional unique text `id` for the subarea. |
| `centroids` | One point strictly inside each basin, snapped to the reach endpoint. | Unique node `id` and real `fi` from 0 to 1. Optional `subarea_id` links to basin ID. If omitted, containment supplies the ID. With neither ID set, the centroid ID identifies the subarea. |
| `confluences` | Points at other junctions and the outlet. | Unique node `id`. Integer `out` must be 1 for exactly one point and 0 elsewhere. |
| `reaches` | Single-part lines connecting points at their endpoints. Either digitising direction works. | Unique `id`, integer `t` and real `s` in m/m. Use 1 natural, 2 unlined, 3 lined or 4 drowned. For 1 and 4 enter zero slope. |

Node and reach IDs must be unique across those layers. Each endpoint must match one point within 0.01 m. Crossing lines do not form a junction. Split a line at a new node before using that node for a control. No geometry is repaired on export.

The default creates a GE 6.45 model with mixed reach header and an outlet print. Keep the three advanced tables absent or empty. PyRomb directs a tree towards the outlet, starts headwater sources, stores and rejoins branches, adds local runoff and routes downstream. Sibling branches use ascending `seq` first and then stable reach ID. Feature order has no hydraulic meaning.

| Optional field | Type and use |
| --- | --- |
| `up_id`, `down_id` | Text node IDs. Set both on every reach to declare directed edges, including split/rejoin networks. Otherwise leave both blank everywhere. Older `upstream_id` and `downstream_id` are accepted. |
| `length_km` | Positive physical length in km. If blank, the full plan length is converted to km and rounded to the nearest metre. Enter the engineering value where these differ. Graphical lengths allow three decimal places. |
| `area_km2` | Optional positive engineering area on a centroid. Otherwise polygon area is used. Use a reviewed explicit value if the writer reports excessive precision. Geometry checks still apply. |
| `name` | Optional graphical name on a point or reach. Defaults to the ID except where the profile needs blank reach names. |
| `seq`, `shift` | Optional reach integers. Sequence orders siblings. A nonzero signed translation in calculation increments replaces a supported non-source link. |
| `print_out`, `station`, `gauge` | On a non-source point request a print with 1, optionally with a text name. Gauge 1 selects actual and 2 dummy. A gauge takes precedence. Actual names belong in STM, with an optional graphical name only in 6.52/T T. A dummy cannot be the terminal print. Interstation membership derives from the validated control sequence. |
| `profile`, `header`, `title` | Outlet only. Text profile 6.45, 002 (headless), 6.45/F F, 6.52/T F or 6.52/T T. Integer header 0 for mixed or 1–4 for a homogeneous network. Optional ASCII model title. |
| `background`, `fi_table` | Outlet only. Optional background reference and FI table mode (profile-default, none or per-source). |
| `raw_excess`, `excess`, `no_print` | For supported annotated profiles only. Centroid raw excess flag 0/1, outlet terminal excess 0/7 and outlet suppression 0/1. Suppression requires explicit controls. |

Graphical profiles have limited schematic vertices. Interior vertices are kept in flow order when they fit. Otherwise the exporter samples the line at equal chainage intervals up to the profile limit. The input geometry and physical routing length are independent of this drawing.

## Ordered controls

Choose **Include advanced model tables** at creation. A populated `controls` table replaces the entire automatic schedule. Clear point gauge, station and print attributes and reach sequence and shift attributes. Supply every operation once, without the terminating zero. Use positive unique integer `seq`, text `kind`, physical `node_id` and optional text `code`. The first listed code is the default. The compiler checks source membership, saved branches, joins, diagnostic taps and profile limits.

| Kind | Code | Other fields |
| --- | --- | --- |
| start, add | 1/11, 2/12 | `reach_id`. The centroid at this node supplies the source. |
| store, join | 3, 4/14 | Save or combine a branch at the named node. |
| route | 5/15 | `reach_id` without a new source. |
| output | 7, 7.1, 7.2 | Ordinary, actual or dummy. Optional `ref_id` identifies the output. Specify distinct IDs for repeated prints. `station` supplies the name where supported. |
| translate | 8/18 | Signed integer `shift` and the replaced `reach_id` for a graphical link. |
| storage, transfer | 6/16, 9/19 | Use the [hydraulic fields and child tables](gis-hydraulics.md). A directed storage connects two nodes without an ordinary reach between them. |

Use `label` only for profiles accepting an independent native annotation. Codes 11–19 request the corresponding supported diagnostic operations. The [typed writer](catg_authoring.md) retains its profile-specific restrictions. For example, a headless diversion needs explicit paths and no nonzero FI. Pipe-only and fractional design controls remain unsupported.

## Worked examples

Use a Python environment with PyRomb and GDAL/OGR installed. From the checkout,
generate each example in a fresh location. See the [first GIS export](gis-example.md)
for expected values or the [original shapefile workflow](original-workflow.md)
for the source data layout.

```sh
python examples/gis_catchment.py tutorial
python examples/gis_legacy.py six-basins.gpkg
python examples/gis_hydraulics.py hydraulics
```

1. Open `tutorial/synthetic.gpkg`. Change the fraction on centroid B from 0.25 to 0.40. Validate and export. Its subarea SB should still cover 1 km² and the catchment 4 km².
2. Open `six-basins.gpkg`. This migrates the upstream synthetic fixture without changing geometry. Seven type-1 reaches had unused slopes of 0.1 or 0.01. The example sets those to zero in the copy. The six basins total 0.06 km². The archived BC polygons are [overlap regression cases](development/gis-history.md#why-the-archived-bc-files-are-negative-tests), unsuitable for modelling without boundary review.
3. Select the `hydraulics/storage` folder. Inspect the storage control, the weir row and its two elevation–storage points. Edit the weir length and export.
4. Select `hydraulics/diversion` separately. Follow the main and effluent reach IDs through the transfer and recovery controls. Their computational order is independent of map order.

The examples demonstrate authoring and validation. They do not establish native simulation or editor acceptance.
