# Direct CATG authoring (issue #8)

Import the typed authoring API from pyromb or pyromb.models.catg. It does not
require GDAL, QGIS, PyRORB, or a native executable. Existing Builder, Traveller
and ordered record entry points remain available.
The model compiles to the existing ordered records and delegates all file
formatting to that writer. No computation is inferred from the schematic.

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

## Choose an entry point

- To build, check, edit and run a complete synthetic example, use the [PyRORB walkthrough](#route-a-storm-before-and-after-an-edit).
- For projected layers, follow the [GIS preflight](catg_gis_preflight.md). The adapter produces the same typed model used below.
- For more complex models, consult [gauges and subareas](catg_gauges_subareas.md), [storage](storage_authoring.md), [transfers](catg-transfers.md) and [mixed topology](catg-mixed-topology.md). Check both the writer profile and the [reader and routing limits](https://github.com/Chain-Frost/pyrorb/blob/main/docs/CMD_FEATURE_MATRIX.md) for your combination.

## Example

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

## Contract and extension points

- The immutable model uses stable string identifiers, independent of native
  ordinals and abbreviated display names. Node/reach IDs are globally unique;
  subarea IDs are a separate namespace. Input tuple order is not computation
  order. Operations explicitly locate a reach, source, stack operation or print
  at a physical node. Each ordinary source and reach must be consumed exactly
  once in a single connected directed tree.
- Physical Decimal fields use km, km², m/m and dimensionless impervious
  fraction. CatgUnits declares these fixed units; other units must be converted
  before construction. XY is dimensionless schematic display data, never a
  length or slope source. There is no tolerance-based endpoint matching.
- GE_645 is the existing 6.45 explicit natural-reach profile with graphical
  rows, code 1/2, store/join 3/4, route 5, and final outlet print 7/flag 70.
  Existing fixed-width node (2 characters) and reach (8 characters) labels and
  exact three-/six-decimal physical precision apply. No independent route
  label. For explicit types, slopes and translations see [reach authoring](catg-reaches.md).
- GE_002 is the existing headless natural-reach profile with code 1/3/4/5/7,
  zero impervious fractions, optional route annotations and intermediate
  prints. The model still requires an explicit physical graph; no graphics
  are written and preview.node_ordinals is empty. Both schematic coordinates
  may be omitted (None/None); 6.45 requires both finite coordinates and names.
  No code 2. No inferred
  native 6.52 profile. These are writer encodings, not engine acceptance.
- Preview validates the entire model and invokes the actual ordered renderer
  to detect native encoding refusal. Source and routed-reach ordinals follow
  the computational sequence; graphical source rows follow source order,
  non-source rows follow routing order, outlet last. Output ordinal and
  logical control ordinal are one-based, not physical line numbers.
- validate() returns an empty tuple or the first structured CatgDiagnostic
  (invalid vs unsupported, location, message). preview/render/export raise
  CatgValidationError with that diagnostic. No silent omission or fallback.
- derive(), add_element(), remove_element() and replace_element() return
  drafts without changing the original. A draft may be temporarily invalid;
  repair references/operations before preview or export. insert_on_reach()
  validates both versions, requires both complete segment records, directed
  endpoints and exact length conservation independent of the caller's Decimal
  context, and inserts a code-5 route after
  the original route. It does not invent geometry or source membership.
  Unaffected IDs remain unchanged; native ordinals may change after editing.
- export() validates before opening, writes ASCII bytes with LF endings and
  uses exclusive creation unless overwrite=True is explicitly supplied.
- Feature owners extend CatgOperation and the physical stack/graph compiler
  with characterised operands and semantics; use Ordered* and the existing
  VectorBlock/GraphicsBlock formatting path. Coordinate graphical changes
  with #16, reach attributes with #9, outputs with #10, source attributes
  with #15, advanced structures with #11–#14, GIS adapters with #17.
  Do not introduce parallel native renderers or assume a numerical solver.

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

## Historical fork preservation

The ordered-writer baseline is ecd5caa45e5c9204233d9a793e4cae9656bbe778, seven
commits after frozen PR16 a323d5709f7ce14c6adf46f01e0224b60668340c. The original
fork main aafcd380da0ffae5ae709e00b0f6e6e2c8e9ba52 and preview
15e065ba1493cbc3cb93b19517477d6d510dd356 remain untouched. The main-only
QGIS explainer and validation script blobs have been retained as historical
records. They are not new acceptance receipts. The preview's Builder,
conftest, basin, model and QGIS test differences are superseded by the PR16
NULL and geometryless-feature validation and corresponding tests; do not
replay older versions. PR16 already includes the corrected basin fixtures
and the later README validation guidance. Python >=3.11 and the ordered
writer contract remain intact.

PyRORB requirements-catg.txt pins ecd5caa45e5c9204233d9a793e4cae9656bbe778;
this change does not repin it. Its current GIS authoring adapter imports
the existing ordered writer, requires source order and compares the parsed
model. Qualification of this new direct model requires focused writer and
consumer round-trip testing; native acceptance remains separate.

The optional `tests/test_catg_consumer.py` reads the original and edited
outputs through PyRORB, checking the exact ordered controls, physical values,
source/reach bindings and print labels. This is an acceptance-only dependency.

Historical main's bounded WBNM test is retained on its original ref, not
replayed into this authoring slice. Its existing `Basin._type` failure is
explicitly excluded from acceptance (as in PR16); no WBNM code or failure
classification was changed. The previous 999-unit nearest-search cap fix
is already present in the accepted PR16 continuation (infinite initial minima).


## Route a storm before and after an edit

Use this fork revision with PyRORB 26.12.20.1 in a clean directory. PyRORB is
optional for authoring. This example supplies a synthetic 20 mm storm and
fixed parameters directly in memory, so it needs no GIS, donor files or native
executable. Each version gets its own ASCII CATG and embedded JSON project.
Keep the output directory for inspection and use a new one for another run.

```python
from decimal import Decimal as D
from pathlib import Path

from pyromb import CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea
from pyrorb.engine_execution import run_engine_project
from pyrorb.integration import parse_run_bytes
from pyrorb.project_json import EmbeddedRun, Project, write_project
from pyrorb.rorb_codec import original_bytes

catchment = CatgModel(
    "One source", CatgProfile.GE_645,
    nodes=(CatgNode("top", "A", 0, 0), CatgNode("end", "B", 2, 2, outlet=True)),
    reaches=(CatgReach("river", "R1", "top", "end", D("2.0"), D(0), 1, 1),),
    subareas=(CatgSubarea("basin", "top", D("2.0"), D(0)),),
    operations=(CatgOperation(1, "top", "river", "basin"),
                CatgOperation(7, "end", physical_print="Outlet")),
)
edited = catchment.replace_element(CatgSubarea("basin", "top", D("2.5"), D(0)))
storm = (
    b"Synthetic storm\nDESIGN\n0.25,68,1,1,1,-99\n0,4\n"
    b"Temporal weights\n10,30,45,15,-99\n20,-99\n"
)
for name, draft in (("base", catchment), ("edited", edited)):
    if errors := draft.validate():
        raise ValueError(errors)
    preview = draft.preview()
    print(preview.source_ordinals, preview.reach_ordinals, preview.outputs)
    raw = draft.export(Path(f"{name}.catg")).read_bytes()
    parameters = (
        f"# BEGIN\nCat file :{name}.catg\nStm file :storm.stm\nLumped kc:T\nVerbosity:3\n"
        "Lossmodel:1\nNum ISA  :1\nISA 1    :2.5,0.8\nNum burst:1\nISA 1    :0,0\n# END\n"
    ).encode("ascii")
    parsed = parse_run_bytes(parameters, raw, storm)
    assert original_bytes(parsed.catchment) == raw
    assert parsed.model.catchment.subareas[0].area_km2 == draft.subareas[0].area_km2
    path = Path(f"{name}.json")
    write_project(path, Project(name, "explicit", EmbeddedRun(parsed.model)))
    result = run_engine_project(path)
    if result.status != "computed_unvalidated":
        raise RuntimeError(result.diagnostics)
    print(name, max(result.hydrographs[0].discharge_m3_s), "m³/s")
```

The two runs keep Kc = 2.5, m = 0.8 and zero losses. Only catchment area changes
from 2.0 to 2.5 km². Expect peaks of about 4.683 and 6.120 m³/s respectively.
The checked print is the outlet at control 2. These results demonstrate that
the edited physical area reaches the Python routing engine. They do not
establish native agreement or provide regional parameter recommendations.
