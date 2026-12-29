# Gauge evidence and editor plans

These records describe earlier development branches. See the [current gauge guide](../catg_gauges_subareas.md) for supported profiles.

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


## Earlier annotated profile handoff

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


## Integration checkpoint

This dependent increment consumes the ordinary annotated G checkpoint
`53910e17bec17760e828d793dd76c2c74d051de4`, F's I-03 correction and D's
station-transition/seed commits. No additional formatter or profile enum.
The prior headless/ordinary sections describe the earlier standalone slice;
the following dispositions supersede its pending ordinary annotated modes.
