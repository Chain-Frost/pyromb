# Drawing profiles and field limits

Choose a `CatgProfile` explicitly when building a [typed model](catg_authoring.md).
`pyromb.models.ge_format` defines the shared profiles and field checks.
`pyromb.models.rorb` writes the ordered records. A stable physical ID identifies
a model object even if its native ordinal, drawing position or display label changes.
Preview the bindings before export. The writer never upgrades a profile implicitly.

| Profile | Version and flags | Maximum authored midpoints per drawn reach | Scope |
| --- | --- | ---: | --- |
| `GE_002` | 002 T F or legacy empty scaffold | 1 | Legacy ordered records |
| `GE_645` | 6.45 T F | 1 | Existing ordinary records, mixed reach types and bounded replacement translations |
| `GE_645_FF` | 6.45 F F | 2 | Annotated natural reaches with blank reach names |
| `GE_652_TF` | 6.52 T F | 1 | Annotated natural reaches with named reaches and nonterminal nodes |
| `GE_652_TT` | 6.52 T T | 5 | Annotated natural reaches with blank reach names and an explicit WMF reference |

The midpoint count includes the first `x`, `y` pair followed by
`CatgReach.additional_midpoints`. The limits reflect demonstrated record layouts.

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
