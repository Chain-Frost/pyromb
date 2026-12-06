# Fixed special-storage CATG authoring (#11)

The existing ordered writer and typed CatgModel support **headless RORB_GE
002** code 6/16. No GIS, PyRORB or native executable is required to construct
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
A modern storage declaration is a directed inlet/outlet edge, not an
ordinary reach or single node. Until the shared annotated profile and
graph-edge contract are integrated and exact graphical payloads evidenced,
graphical storage export is refused. PyRORB #412/#419 demonstrates one
GE 6.52 free-weir table profile, not graphical flag 0/1/2 or multiple
storages. No placeholder graphical records.

Evidence: PyRORB #336, #337, #340, #374, #381, #384 and #412; see the
[feature matrix](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/CMD_FEATURE_MATRIX.md)
for numerical eligibility. Synthetic source tests and optional canonical
reader checks are not native editor or fresh numerical qualification.
ROMB1-I coordinates native qualification on the integrated candidate.
