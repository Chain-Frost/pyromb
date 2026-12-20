# Bounded RORB GE 6.52 gauge and output-selection observations

The frozen writer was PyRomb [#30](https://github.com/Chain-Frost/pyromb/pull/30)
at `bf5c4baea6b568240d0fd4c2a4a1d84d55cf2be3`, tree
`4355cab2b045f3b9420233ce9033ac43000afa9c`. Its
`scripts/export_gauge_witnesses.py` generated the three GE 6.45 T F inputs
and the pre-launch `editor_manifest.json`. All four frozen files matched
their recorded hashes before and after the campaign.

The Windows 10 QA VM ran RORB GE 6.52. The executable SHA-256 was
`0ca65bcef548f26a5f9bceda6c99ed4f545a9498b61c93aa59a00400732d1aea`.
The existing synthetic STM used to enter the editor had SHA-256
`c0df83141d8b9c1f591441e2b01c05e4a54e5c75d724672ba91ac3e584579701`.
Only editor operations were exercised.

## Native observations

- **Three actual gauges.** The editor wrote flag 71 at drawing nodes U, L
  and O (5, 6 and 7) and three computational 7.1 controls without following
  location records. It retained all drawn reach IDs, endpoints and lengths.
  The native calculation order placed B/C before A, with the corresponding
  area order 5, 7, 3, 11 km². Local reach membership is L = R3/R4,
  U = R1, and O = R2/R5/R6. The native save uses natural reach header 1.
- **Actual to design.** Starting from the native three-actual save, the
  editor emitted dummy 7.2 at L and U with attached names Lower Gauge and
  Upper Gauge, and ordinary 7 with the attached name Outlet. It retained
  drawing nodes, directed reaches and native output order.
- **Mixed FI.** The same two dummy gauges and ordinary outlet were saved
  with FI enabled. The editor preserved node FI and wrote 0.25, 0.10, 0 and
  0 in computational source order B/C/A/J.
- **Raw rainfall excess.** The editor set the source excess flag 1 only
  for A and C. Ordinary print flags at U and O remained 70. Both code 7
  records had blank attached location labels.
- **Unprinted outlet.** The editor cleared the print flag at O and emitted
  only the code 7 at U, with a blank attached location label. O remained
  the physical outlet and R6 still routed into it. The terminal excess
  field at O remained zero in this pervious GE 6.52 T F case.

| Case | Bytes | First native save and identical reopened second save SHA-256 |
| --- | ---: | --- |
| Three actual gauges | 5,513 | `b4683d8d59ded17d651f293bf12f8f6007464abb68cc86ee50e9d85e3baf59f3` |
| Actual to design | 5,669 | `fcbec199879f7cd682c4da0fe798f050bbe8ebc1626cc635119740eafa267095` |
| Mixed FI stations | 5,537 | `75fb5e04f92090bd6af80b169f720deeeb4092d1d2dfbfcaf30c51f01c003707` |
| Raw source selection | 5,381 | `658d71b8d5730d3b7fe197f6deabb3f119515d1729d08e4aec3d5fb830eb3b67` |
| Unprinted outlet | 5,093 | `d25d0eb112d7e4c66ac9cbe510542211b144f0935b40a8ecd0bf49e245b4bb31` |

The first resave appeared empty while the delayed File Saved prompt was
pending. After acknowledgement it contained 5,513 bytes and matched the
first save. Each identical second save is represented by the same bytes
in the table.

The pinned PyRORB reader `32f97b36962e9e739c6bbe3f1013079b7d8448da`
and acceptance-only reader `73728dbc2ec96e5c7d5437018b44ceff8c787142`
both refused the three-actual file at 7.1 and both dummy-gauge files at
7.2. Both refused the raw-source and unprinted-outlet files at the blank
attached ordinary-print location. The narrower single terminal test on
the alternate reader remains a separate profile. Native editor success
therefore leaves these source-admission gates and numerical acceptance open.
