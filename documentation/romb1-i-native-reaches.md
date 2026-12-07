# ROMB1-I native reach qualification

Tested PyRomb PR [#24](https://github.com/Chain-Frost/pyromb/pull/24) at
`1c2602033a370780967d62e1b3a51f9112018ec8`, tree
`5ce727e75c262ee6a8c228f5298e3776676629b7`, on foundation
`f529a8fa5a0fa1ffdae7ea758090deee3a23f165`. The canonical PyRORB
consumer was `32f97b36962e9e739c6bbe3f1013079b7d8448da`, tree
`c509f6a4d1a93bd6bd45c4f596455054d931ff77`. [Existing software receipt](https://github.com/Chain-Frost/pyromb/issues/9#issuecomment-7458689585)

## One CMD 6.44 run

The input came from `tests/test_catg_reaches.py::mixed()` and the exact
`PAR` and `STM` constants in `tests/test_catg_reach_consumer.py`.
The pre-execution freeze bound the effective inputs and selected
executables to the exact authored bytes. Windows 10 build 19045 and
CPython 3.14.6 were used for preparation and readback.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Freeze manifest | 10,521 | `8638e5514732ab030f990051fc35bd639c40f2b3cf63e9ee4d6e7ea9b29c5745` |
| GE 002 CMD CATG | 377 | `e3f79214c8f62324843427e067f92601fdbecb93c11c2f78f3a481e6d98eb17a` |
| PAR | 151 | `d662508a8a80c220c6621c562eb1016e8eac6c6ac7c33117ff98b8c3e029452c` |
| STM | 99 | `c0df83141d8b9c1f591441e2b01c05e4a54e5c75d724672ba91ac3e584579701` |
| Installed RORB_CMD.exe | 9,778,880 | `10999ca29f9516c6a7abd26df37cafd433a1cd4ae70d7ac61aa7213845c5ab6f` |
| CMD report | 10,381 | `b082d6d9d5f90737c170974f71b89d5ce18a703be70b376944629dc7aa230598` |
| CMD log | 4 | `92213166b606712b238db29140eaaac87be277b693b020226bd5bc78478838d5` |
| [Hydrograph CSV](romb1-i-mixed-cmd.csv) | 3,447 | `254ed09c0b22d17438cdeafdd17aec186cc415462f8b3c7040194efdc232dc84` |
| Canonical readback and bindings | | `fd55a81f19f34ae0236b0c73133cd73c0a1ec4bdb446a496e149d7c97718ea33` |
| PyRORB refusal receipt | 1,746 | `ede62747c2c954781b3c1e5350a324969217490ab8dfdd57f1505fc6b0223f1d` |

CMD read the relative CATG/STM references and completed with exit code 0.
The report identifies CMD 6.44 and confirms DESIGN, lumped kc 2.5, m 0.8,
constant IL 0 mm and CL 0 mm/h, one ISA and one burst, and a pervious 2 km²
source. It reports 0.25 h increments, 68 calculation increments and 20 mm
rainfall and excess in four steps of 2/6/9/3 mm. Input and executable hashes
were checked again after execution.

The mixed header is 0. The native report gives lengths 1.7, 2.1, 2.4
and 4.2 km for natural, unlined, lined and drowned reaches, respectively.
Active slopes are 0.150% and 0.100%. The drowned reach retains its 4.2 km
physical length and has zero relative delay. Catchment average distance is
10.40 km. Code 8 moves the hydrograph +2 increments towards the end
of the series at node `b` before the unlined reach. Code 18 moves it back
by −2 increments at node `c` before the lined reach.

The canonical reader bound the full report, including 69 rows × 5 columns.
The CSV retains the one-based native table increment and time
(0.25–17.25 h) and the elapsed axis (0–17 h). CMD's reported peak times
use the elapsed axis.

| Native site | Authored identity | Peak from printed Q (m³/s) | Reported peak time (h) | Trapezoidal volume from printed Q (m³) | Reported inclusive volume (m³) |
| --- | --- | ---: | ---: | ---: | ---: |
| Hyd001 Before shift | `print_1`, node `c`, control 4 | 13.6458 | 1.50 | 39,973.05 | `4.00E+04` |
| Hyd002 Translation 2 After | `code18:5:translation_after_flow`, node `c` | 13.6458 | 1.00 | 39,973.05 | `4.00E+04` |
| Hyd003 Translation 2 Before | `code18:5:translation_before_flow`, node `c` | 13.6458 | 1.50 | 39,973.05 | `4.00E+04` |
| Hyd004 After shift | `print_2`, node `c`, control 6 | 13.6458 | 1.00 | 39,973.05 | `4.00E+04` |
| Hyd005 Outlet | `print_3`, node `e`, control 9 | 11.9856 | 1.00 | 39,969.27 | `4.00E+04` |

At native printed precision, Hyd002 equals Hyd004 and Hyd003 equals
Hyd001 over the full series. Hyd002 is Hyd003 moved two samples towards the
start, with two trailing zeros. The frozen PyRORB `python-cmd/cmd-6.44`
source runtime returned `unsupported_feature` with
`cmd_translation_reach_type`. This receipt qualifies native execution and
the recorded native output identities. Cross-engine numerical parity
remains unassessed for this combined profile. The earlier
[five ordinary reach experiments](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/work/2026-12-04-pyr4-b-ordinary-reaches.md)
and [33 translation experiments](https://github.com/Chain-Frost/pyrorb/blob/32f97b36962e9e739c6bbe3f1013079b7d8448da/docs/work/2026-12-04-issue342-hydrograph-translation.md)
supply the existing component evidence.

## RORB GE 6.52 open, save and reopen

The editor ran on a separate hidden desktop on the Windows 10 host because
the guest had a separate RORBwin session. The installed executable matched
`0ca65bcef548f26a5f9bceda6c99ed4f545a9498b61c93aa59a00400732d1aea`
(10,923,068 bytes), and the editor identified itself as RORB GE 6.52.
The ordinary input was exactly
`mixed(CatgProfile.GE_645, translation=False)`. The run specification
referenced the frozen STM to enter the graphical editor. RORBwin was used
for editing and saving only.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Authored GE 6.45 input | 1,875 | `1a2d391bd5e1e62e59442dc2385ba1f0f431d91580b9362e8baf9ccf9b310624` |
| Native ordinary save and reopened translation base | 3,770 | `54cad1d8ccc99afe7bd9462a2da9bb1dabcf7281e7921e34e714f492cb7c262f` |
| Code 8 native save and reopen | 3,654 | `4a786e2b2c6018bb0eb7d435043acf9223674f8e093a8006bbfb7f7f6ffe718c` |
| Code 18 native save and reopen | 3,655 | `9bbf3c766795bd743638506ab6b1fa8e2a33a515b95ab1c1c537fa49ecc16961` |

The original GE 6.45 input hash was unchanged after editing. GE rewrote the
save as annotated 6.52 with mixed header 0. Both graphical and computational
records retained reach types 1/2/3/4 and lengths 1.700/2.100/2.400/4.200 km,
and slope operands 0.150% and 0.100% on types 2 and 3. Each reopened reach dialog displayed its type and length
in kilometres. The two active slope fields displayed 0.15000% and 0.10000%.
The 6.52 save retained
the outlet's graphical print flag and its computational code 7. Its
computational label was blank, where the authored file had `Outlet`.
The title was rewritten to `REACH`. Thus the round trip establishes the
reach values and graph admission and records two metadata losses.

### Translation witness

Starting from the reopened ordinary save, the editor replaced routing on
the existing R2 link from B to C with a shift of −2 calculation increments.
Only R2 was edited. The pre-edit manifest SHA-256 was
e5a7e6d5c4312d18cfb50bfc35b3f4aa600dfb5eab839a860bc99c860d823ba4.
The editor disables its reach-type, length and slope
controls when translation is checked. The saved R2 record retains `2` (reach
type), `2.100` km and `0.150`% as inactive fields. Reopened translation
dialogs show default values in those disabled controls and retain the
selected −2 and print setting.

| R2 editor state | Signed shift field (seventh token from end) | Reach print field (fifth token from end) | Computational record at R2 |
| --- | ---: | ---: | --- |
| Ordinary, print off | 0 | 0 | `5, 2, 2.100, .150, -99` (with native annotation) |
| Translation, print off | −2 | 0 | `8, -2, -99` |
| Translation, Print U/S and D/S on | −2 | 1 | `18, -2, -99` |

In both translation saves the record occupies the former R2 position between
the R1 source/routing control and R3 routing. There is no additional routed
R2 record and there are no additional node print records. Code 18 requests
the paired taps. The separate 6.44 CMD report above verifies native table
order as After then Before. The 6.52 editor witness verifies how the pair
is requested and persisted.

An initial attempt to enter the shift using a direct text-field update
produced a save byte-identical to the ordinary baseline. Its reopened
dialog showed translation off. The retained successful witnesses use input
handled by the editor's integer control, followed by verification of the
saved record and the reopened dialog.

## Coordination

- ROMB1-C can use the native signed R2 field and computational replacement
  when designing the graphical translation binding. The existing headless
  witness inserts independent operations and has a different topology
  contract.
- ROMB1-D can use the native reach print field and paired code 18 identity
  alongside the ordinary outlet label loss. Keep the paired translation
  taps tied to the control and physical link.
- ROMB1-G and the canonical reader owner can review the 6.52 mixed envelope,
  annotations and reach records together. The pinned reader currently refuses
  all three native saves at the 6.52 mixed-profile boundary. The authored
  6.45 ordinary file parses. The existing writer and reader restrictions
  continue to apply pending coordinated implementation and qualification.

Raw native files and screenshots are retained locally. This receipt and the
derived hydrograph CSV contain only evidence from the synthetic witnesses.
