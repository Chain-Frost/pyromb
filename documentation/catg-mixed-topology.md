# Mixed CATG topology composition (ROMB1-F)

The original headless composition combined these B, C, D, E and F topic heads.

- B: `f529a8fa5a0fa1ffdae7ea758090deee3a23f165`
- C: `1c2602033a370780967d62e1b3a51f9112018ec8`
- D: `fcd0ba781ad71caaca3432dc7cc89505e8042905`
- E: `994608b1d8d3e4159258f533f358d5ff83429134`
- F: `99c5000a6c317c69e68403e1891ab2003d4134f6`

It retains one ordered writer, uses the directed storage edge contract, retains station/branch source and reach IDs and extends distributed transfer membership to diagnostic reach controls. Area-free networks have no synthetic subareas or rainfall and use the compact headless GE002 profile. The tests exercise directed storage with prescribed transfer, a distributed transfer across an interstation boundary, and a prescribed-only reservoir. These synthetic model tests establish authoring and readback only. Graphical
storage and [graphical transfers](transfer-graphics-contract.md) each have
bounded support. A drawing containing both nonempty sections remains refused
until a combined profile has separate editor evidence.

## Native witness preparation (no execution)

Use an explicit directory containing the eight public fixture JSON files from the pinned PyRORB checkout:

`python scripts/export_transfer_witnesses.py NEW_DIRECTORY --fixture-dir PYRORB_CHECKOUT/tests/fixtures`

The script verifies all donor Git blob identities, wet original input SHA-256s, prescribed STM identity, and authors thirteen complete bounded native input triplets into a fresh directory without overwriting. It retains wet original PAR/STM bytes; area-free parameter bytes follow the pinned test contracts. The cross-ISA witness uses the original heterogeneous reach operands, explicit two-ISA PAR, original STM and exact retained interstation partition. A standalone prescribed reservoir has neither subareas nor ordinary reaches. The installed-reader acceptance compares full authored and original semantic run models, prescribed-series identities and inclusive clocks, and verifies deterministic file/hash manifests. Historical report hashes are links to retained evidence, not fresh results. Native Windows qualification remains separate; no executable is redistributed or executed.

## Offline execution for [issue #14](https://github.com/Chain-Frost/pyromb/issues/14)

Use the installed PyRORB 26.12.20.1 package and the public
[fixture checkout at 4ba15ad](https://github.com/Chain-Frost/pyrorb/tree/4ba15ad53a242f31cd04372263d955354389e2f1/tests/fixtures).
From the pyromb repository root, replace PYRORB_CHECKOUT with its path.

```sh
PYROMB_NATIVE_DONOR_DIR=PYRORB_CHECKOUT/tests/fixtures PYTHONPATH=src \
  python -m pytest -q tests/test_catg_mixed_topology.py tests/test_catg_topology.py tests/test_transfer_witnesses.py
```

The execution test parses each newly rendered CATG with its PAR and STM and
selects each offline engine explicitly. All 13 runs with `python-cmd` (CMD 6.44
reference implementation) returned `computed_unvalidated`. All 13 independent
`python` runs refused channel I/O with `unsupported_feature` and diagnostic
`unsupported_s2_profile`. Those historical refusals remain the default pinned-reader
expectations and confer no numerical qualification.

With an explicitly installed ENG6-capable PyRORB build, opt into the current reader:

```sh
PYROMB_NATIVE_DONOR_DIR=PYRORB_CHECKOUT/tests/fixtures \
PYROMB_CURRENT_TRANSFER_ENGINE=1 PYTHONPATH=src \
  python -m pytest -q tests/test_transfer_witnesses.py
```

For this mode the test requires all 13 independent `python` calculations to return
`computed_unvalidated`, with the same complete physical time grid, control order,
ordinary print and diagnostic identities as `python-cmd`, and finite nonnegative
discharge ordinates at every retained site. This does not require identical
independent and compatibility-engine arithmetic. It does not execute native
RORB, change the historical reader pin, or add a cross-repository CI dependency.

| Authored cases | Cases | Retained flow series | Samples per series |
| --- | ---: | ---: | ---: |
| Concentrated prescribed, silent code 9, formula and table | 5 | 13 | 17 |
| Distributed prescribed including count beyond remaining reaches | 2 | 10 | 17 |
| Split, recovery and rejoin in both diversion directions | 2 | 14 | 17 |
| Area-free nonlinear channel and branches with storage | 2 | 11 | 49 |
| Distributed inflow crossing the interstation boundary | 1 | 6 | 21 |
| Prescribed-only reservoir outflow | 1 | 1 | 49 |

All 55 retained flow series, including diagnostics where available, met
PyRORB's printed ordinate and integrated volume rounding bounds and matched
the first peak index. The test aligns the native clock by one timestep.
For the reservoir the donor supplies only outflow and peak increment, so
the test checks its 49-point half-hour grid against the input contract.
Reported volume and physical continuity are separate from these checks.

These results compare authored inputs with retained observations. Windows
qualification still needs fresh CMD runs of the exported triplets, with
original clocks, reports and failures preserved. Check editor open and
resave separately for applicable graphical examples. Do not infer support
for mixed graphical sections from headless storage and transfer execution.

## Independent review corrections

ROMB1-I review #28 identified silent foreign-family payload loss in the typed
storage dispatch (I-01) and low-level transfer dispatch (I-02). Check reciprocal
storage/transfer exclusivity before either branch can emit or continue. The
maintained mixed-topology tests exercise both directions at both API boundaries,
including no output creation after refusal. The independent composite probes
also cover required operands, payload readback, model editing and exclusive
export. For I-03, see the
[actual gauge and reach-type boundary](catg_gauges_subareas.md#mixed-reach-independent-finding-i-03).
