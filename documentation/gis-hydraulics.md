# Hydraulic controls in GIS

Use a `storage` or `transfer` row in the ordered controls table to bind a
hydraulic operation. Set `ref_id` to a unique hydraulic identifier and
`station` to the native record label. Set `node_id` to the physical control
location. Keep unused fields null.

The optional structures and curves tables reference the control's `ref_id`.
Within each `ref_id` and `role`, number rows with `child_seq` starting at 1
without gaps. These numbers determine the order of operands regardless of
table row order. Set only fields applicable to the chosen role.

## Storage

Use code 6 or 16. When the storage defines a directed edge, set `outlet_id`
to its distinct downstream **node ID**. A directed edge is required for
graphical storage and occupies the single downstream connection from the
inlet node.

| `method` | Control fields | Child rows |
| --- | --- | --- |
| `parametric` | `ks` in the native hours-based convention and dimensionless `ms` | |
| `table` | | Curve role `sq` with `x` in m³ and `y` in m³/s |
| `weir` | Shared `weir_coef` | Structure role `weir` with `crest_m` and `length_m` in metres, lowest crest first |
| `combined` | Shared `weir_coef`, `entr_loss`, and `bend_loss` | Weir rows and structure role `pipe` with `length_m`, `invert_m`, and `diam_m` in metres, `slope_pct` in percent, and integer `pipe_count`. Put the lowest invert first. |

Weir and combined storage require an elevation-storage relationship and a
common vertical `datum`. For `hs_method=table`, supply curve role `hs` with
`x` as elevation in metres and `y` as signed storage in m³. For
`hs_method=formula`, set `hs_a`, `hs_b`, and `hs_h0` for
S = a(H − H0)ᵇ, in metres and m³. Where supported, omit `init_kind` and
`init_value` to use the native default. To specify the initial state, set
`init_kind` to `drawdown` with positive volume in m³ or `elevation` with
positive elevation in metres, and supply `init_value`. The typed CATG model
checks outlet, curve and initial-state compatibility.

## Transfer

Use code 9 or 19. Set integer `direction` to 1 for an inflow, 0 for a
withdrawal, or −1 for an effluent-first diversion.

| `method` | Control fields and child rows |
| --- | --- |
| `formula` | Native coefficients `a`, `b`, `c`, and `d`. The first two are in m³/s, `c` is in compatible units, and `d` is dimensionless. |
| `table` | Curve role `qd`. Set `x` to incoming discharge and `y` to the requested transfer magnitude, both in m³/s. |
| `prescribed` | Explicit sibling STM basename `stm_file`, exact lowercase SHA-256 `stm_sha`, 1-based `series_ord`, and inclusive zero-based `start_inc` and `finish_inc`. The binder verifies the original file digest. The author supplies its series metadata. |
| `stored` | Set `store_id` to the existing native series ID being recovered. |

For concentrated transfers omit `reach_cnt` or set it to zero. For a
distributed transfer set it to a positive native reach count or −1 for all
remaining routed reaches. Provide the exact effective population as
`distrib` structure rows with `reach_id` in route order.

For a headless diversion, supply distinct `main` and `effluent` structure
rows with `reach_id` in each route's order, an explicit `rejoin_id` node on
the transfer control, and a positive `store_id`. The ordered operation
schedule must independently describe the split, routing, recovery and rejoin.

For supported GE 6.52 T/F graphical transfers, provide `draw_ord`, the
external endpoint `ext_x` and `ext_y`, and the intermediate point `mid_x`
and `mid_y`. Use the node drawing coordinate frame. The CATG compiler
validates the prescribed and formula arrangements and applies the existing
profile limits.
