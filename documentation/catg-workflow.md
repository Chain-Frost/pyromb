# From an authored CATG to a routed design event

The fork wheel includes [the worked example](../examples/catg_workflow.py).
Build or install this fork and add PyRORB in a Python 3.11–3.14 environment.
The example uses the explicit `python-cmd` engine.
All inputs are synthetic. No GIS, native solver, network request or
external project files are needed once the packages are installed.

```sh
python -m pip install pyrorb
python -m pyromb.catg_workflow scratch/catg-demo
```

With Ryan Tools installed, use `ryan-tools guide rorb.author_route_catg`
to inspect inputs, output units and expected peaks offline. The example
requires PyRORB only when imported or run. Base authoring stays independent.

To run the [automated checks](../tests/test_catg_workflow.py) in the
same environment, install pytest and run
`python -m pytest -q tests/test_catg_workflow.py` from the checkout.
The checks cover parameter recovery, the edited hydrograph and refusal
to overwrite an existing directory.

Choose a new destination each time. The script refuses to reuse an existing
directory and leaves any partial results available for diagnosis.

## 1. Construct and edit

The [typed writer](catg_authoring.md) creates `base.catg` with one 2 km²
pervious source, a 3 km natural reach and an outlet print. A separate
`edited.catg` changes the same source to 2.5 km². Stable IDs, drawing
coordinates and the reach stay fixed. For each event PyRORB reads a PAR,
CATG and STM together, checks the CATG bytes and rainfall increments, and
stores the model in a self-contained project JSON.

## 2. Fit and check an unseen storm

Only the base model is used for fitting. Each rainfall value is a depth
over a half-hour interval. The two target hydrographs are synthetic
linear-reservoir controls calculated separately from the search.

| Project | Gross intervals (mm) | Role |
| --- | --- | --- |
| `training.json` | 12, 8 | Compare Kc = 0.5, 0.75 and 1.0 |
| `holdout.json` | 12, 18 | Check only the frozen winner |

For both controls, m = 1, initial loss is 1 mm and continuing loss is
0.1 mm/h. To reproduce the targets, subtract 1.05 mm from the first
interval and 0.05 mm from the second. Each remaining millimetre supplies
2,000 m³ over 1,800 seconds. Set the initial inflow and flow to zero,
apply these two inflows, then append three zero inflows. With storage
time and timestep both 0.5 h, the trapezoidal linear reservoir gives
`Q[i] = (Q[i-1] + I[i-1] + I[i]) / 3`. Round each reported sample to six
decimal places after computing the series.

Inspect `calibration.json` for all three trials. The example requires a
unique minimum root mean square error and all trials to succeed.
`validation.json` binds the holdout to the training report by hash.
Expect Kc = 0.5 and both errors below 0.000001 m³/s. This checks parameter
recovery in an idealised example. Real calibration requires independent
observations, an appropriate event set and engineering review.

## 3. Prepare rainfall and compare the designs

PyRORB reads a fictional BoM-format depth table and an ARR-format point
pattern. The 60-minute, 1% AEP cell contains 42 mm. Pattern 0001 distributes
30% then 70%, yielding 12.6 and 29.4 mm in `base.stm` and `edited.stm`.
These are gross rainfall depths. The example applies no areal reduction,
preburst or climate adjustment. The fixed losses apply once during routing.
The example holds Kc and m fixed to isolate the area edit.

| Result file | Area (km²) | Outlet peak (m³/s) | Physical peak time (h) |
| --- | ---: | ---: | ---: |
| `base-result.json` | 2.0 | 16.574074 | 1.0 |
| `edited-result.json` | 2.5 | 20.717592 | 1.0 |

Each result contains 25 samples from 0 to 12 hours. The area increases
25% and the whole hydrograph scales by the same factor for this linear
case. Both results remain `computed_unvalidated`. A single synthetic
pattern cannot establish a critical duration, flood frequency or native
RORB agreement.
