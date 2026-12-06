# ROMB1-I preliminary independent acceptance receipt

Status: PARTIAL; no final acceptance. Review baseline is PR #25 at
`87d584aa1c50a36c2b636dedf62c4f076fda90bc` (tree
`47febfabecb227c47c4645dde8770d7e30934258`), not the coordinator's
complete candidate. The integration ref remained at ordered writer
`ecd5caa45e5c9204233d9a793e4cae9656bbe778` when inspected. Frozen upstream
PR #16 `a323d5709f7ce14c6adf46f01e0224b60668340c` is unchanged;
ordered writer is seven ahead and zero behind. #25 incorporates B/C/D/E/F;
G #20 at `8f08bf5cfe192ff4114063b5906fe03c353428bc` diverges; H #17
not integrated. Final incremental review checkpoints not yet available.

## Independent findings (source inspection and reproduced execution)

- **I-01 HIGH, acceptance blocker:** [catg.py lines 798–821](https://github.com/Chain-Frost/pyromb/blob/87d584aa1c50a36c2b636dedf62c4f076fda90bc/src/pyromb/models/catg.py#L798-L821).
  Storage codes 6/16 append only storage and continue before the transfer
  exclusivity check. An otherwise valid storage operation carrying a
  concentrated transfer can validate and serialize without the supplied
  transfer. Move operand applicability checks before all early dispatches.
  Owners F/E/B to correct common dispatch.
- **I-02 HIGH, acceptance blocker:** [rorb.py lines 297–318](https://github.com/Chain-Frost/pyromb/blob/87d584aa1c50a36c2b636dedf62c4f076fda90bc/src/pyromb/models/rorb.py#L297-L318).
  Ordered codes 9/19 emit transfer and continue before the storage
  applicability check. A supplied storage payload is lost. Validate both
  payload families before dispatch. Owners F/E/B to correct.
- Tests in `tests/test_romb1_independent_acceptance.py` encode both
  regressions and an independent positive composite + edit and consumer
  field checks. Both defects reproduced in source and installed-wheel execution (see below). Do not xfail,
  weaken or merge this review branch as a replacement for the integration
  candidate. Reuse the test content in the corrected integrated series,
  run it explicitly in source and isolated installed environments, including
  the pinned consumer. The composite probe is a proposed synthetic witness,
  not evidence of native admission.

- **I-03 interoperability boundary:** mixed header 0 plus actual gauge 7.1
  exports but the pinned consumer refuses it. Its documented parser gate is
  [rorb_codec.py lines 1283–1286](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/src/pyrorb/rorb_codec.py#L1283-L1286).
  Mixed dummy 7.2 field checks pass. D/F/A must make the cross-product
  boundary explicit; no inference of native invalidity or consumer repin.
  If authoring is not independently qualified, reject that combination.

## Independent execution

Review-only draft #28, no production edits. Initial run
[47686428641](https://github.com/Chain-Frost/pyromb/actions/runs/47686428641)
at `1e9657b395a0a799ba9540921a6df45c131aef85` reproduced the four negative
failures in source and wheel; the consumer failed at the first (actual)
gauge case. Split the actual and dummy readbacks in
`15a9e3ff993d22b4b9c5dda3f65bc779945e2be2` without changing expectations.
The [repeat run 47686651119](https://github.com/Chain-Frost/pyromb/actions/runs/47686651119),
job 146199582112, has been inspected:

| Stage | Passed | Failed | Deselected |
| --- | ---: | ---: | ---: |
| Source | 1 | 4 | 2 |
| Isolated wheel | 1 | 4 | 2 |
| Installed pinned consumer | 1 | 1 | 5 |

Both source and wheel: storage codes 6/16 silently accept the transfer;
ordered codes 9/19 fail to reject storage. Composite edit, preview, identities,
deterministic serialization and no-clobber pass. Installed consumer: mixed
actual fails with Uncharacterised numerical control code 7.1; mixed dummy
passes asserted effective fields. Wheel built and SHA-256 matches the #25
wheel below. Red CI is intentional adverse evidence, not an infrastructure
failure; do not merge as-is. Temporary review workflow is not an upstream
deliverable. Reuse regression tests on the corrected integrated checkpoint.

## Verified existing evidence

Actual [run 47660582765](https://github.com/Chain-Frost/pyromb/actions/runs/47660582765)
job 146116949159 log checked: exact #25 SHA, Linux CPython 3.11.18,
244 source and 244 installed tests passed (17 skipped each), 91 installed
consumer tests passed. Baseline/source/wheel synthetic legacy RORB and URBS
byte comparison passed. Installed imports outside checkout without osgeo,
qgis or pyrorb and pip check passed. Wheel sha256
faf4f5bd88b67c619999dd9cf8408ddd4b40a27bf505ebdabc2e4c18016128e2;
sdist sha256 13cdaf757e969489428c18e6c7338d2fa6e18ceea15ea4d01d64b0ad64c5d1cd.
Build verified, independent sdist install/inventory not yet demonstrated.
Consumer `32f97b36962e9e739c6bbe3f1013079b7d8448da` and original optional
writer pin unchanged. Test log is retained CI evidence, not an independent
new run. WBNM inherited defect remains separate.

## Reusable owner-local evidence (not independently rerun)

- [G #20 receipt](https://github.com/Chain-Frost/pyromb/pull/20#issuecomment-7458729381):
  exact divergent G revision above, 69 source and 69 isolated-wheel tests,
  105 QGIS/OGR tests; inherited WBNM failure separated. Reuse only for
  unchanged behavior and identical inputs; integration-specific checks remain.
- [E #22 receipt](https://github.com/Chain-Frost/pyromb/pull/22#issuecomment-7462625404):
  `994608b1d8d3e4159258f533f358d5ff83429134`, nine deterministic authored
  GE 002 exports and semantic readbacks; three selected CMD 6.44 wet cases
  (parametric/tabulated, free weir, combined pipe/weir) with 847/847
  ordinates within printed precision. Other six native cases not run;
  no editor acceptance established. Match effective inputs and hashes before
  reusing these receipts; do not rerun identical solver cohorts.
- H #27 `c74efa4110846dd3b63b9e05d326a8447cb647bd` is GIS fixture
  preparation, not a delivered advanced adapter.

## Remaining gate

Use the maintained #7 coverage checklist and PyRORB CMD_FEATURE_MATRIX,
not another numerical matrix. Native acceptance unverified for new authoring;
reuse matched retained donor observations rather than repeat solver campaigns.
Explicit outstanding authoring: annotated GE 6.45 F F / GE 6.52 T F/T T,
counted comments, nonempty graphical storage/I/O, reach translation/diagnostic
flags, raw-excess CSV selection, other uncharacterised modes, GIS adapter.
Owner decision [#26](https://github.com/Chain-Frost/pyromb/issues/26) defers
pipe-only storage and fractional design 6.1/16.1; these are not current gates. Separate true PAR/STM-only settings
(losses, observed data, active fitting/design, rainfall, timing) from CATG fields.
Finish manual/source-register audit, all-family code review and final incremental
review only on coordinator-frozen candidate; confirm existing authoring
refusals, full semantic field checks, exact wheel and sdist, and one bounded
native Windows editor/open/save/reopen + wet execution/GIS campaign.
No upstream modification, native execution by I, release or repin performed.

## Corrected computational checkpoint — independent recheck

Review consumes F #25 `a2d9f6604d9dacb07d8bd3c6fe1cf4d9cf4d7549`, tree `f6a1187ee1c14a72a5c98e012c0dd25ccbea0f7a`, including the `32d08abfe3ccc8ad6a6e428f6ca097a2ade6f727` reciprocal operand correction. The [exact correction CI](https://github.com/Chain-Frost/pyromb/actions/runs/47689045499) job 146207073032 logs 252 source and 252 installed-wheel passes (17 skips each), 99 consumer passes. Subsequent [exact-head CI](https://github.com/Chain-Frost/pyromb/actions/runs/47689393770) job 146208157530: 258 source and 258 installed-wheel passes (20 skips each), 99 consumer passes, three graphical transfer fixture replays. The correction moves both checks before early dispatch. The original independent probes remain unchanged, including the unresolved mixed actual 7.1 readback. This review branch consumes the corrected immutable production tree and retains prior review ancestry; no production file edits. New review-only distribution verification tests source/archive/wheel payload equivalence, wheel RECORD, and installed sdist. The native graphical transfer field contract remains a preparatory component, not integrated authoring.
