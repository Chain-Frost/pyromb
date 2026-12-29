# Working on PyRomb

- Check the target branch, open reviews and [contributor notes](documentation/development/README.md) before editing. Keep fork maintenance separate from proposed upstream changes.
- Preserve Python 3.11 compatibility. Keep direct CATG authoring usable without QGIS, GDAL, PyRORB or a native executable. The QGIS provider lives in [runoff-model](https://github.com/Chain-Frost/runoff-model).
- Use the existing typed model and ordered writer. Preserve physical IDs, computational order, units, field widths, asset bindings and output bytes. Reject unsupported combinations explicitly.
- Run focused tests for affected writers and examples. For packaging changes, verify the wheel outside the checkout. Keep the [documentation index](documentation/README.md) and examples consistent with the shipped API.
- Preserve original fixtures and adverse observations. Report editor, reader and solver results separately. Native validation remains paused until the owner resumes it. Keep changes on this fork unless the owner authorises upstream submission.
