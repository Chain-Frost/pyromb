# PyRomb documentation

Start with [installation and workflow selection](../README.md). The model
builder prepares inputs. Check the target solver and its supported profile
before committing to a particular combination of controls.

## Build and check a catchment

| Task | Guide |
| --- | --- |
| Edit in QGIS | [Plugin and Processing tools](qgis-interface.md) · [Layer schema and layouts](gis-editing.md) · [Hydraulic tables](gis-hydraulics.md) |
| Work through a GIS example | [Synthetic GeoPackage](gis-example.md) · [Original shapefiles, URBS and WBNM](original-workflow.md) |
| Author in Python | [Typed models and connected catchments](catg_authoring.md) · [Bind projected layers to an explicit draft](catg_gis_preflight.md) |
| Review a model | [Connectivity](network.md) · [Figures](plotting.md) · [Draft changes and assumptions](qgis-interface.md#review-an-authoring-draft) |
| Route a CATG | [Synthetic calibration, holdout and design storm](catg-workflow.md) · [PyRORB CATG inspection](https://github.com/Chain-Frost/pyrorb/blob/main/docs/CATG_NETWORK.md) · [PAR projects](https://github.com/Chain-Frost/pyrorb/blob/main/docs/PAR_PROJECTS.md) |

## Capability matrix

The URBS discrepancy in the table is the historical observation in
[issue #67](https://github.com/Chain-Frost/pyromb/issues/67). The linked guide
explains the corrected basin-index mapping.

| Output | PyRomb authoring and checks | PyRORB interoperability | Native evidence |
| --- | --- | --- | --- |
| RORB CATG | Typed or GIS inputs. Checks depend on profile, topology and operation order. | Reader and routing support vary by [engine](https://github.com/Chain-Frost/pyrorb/blob/main/docs/ENGINES.md). The worked example exercises one synthetic model. | [6.52 editor save and reopen](rorb-native-validation.md#rorbwin-ge-652) and [CMD 6.44 wet-series comparison](cmd-comparison.md) cover bounded synthetic cases. See also [mixed reaches](romb1-i-native-reaches.md) and [earlier storage captures](evidence/romb1-e-storage-ge652/). |
| URBS | Command and catchment text. [Example identifiers disagree](original-workflow.md#urbs). | Outside the RORB workflow. | No solver acceptance claimed. |
| WBNM | Runfile template. Review downstream links, units and defaults and complete the event inputs. | Outside the RORB workflow. | No solver acceptance claimed. |

A successful export checks the writer contract. Reading a file back checks
interchange. Opening it in GE checks the editor for that case. Routing and
scientific validation require separate evidence. Keep referenced assets with
the CATG and retain the original inputs when comparing exports.

## RORB reference

- [GE profiles, flags and field widths](ge-format-contract.md)
- [Reach types and translation](catg-reaches.md)
- [Gauges, outputs and subareas](catg_gauges_subareas.md)
- [Storage and outlet structures](storage_authoring.md)
- [Transfers and diversions](catg-transfers.md) · [Graphical transfer fields](transfer-graphics-contract.md) · [Mixed topology](catg-mixed-topology.md)

[Contributor checks, benchmarks and historical records](development/README.md)
