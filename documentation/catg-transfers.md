# Transfers and network topology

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
discharge. Flag 1 requests a + c * max(Q - b, 0)**d, with a and b in m³/s,
c in compatible units, and d dimensionless. Formula parameters a,c,d are
nonnegative and b finite. Below or at the threshold the positive-exponent
formula returns a; the observed d=0 convention requests a+c even at zero.
Type 0 withdrawal is limited to available discharge; diagnostics report the
actual transfer. Flag 3 requests zero below the first knot and linear
interpolation within the table; native routing terminates above the maximum.
The first table D is zero; Q must increase strictly. The parser bounds (50000 pairs,
one million increments) are not a claim of general native capacity. The
retained native evidence covers the small wet inputs, not arbitrary limits,
signed/singular formulae, or extrapolation above the final table knot.

Zero reach count is concentrated; -1 is all remaining in computational
order, and a positive count is capped at remaining reaches. Explicit
reach_ids must equal that effective population, even for a capped count.
Overlapping populations are refused. The solver weights each reach by its
length divided by total affected length, applying half that share at either
end; formula/table requests use the flow at the respective end. The author
only records the explicit population and does not evaluate these rules.
Code 19 exposes downstream and actual
transfer sites in encounter order; code 9 has none. The preview retains
physical node, stable transfer ID and effective reach IDs separately from
ordinary code-7 output ordinals.

Flag 0 requires CatgPrescribedAsset(filename, sha256, series_ordinal, label,
start_increment, finish_increment). This references an explicitly supplied
complete STM. The supplied discharge series uses m³/s; the inclusive zero-based clock is
in calculation increments on the STM timestep grid. The asset identity and clock are caller
declarations, not a computed hydrograph or a substitute for semantic STM
readback. All flag-0 controls consume that asset in exact sequential order.
stage_prescribed_asset verifies original bytes and copies into a caller-selected
existing directory by exclusive creation; it refuses case-insensitive name
collisions and never discovers or generates a source STM. The CATG flag-0
record does not carry the filename or location label: the PAR/STM linkage is
the caller's responsibility and the preview retains the declared identity.
There is no PAR or STM generator. Check the supplied STM against the preview
using the canonical consumer when qualifying the event.

## Explicit stored-hydrograph reuse and diversion

Use store_id on a concentrated flag-0/1/3 transfer and
CatgStoredHydrograph(native_id) on the flag-2 retrieval. Each positive native
ID has exactly one definition and one retrieval in the bounded authoring
contract. Lateral retrieval uses an explicit ordered reach population;
distributed definitions cannot store series. Flag 2 consumes no STM series.
For a diversion, additionally specify CatgDiversionPaths(main_reach_ids,
effluent_reach_ids, rejoin_node_id). Direction 0 continues on main and stores
actual withdrawal; -1 continues on effluent and stores main. Both physical
paths must be continuous, disjoint until the rejoin, and exhaust the two
outgoing edges at the split. All edges must reach the sole outlet, with no
cycles. This admits one explicit split, not arbitrary parallel topology.

Native order: define the split, route the continuing branch, print it at
the rejoin, save/clear (3), recover the other branch via concentrated
flag-2 inflow, route and print that branch, add at the rejoin (4), then
continue to the outlet. Branch outputs have distinct labels. The recovered
branch introduces no rainfall source membership; the original source
remains on the first branch. Code 3/4 alone does not create a diversion.
The preview exposes both roles through the explicit paths, transfer ID,
control order and source membership. Nested splits are unsupported.

For an area-free channel, omit subareas and start with a concentrated
prescribed code-9 inflow. Supply the rainfall-free STM grid explicitly.
Storage can be an edge in this network without an artificial reach.

## Graphical transfers

GE_652_TF supports a single natural three-reach chain with a terminal
print and one or two transfers at the first junction. Bind each
`CatgTransferDrawing` by transfer ID and explicit graphical ordinal.
Only the three combinations in `tests/test_transfer_graphics.py` are
supported. Combining nonempty graphical storage and transfer sections
is outside this profile. Check both physical and computational order
before export.
