# CATG reach types and translation (ROMB1-C, #9)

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
Native per-source FI in homogeneous modes is refused; the 002 foundation
remains pervious-only. D owns expanded FI/output support.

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
three-decimal graphical fields exactly. ROMB1-I's [native receipt](romb1-i-native-reaches.md)
confirms the original authored mixed 6.45 witness opened and saved as 6.52,
retaining all four lengths/types and the active percent slopes. The editor
changed the title and dropped the outlet label; preserve those adverse
findings. Mixed graphical multiple ordinary prints remain unqualified.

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
introduced. The canonical reader at the existing consumer pin explicitly
refuses these flags: the observed negative shift fails its nonnegative
integer parser, and a positive shift reaches the explicit unsupported
flag guard. Tests assert both refusals rather than misrepresenting it as a pass of semantic
re-import. Use GE 002 headless for the already native-executed mixed shift
witness. G owns the final shared 6.52 envelope, and D owns the composed
output bindings; native editor verification of the new authored candidate
and reader admission remain integration requirements.

## Evidence and qualification

- PyRORB [ordinary reach evidence](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/work/2026-12-04-pyr4-b-ordinary-reaches.md):
  five wet CMD 6.44 events, 414 ordinates; raw slopes in percent; physical
  drowned distance retained. Do not rerun these unchanged comparisons.
- [Translation evidence](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/work/2026-12-04-issue342-hydrograph-translation.md):
  33 complete wet cases, 859 ordinates, signed increment operands, after/before
  order, bounded native horizon behaviour, two zero-shift timeouts.
- [Mixed-control evidence #396](https://github.com/Chain-Frost/pyrorb/issues/396)
  qualifies specific combined typed-storage/formula-transfer arrangements,
  not every mixed translation network.

`tests/test_catg_reaches.py::mixed` constructs one 2 km² source, four
lengths 1.7/2.1/2.4/4.2 km, slopes 0.15%/0.10% for types 2/3, +2 code 8
and −2 code 18, ordinary intermediate pre/post prints and terminal print.
The consumer test pairs it with an authored wet DESIGN storm (20 mm,
0.25 h, 68 increments, weights 10/30/45/15, kc 2.5, m 0.8, zero losses).
The same graph without shifts is a graphical candidate; homogeneous
variants exercise headers 1–4. These are authored inputs, not native
goldens. The tests generate bytes deterministically and test the canonical
reader at the existing foundation consumer pin, not a runtime dependency.

ROMB1-I completed the bounded native CMD 6.44 wet mixed run and GE 6.52
editor save/reopen. See the [receipt](romb1-i-native-reaches.md) and
[345 native ordinates](romb1-i-mixed-cmd.csv). Both code-18 taps match the
corresponding ordinary prints at every ordinate; PyRORB refuses the combined
profile, so cross-engine numerical parity is unassessed. The historical input hashes remain regression references. The coordinator's
composition deliberately uses G's corrected GE 6.45 title comment instead of
the stale `C REACH` comment. The headless hash remains unchanged. For the
ordinary graphical witness, reverse precisely the corrected title comment
and require the complete historical input hash, alongside the new candidate
hash. This is a metadata-only intended difference only if that exact-byte
regression passes; the changed bytes have not themselves received native
editor qualification. The final integrated
candidate requires only proportionate qualification of changed paths:
open/save/reopen the newly authored translated-link variants, verify the
signed field, print flag, replacement control and inactive attributes,
and retain the metadata losses. Do not repeat unchanged native campaigns.
Canonical reader/solver admission remains a distinct PyRORB responsibility.
