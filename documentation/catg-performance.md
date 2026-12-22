# CATG authoring performance

The [benchmark](../scripts/benchmark_catg.py) measures the Python calls a
client makes to construct, validate and write a synthetic model. Use it to
size offline authoring jobs. Native editor capacity, rainfall, routing and
GIS ingestion are outside the measurements.

## Reproduce

From the repository root with the normal Python dependencies installed,
run the following in a POSIX shell. The default profile is headless GE 002.

```sh
export PYTHONPATH=src PYTHONHASHSEED=0
python scripts/benchmark_catg.py --sizes 63 255 1023 4095 16383 --repeats 5
python scripts/benchmark_catg.py --graphical --sizes 63 255 1023 --repeats 5
```

The command prints JSON with raw samples, medians, traced allocations,
byte counts, SHA-256 digests, runtime and imported package path. Capture
the git revision alongside results. For an installed wheel, unset
`PYTHONPATH` and run the script by absolute path outside the checkout.

At each odd reach count the chain has one upstream source. The binary
tree has (reaches + 1) / 2 sources, with explicit store and join controls.
Every source contributes 1 km² with zero impervious fraction. Each natural
reach is 1 km long. The sole print is at the outlet. These are computational
stress cases with changing total area. The GE 6.45 generator uses two
base-36 characters per node, allowing 1,296 unique names including the
outlet. This is a naming constraint of the generator.

## Results

Writer `422d0df294ca4637c3a3649733182dd59dcadff4` on Linux x86-64,
CPython 3.12.16, Intel Xeon Platinum 8573C, nine logical CPUs visible,
one Python process in a shared environment. Run one warm-up per case
then five timed repetitions. Each value is the median wall time in
milliseconds. Treat timings as indicative because host load and temporary
filesystem caching vary.

| Profile | Shape | Reaches | Sources | Build ms | Validate ms | Export ms | Peak MiB | File bytes | SHA-256 prefix |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| GE 002 | Chain | 63 | 1 | 0.92 | 4.18 | 5.73 | 0.09 | 988 | `fe1e6ff12fff` |
| GE 002 | Tree | 63 | 32 | 0.70 | 6.59 | 7.30 | 0.12 | 1,551 | `0b77b138a5e9` |
| GE 002 | Chain | 255 | 1 | 1.49 | 8.35 | 6.75 | 0.29 | 3,293 | `3d99d7d879e3` |
| GE 002 | Tree | 255 | 128 | 3.69 | 15.60 | 13.23 | 0.46 | 5,603 | `d9162a9352e1` |
| GE 002 | Chain | 1,023 | 1 | 6.96 | 30.07 | 35.33 | 1.12 | 12,510 | `2eeac28b937e` |
| GE 002 | Tree | 1,023 | 512 | 9.53 | 44.11 | 43.15 | 1.77 | 21,809 | `04aa81774468` |
| GE 002 | Chain | 4,095 | 1 | 39.71 | 203.31 | 175.97 | 4.45 | 49,374 | `a0252b3e63a9` |
| GE 002 | Tree | 4,095 | 2,048 | 29.80 | 116.88 | 114.24 | 7.19 | 86,628 | `67f777419b27` |
| GE 002 | Chain | 16,383 | 1 | 85.75 | 403.36 | 372.97 | 17.41 | 196,831 | `e6273e028853` |
| GE 002 | Tree | 16,383 | 8,192 | 215.86 | 1,036.27 | 1,158.22 | 28.21 | 345,906 | `192abf181e6a` |
| GE 6.45 | Chain | 63 | 1 | 0.32 | 11.14 | 11.29 | 0.31 | 17,900 | `eccda219548d` |
| GE 6.45 | Tree | 63 | 32 | 0.38 | 12.04 | 10.71 | 0.33 | 18,902 | `0b725ee2f870` |
| GE 6.45 | Chain | 255 | 1 | 1.85 | 35.05 | 36.55 | 1.17 | 70,126 | `fb2b6dc97ff5` |
| GE 6.45 | Tree | 255 | 128 | 3.42 | 61.97 | 51.94 | 1.30 | 74,238 | `51f017eb05b9` |
| GE 6.45 | Chain | 1,023 | 1 | 5.22 | 173.96 | 180.48 | 4.57 | 279,024 | `62622150c603` |
| GE 6.45 | Tree | 1,023 | 512 | 12.92 | 256.43 | 237.62 | 5.07 | 295,578 | `ef625506596e` |

- Build includes generating all typed inputs, operations and the draft.
- Validation includes full rendering. Export independently validates and
  renders before writing a new temporary file, without a disk flush barrier.
  Calling both repeats that work. Use export alone if structured diagnostics
  are unnecessary.
- Peak MiB is the Python allocation peak measured with `tracemalloc` during
  a separate build, validate and export pass. It excludes imports and
  does not measure process RSS. Garbage collection runs before each sample.
- Correctness checks outside the timed sections compare the outlet's exact
  source and reach membership and order, rendered bytes, and every file
  against the warm-up. The measurements establish deterministic writing
  for these cases. They do not establish native or hydraulic acceptance.

## Where time goes

A separate `cProfile` run around `model.validate()` on a 4,095-reach GE 002
tree attributed about 48% of cumulative validation time to `_graph`.
Across all stages, `_identifier` took about 33%. On a 1,023-reach graphical
tree, `checked_field` accounted for about 54%. These cumulative figures
overlap. To repeat, run this after the environment setup above.

```sh
PYTHONPATH=src:scripts python - <<'PY'
import cProfile
from benchmark_catg import build

for count, drawing in [(4095, False), (1023, True)]:
    model = build("tree", count, drawing)
    profiler = cProfile.Profile()
    profiler.runcall(model.validate)
    profiler.print_stats("cumulative")
PY
```

## Graphical downstream references

The ordered writer now checks nonzero downstream ordinals against the
existing node ID set. Previously each check copied every ID into a tuple
and then searched it. The outlet sentinel remains integer zero. Other
graph and field validation still applies.

Compared with fork main `7ed2759`, all six GE 6.45 cases in the five-repeat
command above produced identical SHA-256 digests on Linux x86-64 with
CPython 3.12.16. Wall times varied substantially between runs.

To isolate the change, build each 1,023-reach graphical model once using
`build(shape, 1023, True)`. Alternate the original and revised
`render_ordered_catg` implementations within one interpreter, reversing
their order each pair. Collect garbage before each call, time
`model.render()` with `time.process_time_ns()` and verify the returned
text outside the timer. Discard two warm-up pairs. The following medians
cover 20 measured pairs per shape.

| Shape | Original CPU ms | Revised CPU ms |
| --- | ---: | ---: |
| Chain | 115.46 | 105.86 |
| Binary tree | 110.54 | 107.16 |

These measurements cover rendering only. They do not establish a general
speedup for GIS ingestion, disk writes or other model sizes.
