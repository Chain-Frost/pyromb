# Ordinary channel transfers (ROMB1-F / #13)

Use CatgOperation(9 or 19, node_id, transfer=CatgTransfer(...)) on the
headless GE_002 natural-reach profile. The existing ordered writer emits
the operands; no separate CATG serializer or flow solver exists.

    from decimal import Decimal as D
    from pyromb import CatgOperation, CatgTransfer, CatgTransferFormula

    lateral = CatgOperation(19, "junction", transfer=CatgTransfer(
        "baseflow", 1, "Baseflow", CatgTransferFormula(D("0.75"), D(2), D(0), D(1)),
        reach_count=2, reach_ids=("r2", "r3"),
    ))

Type 1 adds flow; type 0 removes available flow. Formula and Q/D table
magnitudes use the documented native parameters, Q/D in m³/s, not a signed
discharge. Formula parameters a,c,d are nonnegative and b finite. The first
table D is zero; Q must increase strictly. The parser bounds (50000 pairs,
one million increments) are not a claim of general native capacity. The
retained native evidence covers the small wet inputs, not arbitrary limits,
signed/singular formulae, or extrapolation above the final table knot.

Zero reach count is concentrated; -1 is all remaining in computational
order, and a positive count is capped at remaining reaches. Explicit
reach_ids must equal that effective population, even for a capped count.
Overlapping populations are refused. Code 19 exposes downstream and actual
transfer sites in encounter order; code 9 has none. The preview retains
physical node, stable transfer ID and effective reach IDs separately from
ordinary code-7 output ordinals.

Flag 0 requires CatgPrescribedAsset(filename, sha256, series_ordinal, label,
start_increment, finish_increment). This references an explicitly supplied
complete STM. The asset identity and inclusive zero-based clock are caller
declarations, not a computed hydrograph or a substitute for semantic STM
readback. All flag-0 controls consume that asset in exact sequential order.
stage_prescribed_asset verifies original bytes and copies into a caller-selected
existing directory by exclusive creation; it refuses case-insensitive name
collisions and never discovers or generates a source STM. The CATG flag-0
record does not carry the filename or location label: the PAR/STM linkage is
the caller's responsibility and the preview retains the declared identity.
There is no PAR or STM generator. Check the supplied STM against the preview
using the canonical consumer when qualifying the event.

Evidence: PyRORB 32f97b36962e9e739c6bbe3f1013079b7d8448da,
docs/work/2026-12-04-issue343-prescribed-channel-io.md, issue344-formula-channel-io,
issue346-table-channel-io and issue347-distributed-channel-io at that revision;
the compiled mixed controls #392 and cross-ISA #397 extend bounded numerical
evidence. Reuse these observations rather than launch duplicate CMD trials.
New authored semantic reader tests do not establish fresh native numerical
or RORBwin editor acceptance.

**Refusals and dependencies:** nonempty graphical I/O is rejected by the
pinned canonical reader and native graphical row layout has not been
characterised. No guessed graphics. Flag 2, split/rejoin and area-free
networks belong to the separate #14 review increment; cross-ISA and storage
composition consume D/E's contracts. No general flow-limit controls or
unqualified GE profile claimed. The legacy Traveller writer is unchanged.
