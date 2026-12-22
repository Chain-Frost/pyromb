# Inspecting catchment connectivity

Use `pyromb.network` to inspect GIS features before construction, or a
`Catchment` or typed `CatgModel` before export.

```python
from pathlib import Path
from pyromb.network import inspect_features, inspect_network

# The same feature lists used by Catchment. Distances are in metres.
draft = inspect_features(confluences, basins, reaches, tolerance=0.05,
                         short_reach=1.0)
for issue in draft.diagnostics:
    print(issue.severity, issue.code, issue.message, issue.node_ids, issue.reach_ids)

network = inspect_network(model)
Path("connectivity.csv").write_text(network.to_csv(), encoding="utf-8")
Path("inspection.json").write_text(network.to_json(), encoding="utf-8")
if not any(d.severity == "error" for d in network.diagnostics):
    outlet = next(n.identifier for n in network.nodes if n.outlet)
    print(network.contributing_area_km2(outlet), network.impervious_fraction(outlet))
    print(network.longest_path_km(outlet), network.cumulative_length_km(outlet))
```

## Interpreting an inspection

- Supply legacy inputs in Builder units of projected metres, km² and m/m.
  Optional `declared_lengths_m` maps reach IDs to independent lengths.
  Differences larger than `length_tolerance_m` generate warnings. No slope,
  length, connectivity or vertex is corrected. Crossing warnings identify
  proper interior segment intersections only. A crossing need not be a junction.
- For a valid tree the existing Catchment topology check orients reaches.
  A reversed line is copied in flow order. Original features and incidence
  matrices remain untouched. Continue to use `Catchment.connect()` for dense
  matrices. If the tree is rejected, the schedule has blank endpoints and
  keeps drawable linework in digitised order. Use the findings for unresolved
  components. For snapping errors the first point is the endpoint and
  subsequent points are nearest or ambiguous candidate locations.
- Typed model XYs are drawing coordinates. Their spacing never determines
  length, slope or connections. The review checks physical references,
  directed cycles and reachability, then includes the first strict preview
  failure. The writer remains authoritative. Unsupported controls and errors
  block physical membership queries. Warnings and information do not.
- `connected_components()` and `find_cycles()` describe resolved links only.
  Cycles are grouped by strongly connected component. For rejected legacy
  trees use `legacy_cycle` and `disconnected` findings instead. Typed
  diversions can split and rejoin. `paths_to_outlet(node_id)` yields distinct
  tuples of links even when parallel branches have identical node sequences.
- `upstream_nodes` and `downstream_nodes` exclude the query node.
  `upstream_reaches` excludes storage links. `upstream_storages` uses control
  order. `contributing_subareas` includes the local source. Sources and
  reaches count once at rejoins. The area represents physical membership,
  not routed discharge or a flow fraction. Impervious fraction is area
  weighted and undefined for zero area. Longest and cumulative lengths
  consider upstream physical reaches only, with no distance added for storage.
  `interstation_areas` comes directly from a successful typed preview.
- JSON preserves decimal fields as strings. This is a diagnostic snapshot,
  separate from the PyRORB reader interchange. A clear inspection is not
  evidence of native execution or numerical agreement.
