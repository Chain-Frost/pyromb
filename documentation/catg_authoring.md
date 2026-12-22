# Direct CATG authoring

Build an immutable model in Python without GIS or a routing engine. The ordered
writer emits the control records in the order you supply. Use the preview to
check the physical bindings before exporting.

- [Reach types and translation](catg-reaches.md)
- [Gauges, diagnostics and subareas](catg_gauges_subareas.md)
- [Drawing profiles and field limits](ge-format-contract.md)
- [Storage and structures](storage_authoring.md)
- [Transfers and topology](catg-transfers.md)
- [GIS construction](catg_gis_preflight.md)

## Example

Run in a fresh directory. Both exports use exclusive creation.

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

## Model and file constraints

- The immutable model uses stable string identifiers, independent of native
  ordinals and abbreviated display names. Node/reach IDs are globally unique;
  subarea IDs are a separate namespace. Input tuple order is not computation
  order. Operations explicitly locate a reach, source, stack operation or print
  at a physical node. Each ordinary source and reach must be consumed exactly
  once in the connected network.
- Physical Decimal fields use km, km², m/m and dimensionless impervious
  fraction. CatgUnits declares these fixed units; other units must be converted
  before construction. XY is dimensionless schematic display data, never a
  length or slope source. There is no tolerance-based endpoint matching.
- Choose a profile that can encode the complete model. GE_002 uses a
  headless graph with zero impervious fractions. Graphical profiles require
  explicit schematic coordinates, and have different precision limits.
- To split a diagnostic route or translated link, use `derive()` and assign
  both segments and the revised controls explicitly. The automatic split
  cannot preserve the original monitoring location.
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
- Within each graphical record type, names must be unique ignoring case
  and contain no whitespace. Avoid titles resembling GE section markers.
  Each physical print requires its own node and label.

## Read back an export

With PyRORB installed, run this after the example to check the computational
order and confirm that the reach split preserved total length.

    from pathlib import Path
    from pyrorb.rorb_codec import parse_catg

    before = parse_catg(Path("example.catg").read_bytes()).model
    after = parse_catg(Path("example-edited.catg").read_bytes()).model
    assert [c.code for c in after.controls] == [1, 3, 1, 4, 5, 5, 7]
    assert sum(r.length_km for r in before.reaches) == sum(r.length_km for r in after.reaches)
    assert after.subareas[0].area_km2 == D("1.50")

The optional reader checks in `tests/test_catg_consumer.py` also verify
physical values, ordered source and reach bindings and print locations.
Native editor and solver compatibility require separate checks.

## Splitting a reach with dependent controls

`insert_on_reach()` refuses automatic insertion on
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
