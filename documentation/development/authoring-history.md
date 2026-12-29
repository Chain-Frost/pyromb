# Direct CATG authoring history

These notes record the original typed writer integration. The dependency
pin, branch states and WBNM failure refer to that revision only. For current
usage see [Author a CATG in Python](../catg_authoring.md).

## Original integration record

The ordered-writer baseline is ecd5caa45e5c9204233d9a793e4cae9656bbe778, seven
commits after frozen PR16 a323d5709f7ce14c6adf46f01e0224b60668340c. The original
fork main aafcd380da0ffae5ae709e00b0f6e6e2c8e9ba52 and preview
15e065ba1493cbc3cb93b19517477d6d510dd356 remain untouched. The main-only
QGIS explainer and validation script blobs have been retained as historical
records. They are not new acceptance receipts. The preview's Builder,
conftest, basin, model and QGIS test differences are superseded by the PR16
NULL and geometryless-feature validation and corresponding tests; do not
replay older versions. PR16 already includes the corrected basin fixtures
and the later README validation guidance. Python >=3.11 and the ordered
writer contract remain intact.

PyRORB requirements-catg.txt pins ecd5caa45e5c9204233d9a793e4cae9656bbe778;
this change does not repin it. Its current GIS authoring adapter imports
the existing ordered writer, requires source order and compares the parsed
model. Qualification of this new direct model requires focused writer and
consumer round-trip testing; native acceptance remains separate.

The optional `tests/test_catg_consumer.py` reads the original and edited
outputs through PyRORB, checking the exact ordered controls, physical values,
source/reach bindings and print labels. This is an acceptance-only dependency.

Historical main's bounded WBNM test is retained on its original ref, not
replayed into this authoring slice. Its existing `Basin._type` failure is
explicitly excluded from acceptance (as in PR16); no WBNM code or failure
classification was changed. The previous 999-unit nearest-search cap fix
is already present in the accepted PR16 continuation (infinite initial minima).
