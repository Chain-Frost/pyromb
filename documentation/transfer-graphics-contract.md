# Graphical transfer field contract — bounded GE 6.52 T/F

Evidence: [ROMB1-I/G native receipt and original bytes](https://github.com/Chain-Frost/pyromb/tree/cc696f638793a9ac3db4cf7a1b9de5a505cb5a5d/documentation/evidence/romb1-f-graphical-transfers).
The three accepted original/resave pairs are byte-identical; the zeroed first
mixed attempt remains adverse evidence, not an accepted formula/count witness.

## Physical and graphical bindings

`pyromb.models.transfer_graphics` provides a typed drawing attachment, a
checked semantic field payload and conservative schema for the existing G
`fixed_record` formatter. There is no second renderer and no new profile enum.
The following exact combinations are evidenced (definition, direction, count,
code): (0,1,0,19), (0,0,0,19), (1,0,2,19), (1,1,2,9).
No general cartesian product, additional counts, flags 2/3, nonzero reuse IDs,
diversion, other GE profiles or new solver support is asserted.

A stable transfer ID identifies the operation; the graphical ordinal is
explicitly assigned separately (1 or 2 in the observed cases). A caller
supplies both external and midpoint schematic coordinates. The existing renderer normalizes
them with the whole drawing, including the actual bound node. An inflow writes 0 -> node with external/midpoint/node
coordinates; an outflow writes node -> 0 with the reverse orientation.
Native row field order is retained, including all three unknown trailing zero
columns; do not reinterpret them. The conservative schema is verified against
the observed rows, not a determination of native field maxima. Apply G's
checked formatting, reject field overflow/precision loss; for the name
field use a leading separator followed by the full location label (spaces
inside the label are valid). The three coordinate ordinates have a leading
"C " then three width-15, 3-decimal fields per axis; this is not the same as
G's reach-midpoint continuation count. Reuse G's checked_field for each field
without treating the transfer polyline as a reach.

The editor's two display roles are retained as declaration-level provenance
only. A distributed code 19 still carries the separate ordered physical
reach membership and CMD diagnostic roles in CatgTransferBinding; it must
not be collapsed into the misleading native editor label "concentrated".
No fresh native solver result is claimed.

## Authoring a transfer drawing

Use `CatgProfile.GE_652_TF` on a single-source chain of three natural reaches
with a named outlet print, zero FI and no excess selections. Place transfers
at the first junction after reach 1. Supply `CatgModel.transfer_drawings` as
a tuple of `CatgTransferDrawing(transfer_id, graphical_ordinal, external, midpoint)`
using the unscaled schematic XY frame of the nodes and reaches.

| Variant | Computation at junction in order | Graphical ordinals in that order |
| --- | --- | --- |
| Point inflow | 19 prescribed inflow | 1 |
| Distributed outflow | 19 prescribed inflow, 19 formula outflow over reaches 2 and 3 | 1, 2 |
| Distributed inflow | 9 formula inflow over reaches 2 and 3, 19 prescribed outflow | 2, 1 |

The [executable examples](../tests/test_transfer_graphics.py) build all three
cases with explicit transfer identifiers and an external STM declaration.
Use the existing `stage_prescribed_asset` helper to verify and stage the
original STM separately. A CATG alone cannot identify the prescribed
filename, digest, series or clock. The point label identifies its graphical
record only. Native formula operands must fit the three-decimal fields.
Invalid or extra drawings, unsupported combinations, and inconsistent
ordered reach populations are refused before export.

[PyRORB #437](https://github.com/Chain-Frost/pyrorb/issues/437) supports
[consumer checks](../tests/test_catg_transfers.py) on 26.12.20.1 for
original bytes, source spans, node and reach bindings, print flags, signed
coefficients and graphical order. The earlier pinned reader explicitly
refuses nonempty graphical transfers. Neither profile requires a solver.
These newly generated files still need editor qualification before any
claim of native interoperability.

The focused tests use the exact evidence checkout as an acceptance-only
dependency and independently check all three SHA-256 hashes, byte-identical
resaves, every header and coordinate field, reversal of physical endpoint
orientation and the reversed computational order. Do not copy or regenerate
the native files or repeat the Windows editor acquisition. The successful
headless solver receipts and native report labels remain unchanged.
