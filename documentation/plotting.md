# Catchment figures

Inspect a typed model without writing a CATG, or inspect legacy GIS features before calling `connect()`. See [network diagnostics](network.md) for units, validity and membership rules.

```python
from pyromb.network import inspect_features
from pyromb.plotting import plot_geometry, plot_schematic, plot_operations

draft = inspect_features(confluences, basins, reaches, tolerance=0.05)
plot_geometry(draft).savefig("snapping.png", dpi=240)

# model is a CatgModel. The last view validates the ordered controls.
plot_geometry(model, colour_by="impervious_fraction", show_details=True).savefig("areas.svg")
plot_schematic(model, show_ordinals=True).savefig("network.pdf")
plot_operations(model).savefig("operations.svg")
```

The library returns standalone Matplotlib figures. Choose fresh paths because savefig overwrites existing files. Supply a Matplotlib axis with `ax=` or set figure size in inches with `figsize=(12, 8)`. The library never opens a window. The interactive example separately calls show.

## Choosing a view

- Geometry preserves supplied vertices with equal axis scales. Editor coordinates are drawing units. For optional polygons pass `polygons={"source-id": [(x, y), ...]}` with one exterior ring per subarea in the same coordinates. Basin objects alone do not retain boundary rings.
- Reach arrows show resolved flow direction. Unresolved lines keep their original order without arrows. Red marks identify errors, orange marks warnings. Snapping gaps include candidate distances and tolerance. Review the textual diagnostics for errors without a spatial location.
- The schematic uses downstream depth and stable IDs, including separate links for parallel branches. It requires resolved acyclic links. Layout distances have no hydraulic meaning. Native reach numbers are routed ordinals and exclude translations.
- Operation boxes show sequence, control code and stack depth after execution. The lines follow running, saved and recovered dependencies. For headless files this view requires no node coordinates.
- Use `show_node_labels`, `show_reach_labels`, `show_flow_direction`, `show_controls`, `show_diagnostics` and `legend` to reduce clutter. Label offsets minimise overlap but crowded drawings may need a larger figure. Pass the typed model directly to retain controls and native ordinals.
- Colour choices include `reach_type`, `length_km`, `slope_m_per_m`, `interstation_area`, `area_km2`, `impervious_fraction` and `contributing_area_km2`. Interstation colouring requires validated membership. Use `plot_incidence(matrix)` for either dense array from `Catchment.connect()`.
- Storage, weir and pipe symbols identify structure classes. Transfer symbols indicate inward, outward or effluent roles. They do not describe outlet dimensions or diverted volumes.

## Existing files

The optional PyRORB reader supplies a JSON-compatible `catg-network/1` document. Neither package installs the other. The same document can be transferred via JSON when using separate environments.

```python
from pathlib import Path
from pyrorb.catg_network import inspect_network

view = inspect_network(Path("original.catg"))
for note in view["diagnostics"]:
    print(note)
if view["status"] == "parsed":
    plot_operations(view).savefig("controls.svg")
    if view["nodes"]:
        plot_geometry(view).savefig("drawing.svg")
```

Unbound drawings retain their editor order. They provide no basis for assigning runoff by row number. The reader identifies source lines with one-based numbers. A diagram does not qualify routing or native editor behaviour.
