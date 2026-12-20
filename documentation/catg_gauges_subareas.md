# Gauging, diagnostics and subarea authoring

ROMB1-D, issues [#10](https://github.com/Chain-Frost/pyromb/issues/10) and
[#15](https://github.com/Chain-Frost/pyromb/issues/15). This extends the existing
[typed CATG foundation](catg_authoring.md) and single ordered writer. It does
not generate PAR/STM, select FIT/TEST/DESIGN, generate rainfall, or run routing.

## Current explicit profiles

| Profile | Gauging and ordinary outputs | Diagnostics | Areas and FI |
| --- | --- | --- | --- |
| GE 002, implicit natural, headless | Intermediate/terminal 7; interior 7.1/7.2; terminal 7.1 | 11 first source with one ordinary print; 12 added source, 14 join, 15 reach | Ordered code 1/2/11/12 sources; flag 0, all fractions zero |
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


## Whole-catchment actual-station transition

For a validated actual-station CATG, provide a complete explicit mapping from
stable output IDs to the intended native DESIGN site labels:

```python
design = observed_model.convert_actual_stations_for_design({
    "upper-gauge": "Upper Gauge",
    "lower-gauge": "Lower Gauge",
    "outlet": "Outlet",
})
```

Every nonterminal actual control becomes 7.2; a terminal actual becomes
ordinary 7. Existing ordinary/dummy outputs are unchanged. The edit validates
both models, checks stable site identities, source/reach/node and control
ordinals and local ISA membership, and never changes calibration settings,
observations or PAR/STM. Missing, extra or duplicate/invalid station labels
fail closed. Use the single-station method only for an explicitly selected
interior actual-to-dummy edit. This API does not choose design losses or adopt
FIT parameters.

## Annotated graphical selection handoff

`pyromb.models.output_selection` supplies the typed native node flag
semantics to the single G renderer. It returns checked fields, not CATG
records or profile admission. The ordinary/station mapping is None → 0,
7 → 70, 7.1 → 71, 7.2 → 72. Raw source excess flag 1 is separate. The
observed terminal excess field 7 is explicit and must not be inferred from
a missing print. A terminal dummy, source print in the annotated layout,
raw excess on a non-source, and diagnostic controls used as ordinary output
flags are refused at the field boundary. Whole-profile validation still
owns explicit control-to-node annotation, attached labels, source order,
outlet closure, print population and complete render/readback.

| Pending graphical case | Evidence boundary |
| --- | --- |
| GE 6.52 T F, selected raw excess | #353 single-source native raw CSV; pinned reader accepts source excess 1 independently of ordinary outputs, and public authored two-selection case. |
| GE 6.52 T F, intermediate-only | Pinned `test_ge_652_profile.py::_intermediate_652` preserves terminal print 0, terminal excess 7, explicit physical outlet and at least one intermediate 70. |
| GE 6.52 T T, intermediate-only | Pinned reference-profile test retains terminal print/excess 0/0 and opaque WMF reference. |
| GE 6.45 F F / 6.52 T T actual or dummy | #414/#415 reader and native receipts; exact control population constraints, actual names supplied by STM. |
| Zero ordinary/station outputs | Refused by pinned reader; no all-unprinted CATG admission claimed. |

The current D branch continues refusing these annotated authoring profiles
until G integrates the checked header, annotation and attachment path.
Do not infer general raw + unprinted, fractional + FI or unsupported
profile combinations.

### Mixed-reach independent finding I-03

The public PyRORB #415 witness
[`translated-branch-observed/model.catg`](https://github.com/Chain-Frost/pyrorb/blob/73728dbc2ec96e5c7d5437018b44ceff8c787142/tests/fixtures/rorb/cmd644-gauging/translated-branch-observed/model.catg)
has computation header 0 and exclusively natural type-1 reaches, three
actual 7.1 stations and a +2 shift with a pending branch. It has retained
native evidence, but the unchanged pinned reader at
`32f97b36962e9e739c6bbe3f1013079b7d8448da` refuses actual stations outside
implicit-natural header 1. This is a consumer-admission limit, not native
invalidity. F's composed correction refuses unevidenced heterogeneous
actual-gauge authoring while retaining the natural header-0 case and
mixed dummy 7.2; the independent review and current consumer pin remain
unchanged. Do not duplicate F's dispatch guard or generalise the native
evidence to non-natural reaches.


### Bounded graphical editor seed manifest

Run from the fork checkout (with PyRomb installed, Python >=3.11):

```sh
python scripts/export_gauge_witnesses.py NEW_DIRECTORY
```

This uses the existing admitted ordinary GE6.45 writer and creates three
deterministic synthetic seeds plus an exclusive-create `editor_manifest.json`.
It records the SHA-256 of each seed, native source/reach/node ordinals,
source areas/FI, computational codes, outputs and pending-branch membership.
The five finite editor-only plans cover three actual stations, deliberate
actual-to-design transition, mixed-FI stations, two selected raw-excess
sources, and an intermediate-only output with an unprinted physical outlet.
The seed with two ordinary outputs is pervious; mixed FI is isolated so that
an uncharacterised combination is not silently treated as valid.

For ROMB1-I/#18, use these only for unresolved graphical records and final
integrated qualification; reuse existing #353/#415 evidence where it already
answers the question. Freeze exact code revision and seed/manifest hashes;
use a legitimate separate local Windows profile and fresh scratch copies.
Record actual executable hash/version, open status, first accepted save,
reopen/resave, any native refusal or title/label/order rewrite, actual
node/reach/source/print bindings and before/after hashes. Do not regenerate
or overwrite a retained original. These plans are not native runs, and the
seed ordinary readback does not establish the advanced editor feature.
No private project or native binary is included.


## Annotated output continuation on the shared G writer

This dependent increment consumes the ordinary annotated G checkpoint
`53910e17bec17760e828d793dd76c2c74d051de4`, F's I-03 correction and D's
station-transition/seed commits. No additional formatter or profile enum.
The prior headless/ordinary sections describe the earlier standalone slice;
the following dispositions supersede its pending ordinary annotated modes.

- GE 6.52 T F raw-excess selections use the existing G annotation path and
  distinct source flag 1. For the non-raw ordinary profile, choose explicit
  `CatgNode.terminal_excess=7` on the physical outlet and the evidenced print population (two outputs if
  terminal printed; one if terminal unprinted). A source selection and an
  unprinted terminal are not combined without evidence.
- GE 6.52 T F/T T permit `unprinted_outlet=True` with one intermediate
  ordinary output and final physical routing to the terminal. Remove the
  terminal print operation explicitly; neither a blank code-7 record nor
  a fabricated output ID is emitted. Preview identifies the unprinted
  terminal node and one full physical ISA with `boundary_output_id=None`.
  Zero-output vectors and unprinted GE 002 / GE 6.45 remain refused.
- GE 6.52 T T permits one terminal actual station (code "7.1", flag 71),
  with optional `CatgOperation.graphical_station_label` drawing text.
  `physical_print` remains empty because STM supplies the actual station
  identity. The drawing-only label is cleared on explicit conversion to
  the ordinary design terminal. Mixed graphical actual/dummy/translation
  combinations remain outside this increment.
- The current pinned consumer refuses the fractional annotated source;
  a second acceptance-only readback at #415
  `73728dbc2ec96e5c7d5437018b44ceff8c787142` tests its characterised
  terminal observed profile. Neither the runtime pin nor the default
  consumer has changed. Authored records and reader acceptance are not a
  new native editor qualification.

Examples on an existing validated two-print GE 6.52 T T model:

```python
from dataclasses import replace

# Remove only the terminal print; retain the physical outlet and final reach.
intermediate_only = replace(model, operations=model.operations[:-1], unprinted_outlet=True)
assert intermediate_only.preview().unprinted_outlet_node_id is not None

# For a terminal-only actual gauge, preserve the explicit physical node.
actual = replace(terminal_only, operations=(
    *terminal_only.operations[:-1],
    CatgOperation("7.1", "outlet", output_id="gauge", graphical_station_label="Drawing gauge"),
))
design = actual.convert_actual_stations_for_design({"gauge": "Design Outlet"})
```

GE 6.45 F F mixed gauge/translation requires C's directed translation
edge and the exact #415 control populations, not a guessed ordinary
reach.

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

In the [retained editor captures](https://github.com/Chain-Frost/pyromb/tree/8326ba00da620e7bcbd19d12c6e119039507bc59/documentation/evidence/romb1-d-gauge-editor-ge652)
the mixed case has B/C/A/J areas 5/7/3/11 km² and fractions
0.25/0.10/0/0. Nonzero fractions select a per-source table by default.
An explicit absent table cannot discard a fraction. The computational
table requires exact five-place representation. Other annotated layouts
still require zero FI. DCIA and ICIA fields remain unverified and
unsupported. Loss settings, station observations and rainfall assignment
belong in PAR or STM. Test authored files separately in the editor under
[the Windows handoff](https://github.com/Chain-Frost/pyrorb/issues/451).
