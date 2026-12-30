# Shared GE formatting contract

Choose a `CatgProfile` explicitly when building a [typed model](catg_authoring.md).
`pyromb.models.ge_format` defines the shared profiles and field checks.
`pyromb.models.rorb` writes the ordered records. A stable physical ID identifies
a model object even if its native ordinal, drawing position or display label changes.
Preview the bindings before export. The writer never upgrades a profile implicitly.

| Profile | Version and flags | Maximum authored midpoints per drawn reach | Scope |
| --- | --- | ---: | --- |
| `GE_002` | 002 T F or legacy empty scaffold | 1 | Legacy ordered records, including the prescribed-only compact headless case |
| `GE_645` | 6.45 T F | 1 | Existing ordinary records, mixed reach types and bounded replacement translations |
| `GE_645_FF` | 6.45 F F | 2 | Annotated natural reaches with blank reach names |
| `GE_652_TF` | 6.52 T F | 1 | Annotated natural reaches with named reaches and nonterminal nodes, including the separate families below |
| `GE_652_TT` | 6.52 T T | 5 | Annotated natural reaches with blank reach names and an explicit WMF reference |

The midpoint count includes the first `x`, `y` pair followed by
`CatgReach.additional_midpoints`. The limits reflect demonstrated record
layouts. R1 §§6.1, 6.6 and 6.8.1 describe editor limits of 200 midpoints,
50 comments of 256 characters per node or reach and labels shorter than
29 characters. A GUI limit alone cannot establish a fixed-column width.

## Policy

Use printable ASCII for titles and records. The `formatting.json` fields
reserve a separator and allow two characters for a node name and eight for
a reach name. Reject overflow, ambiguous display names and control characters.
The writer never truncates labels. Decimal physical fields reject precision
loss independently of the Decimal context. Legacy GIS floats retain their
historical precision.

Check node and reach ordinals and their endpoint references before
normalisation. Scale all supplied drawing points together, preserving aspect
by default even for straight lines and handling coincident points and large
finite extents. Drawing scale has no effect on physical area, slope or length.
Legacy GIS output retains its independent axes for byte compatibility.

In 6.52 T T supply `background_reference` explicitly, for example
`C:\maps\model.wmf`. The reference is an opaque absolute Windows drive path
with a lowercase `.wmf` extension.
The writer checks its form, rejects traversal, UNC and drive-relative paths,
device names, alternate streams and record delimiters, and never looks up
or copies the asset. All other profiles refuse a reference.

Counted file, area, FI, node and reach comments remain zero. All ten retained
public regression CATGs inspected for these fields had zero counts. A title
and an attached `C <location>` record immediately after a node are separate
records. Supply the location through its bound output operation. Do not
substitute the drawing name or inject a comment into a label.

## Ordinary annotated authoring

The three annotated profiles use implicit natural header 1 and ordinary
controls 1/2/3/4/5/7. Source labels bind to their actual nodes. Computational
areas have five decimal places and graphical areas six. The ordinary case
has one or two distinct named non-source prints including the outlet.

- In 6.52 T F choose raw excess on at least one source
  (`CatgSubarea.raw_excess=True`) or explicitly set
  `CatgNode.terminal_excess=7` at the physical outlet with two ordinary prints.
  This is a bound on this writer. Native zero-excess cases exist.
- In 6.52 T F and T T, `unprinted_outlet=True` keeps one intermediate
  ordinary print and ends on a routing control at the physical outlet.
  T F requires terminal excess 7 for this variant. Raw excess is excluded.
- In 6.52 T T a single terminal actual gauge (7.1) can have a separate
  graphical label. The computational location stays blank.

Never add a diagnostic or a print to obtain a reader pass.

## Separate graphical families

The following 6.52 T F cases have their own bindings. Do not combine
nonempty storage and transfer drawings, or infer support for other
combinations from a shared version header.

- [Gauges](catg_gauges_subareas.md) use the four-source, two-branch
  layout in seed or editor order. Three actual controls (7.1) use flag 71
  with blank locations. DESIGN conversion gives two dummy controls (7.2)
  and an ordinary outlet (7), flags 72/72/70 and matching attached and
  computational labels. Only the dummy pair with ordinary outlet supports
  annotated per-source FI, exact to five decimal places. Both cases
  exclude raw and terminal excess.
- [Storage](storage_authoring.md) uses directed 6/16 edges with explicit
  inlet and outlet bindings. Ten single-storage cases and one two-storage
  case give twelve bindings. Names must fit 20 characters. Each icon and
  its continuation records follow the corresponding storage operation.
- [Transfers](transfer-graphics-contract.md) use `CatgModel.transfer_drawings`
  with controls 9/19. The writer checks the stable transfer ID, one external
  endpoint 0, the internal node ordinal and its normalised position. One or
  two drawings are written in graphical ordinal order even when the controls
  refer to ordinals 2 then 1. Each axis has three points. The prescribed
  asset identity and physical reach membership remain independent.

[Replacement translations](catg-reaches.md) are a separate 6.45 T F case.
A single interior link replaces a reach in an explicit-header serial chain.
The [editor saves](https://github.com/Chain-Frost/pyromb/tree/76491d6b915107c6ae7f0d7d7f29089ed27eec0c/documentation/evidence/romb1-i-translated-links)
were rewritten as 6.52. That observation does not authorise general 6.52
translation export or establish wet routing results.

## Evidence and remaining acceptance

The [#36 verification record](https://github.com/Chain-Frost/pyromb/pull/36#issuecomment-7884544700)
covers the integrated storage and transfer writer at
`037967b03263a29338d059ee4e9d129d4b23b075`. PyRORB 26.12.20.1 accepts those
drawings. The historical reader at `32f97b36962e9e739c6bbe3f1013079b7d8448da`
refuses them. Retain both expectations. See the [field checks](../tests/test_ge_format.py),
[annotated output checks](../tests/test_ge_annotated.py),
[storage checks](../tests/test_storage_graph.py) and
[transfer replay](../tests/test_transfer_graphics.py).

Reuse the [eleven exact storage cases](https://github.com/Chain-Frost/pyromb/tree/73213d4c8c34f9b558557020a7e9431a353efe26/documentation/evidence/romb1-e-storage-ge652-exact),
[three transfer pairs](https://github.com/Chain-Frost/pyromb/tree/cc696f638793a9ac3db4cf7a1b9de5a505cb5a5d/documentation/evidence/romb1-f-graphical-transfers)
and [five gauge and source captures](https://github.com/Chain-Frost/pyromb/tree/8326ba00da620e7bcbd19d12c6e119039507bc59/documentation/evidence/romb1-d-gauge-editor-ge652).
In the gauge captures station drawing order U/L/O differs from computation
order L/U/O. Source order B/C/A/J carries FI 0.25/0.10/0/0 in the mixed
case. The raw and intermediate-only editor saves include blank ordinary
labels. The unprinted outlet retains terminal excess 0. Preserve these
differences when comparing authored variants.

[RORB GE 6.52 validation](rorb-native-validation.md#rorbwin-ge-652) records
17 T F exports with zero counted comments. GE refused each original file.
Adding the two required warning records immediately after the version line
allowed all 17 to open, save, reopen and resave. Each pair of saves was
byte-identical. GE rewrote descriptive labels. The readback retained the
other typed fields and normalised graphical records. The writer also emits
the warnings for T T, which has software header coverage.

[Issue #16](https://github.com/Chain-Frost/pyromb/issues/16) remains open for
the following evidence gaps.

- Track same-dialect open, display, save and reopen for 002, both 6.45
  variants, 6.52 T T and untested 6.52 T F layouts. A save that changes
  versions only establishes the observed conversion.
- Obtain nonzero counted comment records with boundaries and continuations
  before extending the schema. GE 6.49 and other flags remain unsupported.
- Check a harmless WMF present and absent, display settings and saved path
  behaviour. Relative references and portability remain unqualified.

On a legitimate local Windows installation, use isolated copies and record
input and executable hashes, versions, diagnostics, display evidence and
original and saved bytes. Include straight and bent reaches where supported
and distinct physical IDs, names and print labels. Compare source, reach,
output and operation bindings, areas, lengths, slopes and geometry. R1 §6.1
warns of computational reordering on save. Record any ordinal remapping
explicitly. A reader round trip alone establishes neither editor display
nor numerical acceptance. Keep private inputs and executables private.
