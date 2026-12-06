# Shared GE formatting contract (#16)

This is the first, bounded ROMB1-G implementation slice. It does not qualify the native editor or claim full annotated-profile authoring. The sole existing writer remains `pyromb.models.rorb`; `pyromb.models.ge_format` supplies checked formatting and profile primitives. B owns the typed model, stable physical IDs, native ordinal allocation and computational dispatch. Family owners supply typed flags and payloads rather than another renderer.

| Profile | Bounded background record | Bounded reach midpoint count | Binding requirement |
| --- | --- | ---: | --- |
| 002 | T F (or existing empty scaffold) | 1 | Existing ordered legacy contract |
| 6.45/T F | T F | 1 | Existing fixed-width explicit/implicit ordinary records |
| 6.45/F F | F F | 2 | Annotated implicit-mode controls, blank reach name in admitted reader profile |
| 6.52/T F | T F | 1 | Annotated implicit-mode controls, attached physical print labels and explicit terminal/excess flags |
| 6.52/T T | T T plus absolute-drive WMF reference | 5 | Annotated implicit-mode controls, blank reach names in admitted reader profile |

Evidence: frozen ordered writer `ecd5caa45e5c9204233d9a793e4cae9656bbe778`, existing formatting.json and the public native 6.45 fixture in PyRORB; canonical reader `Chain-Frost/pyrorb@32f97b36962e9e739c6bbe3f1013079b7d8448da` (`rorb_codec.py`, `tests/test_ge_652_profile.py`); original-profile work records 2026-12-02 and 2026-12-06. R1 manual §§6.1, 6.6 and 6.8.1 describes editor roles, up to 200 reach midpoints, up to 50 comments of 256 characters per node/reach, reach/print labels shorter than 29 characters and WMF background display/save settings. These UI limits do not establish the later fixed-record widths, counted comment layout or asset portability. The bounded continuation counts above reflect reader/evidence constraints, not native maxima.

## Profile API

The single `CatgProfile` enum is defined in `pyromb.models.ge_format` and re-exported by `pyromb.models.catg`. Existing `GE_002` and `GE_645` values are unchanged. `GE_645_FF`, `GE_652_TF` and `GE_652_TT` represent explicit bounded variants; the typed model and public ordered renderer refuse these until matching annotated computational bindings are implemented. No inferred profile upgrades.

## Policy

Existing node/reach fields use `formatting.json` widths (name payload 2 and 8 ASCII characters respectively). A separator is reserved for every field, and rendered length must match the schema. No silent truncation, overflow, controls, Unicode replacement or display-name collision. Decimal physical fields reject loss of precision, independently of Decimal context; legacy GIS floats retain their historical formatting precision. Native node/reach ordinals and their downstream/endpoint references are checked before normalization. General title and record text must be printable ASCII. Drawing normalization is independent of physical area, slope and length; includes all supplied drawing coordinates, preserves aspect by default, handles coincident/straight and very large finite extents. The historical GIS independent-axis output is retained where necessary to preserve existing valid bytes.

The optional 6.52 T T reference is strictly a caller-supplied, opaque absolute Windows drive WMF string. No filesystem resolution, copying, native display or portable relative asset semantics are established. Reject traversal, UNC, drive-relative, alternate stream, device names and record delimiters. Do not infer background flags from asset existence. GE 6.49 and other flags remain unsupported. Counted comments remain zero until native record evidence is obtained; all ten public retained regression CATG objects were checked for counted comment sections and none has a nonzero count. Title and attached physical print labels are distinct records, not interchangeable comments. `attached_print_record(label)` supports the observed `C <physical location>` immediately after a node; a low-level node row may explicitly supply `physical_print_label` with native ordinary print flag 70. D/B own the association with control 7 and its other variants; the graphical serializer never infers this association.

## Native witness and acceptance requirements

Reuse retained native and canonical reader evidence; do not republish private inputs. On a legitimate local Windows installation, freeze a minimal authored ordinary tree for each supported profile, including a straight and bent reach where supported, distinct physical IDs/display names/print labels, and an optional harmless WMF with explicit reference. Retain input hashes, executable/version hashes, screen or structured open/save/reopen evidence, original and saved bytes, diagnostics, and a semantic comparison of physical graph/source/reach/print bindings, areas, lengths, slopes, drawing coordinates and ordered operations. R1 §6.1 warns native editor save may reorder computational data; report that and require explicit remapping rather than interpreting it as byte-equivalence. Use only a separate scratch copy, no hosted native execution. Do not call a reader-only pass native display qualification.

## Provisional B–F composition

The qualified G topic `8f08bf5cfe192ff4114063b5906fe03c353428bc` is retained as a parent. This reconciliation consumes corrected B/C/D/E/F composition `32d08abfe3ccc8ad6a6e428f6ca097a2ade6f727` (#25; CI 47689045499). Preserve its typed dispatch (including I-01/I-02 payload-exclusivity corrections), reach types/active native percent slopes, explicit reach header and impervious table, output identities, area-free compact header, and historical legacy reach termination safeguards. Only the existing graphical formatter and duplicate graphical guards are reconciled; no family feature is promoted to graphical acceptance merely by composing. Independent I-03 mixed actual-gauge compatibility remains open. Coordinator integration still requires review and qualification; no upstream or release action.
