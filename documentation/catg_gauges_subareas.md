# Gauging, diagnostics and subarea authoring

Use GE_002 for headless gauging and diagnostic controls. Actual gauges
require natural reaches. For graphical models, see the [drawing profiles](ge-format-contract.md).
The model requires local sources and reaches at every interstation partition.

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

With dummy gauges, use distinct names for all dummy and ordinary sites,
including the outlet. Names must be unique ignoring case, contain at most
28 characters and use single spaces between words. Only the terminal site
can be named `Catchment Outlet`. A single GE 6.45 outlet may retain a short
graphical name distinct from its print label. Its node and reach endpoints
must still describe the same downstream path as the ordered controls.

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
They do not create ordinary print locations. Use `CatgSubarea.raw_excess`
only on supported GE_652_TF profiles. Impervious fractions must match
the source order. The NONE table choice requires every fraction to be zero.

## GE 6.52 T F multi-station authoring

Run `python scripts/export_gauge_witnesses.py --stations scratch/stations`
with the writer installed. The directory must be new. Without `--stations`
the command still produces the original GE 6.45 editor seeds.
The new manifest records file hashes, local interstation membership,
physical IDs and source order for three authored models.

| Model | Branch stations | Outlet | Impervious fractions |
| --- | --- | --- | --- |
| actual_three | actual 7.1, flag 71 | actual 7.1 | zero |
| actual_to_design | dummy 7.2, flag 72 | ordinary 7, flag 70 | zero |
| mixed_fi_stations | dummy 7.2, flag 72 | ordinary 7, flag 70 | per source |

Use `convert_actual_stations_for_design` with all three explicit labels.
Actual locations are blank. The design drawing and computational labels
must agree. Upper Gauge receives A, Lower Gauge receives B and C, and
the outlet adds J. The editor visits B/C before A. The seed visits A
first. Both orders keep J last and bind its area to the join.
