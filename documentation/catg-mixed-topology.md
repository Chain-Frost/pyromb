# Mixed CATG topology composition

Use the [typed model](catg_authoring.md) to declare the order of operations.
Preview each source, reach and output binding before writing the CATG.

- For a [storage](storage_authoring.md) with prescribed inflow, keep the directed storage endpoints distinct from the node receiving the transfer. Retain the prescribed input file with the export.
- For a [distributed transfer](catg-transfers.md) crossing a station boundary, check the affected reach IDs in computational order. Include diagnostic reaches in that population and verify [interstation membership](catg_gauges_subareas.md).
- For a prescribed-only reservoir without contributing area, use the compact headless GE 002 profile. Do not add fictitious subareas or rainfall.

Graphical storage and [graphical transfers](transfer-graphics-contract.md)
have separate profile requirements. The writer rejects a drawing with
both sections populated. A successful headless export cannot establish
support for that combination in the graphical editor.

See the [fixture instructions and historical results](development/topology-history.md)
for the offline comparisons and their limits.
