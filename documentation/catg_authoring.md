# Direct CATG authoring (issue #8)

Import the typed authoring API from pyromb or pyromb.models.catg. It does not
require GDAL, QGIS, PyRORB, or a native executable. Existing Builder, Traveller
and OrderedControl/OrderedNode/OrderedReach/render_ordered_catg are unchanged.
The model compiles to the existing ordered records and delegates all file
formatting to that writer. No computation is inferred from the schematic.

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
        operations=(CatgOperation(1, "left", "r-left", "sa-a"),
                    CatgOperation(3, "join"),
                    CatgOperation(1, "right", "r-right", "sa-b"),
                    CatgOperation(4, "join"),
                    CatgOperation(5, "join", "r-out"),
                    CatgOperation(7, "outlet", physical_print="Outlet")),
    )
    assert model.validate() == ()
    preview = model.preview()
    print(preview.source_ordinals, preview.reach_ordinals, preview.outputs)
    model.export("example.catg")  # exclusive create, ASCII/LF
    edited = model.insert_on_reach(
        "r-out", CatgNode("middle", "M", 6, 2),
        CatgReach("r-out", "R3", "join", "middle", D("1.000"), D(0), 5.5, 2),
        CatgReach("r-tail", "R4", "middle", "outlet", D("1.500"), D(0), 7, 2),
    )
    edited = edited.replace_element(CatgSubarea("sa-a", "left", D("1.50"), D("0.2")))
    assert edited.validate() == ()
    edited.export("example-edited.catg")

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
  label. Nonzero slope and non-natural reach types are refused until #9.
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
