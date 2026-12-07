# ROMB1-F graphical transfer evidence, 7 December 2026

This evidence slice belongs to #13 and #14, with ROMB1-A coordinating #7/#18 and
ROMB1-G coordinating the graphical contract in #16 and PR #20.

| Checkpoint | Exact revision |
| --- | --- |
| PyRomb PR #23, standalone F | `99c5000a6c317c69e68403e1891ab2003d4134f6` |
| PyRomb PR #25, mixed F and evidence branch base | `87d584aa1c50a36c2b636dedf62c4f076fda90bc` |
| ROMB1-G ordered writer for the independent editor seed | `8f08bf5cfe192ff4114063b5906fe03c353428bc` |
| Canonical PyRORB consumer | `32f97b36962e9e739c6bbe3f1013079b7d8448da` |

The [exact-head #25 CI receipt](https://github.com/Chain-Frost/pyromb/actions/runs/47660582765)
covers 244 source, 244 installed-wheel and 91 installed consumer tests.
The [ROMB1-F handoff](https://github.com/Chain-Frost/pyromb/issues/18#issuecomment-7458967874)
identifies the existing CMD observations and deterministic exporter. The editor investigation
reuses that evidence.

## Retained evidence inspected

The counts below are files, including any overlapping copies across custody groups.
The scan reads original bytes and checks the decimal count immediately following
the graphical section marker. The local inventory files retain relative names
and individual hashes. Some custody groups contain restricted data.

| Inventory | Checked | Explicit zero | No counted section | Nonzero | Local inventory SHA-256 |
| --- | ---: | ---: | ---: | ---: | --- |
| Pinned reader fixture CAT/CATG files | 22 | 22 | 0 | 0 | `554c373d1f44eae2d8721fd43dc93d9c4bd98a55c6d0298b7aa8f02d1b63a0be` |
| PYR4-F local native files | 31 | 31 | 0 | 0 | `9d92159c0b2001c5e66ec37add5964709db30ce20c83d5ca31372b40a6e0764e` |
| PYR4 private custody | 144 | 79 | 65 | 0 | `ab7922413b8cf437764854cdadfa771d66a2969a3787a810d66983689e8c5dac` |
| Historical Windows VM catchments | 275 | 275 | 0 | 0 | `dac083b2006f254485df28d2a39cb9a279a0ce609847999e9a664f282d91efcd` |
| Installed sample CAT/CATG files | 7 | 1 | 6 | 0 | `39d2c809b2fd9b9f36aafe0986dbc73375c8d36d2da6c7511f99d3ce412134d0` |
| F exporter from the pinned checkout | 13 | 10 | 3 | 0 | `c24feca84458f631c17cd9b6373a23d4daff0a127e2b5c1f6e49bdea1c9bbe61` |

The F exporter reproduced 13 linked CATG/PAR/STM triplets. Its manifest SHA-256 is
`bf2c19568fe75d3bea02c28ef1b685613b6761c249363dd19f85492fad9b28db`.
The manifest records the donor CATG and historical report hashes as well as
the triplet hashes. These are computational controls and asset-clock evidence.
The inventory found zero nonempty graphical witnesses in the inspected corpus.

The synthetic [seed](seed.catg) uses GE 6.45 T/F with one 2 km² source and
three natural reaches. Its physical chain is A → J1 → J2 → O and its reach
lengths are 1.25, 2.5 and 4.75 km. The seed SHA-256 is
`06ce61a79f3873cf02a826f819b37204242ab6a333765c7e2af74dedee85abbc`.
The pinned reader admitted it and recovered one source, three reaches in that
order and one ordinary print labelled O. The input has zero transfer rows.
This focused seed check does not repeat the qualified suites.

## Native settings and save/reopen

The installed RORBwin executable reported 6.52 in the Windows 10 Enterprise
Evaluation guest, build 19045. The 10,923,068-byte executable SHA-256 was
`0ca65bcef548f26a5f9bceda6c99ed4f545a9498b61c93aa59a00400732d1aea`.
The editor opened the GE 6.45 T/F seed, then saved native GE 6.52 T/F with
annotated computational controls. RORBwin and RORB GE displayed missing-INI
notices and used defaults. Owner-authorized license acceptance preceded editing.

The Run Specification selected separate CATG and existing STM, IL/CL with the mode
specified by the storm, single routing-parameter set, flows and all input data,
text output, and ARR2016. The saved 28,119-byte PAR, SHA-256
`f5f0ba90a27b79bbed83c402cf22bf63324c52b2bc3c73ea4d0cd8668c6f6f0c`,
references the seed CATG and the staged 138-byte STM. The STM SHA-256 is
`b9ddc6f0c533867c2c2ceee0adc8306183eb3df8b17924be02a70d5815e5c8ee`.
It is the retained prescribed fixture's DESIGN storm, with 0.25-hour
increments and one prescribed series, labelled External, on increments 2–5 (inclusive).
The native flag-0 CATG records contain no STM filename or series label. The
separate files were configured in Run Specification and the editor performed
only open/edit/save operations. No numerical run or asset-to-model binding test
was performed. The native PAR, STM, editor captures and detailed inventories
are held in local custody under the investigation directory.

| Native CATG | Bytes | SHA-256 | Editor result |
| --- | ---: | --- | --- |
| [Point inflow](point-in.catg) and [resave](point-in-reopened.catg) | 3,582 each | `b674f18a35f529b162649dccfdf75dbb5f249e7e85e3cf465d6458279ef58f60` | Closed, reopened and resaved byte for byte |
| [First mixed save](mixed.catg) | 4,033 | `a08c92e07a87e0e27b0dc2caba5b6800a99bef1f8c74313874aa62b5ba1cef12` | Automation attempt retained with reach count and formula values reset to zero |
| [Distributed outflow plus point inflow](distributed.catg) and [resave](distributed-reopened.catg) | 4,034 each | `cb669c8dbca71087eede724afe449afb87084353754596311477cfd3066ddf02` | Closed, reopened and resaved byte for byte |
| [Distributed inflow plus point outflow](reversed.catg) and [resave](reversed-reopened.catg) | 4,032 each | `0412ecc5c832dbb6e430904b6cad60e3d17ea07d90ffd48da58a5d8db94d2fea` | Closed, reopened and resaved byte for byte |

The first mixed save exposed a UI automation failure. Direct text assignment
showed the intended reach count in the control, but the saved count and all
formula values were zero. Physical keyboard entry and tabbing committed the
values. Readback of the distributed record after reopening showed count 2 and
formula values 0.125, 0.250, 0.375 and 1.000. The editor warned that calculation
order had changed after adding the transfers. The save dialog reported success
before the output file was fully written. The hashes above were taken after
acknowledging the dialog and checking the completed bytes.

## Observed 6.52 T/F records

Each observed transfer uses a header row and one X row and Y row, each holding
three drawing ordinates. The header has a 1-based graphical ordinal, location
label and two graphical endpoint numbers. An external end uses 0. For this
drawing an inflow places J1 (node 2) in the downstream field, and the main-stream
outflow places J1 in the upstream field. Reversal also reverses the order of
the X/Y endpoint ordinates while preserving the midpoint. This evidence
covers external transfers anchored to one internal node.

The following are the observed start columns of the tokens, for these
specific single-digit values. They do not establish maximum field widths.

| Column | Observation |
| ---: | --- |
| 8, 10 | Graphical ordinal and beginning of location text |
| 35, 41 | Upstream and downstream node numbers |
| 44 | 1 when print I/O and running hydrograph is selected, 0 when cleared |
| 47, 53, 56, 65 | Definition, distributed reach count, direction, identifier |
| 76, 91, 106, 121 | Formula A, B, C, D |
| 131, 134, 137 | Zero in every captured row. Semantics remain unverified. |

| Save | Graphical record | Physical association | Definition / direction / count / ID | Native control |
| --- | --- | --- | --- | --- |
| Point inflow and distributed-outflow mixed | 1, Point in J1 | External → J1 | 0 / 1 / 0 / 0 | `19, 0, 0, 1, 0, -99` |
| Distributed-outflow mixed | 2, Lateral out J1 | J1 → external, applies to R2 J1→J2 and R3 J2→O | 1 / 0 / 2 / 0 | `19, 1, 2, 0, 0`, location and formula records |
| Reversed mixed | 1, Point out J1 | J1 → external | 0 / 0 / 0 / 0 | `19, 0, 0, 0, 0, -99` |
| Reversed mixed | 2, Lateral in J1 | External → J1, applies to R2 J1→J2 and R3 J2→O | 1 / 1 / 2 / 0 | `9, 1, 2, 1, 0`, location and formula records |

The reach IDs come from the two routing controls following the declaration
and their established physical associations. The graphical I/O rows do not
enumerate that reach population. In the first accepted mixed save, native
control order is point then lateral. In the reversed save it is lateral then
point, while the graphical IDs remain 1 for point and 2 for lateral.

On the reopened distributed-outflow file the native **Hydrograph Output Order**
dialog listed the following identities. It displayed no missing nodes,
reaches, storages or I/O records.

| Site | Editor description | Graphical I/O | Ordinary node |
| ---: | --- | ---: | ---: |
| 1 | Concentrated channel inflow at Point in J1 - Downstream | 1 | |
| 2 | Concentrated channel inflow at Point in J1 - Inflow | 1 | |
| 3 | Concentrated channel outflow at Lateral out J1 - Downstream | 2 | |
| 4 | Concentrated channel outflow at Lateral out J1 - Outflow | 2 | |
| 5 | Calculated Hydrograph | | 4 |

Sites 3–4 are labelled concentrated by the editor despite the saved count of
2. The editor provides two entries for that declaration and no per-reach
forensic identity in this table. Historical CMD code 19 reports per-reach
diagnostics for its distributed profile. Native RORBwin solver reporting for
these new CATGs remains unmeasured. The reopened reversed save listed point
outflow downstream and outflow as sites 1–2 (I/O 1) and node 4 calculated
hydrograph as site 3. Lateral inflow used code 9 and produced no editor entries.
Exact screen captures for the distributed and reversed tables have SHA-256
`754b6170d7327dba476d094e6b25b1ea125ed0ba874110dd9cd56497de5cde42` and
`2be4f0ef8681c1c394ec5ecc40c02e891b9f42131b1cd53fc86bb12118cbeaa4`.

## Canonical reader and typed authoring handoff

- **Canonical PyRORB reader owner and ROMB1-G:** The pinned reader rejects every
  native save with the nonempty graphical-section diagnostic. A temporary
  in-memory discriminator with only the graphical I/O section emptied exposes
  a second rejection, uncharacterised control 9/19 in this GE 6.52 profile.
  Admit the observed three-record payload and corresponding control codes
  together for 6.52 T/F. Preserve exact record spans and comments, validate
  count and section bounds and the external/node association, and bind control
  order independently from graphical ordinal. The reversed witness catches an
  ordinal-zip implementation. The formula location occurs in the vector;
  the prescribed flag 0 has no vector location and needs unambiguous graphical
  binding. Ambiguous mappings should fail closed.
- **ROMB1-F:** After canonical semantic admission, extend the shared G renderer
  and existing typed transfer bindings for the evidenced flags and directions.
  Preserve ordinary print IDs, graphical native ordinal and transfer
  diagnostic provenance separately. Maintain the separate explicit STM and
  clock contract. Reuse these exact native bytes for reader and authoring
  regression cases, including the native pre-reopen and repeated-save hashes.
- **ROMB1-A and I:** Incorporate this evidence-only branch into the
  coordinator's #18 review and retain the distinctions between editor
  readback, canonical admission and native execution. The editor offered flag
  2 (previously identified location), flag 3 (table), and direction -1
  (effluent modelled next). Their records, additional count conventions,
  nonzero identifiers, diversions, other GE profiles, comments and unknown
  fields remain outside the graphical admission supported by these witnesses.
  The existing #14 headless evidence retains its own reviewed scope.

## Custody verification and coordination, 7 December 2026

All eight CATGs were compared byte for byte across their original commit,
working copies and local capture files. All three accepted save/reopen pairs
were identical. The six inventory digests, linked export manifest, saved PAR,
matching retained STM and both Hydrograph Output Order capture digests were
recomputed and matched this receipt. The installed host copy of RORBwin.exe
also matched the recorded Windows guest executable hash and byte count. The
two retained editor captures confirm the site and I/O identities above,
including the empty Reach column. This verification reused the native editor
session evidence.

A focused Windows CPython 3.14.6 probe of the exact pinned reader accepted
the seed as `rorb_ge_645` with three reaches. All seven native CATG files
with transfer records, including the adverse mixed save and the three
resaves, returned `Graphical #INFLOW/OUTFLOW feature is not characterised`.
An in-memory copy with only that section emptied returned
`Uncharacterised numerical control code 19` for the point and distributed
outflow witnesses and `Uncharacterised numerical control code 9` for the
reversed witness. The native bytes were retained. The temporary copies only
locate the second rejection.

[PyRORB #437](https://github.com/Chain-Frost/pyrorb/issues/437) tracks canonical
admission of these exact witnesses, including the annotated formula
continuation and unique physical/control binding. The
[F typed field contract](https://github.com/Chain-Frost/pyromb/blob/17a710dd175fc111e4c79f29165c40d8340f65d1/documentation/transfer-graphics-contract.md)
and [G shared formatter receipt](https://github.com/Chain-Frost/pyromb/pull/20#issuecomment-7463364775)
cover the prepared payload and exact section replay. Once #437 is qualified,
F and G can connect the checked payload to the shared writer. A coordinates
the combined candidate under [#7](https://github.com/Chain-Frost/pyromb/issues/7),
and [#18](https://github.com/Chain-Frost/pyromb/issues/18) retains final native
editor readback of newly authored files.
