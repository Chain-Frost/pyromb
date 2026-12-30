# Windows validation of PyRomb CATG exports

On 30 December 2026, **RORB GE 6.52 refused all 17 original graphical exports**.
All stopped at the subarea area comments record before the first save.
[Correction #69](https://github.com/Chain-Frost/pyromb/pull/69) restores
two native warning records after the version line. Removing those two
lines from each corrected file reproduces the frozen original exactly.

Separately, **RORB CMD 6.44 completed 12 fresh wet runs**. All 1,294 printed
ordinates matched retained donor observations. These are separate network
inputs. The editor checks do not qualify the graphical files as wet runs.

## Revisions and scope

The [Windows assignment](https://github.com/Chain-Frost/pyrorb/issues/451#issuecomment-8157521413)
was resumed by the owner for the editor and solver cohorts. The host ran
Windows 10 build 19045. Python 3.11.16 generated the inputs and performed
the primary readback and engine comparisons. The writer was installed
separately from this results branch.

- Historical writer #36 at `33a719463666e72573a94ed2895340f1007dbe49` and tested revision `796a65c465b3a660eba38107bd79c1cffec45e3a` share tree `94fc709b8356b1e8b8e5223df518ece55f44d5b3`.
- ROMB10 #65 at `2301af8bb07933f0687414cf87ca9ca0f95af224` and main at `680986625602479971372fbbb799580ea7e971fc` each regenerated all 59 files byte for byte, including the 17 original editor inputs, 13 network triplets and three manifests.
- The corrected writer at `ccf898ddc93be265f11ef2fe56f214a751ec8179` has tree `39a82667fac59f1a5412c28485264c3654145c95`. With PyRORB 26.12.20.1 the focused source and installed wheel runs each passed 194 tests. With the historical reader at `32f97b3` each passed 190 with four reader-specific skips.

## RORBwin GE 6.52

The executable SHA-256 was `0ca65bcef548f26a5f9bceda6c99ed4f545a9498b61c93aa59a00400732d1aea`.
The automated editor ran serially on isolated Windows desktops. Two startup
attempts stopped at the splash screen before any file opened. The Windows
file picker also reported an unavailable location. The driver supplied
absolute scratch paths and checked the loaded file and both save targets.
Original input hashes were unchanged. The [GE receipt](ge-652-results.json)
records each original refusal, corrected input hash, first save (a) and
reopened save (b). Both saves were retained separately.

| Family | Case | Original | Corrected save and reopen | Descriptive label changes |
| --- | --- | --- | --- | ---: |
| Stations | `actual_three` | Refused | Identical resave | 17 |
| Stations | `actual_to_design` | Refused | Identical resave | 17 |
| Stations | `mixed_fi_stations` | Refused | Identical resave | 17 |
| Storage | `formula_outlets` | Refused | Identical resave | 5 |
| Storage | `free_weir` | Refused | Identical resave | 5 |
| Storage | `free_weir_hs_formula` | Refused | Identical resave | 5 |
| Storage | `mixed_network` | Refused | Identical resave | 9 |
| Storage | `multiple_outlets` | Refused | Identical resave | 5 |
| Storage | `parametric` | Refused | Identical resave | 5 |
| Storage | `parametric_hs_formula` | Refused | Identical resave | 5 |
| Storage | `parametric_hs_table` | Refused | Identical resave | 5 |
| Storage | `tabulated` | Refused | Identical resave | 5 |
| Storage | `tabulated_hs_formula` | Refused | Identical resave | 5 |
| Storage | `tabulated_initial` | Refused | Identical resave | 5 |
| Transfer | `distributed` | Refused | Identical resave | 7 |
| Transfer | `point-in` | Refused | Identical resave | 7 |
| Transfer | `reversed` | Refused | Identical resave | 7 |

GE rewrote descriptive reach and control labels. The typed readback and
normalised graphical records showed no other field changes. The checks
cover the following synthetic 6.52 T F layouts with zero counted comments.

- The three actual stations kept flag 71 and blank labels. The design conversion retained two dummy stations with flag 72 and the ordinary terminal print with flag 70. Upper receives A, Lower receives B and C, and J contributes locally at the outlet. Mixed B/C/A/J retained areas 5/7/3/11 km² and impervious fractions 0.25/0.10/0/0.
- Eleven storage layouts retained twelve directed bindings, ordinals, controls 6 or 16, initial conditions, discharge and elevation flags, weirs, pipes and continuation values.
- The three transfer drawings retained direction, formulas, node ordinals, R2/R3 membership, print roles and reversed computational order where applicable. External storm identity requires separate evidence.

This checks recorded geometry and fields. Visual fidelity, WMF display,
nonzero comments and mixed storage with transfers remain outside scope.
No matched wet station PAR and STM were available.

## RORB CMD 6.44

See the [comparison and limitations](cmd-comparison.md) and
[per-series metrics](cmd-series-comparison.json). Each fresh case used a
new directory, a 90-second timeout and unchanged input bytes. No retries
were needed. The final column counts complete series within the native
printed ordinate rounding bounds for each engine.

| Network | Fresh series | Ordinates | python-cmd / independent python |
| --- | ---: | ---: | --- |
| `inflow` | 3 | 51 | 3 / 1 |
| `valid-out` | 3 | 51 | 3 / 1 |
| `silent-9` | 1 | 17 | 1 / 0 |
| `formula` | 3 | 51 | 3 / 0 |
| `table-valid-in` | 3 | 51 | 3 / 0 |
| `lateral-prescribed` | 5 | 85 | 5 / 2 |
| `lateral-count-exceeds-remaining` | 5 | 85 | 5 / 2 |
| `diversion-0` | 7 | 119 | 7 / 0 |
| `diversion--1` | 7 | 119 | 7 / 0 |
| `area-free-nonlinear` | 3 | 147 | 3 / 1 |
| `area-free-branches` | 8 | 392 | 8 / 8 |
| `isa-cross-boundary-inflow` | 6 | 126 | 6 / 2 |
| `area-free-reservoir` | 0 | 0 | Held as a possible repeat |

The retained reservoir outlet contributes 49 earlier ordinates only.
No additional native run was inferred from the three proxy series.
No change to goldens, tolerances, engine defaults or scientific acceptance
follows from these observations. The #26 controls remain deferred.
