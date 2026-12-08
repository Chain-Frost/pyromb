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
tap. Both require the running hydrograph at the explicitly identified node,
do not consume a physical reach or source, and preserve the order relative
to routing and ordinary prints. The typed preview exposes the translation
ordinal, control ordinal, physical node, phase and canonical series ID in
`translation_outputs`; these are distinct from ordinary print IDs.
No storage or routing equations are implemented. The shift is a count,
not minutes, hours, length or a continuous time interval. The accepted
nonzero range is ±16,777,216 (signed exact CMD integer input). A zero shift is
refused because native zero-shift witnesses timed out. Horizon-dependent
native numerical behaviour is not inferred by the writer.

Graphical 6.45 reach type, physical length, and active native slope agree
with computational records; lengths and slopes must fit the existing
three-decimal graphical fields exactly. Native editor confirmation of the
active slope field and all combinations is pending. Nonzero graphical
translation flags and graphical multi-print combinations are deliberately
not invented: current canonical reader refuses nonzero graphical reach
translation flags, and mixed graphical prints lack a characterised binding.
Use GE 002 headless for the authored mixed shift witness. G and D own the
shared graphical profile and output bindings; coordinate integration before
opening those combinations. No new graphical formatter.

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

ROMB1-I: freeze rendered bytes, PAR/STM, revision and legitimate native
executable hashes before launching the bounded mixed witness and one
graphical editor open/save/reopen witness. Record effective input controls,
length/slope/type/translation, native output identity, both clocks and
full wet hydrographs. Keep refusals and differences; compare via existing
PyRORB machinery only where the selected engine admits the profile.
Do not treat parser admission as editor or numerical acceptance, and do not
repeat the established 33/five native campaigns. The final integrated
candidate, not isolated topic results, is the acceptance target.
