# Native RORB validation of CATG exports

**Pending Windows execution.** These tables record the inputs selected for
[PyRomb #18](https://github.com/Chain-Frost/pyromb/issues/18).
Use the [single Windows prompt, step 2a](https://github.com/Chain-Frost/pyrorb/issues/451)
for generation commands, evidence handling and acceptance criteria.

The writer under test is [#36 at 796a65c4](https://github.com/Chain-Frost/pyromb/commit/796a65c465b3a660eba38107bd79c1cffec45e3a),
tree `94fc709b8356b1e8b8e5223df518ece55f44d5b3`. Check out the writer
separately. This results branch starts from the earlier integration base so
that its diff contains only the validation record. If using a later revision,
record its commit and tree and verify every input hash before execution.

## RORBwin GE 6.52

Keep the original bytes and each save separately. For each case record
the save and resave hashes, field differences, remapped ordinals and a
sanitised evidence reference. Check physical station and source bindings
for #10, all 12 storage bindings and outlet operands for #11 and #12,
and transfer direction, membership and computational order for #13.

| Family | File | Input SHA-256 | Open, save and reopen | Second save and field comparison |
| --- | --- | --- | --- | --- |
| Station | `actual_three.catg` | `9f7c20a2e13879b70466782fd9e4553faecfe45b1ccd8da43d31649abdd5f1ff` | Pending | Pending |
| Station | `actual_to_design.catg` | `6665ec83bc9ff5679e65a081e8f0e1645902f1faffb0a9ce3e04f4bed1b260bf` | Pending | Pending |
| Station | `mixed_fi_stations.catg` | `fdf54984882f625a1266975a3f5f4149c1f214bb0ca28b98cab1e6ae9bb3db1e` | Pending | Pending |
| Storage | `formula_outlets.catg` | `d240e0c4129e2c3b003b91c852f342bb212dc967104bb85f3ef1f7c43a2cf0b4` | Pending | Pending |
| Storage | `free_weir.catg` | `8f1af95e4d6d85c6d9ad3ebe0aa03e5c96d33dece2993f478ba151055df8d024` | Pending | Pending |
| Storage | `free_weir_hs_formula.catg` | `be6b99dc813588ef5095aa8fc08743185bcb48f1860d0c943d636b806259cd65` | Pending | Pending |
| Storage | `mixed_network.catg` | `b0b36f77d869c4b841cff00b89bee0a4a27c5d7835a663303f988901d7e2b97f` | Pending | Pending |
| Storage | `multiple_outlets.catg` | `c5e8b0c7e409768edf6f012772a83a76d44f5320672c5aaaf886736d4967cbaa` | Pending | Pending |
| Storage | `parametric.catg` | `9ea1565f33dc0ac572d11e63bfbaa8ae54e0e1a75b039a564ad92ffd7b296a96` | Pending | Pending |
| Storage | `parametric_hs_formula.catg` | `af146821803a3d43f1df9a2e2ea255c830c3d388e909601d32efd512f98b9171` | Pending | Pending |
| Storage | `parametric_hs_table.catg` | `06c96dd8274aeffbc147e7077f68c6e90af24d41d5ca7bf00c72b94444973165` | Pending | Pending |
| Storage | `tabulated.catg` | `e27a394eadf9a22be2be3f319a7ccebb1a77c9877d7d69e6e30b45bf0dbb887d` | Pending | Pending |
| Storage | `tabulated_hs_formula.catg` | `c4bbfbbeab089247c0fccf43d4286a9446169df0466073c4f82dd8874e185d96` | Pending | Pending |
| Storage | `tabulated_initial.catg` | `b3ea277f2698e0025cf20f7f07fe301e2afd67115ca561eb0c9b004b89cebfc3` | Pending | Pending |
| Transfer | `point-in.catg` | `b823d8d94143c83c89804fad58ed6b04a1ba58bb15b888ea9b63221651d18390` | Pending | Pending |
| Transfer | `distributed.catg` | `d96add31c9c58bd24fe5344e797157515c4e58761bb483c69a9f64d9bd9e4c3c` | Pending | Pending |
| Transfer | `reversed.catg` | `608c05b2db124c501fbf93cdd663ac00a795e69dc101c4c41525e89cccf2c88a` | Pending | Pending |

## RORB CMD 6.44

For #14 use the exported network manifest with SHA-256
`bf2c19568fe75d3bea02c28ef1b685613b6761c249363dd19f85492fad9b28db`.
Verify all three file hashes and effective settings. Cite any matching
previous qualification instead of repeating the run. Report fresh runs,
prior evidence, refusals and missing prerequisites separately. The offline
comparison of 55 retained series covers 1,343 ordinates. It does not
establish fresh CMD execution.

| Case | Input match or eligibility | Native outcome and evidence |
| --- | --- | --- |
| `inflow` | Pending | Pending |
| `valid-out` | Pending | Pending |
| `silent-9` | Pending | Pending |
| `formula` | Pending | Pending |
| `table-valid-in` | Pending | Pending |
| `lateral-prescribed` | Pending | Pending |
| `lateral-count-exceeds-remaining` | Pending | Pending |
| `diversion-0` | Pending | Pending |
| `diversion--1` | Pending | Pending |
| `area-free-nonlinear` | Pending | Pending |
| `area-free-branches` | Pending | Pending |
| `isa-cross-boundary-inflow` | Pending | Pending |
| `area-free-reservoir` | Pending | Pending |

## Additional checks and disposition

- #10 — Record wet station checks separately when matching observations,
  storm data and parameters are available. Preserve previous qualified runs.
- #16 — Record dialect, geometry, comment and WMF display checks separately.
  A path preserved in a CATG does not establish that the editor displays it.
- #18 — Record Windows version, executable hashes, dependencies, effective
  settings, evidence locations, failures and outstanding limitations. Report
  editor acceptance and numerical comparisons separately. Link any corrective
  PR and identify which cases need rechecking.

Keep private models, restricted raw outputs and executables out of this fork.
The deferred #26 controls remain outside these acceptance claims.
