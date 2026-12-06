# Mixed CATG topology composition (ROMB1-F)

This candidate combines the independently qualified B, C, D, E and F topic heads:

- B: `f529a8fa5a0fa1ffdae7ea758090deee3a23f165`
- C: `1c2602033a370780967d62e1b3a51f9112018ec8`
- D: `fcd0ba781ad71caaca3432dc7cc89505e8042905`
- E: `994608b1d8d3e4159258f533f358d5ff83429134`
- F: `99c5000a6c317c69e68403e1891ab2003d4134f6`

It retains one ordered writer, uses the directed storage edge contract, retains station/branch source and reach IDs and extends distributed transfer membership to diagnostic reach controls. Area-free networks have no synthetic subareas or rainfall and use the compact headless GE002 profile. The tests exercise directed storage with prescribed transfer, a distributed transfer across an interstation boundary, and a prescribed-only reservoir. These are authoring/semantic witnesses, not new native observations. Nonempty graphical I/O remains explicitly unsupported pending characterisation. Do not merge or publish this candidate independently of coordinator review.

## Native witness preparation (no execution)

Use an explicit directory containing the eight public fixture JSON files from the pinned PyRORB checkout:

`python scripts/export_transfer_witnesses.py NEW_DIRECTORY --fixture-dir PYRORB_CHECKOUT/tests/fixtures`

The script verifies all donor Git blob identities, wet original input SHA-256s, prescribed STM identity, and authors thirteen complete bounded native input triplets into a fresh directory without overwriting. It retains wet original PAR/STM bytes; area-free parameter bytes follow the pinned test contracts. The cross-ISA witness uses the original heterogeneous reach operands, explicit two-ISA PAR, original STM and exact retained interstation partition. A standalone prescribed reservoir has neither subareas nor ordinary reaches. The installed-reader acceptance compares full authored and original semantic run models, prescribed-series identities and inclusive clocks, and verifies deterministic file/hash manifests. Historical report hashes are links to retained evidence, not fresh results. Native Windows qualification remains separate; no executable is redistributed or executed.

## Independent review corrections

ROMB1-I review #28 identified silent foreign-family payload loss in the typed
storage dispatch (I-01) and low-level transfer dispatch (I-02). Check reciprocal
storage/transfer exclusivity before either branch can emit or continue. The
maintained mixed-topology tests exercise both directions at both API boundaries,
including no output creation after refusal. The independent composite probes
also cover required operands, payload readback, model editing and exclusive
export. For I-03, see the
[actual gauge and reach-type boundary](catg_gauges_subareas.md#actual-gauges-and-reach-types).
