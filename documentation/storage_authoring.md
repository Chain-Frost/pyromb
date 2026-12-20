# Fixed special-storage CATG authoring (#11)

The existing ordered writer and typed CatgModel support **headless RORB_GE
002** and bounded **GE 6.52 T F** storage controls 6/16. No GIS, PyRORB or native executable is required to construct
a model. PyRORB remains the reader and solver.

```python
from decimal import Decimal as D
from pyromb import CatgOperation
from pyromb.models.storage import CatgStorage, ParametricDischarge, VolumeDrawdown

basin = CatgStorage("detention-a", "Detention A", ParametricDischarge(D("2.25"), D("0.8")),
                    initial=VolumeDrawdown(D("99")))
operation = CatgOperation(16, "outlet", storage=basin)
```

Insert the operation at the already-running physical node via
derive(operations=...). Storage IDs are distinct from nodes, reaches and
source IDs. CatgPreview.storages binds stable storage ID, physical node,
native storage and control ordinals and code. Code 16 requests separate
outflow and inflow diagnostic hydrographs; code 6 does not. Storage and
elevation summary availability depends on the native profile; these are
not ordinary code-7 print ordinals. No routing or level calculation occurs.

Flag 0 uses positive native ks (hours-based convention), dimensionless ms.
Flag 1 uses ordered nonnegative storage (m³) and discharge (m³/s) pairs.
Discharge starts at zero and strictly increases; storage is nondecreasing.
Repeated lower/interior S knots are preserved; the terminal interval must
have positive width. H-S flags 0 (none), 1 (increasing elevation in metres,
nondecreasing signed storage in m³), 2 (S=a(H-H0)^b) are explicit.
H-S data requires a common caller-declared vertical datum (e.g. AHD); the
datum name itself is not a native field. VolumeDrawdown is a positive
deficit rendered as a negative operand. InitialElevation is a positive
native elevation below cease-to-flow; fixed S-Q initial elevation requires
an in-domain H-S table. Formula H-S with drawdown for fixed S-Q is outside
this bounded slice. A deficit with a table must lie within its storage
domain. A terminated table operand equal to -99 is refused, not ambiguously
encoded; the drawdown prefix -99 is allowed. Decimal operands are rendered
without rounding or knot reordering.

The headless profile intentionally has zero graphical storage declarations.
The [directed graphical form](#ge-652-t-f-storage-export) uses explicit
endpoints on the same typed operations.

Evidence: PyRORB #336, #337, #340, #374, #381, #384 and #412; see the
[feature matrix](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/CMD_FEATURE_MATRIX.md)
for numerical eligibility. Synthetic source tests and optional canonical
reader checks are not native editor or fresh numerical qualification.
ROMB1-I coordinates native qualification on the integrated candidate.

## Hydraulic structures (#12)

The same CatgStorage payload accepts FreeWeirDischarge (flag 3) or
CombinedDischarge (flag 2). No S-Q curve is invented or substituted.

```python
from decimal import Decimal as D
from pyromb.models.storage import (
    CatgStorage, CombinedDischarge, ElevationStorageTable, FreeWeirDischarge,
    PipeGroup, WeirOutlet,
)

spillways = FreeWeirDischarge((WeirOutlet(D(101), D(4)),
                             WeirOutlet(D("101.5"), D(3))), D("1.7"))
pipes = (PipeGroup(D(30), D("0.5"), D(100), 1, D(1)),
         PipeGroup(D(18), D("1.5"), D("100.35"), 2, D("0.75")))
outlets = CombinedDischarge(spillways, pipes, D("0.5"), D("0.2"))
basin = CatgStorage("basin-1", "Outlet basin", outlets,
                    ElevationStorageTable(((D(99), D(0)), (D(100), D(5000)),
                                           (D(110), D(55000)))), datum="AHD")
```

Weir crest and length, pipe length/diameter/invert are in metres, pipe
slope is in **percent** (not the ordinary reach m/m convention), counts
are positive integers, and entrance/bend losses are nonnegative native
coefficients. One common weir coefficient and one pair of pipe loss
coefficients are encoded; no independent per-group coefficients are
silently discarded. Up to 100 spillways and 100 pipe groups follow the
documented and native-tested #381 source bounds. The lowest crest and
invert must be first; later groups retain their original input order.
The lowest pipe invert must not exceed the lowest crest.

Outlets require an explicit shared vertical datum and H-S table or formula.
A table must cover all outlet elevations, extend above all outlets, have
nonnegative storage at cease-to-flow and increase above that level. This
is a bounded source-validation policy; the selected engine separately
checks its own generated grid and effective event. Formula H-S supports
volume deficits and positive initial elevations between its datum and
cease-to-flow (#393); a deficit below the formula's elevation domain is
retained without inventing a level. For a free-weir table, a positive
initial elevation below its first knot retains the original source token
and uses the first volume for domain validation (#412/#419). The older
pinned reader may refuse that later-evidenced original layout. Other
initial table levels and explicit deficits must lie in the supplied
domain.

CatgStorage.discharge_flag, elevation_flag and initial_operand expose the
same derived values for future graphical formatting; these are not
independent user flags. Native operands are emitted in original group
order with the counted rows and final -99 terminators used in the
published synthetic CMD witnesses. Exact source fields are distinct
from numerical-engine eligibility; no hydrographs are computed here.

**Deferred authoring (#26):** pipe-only special storage and fractional design
controls 6.1/16.1. The particular #412 original failed CMD 6.44 before
routing and lacked a usable H-S relation; this does not invalidate all
native pipe-only configurations. The tested CMD design input routine did
not supply trial geometry (#341/#379/#398). Writer guards remain until the
native declarations are implemented and qualified. Neither deferred family
is a present acceptance gate. Independent per-group loss coefficients and
unevidenced graphical layouts are also refused, rather than silently changed.
Do not fabricate a weir, rating curve or trial input. Caller-defined fixed
trials remain separate PyRORB projects.

Evidence: PyRORB #338, #339, #381, #393, #398, #412 and the retained
public tests/fixtures/cmd-prescribed-storage.json at
32f97b36962e9e739c6bbe3f1013079b7d8448da. Native GUI acceptance and
matched wet execution of PyRomb-authored files remain ROMB1-I's
consolidated qualification; the numerical solver work is not repeated.

## Directed physical storage edges and graphical handoff

For a distinct physical inlet/outlet, set
`CatgOperation(16, "inlet", storage=basin, storage_outlet_id="outlet")`.
Both nodes must exist and the storage edge is the inlet's sole outgoing
edge. No ordinary reach is introduced for the storage. The explicit
ordered computation moves the running hydrograph from inlet to outlet;
subsequent controls must reference the downstream node. The existing
headless in-place node form remains valid when storage_outlet_id is absent.
Preview.storages preserves inlet, optional outlet, storage and control
ordinals, independently of ordinary reach/print ordinals. GE002 does not
serialize these physical node IDs; its reader can verify the corresponding
ordered storage and reach identities, not graphical geometry.

## GE 6.52 T F storage export

Use `CatgProfile.GE_652_TF`, named nodes with XY, named natural reaches
with display midpoints, zero impervious fraction and one named ordinary
terminal print. Keep raw and terminal excess flags at zero. Assign the
storage operation its own distinct interior inlet and outlet. The writer
places the icon halfway between the normalised endpoints. Display
coordinates have no hydraulic meaning.

The supported single-storage vectors are 1, 6 or 16, 5, 7. All ten
observed combinations of S-Q and H-S types are covered. The branched
two-storage vector 1, 16, 3, 1, 4, 6, 5, 7 uses a parametric basin before
the confluence and a tabulated basin after it, both without H-S data.
Ordinals follow the storage control order. Use distinct storage names of
up to 20 characters, at most three knots per table and at most two
spillways and two pipe groups. Unrepresentable operands and unqualified
profile combinations are refused. Existing headless limits remain unchanged.

Generate all eleven public examples in a fresh directory with

```sh
python scripts/export_storage_witnesses.py --graphical scratch/storage-graphical
```

The [editor captures](https://github.com/Chain-Frost/pyromb/tree/73213d4c8c34f9b558557020a7e9431a353efe26/documentation/evidence/romb1-e-storage-ge652-exact)
establish the graphical and annotated storage records. Tests compare
these records using the original icon positions and independently verify
authored files with PyRORB 26.12.20.1. The pinned historical reader
continues to refuse graphical storage. The integrated writer still needs
native editor verification of the newly exported CATGs. Preserve any
changes to labels, diagnostics, ordinals, numeric operands or geometry.
No new solver qualification is implied.

## Reproducible synthetic witnesses

With PyRomb installed, run:

```sh
python scripts/export_storage_witnesses.py scratch/storage-witnesses
```

The exporter creates nine distinct headless CATGs covering both control
codes, the four discharge flags, all three elevation-storage flags,
signed drawdown, initial elevation, multiple outlets and a mixed branched
network. Its deterministic JSON manifest records file SHA-256, ordered
control codes, storage IDs, physical bindings, ordinals and initial-state
operands. Existing target files are refused; no native executable or
private evidence is needed. The manifest explicitly records native
execution as not run. Freeze these inputs before selecting wet events;
ROMB1-I owns matched native execution, editor readback and evidence
receipts. These headless files do not establish modern graphical
round-trip or graphical record widths.


## Historical native acquisition

The [7 December native receipt](https://github.com/Chain-Frost/pyromb/pull/22#issuecomment-7462625404)
qualified the three selected headless wet cases (847/847 discharge ordinates)
and all nine semantic exports at 994608b1d8d3e4159258f533f358d5ff83429134.
The six unselected wet cases remain not_run. Reuse this receipt; do not
repeat the underlying CMD campaign.

The original `--editor-seeds` option reproduces only the geometry and
edit plan behind the retained captures. Its temporary S1 and S2 reaches
are placeholders for editing. Never route these geometry seeds. Use
`--graphical` for the complete directed models.
