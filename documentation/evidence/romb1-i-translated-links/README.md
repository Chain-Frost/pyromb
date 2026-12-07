# ROMB1-I translated-link native editor acceptance

On 7 December 2026, both authored translated-link CATGs opened in RORBwin GE
6.52 on the Windows 10 VM. Each saved as annotated GE 6.52 T F, reopened from
its saved path, and produced a byte-identical second save. The native checks
covered the single-source serial model with one interior translated link.

## Revisions and input freeze

- Writer [coordinator PR #30](https://github.com/Chain-Frost/pyromb/pull/30)
  at `bf5c4baea6b568240d0fd4c2a4a1d84d55cf2be3`, tree
  `4355cab2b045f3b9420233ce9033ac43000afa9c`. The coordinator froze this
  checkpoint for bounded native qualification.
  [Checkpoint decision](https://github.com/Chain-Frost/pyromb/issues/18#issuecomment-7468008323)
- Translation implementation [PR #24](https://github.com/Chain-Frost/pyromb/pull/24)
  at `754a1cd744eb44142d7c2253cc4f7cff62964903`, tree
  `bb49a6b90d884f9d2d06295a593a67069eb1ebe1`.
- Generation ran on Windows 10 build 19045 with CPython 3.14.6, using
  `tests/test_catg_reaches.py::graphical_translation(code, shift=-2)` for 8 and 18.
  All 46 reach tests passed locally. Exact-checkpoint CI passed 368 source,
  368 isolated-wheel and 151 pinned-reader/consumer tests.
  [CI 47722718972](https://github.com/Chain-Frost/pyromb/actions/runs/47722718972)
- [Editor freeze manifest](freeze.json) SHA-256
  `2c56a9de7d831c40da67150fe01de16145e1c2145aae5a94b6821bf732b8e514`.
  Both CATGs and the STM used to enter the editor were rehashed on the VM
  before opening and after the round trips. RORBwin.exe on the VM matched
  `0ca65bcef548f26a5f9bceda6c99ed4f545a9498b61c93aa59a00400732d1aea`
  (10,923,068 bytes). The retained host CMD 6.44 identity is
  `10999ca29f9516c6a7abd26df37cafd433a1cd4ae70d7ac61aa7213845c5ab6f`
  (9,778,880 bytes). No solver launched.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| [Code 8 authored](code8.catg) | 1,889 | `17b633269935bd9f86bdeebbcbc3aeed5ded1563bcbb6e0e882a61073d4af233` |
| [Code 8 native save](code8-native.catg), also the reopened second save | 3,654 | `4ccd095b7a1191f99ba4269926c2c5f63efeab603ebff1cb149808f986d4e803` |
| [Code 18 authored](code18.catg) | 1,890 | `a9e028a9392d48c81ca72ce142c34ff433be7fa8c555444ead5db31fee9101d2` |
| [Code 18 native save](code18-native.catg), also the reopened second save | 3,655 | `0eb2481413e067417d7d99952db931f59cb2d2954c3799b7f9fa7b949a6ae5f4` |

The originals, first saves and second saves were compared from the captured
bytes. Each second save is retained locally. The first automated attempt
encountered the startup splash before either original was opened. A later
automation interruption at the code 8 reopen file dialog was resolved in the
same editor session. The first native save and both interruptions were retained.

## Verified fields

| Field | Code 8 | Code 18 |
| --- | --- | --- |
| Drawing link and endpoints | R2, B → C, ordinals 2 → 3 | R2, B → C, ordinals 2 → 3 |
| Graphical shift and computational shift operand | −2 increments | −2 increments |
| Reach print flag | 0 | 1 |
| Inactive reach type, length and slope | 2, 2.100 km, 0.150% | 2, 2.100 km, 0.150% |
| Mixed header and computational control order | 0 and 1 → 8 → 5 → 5 → 7 | 0 and 1 → 18 → 5 → 5 → 7 |
| Routed reaches | R1, R3, R4 | R1, R3, R4 |

R2 appears only as the translated drawing link and replacement computational
control. Neither save adds a routed R2 or an ordinary intermediate print.
Code 18 requests the paired taps. The authored mapping binds After to C and
Before to B. Both saves retain all node labels A–E and reach labels R1–R4.
The outlet at E keeps its graphical print flag 70 and computational code 7,
but the editor clears the computational label `Outlet` in both saves.
The title and graphical title comment both retain `Synthetic mixed reach witness`.
This composition changes only the graphical title comment in the authored
variants relative to standalone #24, which used the literal `C REACH`.

## Remaining limits

The pinned PyRORB consumer `32f97b36962e9e739c6bbe3f1013079b7d8448da` refuses
the GE 6.45 originals at the signed `-2` graphical field and the GE 6.52
saves at its mixed-mode qualification boundary.
[PyRORB #436](https://github.com/Chain-Frost/pyrorb/issues/436)

The ordinary editor qualification and the 345-ordinate CMD 6.44 receipt at
`79181af51ecb7348e7d1377f0da5f16fbc0f446f` were reused. The bounded editor
receipt covers the two negative-shift variants, and mixed-engine numerical
parity remains open.
[Prior CMD and editor qualification](../../romb1-i-native-reaches.md)
