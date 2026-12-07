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

## Independent corrected-head result — 7 December 2026

[Review run 47689637402](https://github.com/Chain-Frost/pyromb/actions/runs/47689637402), job 146208925120, tested review head `d87dc8410ad4cf69c40cd22b4abc11480274a923` with both correction and original review ancestry. Comparison against production `a2d9f6604d9dacb07d8bd3c6fe1cf4d9cf4d7549` contains four review-only files; no production payload differs. Exact logs inspected:

| Stage | Result |
| --- | --- |
| Source independent probes | 5 passed, 2 deselected |
| Installed wheel independent probes | 5 passed, 2 deselected |
| Installed sdist independent probes | 5 passed, 2 deselected |
| Pinned consumer independent probes | 1 passed, 1 failed, 5 deselected |
| Archive integrity | 39 sdist files, 38 wheel RECORD entries, 34 package files; source/wheel/sdist/installed payloads byte-identical |

The four original negative tests (I-01 codes 6/16, I-02 codes 9/19) now pass unchanged in all three environments, including no-clobber. **I-01/I-02 verified corrected on this immutable computational checkpoint**, subject to preservation in final integration. Composite construction/edit/export passes. I-03 remains the same actual 7.1 mixed-header refusal; mixed dummy 7.2 field comparison passes. The workflow overall is red solely because the original actual-gauge readback assertion remains unresolved, not because the fixes or packaging failed. No xfail or weakening. [Related consumer gauge issue #414](https://github.com/Chain-Frost/pyrorb/issues/414#issuecomment-7463138642) records the distinct headless mixed combination. No new native-invalidity claim.

The built wheel `d2492ae710d60d50102b93623347a596a855c2de48e86ad6d5e1ff17494e6607` and sdist `7a4786c1a0682df05990ab3f19fb4ccda7eed100edb5112d3d501f92439538a7` match F's exact-head CI artifacts. Wheel rebuilt from sdist also has the exact same SHA-256. Every wheel RECORD hash/size, archive path/member, and installed package byte checked; pip check passed. Package version 0.3.1 is inherited, not a release allocation. The review-only verification script/workflow are acceptance tooling, not proposed upstream runtime changes. Full integrated candidate checks remain due.

## New native evidence and external dependencies

- [Mixed reach receipt](https://github.com/Chain-Frost/pyromb/blob/79181af51ecb7348e7d1377f0da5f16fbc0f446f/documentation/romb1-i-native-reaches.md), validated C code `1c2602033a370780967d62e1b3a51f9112018ec8`: independently recomputed the published 69-row CSV, verified both physical/native clocks, Hyd002=Hyd004, Hyd003=Hyd001 and exact two-sample backward shift with zero tail. Outlet printed peak 11.9856 m³/s at 1.00 h elapsed; printed-grid trapezoidal volume 39,969.27 m³. 345 native ordinates retained; pinned reference engine explicitly refuses `cmd_translation_reach_type`, so numerical parity remains unassessed. Native ordinary mixed editor readback retained reach types, lengths and active slopes but rewrote title and dropped outlet label. Native translated link replaces, rather than supplements, routing; inactive metadata retained. C's later `754a1cd744eb44142d7c2253cc4f7cff62964903` authors the bounded candidate, not yet in #25; [PyRORB #436](https://github.com/Chain-Frost/pyrorb/issues/436) tracks reader and combined solver admission. Do not rerun identical original wet/editor witnesses. Qualify newly authored translated-link records in final integration.
- [Graphical transfer evidence](https://github.com/Chain-Frost/pyromb/tree/cc696f638793a9ac3db4cf7a1b9de5a505cb5a5d/documentation/evidence/romb1-f-graphical-transfers): three native original/resave pairs have identical Git blob identities, with exact SHA-256/field replay confirmed in F CI. Five row headers and ten coordinate continuations, reversed computation versus graphical order, failed first zeroed save retained. F payload is not a complete writer/reader. [PyRORB #437](https://github.com/Chain-Frost/pyrorb/issues/437) tracks the exact bounded nonempty graphical transfer reader admission, no broad solver investigation or dependency repin. The native evidence is editor-only, not a wet computation.
- [Local preflight](https://github.com/Chain-Frost/pyromb/issues/18#issuecomment-7463091669) verified actual Windows versions and retained executable hashes. Activation remains blocked by missing coordinator-frozen integrated candidate; no new native launches requested. Existing E/G receipts remain reusable. Pipe-only and fractional storage design remain deferred under #26. No final integrated acceptance, merge, release or upstream action.

## Later I-03 disposition and topic progress

The later F/D correction `17a710dd175fc111e4c79f29165c40d8340f65d1` (tree `08317e450574654737a42b9e027c12238730a773`) supersedes the earlier I-03 authoring failure. Independently inspected both guards in catg.py and rorb.py, the maintained independent probes (including new required-operand and refusal assertions) and actual [CI 47689675698](https://github.com/Chain-Frost/pyromb/actions/runs/47689675698) job 146209044400: 270 source and 270 wheel passes (23 skips each), 114 pinned consumer passes, 3 graphical fixture replays. These are verified existing CI runs, not a new independent execution on that head. The heterogeneous 7.1 model now refuses before export in both APIs. Implicit-natural actual and mixed dummy cases pass semantic readback. I independently read the exact [public header-0 actual-station CATG](https://github.com/Chain-Frost/pyrorb/blob/73728dbc2ec96e5c7d5437018b44ceff8c787142/tests/fixtures/rorb/cmd644-gauging/translated-branch-observed/model.catg), blob `8256132e806f07c8f7bbc80bb933709bd1507764`: all five reach operands are type 1; three 7.1 controls. Retain this evidenced form and explicitly test pinned-reader refusal rather than imposing an unsupported header-1 restriction. **I-03 authoring boundary resolved on F's immutable checkpoint; natural header-0 reader admission is external and remains refused at the consumer pin.** The earlier red review run remains historical adverse evidence; the original independent probes have now been adapted and incorporated by F into the maintained test selection. Do not merge review-only tooling or duplicate the tests.

The G B–G composition `aab3b3018012cd57fce89695ff1e4fc163080467` consumes older F `a2d9f66`; [actual run 47689665543](https://github.com/Chain-Frost/pyromb/actions/runs/47689665543) verified 307 source/307 wheel (20 skips each), 99 consumer and 3 immutable transfer field replays. It does not yet contain F's I-03 correction or later C translated-link slice. H #27 `e21987555843be05916d219d4a49c1aa6bd62f7e` has private GIS preflight implementation, not a complete adapter. Integration still at ordered baseline on last refresh. Do not certify these moving topic heads as complete integrated acceptance.

**Unblocked local evidence acquisition:** E #22 `75058dd4f3a4b2dbb53e27816c6c549776ae4e2b` provides an editor-only two-seed/eleven-case manifest via `python scripts/export_storage_witnesses.py --editor-seeds NEW_DIRECTORY`, green [CI 47689676344](https://github.com/Chain-Frost/pyromb/actions/runs/47689676344). This bounded editor-origin acquisition can proceed before integrated-writer freeze, unlike final authored-model qualification. Use actual native storage replacements for temporary S1/S2 geometry, capture unchanged original save/reopen bytes and adverse variants, no additional CMD or numerical campaign, no pipe-only/fractional design (#26). Coordinate exclusive Windows session with existing local owners; preserve restricted material privately. See [E instructions](https://github.com/Chain-Frost/pyromb/blob/75058dd4f3a4b2dbb53e27816c6c549776ae4e2b/documentation/storage_authoring.md#native-editor-acquisition-before-graphical-integration). I owns bounded evidence receipt; E/G own implementation from evidence; final integrated verification awaits A freeze.

## Native storage evidence intake and frozen bounded composition — 7 December 2026

[Native storage evidence](https://github.com/Chain-Frost/pyromb/tree/d00ed98e7f0e921db998d741e77bd9f775810b20/documentation/evidence/romb1-e-storage-ge652) at `d00ed98e7f0e921db998d741e77bd9f775810b20`: independently fetched base64 originals through authenticated GitHub and recomputed 11/11 SHA-256s; 11/11 graphical section row-width lists match manifest, counts total 12, and 12/12 storage ordinals, inlet/outlet references, names and annotated 6/16 codes agree with manifest and raw rows. The local owner verified all eleven original/reopen pairs; resave files are in local custody, so this GitHub audit does not independently claim direct resave-byte comparison. All ten applicable discharge/H-S flag pairs plus the branched two-storage layout are available to E/G. Retain native name truncation and inactive fields. The archive used alternate geometry; its plain parametric case is code 16 / deficit 99 m³ versus the pinned plan code 6 / zero state. [Local exact-seed handoff](https://github.com/Chain-Frost/pyromb/issues/18#issuecomment-7467957492) records the ongoing separate exact-seed session. No duplicate native or wet execution requested; layout work need not wait. Pinned reader still refuses full sections and both combined computational derivatives. [PyRORB #438](https://github.com/Chain-Frost/pyrorb/issues/438) tracks the bounded reader dependency separately from earlier #412/#419 and numerical cases; no production change/repin.

Coordinator [#30 bounded checkpoint](https://github.com/Chain-Frost/pyromb/pull/30#issuecomment-7468008906) `bf5c4baea6b568240d0fd4c2a4a1d84d55cf2be3`, tree `4355cab2b045f3b9420233ce9033ac43000afa9c`, is not final integration. Exact ancestry contains E evidence, G, D, C and prior F corrections; H and advanced public storage/I/O rendering remain incomplete. Independent inspection of [run 47722718972](https://github.com/Chain-Frost/pyromb/actions/runs/47722718972), job 146313851165: 368 source/368 wheel passed (37 skips each), 151 pinned consumer, 3 retained transfer field replays and 2 acceptance-only later graphical actual-gauge tests. No source/wheel repeat needed. The prior failed run 47722507618 was solely the historical ordinary GE 6.45 witness hash. Examined exact correction: candidate hash 1912b1acbb2f9719a5947bd57e2d755025b81cc8478de9e0e6e4d9cdd9292060 reverses to historical 1a2d391bd5e1e62e59442dc2385ba1f0f431d91580b9362e8baf9ccf9b310624 by changing only the unique corrected title comment to C REACH. Headless hash remains e3f79214c8f62324843427e067f92601fdbecb93c11c2f78f3a481e6d98eb17a. Accept the narrow metadata correction, not a new native golden; native readback of changed bytes remains pending. Wheel SHA-256 2c00288094e050bbd73c17dc16ebc2a88e5e0d85be92e74070d5070b6d97b521 and sdist e7a10ce87cd41ecf2289ca9ec000eb75c62d0ffed19988df343e2cb0de342029 logged. This review branch now carries the exact composed production tree including maintained independent probes, with historical review ancestry and three review-only files. The separate independent package check reuses the verifier and tests the installed sdist, not another entire suite. No code change, merge, release or repin.

Native editor work: I coordinates exclusive Windows access. Keep the active exact-seed storage session in control until its receipt is sealed. Then use the bounded frozen #30 SHA for D's three seed/five edit cases (existing exporter) and C's two translated-link cases, and the title-corrected ordinary witness where relevant. No duplicate wet campaigns. Retain native title/label losses, source/ISA mapping, terminal excess and raw flags, actual/dummy distinctions, signed shift and inactive drawing metadata, graph/control/site identities and reader refusals. The final integrated campaign remains separate after H and advanced graphical bindings/reader dispositions. No new native execution by I in this review.

### Independent distribution result

[Run 47723374074](https://github.com/Chain-Frost/pyromb/actions/runs/47723374074), job 146315948178, completed successfully at review head `7bc209a7aedee1d492777fb27c22911ef5c358c2` carrying exact bounded #30 production `bf5c4baea6b568240d0fd4c2a4a1d84d55cf2be3`. Inspected actual Python 3.11.18 logs: both exact coordinator wheel and sdist SHA-256s matched, 40 wheel RECORD entries and 41 sdist files verified; all 36 package files identical across source, installed wheel, and installed wheel rebuilt from sdist. Rebuilt wheel byte-equal to original; installed imports outside checkout, no GIS/PyRORB dependency, pip check passed. Focused installed sdist probes: 73 passed, 7 expected dependency skips, 10 deselected. This completes the bounded checkpoint's independent distribution gate; no repeat of the 368/151 maintained checks or native runs needed. Final changed candidate still requires proportionate verification. Review-only workflow and script must not enter upstream runtime series.
