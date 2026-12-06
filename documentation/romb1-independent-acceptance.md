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

## Independent findings (source inspection, not execution)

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
  field checks. They are **not executed**; the two negative probes are
  expected to fail on the reviewed head by static inspection. Do not xfail,
  weaken or merge this review branch as a replacement for the integration
  candidate. Reuse the test content in the corrected integrated series,
  run it explicitly in source and isolated installed environments, including
  the pinned consumer. The composite probe is a proposed synthetic witness,
  not evidence of native admission.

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

## Remaining gate

Use the maintained #7 coverage checklist and PyRORB CMD_FEATURE_MATRIX,
not another numerical matrix. Native acceptance unverified for new authoring;
reuse matched retained donor observations rather than repeat solver campaigns.
Explicit outstanding authoring: annotated GE 6.45 F F / GE 6.52 T F/T T,
counted comments, nonempty graphical storage/I/O, reach translation/diagnostic
flags, raw-excess CSV selection, unsupported design-storage declarations,
other uncharacterised modes, GIS adapter. Separate true PAR/STM-only settings
(losses, observed data, active fitting/design, rainfall, timing) from CATG fields.
Finish manual/source-register audit, all-family code review and final incremental
review only on coordinator-frozen candidate; confirm existing authoring
refusals, full semantic field checks, exact wheel and sdist, and one bounded
native Windows editor/open/save/reopen + wet execution/GIS campaign.
No upstream modification, native execution, release or repin performed.
