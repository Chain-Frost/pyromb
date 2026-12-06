# Gauging, diagnostics and subarea authoring

ROMB1-D, issues [#10](https://github.com/Chain-Frost/pyromb/issues/10) and
[#15](https://github.com/Chain-Frost/pyromb/issues/15). This extends the existing
[typed CATG foundation](catg_authoring.md) and single ordered writer. It does
not generate PAR/STM, select FIT/TEST/DESIGN, generate rainfall, or run routing.

## Current explicit profiles

| Profile | Gauging and ordinary outputs | Diagnostics | Areas and FI |
| --- | --- | --- | --- |
| GE 002, headless | Intermediate/terminal 7; interior 7.2; interior/terminal 7.1 with natural reaches | 11 first source with one ordinary print; 12 added source, 14 join, 15 reach | Ordered code 1/2/11/12 sources; flag 0, all fractions zero |
| GE 6.45, non-annotated, explicit natural | Ordinary 7, including multiple named non-source graphical nodes and distinct reach lengths | Not admitted | Ordered code 1/2, graphical areas/FI; flag 1 table or explicit flag 0 with all-zero fractions |
| GE 6.45 F F / GE 6.52 T F or T T | Pending #16 annotated node/control/print bindings, actual/dummy graphical flags and unprinted-outlet profiles | Separate annotated-profile work | Raw rainfall-excess flag 1 requires GE 6.52; not silently ignored |

Profile limitations are authoring limitations, not assertions about what the
native executables cannot do. No all-unprinted vector, terminal 7.2, station
without local sources/reaches, or reach-interior print without an explicit
physical node is admitted in the currently implemented profiles. Multiple
ordinary graphical prints must use distinct node labels (currently at most two
ASCII characters under the foundation's inline node format); #16 owns attached
labels and annotated drawings. The historical single-terminal-print contract is
unchanged.

## Branched gauge example

```python
from decimal import Decimal as D

from pyromb import (
    CatgModel, CatgNode, CatgOperation, CatgProfile, CatgReach, CatgSubarea,
    CatgAreaProvenance,
)

model = CatgModel(
    "Synthetic branched stations", CatgProfile.GE_002,
    nodes=(CatgNode("a", ""), CatgNode("b", ""), CatgNode("join", ""),
           CatgNode("out", "", outlet=True)),
    reaches=(
        CatgReach("west", "", "a", "join", D(5), D(0)),
        CatgReach("east", "", "b", "join", D(4), D(0)),
        CatgReach("tail", "", "join", "out", D("2.5"), D(0)),
    ),
    subareas=(
        CatgSubarea("local", "join", D("0.5"), D(0)),
        CatgSubarea("b", "b", D("2.5"), D(0)),
        CatgSubarea("a", "a", D("1.25"), D(0),
                    CatgAreaProvenance("caller-supplied", "synthetic")),
    ),
    operations=(
        CatgOperation(1, "a", "west", "a"),
        CatgOperation(3, "join"),
        CatgOperation(1, "b", "east", "b"),
        CatgOperation("7.1", "join", output_id="east-gauge"),
        CatgOperation(4, "join"),
        CatgOperation(2, "join", "tail", "local"),
        CatgOperation(7, "out", physical_print="Outlet", output_id="outlet"),
    ),
)
preview = model.preview()
assert preview.source_ordinals == (("a", 1), ("b", 2), ("local", 3))
assert preview.outputs[0].source_ids == ("b",)
assert preview.interstation_areas[0].source_ids == ("b",)
assert preview.interstation_areas[1].source_ids == ("a", "local")
design = model.convert_actual_to_dummy("east-gauge", "East Gauge")
assert design.preview().interstation_areas == preview.interstation_areas
assert design.preview().outputs[0].output_id == "east-gauge"
design.export("synthetic-gauges.catg")
```

The 7.1 emits only its control record; its station name and observations belong
to STM. 7.2 emits a separate nonempty dummy name record. Converting an interior
actual station preserves the physical output ID, source/reach memberships and
print-control ordinal. A terminal actual station must be deliberately replaced
with ordinary 7 for the bounded DESIGN profile, rather than converted to an
unsupported terminal dummy. No actual observational parameters are adopted by
the edit.

The pending west hydrograph is not consumed by the east gauge: it remains on
the stack until the subsequent join. Output membership is cumulative on the
running branch; ISA membership is local, with earlier allocated partitions
removed. Ordinary nonterminal prints do not create ISA boundaries. Preview
ordinals identify print controls, not native HydNNN report columns; actual
observations and diagnostics can add native report columns.

## Diagnostic and subarea configuration

Use the paired codes directly in CatgOperation: 11 instead of a first 1,
12 instead of 2, 14 instead of 4, 15 instead of 5. They retain the same
source/reach/store/join roles and expose separate `preview.diagnostic_taps`
with control ordinal, quantity role, node, source and reach identities.
They do not create ordinary prints. The paired 16/18/19 controls belong
to the corresponding storage/translation/I/O owners. Do not use the
diagnostic code to request RORBwin raw-excess CSV.

`CatgSubarea.area_provenance` retains caller-supplied or geometry-derived
source provenance (the latter requires a nonempty reference) as authoring
metadata; it is not emitted as a new native field. `CatgSubarea.raw_excess`
is an explicit bool selection reserved for the annotated GE 6.52
integration. It fails closed in these profiles. The observed native flag
1 represents the per-source raw-excess/CSV request, not an additional
separate CSV flag. Archive options are separate.

`CatgImperviousTable.PROFILE_DEFAULT` retains the original bytes:
implicit mode 1 has flag 0 and explicit mode 0 has a flag 1 per-source
table. Select `NONE` only if all fractions are zero, or `PER_SOURCE` for
the characterised explicit profile. A flag 1 table can contain zero values;
the writer never replaces nonzero fractions with a flag 0 sentinel.
Both tables use the exact computational source order; area and FI must
match the explicit graphical source rows. No extra DCIA/ICIA field or
impervious loss method is inferred. PyRORB #118 and its source register
record the remaining evidence boundary; PAR/STM loss settings are not CATG.

## Evidence and qualification boundary

Reused PyRORB reference revision `32f97b36962e9e739c6bbe3f1013079b7d8448da`
and its [feature matrix](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/CMD_FEATURE_MATRIX.md),
rows 04, 14, 25, 27, 31, 32. The public synthetic [dummy and actual
gauges](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/work/2026-12-04-pyr4-h-gauging.md),
[diagnostic and raw excess](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/work/2026-12-04-pyr4-g-routing-diagnostics.md),
and [mixed graphical gauging](https://github.com/Chain-Frost/pyrorb/pull/415)
receipts establish bounded native control/field semantics. They are not new
execution results for the example above. PyRORB #432 retains adopted
parameter workflow ownership. #18 coordinates consolidated native
open/save/run witnesses; use frozen synthetic inputs and existing
receipts without copying private inputs or running the native executables
on hosted CI. The combined graphical station + FI + raw-excess + wet
qualification remains pending the shared G profile/binding contract.

### Reproducible synthetic witnesses

The public helpers `native_isa_branch()` and `mixed_fi_graphical_witness()`
in `tests/test_catg_authoring.py` author (respectively) the retained branched
three-ISA wet case and a modern three-source, two-output mixed-FI case. The
first deliberately supplies subareas out of computational order, and the
second includes one fully pervious source and two distinct nonzero fractions.
Both exercise the single ordered writer.

The optional installed-consumer suite uses the already pinned PyRORB checkout
at `consumer/` (provided by the existing fork CI) to compare the authored
three-ISA model and exact effective PAR/STM binding to the retained
`tests/fixtures/rorb/cmd644-gauging/isa-branch` witness. It then compares the
reference Python-CMD hydrographs to the original native printed ordinates,
not to a regenerated golden or a new native capture. The mixed-FI witness
tests graphical and computational correspondence separately; it does not
claim a new native wet result. For local native qualification, use these
public synthetic authoring functions and the existing `#18` custody/run
protocol. Do not run native executables on hosted CI.

### Actual gauges and reach types

GE 002 authoring supports actual stations (7.1) with natural reaches under
header 1 or header 0. The [retained CMD 6.44 TEST witness](https://github.com/Chain-Frost/pyrorb/tree/73728dbc2ec96e5c7d5437018b44ceff8c787142/tests/fixtures/rorb/cmd644-gauging/translated-branch-observed)
has header 0, five explicitly typed natural reaches and three actual stations.
The pinned PyRORB reader at
[32f97b3](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/src/pyrorb/rorb_codec.py#L1283-L1286)
admits 7.1 only under header 1 in GE 002. Reading the evidenced header 0 form
requires a separate consumer extension.

The typed and ordered writers reject 7.1 with non-natural reaches pending
evidence for that GE 002 combination. Mixed reaches with a deliberately chosen
interior dummy station (7.2) remain supported. The station code is preserved,
and the order and identities of sources, reaches and ISA boundaries are
independent of this validation.
