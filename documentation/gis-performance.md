# GIS candidate lookup

The advanced GIS builder reuses the validated node coordinates and a layer index for every reach. Basin assignment uses the same index on OGR polygon envelopes. Each query searches the wider axis by binary search and filters the other axis before applying the original Euclidean distance or OGR containment test. Hits retain provider order, including ambiguous matches. The index never snaps a vertex or selects the nearest candidate.

Long overlapping envelopes and dense clusters can still require scanning many features. The basin overlap check runs separately. The measurements below apply to a synthetic chain and adjacent rectangles.

## CPU time in seconds

| Features | Endpoints before | Endpoints indexed | Basins before | Basins indexed |
| ---: | ---: | ---: | ---: | ---: |
| 125 | 0.04092 | 0.00161 | 0.06574 | 0.00443 |
| 250 | 0.15395 | 0.00441 | 0.28433 | 0.00769 |
| 500 | 0.66113 | 0.00892 | 1.12390 | 0.01371 |
| 1,000 | 2.78539 | 0.02422 | 4.42069 | 0.04164 |

Baseline [838fc7d](https://github.com/Chain-Frost/pyromb/commit/838fc7d621784a339dbcad2638596c3615dd3eac) and ROMB3 GIS changes on Linux x86-64, Intel Xeon Platinum 8573C, CPython 3.13.5, GDAL 3.10.3. Each value is the median of three single-process measurements with Python's `time.process_time()` on a shared host. The intervals exclude input generation, file IO, CATG rendering and routing.

To reproduce each row for a size N, construct both inputs in memory before timing.

- For endpoints, use nodes with string IDs for integers 0 through N at (i, 0) metres. Time all N calls to `directed_line` from (i, 0) to (i + 1, 0) at 0.01 m tolerance. Pass the original coordinate dictionary on the baseline. For the indexed run, include constructing one `EndpointIndex` inside the timed interval and pass it to each call.
- For basins, use the `MemoryLayer` and `rectangle` helpers in `tests/test_basin_containment.py`. For i from 0 through N − 1, use a 1 m by 10 m rectangle spanning x = i to i + 1, one centroid at (i + 0.5, 5), ID str(i) and zero impervious fraction. Time the full `Builder().basin(centroids, polygons)` call, including OGR polygon creation and overlap checks.
