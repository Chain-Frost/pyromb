# Reach types and translation

The typed authoring contract in `pyromb.models.catg` now accepts all four ordinary
reach types: `ReachType.NATURAL`, `UNLINED`, `LINED`, and `DROWNED`.
`CatgReach.length_km` is the physical distance, independent of XY.
`CatgReach.slope_m_per_m` is explicit; unlined/lined reaches convert exactly
to native percent (0.0015 m/m becomes 0.15%). Natural/drowned types require
zero slope in the typed API, because they have no computational slope
operand. Drowned length is never changed to zero. Legacy GIS natural/drowned
nonoperative display slope metadata remains unchanged; active slope operands
use the corrected accessor and percent encoding.

`CatgModel(..., reach_header=0)` explicitly selects mixed records; header
1–4 selects a homogeneous type and refuses disagreement with any physical
reach. Omitting the header preserves legacy profile defaults (002 → 1,
6.45 → 0). `derive(reach_header=...)` changes the explicit selection; use
`dataclasses.replace(model, reach_header=None)` to return to the profile
default. Header and graphical envelope are independent.
Existing natural output and positional constructor arguments are preserved.
The ordered writer retains the existing `explicit_reach_types` keyword
for envelope/default compatibility; `reach_header` is optional.
GE_002 requires zero impervious fractions. Use the documented GE_652_TF
dummy station profile for a homogeneous per-source fraction table.

`CatgOperation(8, "node-id", translation_increments=2)` moves the current
hydrograph forward by two calculation increments; a negative count moves it
backward. Code 18 requests after/before taps in that order. Code 8 has no
tap. In GE 002 headless mode, both require the running hydrograph at the
explicitly identified node, do not consume a physical reach or source,
and preserve the order relative to routing and ordinary prints. The typed preview exposes the translation
ordinal, control ordinal, physical node, phase and canonical series ID in
`translation_outputs`; these are distinct from ordinary print IDs.
No storage or routing equations are implemented. The shift is a count,
not minutes, hours, length or a continuous time interval. The accepted
nonzero range is ±16,777,216 (signed exact CMD integer input). A zero shift is
refused because native zero-shift witnesses timed out. Horizon-dependent
native numerical behaviour is not inferred by the writer.

Graphical 6.45 ordinary reach type, physical length, and active native slope
agree with computational records; lengths and slopes must fit the existing
three-decimal graphical fields exactly. The editor may change titles
and remove outlet labels during conversion to a later file version.

## Graphical translation link replacement (bounded editor candidate)

Native GE 6.52 save/reopen established that a translation on R2 from B to C
replaces the previous code 5 routing operation. The graphical row's signed
translation field (seventh token from end) is −2; its reach print field
(fifth token from end) is 0 for code 8 or 1 for code 18. Type 2, 2.100 km
and 0.150% are retained **inactive editor metadata**, not routing operands.
There is no second routed R2 record. The paired taps are After at C and
Before at B, in that order, and share the R2 identity.

Use the same typed model, replacing the existing routing operation with
`CatgOperation(18, "b", reach_id="r2", translation_increments=-2)`.
An explicit link reference is required for a graphical translation. This
consumes the link once, advances the running graph node to C, and excludes
it from `preview.reach_ordinals` (computationally routed reaches only).
`preview.graphical_reach_ordinals` includes all drawing links. Code 18's
`translation_outputs` map both endpoint IDs and the shared link ID.
Do not split a translated link with the automatic routed-reach split
helper; edit it explicitly instead.

This emits a **GE 6.45 T/F editor candidate**, using the established
shared record fields. Only one interior replaced link in a mixed-header
single-source serial tree is supported; other graphical combinations
remain refused. The negative shift is observed in GE 6.52; positive signed
values are supported in the same candidate encoding, not claimed as
native editor-qualified. No new graphical formatter or 6.52 profile is
introduced.
