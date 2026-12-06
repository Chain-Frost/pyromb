# ROMB1-E RORB GE 6.52 storage record acquisition

The eleven witness CATGs are native editor saves of public synthetic models. They cover all ten applicable discharge and elevation?storage flag pairs and one branched two-storage layout. The two ordinary CATGs are the input geometry seeds. All originals and reopen/resave copies were acquired on the Windows 10 QA guest from the installed RORBwin 6.52 executable, SHA-256 `0ca65bcef548f26a5f9bceda6c99ed4f545a9498b61c93aa59a00400732d1aea`. Native editor startup and file paths were confined to the task directory on the guest. The archived CATGs contain synthetic model data and no guest paths.

The acquisition reused the public ROMB1-F ordinary GE 6.45 profile as single-storage starting geometry. That input was SHA-256 `06ce61a79f3873cf02a826f819b37204242ab6a333765c7e2af74dede85abbc`. The separate branched geometry was generated through the existing ordered PyRomb writer, with B entering the join from a separate reach. Its input was SHA-256 `f03365ece728ca89103ca2dfaf5bffd9a6cef26cc92178970a8e5e656a704b47`. Placeholder reaches were removed in the editor before creating storage edges. Geometry and lengths are intentionally synthetic. The typed storage parameters came from the frozen ROMB1-E export at `994608b1d8d3e4159258f533f358d5ff83429134` and the subsequently published editor operand cases at `75058dd4f3a4b2dbb53e27816c6c549776ae4e2b`.

## Captured files

Every original and reopen/resave pair had the same SHA-256. The archived copy is the first native save. The flags column gives the discharge and H?S selectors. Reader results refer to the separate annotation-trimmed computational derivative described below.

| Witness | Discharge / H?S flags | Computational derivative | Original and reopen/resave SHA-256 |
| --- | --- | --- | --- |
| [parametric](parametric-native.catg) | 0 / 0 | active values matched | `7ffa2bc66c6e08cb9d41df8f2de5df8d778df79851c0676ad94ce755b1b7efc8` |
| [tabulated](tabulated-native.catg) | 1 / 0 | active values matched | `a10375840faed1952da455991bb0684756a5acbe2eef681c46bfb94951977e1d` |
| [combined-formula](combined-formula-native.catg) | 2 / 2 | refused | `fac96736e7f2871d73ee33cc16a9f235326d8dcb849dd49a73ba452ea20c9ac8` |
| [combined-table](combined-table-native.catg) | 2 / 1 | refused | `fc46c8391e573026eca87da7ead99ff14c0be043514ac6f430325ff587448ebd` |
| [branched](branched-native.catg) | 0 / 0 and 1 / 0 | active values matched | `b759cfa6094c3d0a66a07f538fdfe78fba225a7f789957af95edb7f59f2bf39d` |
| [parametric-hs-table](parametric-hs-table-native.catg) | 0 / 1 | active values matched | `a3b33560cd1fe960ffda054e539e8e0945a796c478f29a48b8039cf7f7a84a34` |
| [parametric-hs-formula](parametric-hs-formula-native.catg) | 0 / 2 | active values matched | `93733ebf89f6ffde46e70f27de1df02185d84b83a5f06980b4bb788b47712651` |
| [tabulated-hs-table](tabulated-hs-table-native.catg) | 1 / 1 | active values matched | `89296bb86a5fa565d19937bb36fe843380ba355dc078f7e52ba3deb654ad99cf` |
| [tabulated-hs-formula](tabulated-hs-formula-native.catg) | 1 / 2 | active values matched | `b3020b3181a1f50d19356d549dcbb22c372186b2a01bbe8ee3f8777b3605ca9c` |
| [free-weir-hs-table](free-weir-hs-table-native.catg) | 3 / 1 | active values matched | `15785e7767ae79d451bdea009d157ce6a49aa4a3e12b811c8adaf3710dd19f17` |
| [free-weir-hs-formula](free-weir-hs-formula-native.catg) | 3 / 2 | active values matched | `0464103861ed7d4e8eed1d10b28f9736f701e2ea61756966f8c30ea1071e6a6d` |

The tabulated H?S formula witness requested `Table power elevation`. RORB GE wrote `Table power elevatio` in both the graphical and computational labels. The original bytes retain this rewrite. The requested and saved labels are both recorded in the manifest. The active parameters and graph association agreed.

## Record checks

The verification checked each original against its reopened and separately re-saved copy. It kept the original bytes for every case. The single-layout storage edge joins native nodes 2 to 3 between R1 and R3. In the branched layout, storage 1 joins nodes 2 to 3 at control 2 with diagnostics (code 16), and storage 2 joins nodes 3 to 4 at control 6 without diagnostics (code 6). Native reach 2 routes subarea B from node 6 to node 3, before the confluence addition and the second storage. The native control sequence is 1, 16, 3, 1, 4, 6, 5, 7. The annotated control vector and graphical endpoints were checked directly against the saved bytes.

Each storage began with a 125-byte header, excluding CRLF. The observed sequence was the header, declared spillway rows, coefficient and loss row, declared pipe rows, formula and relationship selector row, S–Q continuations when counted, H–S count, and H–S continuations when counted. [The measurement manifest](manifest.json) includes each observed record width and token span. These observations apply to the captured counts and precisions. The editor retained some inactive inputs across relation changes, including earlier formula coefficients, S–Q pairs, and pipe groups. The active selectors and computation determine which fields participate in routing.

RORB GE warned that changing the graph could change calculation order. The saved vector was inspected after the warning was acknowledged. An initial attempt to select the combined discharge option before supplying its H–S relation raised the native missing-relation dialog. The saved formula and table cases were built after setting the applicable H–S relation. The intermediate editor state was discarded and a clean saved base was reopened.

## Canonical reader and delivery

The full CATGs were offered directly to the pinned PyRORB reader at `32f97b36962e9e739c6bbe3f1013079b7d8448da`. Unsupported graphical `#STORAGES` was retained as an explicit result. For diagnosis only, the verifier also offered the unmodified computational body behind a GE 002 header, then tested a separate derivative removing the recognized explanatory suffixes from specific storage operand records. It did not change any original. The other nine computational derivatives reproduce the active typed storage parameters and ordered controls when compared against the recorded native labels. The two combined computational records remain refused even on that derivative. The native editor writes individual spillway rows and a separate coefficient/loss/count record, while the pinned reader expects them together. The verifier independently checked the Decimal operand stream, original control indices and physical graph edges against the exact typed witness inputs.

The current evidence qualifies the observed native editor records. Modern PyRomb storage serialization and integrated reader readback remain pending the agreed G formatter and reader contracts. No new wet calculations were needed for this editor-only acquisition. Reuse the three earlier CMD calculations and their complete 847-ordinate receipt. [CMD receipt](https://github.com/Chain-Frost/pyromb/pull/22#issuecomment-7462625404)
