# Native CMD qualification of 12 authored transfer networks

Twelve RORB CMD 6.44 processes ran serially on 30 December 2026. Each used a fresh directory and the original frozen CATG, STM and PAR bytes. All 12 exited successfully, produced a complete 6.44 report, and preserved the input hashes. The per-series comparison covers **54 series and 1,294 ordinates**, including 24 calculated print series and 30 transfer or storage diagnostics. All 54 native ordinate token vectors match the previously retained donor vectors exactly under the bound site and clock.

## Numerical results

| Measure | python-cmd / cmd-6.44 | python / engineering-v1 |
| --- | ---: | ---: |
| Full series within printed ordinate rounding bounds | 54/54 | 17/54 |
| Physical trapezoidal volume within propagated ordinate rounding bounds | 54/54 | 17/54 |
| First peak index matches printed native series | 54/54 | 54/54 |
| Native reported peak magnitude and time scalar checks | 54/54 and 54/54 | 26/54 and 54/54 |
| Native reported inclusive volume scalar check | 54/54 | 45/54 |
| Largest absolute ordinate error | 0.00004983 m³/s | 0.05047 m³/s |
| Largest peak-normalised ordinate error | 0.01114% | 0.82671% |
| Largest RMS ordinate error | 0.00003327 m³/s | 0.01902 m³/s |
| Largest peak-normalised RMS ordinate error | 0.00609% | 0.29776% |
| Largest absolute peak error | 0.00004868 m³/s | 0.04257 m³/s |
| Largest absolute relative peak error | 0.00615% | 0.82671% |
| Largest absolute physical volume error | 0.54098 m³ | 421.96195 m³ |
| Largest absolute relative physical volume error | 0.00327% | 0.46480% |

Absolute and percentage maxima can come from different series. The JSON gives signed relative peak and volume differences, separately defined reported and physically integrated volumes, first peak indices and times, source bindings, executable and input/report digests, and per-series verdicts. Percentage metrics use CMD peak or volume as the corresponding denominator. A zero reference denominator yields a null percentage.

The tested reports use one-based increments with raw times one increment ahead of the physical clock. The comparison checks the complete reported increment count, report labels and printed control/reach order before comparing ordinates. The reported volume is consistent with inclusive sample sums in all 54 series. Eight series distinguish that convention from simple trapezoidal integration at the reported precision. The two branch-storage flow diagnostics are included. The reports used here do not establish storage state or a full native continuity balance. Independent-engine rounding discrepancies describe differences at CMD precision. The synthetic cohort does not establish an engineering accuracy threshold, broader applicability or scientific acceptance.

## Provenance and scope

- Writer revision `33a719463666e72573a94ed2895340f1007dbe49`, donor fixture revision `4ba15ad53a242f31cd04372263d955354389e2f1`, stage manifest SHA-256 `bf2c19568fe75d3bea02c28ef1b685613b6761c249363dd19f85492fad9b28db`.
- CMD executable SHA-256 `10999ca29f9516c6a7abd26df37cafd433a1cd4ae70d7ac61aa7213845c5ab6f`, matching the retained CMD 6.44 identity. Frozen run plan SHA-256 `19882c73303e5d170e00b4508ed8eb2d0b5f12b3ace2da98c2bb36a28159fe3b`.
- Offline engine source revision `9af268f74eddce1999255541de8fb3496c5455ed`, Windows CPython 3.11.16, ryan-core 26.12.29.29. The independent CPython 3.14.6 cross-check reproduced all Q hashes and verdicts. The supplemental inclusive grid sums differed by at most 1.17 × 10⁻¹⁰ m³.
- Both fresh Python runs matched their earlier ENG6 full-precision hashes for 54/54 python-cmd and 50/54 python series. The four independent-engine hash differences also appear under local Python 3.14.6. These occur at the diversion--1 outlet and the isa-cross-boundary-inflow dummy gauge and reaches 2 and 3 downstream. Against the earlier ENG6 summary the largest changes in maximum absolute error and integrated volume are below 6e-17 m³/s and 6e-11 m³ respectively. Those bounds describe changes in summary metrics, not pointwise differences between full-precision series. The cause of the hash differences is unverified.
- The area-free reservoir was held as a potential repeat because its CATG and STM match the retained donor and original PAR provenance remains incomplete. The existing reservoir evidence covers one outlet series. No wet gauge station cases were attempted because matched station PAR and STM settings were unavailable.

[Machine-readable CMD comparison](cmd-series-comparison.json) · [Prior ENG6 comparison](https://github.com/Chain-Frost/pyrorb/blob/9af268f74eddce1999255541de8fb3496c5455ed/docs/work/2026-12-27-eng6-transfer-qualification.md) · [Run scope and handoff](https://github.com/Chain-Frost/pyrorb/issues/451#issuecomment-8157521413)
