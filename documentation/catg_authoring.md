# Author a CATG in Python

Build a `CatgModel` when you know the physical network and the order of
RORB operations. Install PyRomb in your Python environment. Direct authoring
works without GDAL, QGIS, PyRORB or a native executable.

If you already have a [connected catchment](#connected-catchments), use
the existing adapter. To bind projected layers to a draft, follow the
[GIS preflight guide](catg_gis_preflight.md).

## Example

Run this in an empty directory. Two sources drain to a junction. The
operations save the left hydrograph, start the right branch, combine both
at the junction and route the result to the outlet. The second export
splits the downstream reach and increases the left source area.

```python
from decimal import Decimal as D
from pyromb import (
    CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea,
)

model = CatgModel(
    "Example", CatgProfile.GE_645,
    nodes=(CatgNode("left", "A", 0, 0),
           CatgNode("right", "B", 0, 4),
           CatgNode("join", "J", 5, 2),
           CatgNode("outlet", "O", 8, 2, outlet=True)),
    reaches=(CatgReach("r-left", "R1", "left", "join", D("5.000"), D(0), 2, 1),
             CatgReach("r-right", "R2", "right", "join", D("4.000"), D(0), 2, 3),
             CatgReach("r-out", "R3", "join", "outlet", D("2.500"), D(0), 6, 2)),
    subareas=(CatgSubarea("sa-a", "left", D("1.25"), D("0.2")),
              CatgSubarea("sa-b", "right", D("2.50"), D("0.3"))),
    operations=(CatgOperation.start("left", "r-left", "sa-a"),
                CatgOperation.store("join"),
                CatgOperation.start("right", "r-right", "sa-b"),
                CatgOperation.join("join"),
                CatgOperation.route("join", "r-out"),
                CatgOperation.print_at("outlet", "Outlet")),
)
prepared = model.prepare()
preview = prepared.preview
print(preview.source_ordinals, preview.reach_ordinals, preview.outputs)
prepared.export("example.catg")  # exclusive create, ASCII/LF
edited = model.insert_on_reach(
    "r-out", CatgNode("middle", "M", 6, 2),
    CatgReach("r-out", "R3", "join", "middle", D("1.000"), D(0), 5.5, 2),
    CatgReach("r-tail", "R4", "middle", "outlet", D("1.500"), D(0), 7, 2),
)
edited = edited.replace_element(CatgSubarea("sa-a", "left", D("1.50"), D("0.2")))
edited.export("example-edited.catg")
```

Check that `example.catg` has sources `sa-a` and `sa-b` in that order and
the outlet print at control 6. In `example-edited.catg` the two downstream
segments still total 2.5 km and the left source covers 1.50 km².

## Validate and export

Keep the prepared snapshot when you need both a preview and a file. Its
`text` is the exact content written by `prepared.export(path)`. Preparing
a model validates the complete graph and native encoding. An edit returns
a new model, so prepare it separately. For a single write, call
`model.export(path)` directly.

Use `add_source` for a source on a running branch, `translate` for a signed
time shift and `actual_gauge` or `dummy_gauge` for station outputs. A stack
save (`store`) is different from a physical reservoir (`route_storage`).
Use `apply_transfer` for a typed inflow or outflow. The original
`CatgOperation(code, ...)` constructor remains available for explicit
native controls, including diagnostics. Both forms use the same validator.

Use `model.validate()` for a non-raising check. It returns an empty tuple
or a tuple containing the first `CatgDiagnostic`. Check its location and
message to distinguish invalid input from unsupported controls. Calling
`prepare()`, `preview()`, `render()` or `export()` on a rejected draft raises
`CatgValidationError`. Export validates before opening the destination and
requires a fresh path unless you explicitly pass `overwrite=True`.

## Choose units, identifiers and a profile

- Use `Decimal` for physical values in kilometres, square kilometres,
  slope in m/m and impervious fraction from 0 to 1. Convert to these
  units before construction. Schematic coordinates only position the
  drawing. They cannot determine length, slope or connectivity.
- Give every node and reach a unique string ID. Subareas have a separate
  ID namespace. Connect endpoints by ID and specify the operations in
  computational order. In an ordinary tree each source and reach is used
  once. Reordering the input tuples cannot change the operation schedule.
- Choose a [GE format profile](ge-format-contract.md) before setting
  drawing labels and coordinates. The example uses `GE_645` with short
  node and reach names. Use `GE_002` for a supported headless model.
  Its graph is still explicit but `preview.node_ordinals` is empty.
- Review source and routed reach ordinals in computational order.
  Graphical rows list sources first, then other nodes in routing order,
  with the outlet last. Output and logical control ordinals are one-based
  and may change after an edit. Keep stable IDs for cross-references.

See [reach types and translations](catg-reaches.md),
[gauges and subareas](catg_gauges_subareas.md), [storage](storage_authoring.md),
[transfers](catg-transfers.md) and [mixed topology](catg-mixed-topology.md)
for the supported combinations.

## Edit a draft

`derive()`, `add_element()`, `remove_element()` and `replace_element()`
return new drafts. Repair references and operations before exporting.
`insert_on_reach()` checks both models, directed endpoints and exact length
conservation. Provide both complete segment records. The helper inserts
a code-5 route after the original route and preserves unaffected IDs.

## Splitting a reach with dependent controls

`insert_on_reach()` and the GIS split helper refuse automatic insertion on
translated links (8/18), diagnostic routes (11/12/15), members of a
distributed transfer (9/19), and either path of a diversion. The original
reach ID alone cannot preserve a physical binding. For example, if the
upstream segment keeps the ID, a one-reach channel loss on a 700 m reach
could silently apply only to the first 200 m after a split.

For these edits, use `model.derive(nodes=..., reaches=..., operations=...)`
to supply the complete revised network. Check directed endpoints and total
length explicitly. To retain the full transfer extent in the example, set
`reach_count=2` and `reach_ids=("head", "tail")` on the transfer and route both
segments in that order. Update any affected diversion path, select diagnostic
locations deliberately and check the new bindings in `preview()` before export.
Recheck routing results after splitting even if total length is unchanged.

## Connected catchments

After `catchment.connect()`, call `Traveller(catchment).getVector(RORB())` with a fresh traveller.
The adapter supplies the original reach order to the same automatic scheduler used by
GIS layers. Both compile through the typed model and ordered CATG renderer. A successful
export consumes the traveller. Failed preparation leaves it available for correction and retry.

The original Python call retains its GE 6.45 presentation, including the REACH title, blank
outlet print label, junction numbering, unused drawing references, axis scaling and fixed
decimal fields. Its physical source tables retain five decimals and the drawing retains six.
New QGIS layer exports use the typed defaults and explicit engineering overrides. Use
the layer interface for advanced fields and controls. A connected catchment has no such tables.
URBS and WBNM retain their own model formats.

## Route a storm before and after an edit

Follow the [runnable PyRORB example](catg-workflow.md) for a separate
single-source catchment. It holds reach length fixed and changes only
source area so you can isolate the effect on outlet flow. Check the
[PyRORB feature matrix](https://github.com/Chain-Frost/pyrorb/blob/main/docs/CMD_FEATURE_MATRIX.md)
before routing your own model. Successful export only verifies that
PyRomb can encode the selected model.
