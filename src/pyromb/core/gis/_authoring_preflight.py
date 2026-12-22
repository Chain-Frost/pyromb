"""Validate the advanced GIS boundary independently of CATG control encoding.

These internal helpers neither construct typed controls nor change the legacy
Builder and VectorLayer contracts. Geometry remains in projected metre units.
"""

from collections.abc import Iterable, Mapping, Sequence
from fractions import Fraction
from math import hypot, isfinite
from numbers import Real
from typing import Protocol

from ._spatial import EnvelopeIndex

XY = tuple[float, float]


class _Record(Protocol):
    def __getitem__(self, key: str, /) -> object: ...


def physical_id(value: object, location: str) -> str:
    """Require exact string identity; never coerce or trim provider values."""
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{location}: expected a nonblank, unpadded string ID")
    return value


def index_records(records: Iterable[_Record], *, field: str, kind: str) -> dict[str, _Record]:
    """Index named attributes, rejecting missing or duplicate physical IDs."""
    result: dict[str, _Record] = {}
    for i, record in enumerate(records):
        location = f"{kind} record {i} field {field!r}"
        try:
            value = record[field]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"{location}: missing ID") from exc
        identifier = physical_id(value, location)
        if identifier in result:
            raise ValueError(f"{location}: duplicate ID {identifier!r}")
        result[identifier] = record
    return result


def require_join(actual: Iterable[str], expected: Iterable[str], *, kind: str) -> None:
    """Require complete one-to-one join keys, including no unconsumed rows."""
    a, e = tuple(actual), tuple(expected)
    for ids, side in ((a, "supplied"), (e, "expected")):
        for identifier in ids:
            physical_id(identifier, f"{kind} {side}")
        if len(set(ids)) != len(ids):
            raise ValueError(f"{kind}: duplicate {side} join IDs")
    missing, unused = sorted(set(e) - set(a)), sorted(set(a) - set(e))
    if missing or unused:
        raise ValueError(f"{kind}: missing IDs {missing!r}; unused IDs {unused!r}")


def _real(value: object, location: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{location}: expected a finite real number")
    try:
        result = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"{location}: expected a finite real number") from exc
    if not isfinite(result):
        raise ValueError(f"{location}: expected a finite real number")
    return result


def point_xy(point: Sequence[object], location: str) -> XY:
    """Read exactly two finite XY coordinates, with no implicit Z handling."""
    if not isinstance(point, Sequence) or isinstance(point, (str, bytes)) or len(point) != 2:
        raise ValueError(f"{location}: expected exactly two XY coordinates")
    return _real(point[0], location), _real(point[1], location)


def line_xy(points: Sequence[Sequence[object]], location: str) -> tuple[XY, ...]:
    """Validate a nondegenerate line without changing its vertices."""
    line = tuple(point_xy(p, f"{location} vertex {i}") for i, p in enumerate(points))
    if len(line) < 2 or len(set(line)) < 2:
        raise ValueError(f"{location}: requires a non-zero-length line")
    if any(not isfinite(hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(line, line[1:])):
        raise ValueError(f"{location}: non-finite segment length")
    return line


def endpoint_tolerance(value: float) -> float:
    """Validate the tolerance even when the input contains no reaches."""
    tolerance = _real(value, "Endpoint tolerance (m)")
    if tolerance < 0:
        raise ValueError("Endpoint tolerance (m) must be nonnegative")
    return tolerance


class EndpointIndex:
    """Reuse a validated node layer across all reach endpoint checks."""

    def __init__(self, coordinates: Mapping[str, XY]) -> None:
        """Snapshot the builder's already validated IDs and coordinates."""
        self.coordinates = dict(coordinates)
        self._ids = tuple(self.coordinates)
        self._index = EnvelopeIndex((x, x, y, y) for x, y in self.coordinates.values())

    def matches(self, x: float, y: float, tolerance: float) -> list[str]:
        """Retain every node within the exact circular tolerance, in input order."""
        result = []
        for i in self._index.candidates(x, y, tolerance):
            identifier = self._ids[i]
            nx, ny = self.coordinates[identifier]
            if hypot(x - nx, y - ny) <= tolerance:
                result.append(identifier)
        return result


def directed_line(
    points: Sequence[Sequence[object]],
    nodes: Mapping[str, Sequence[object]] | EndpointIndex,
    *,
    upstream_id: str,
    downstream_id: str,
    tolerance_m: float,
    location: str,
) -> tuple[XY, ...]:
    """Validate named endpoints and orient a copy upstream to downstream.

    Both digitising directions are accepted, but each endpoint must have
    exactly one candidate within the explicitly supplied tolerance. No snap.
    """
    tolerance = endpoint_tolerance(tolerance_m)
    expected = (physical_id(upstream_id, location), physical_id(downstream_id, location))
    if expected[0] == expected[1]:
        raise ValueError(f"{location}: upstream and downstream IDs must differ")
    if not isinstance(nodes, EndpointIndex):
        nodes = EndpointIndex({physical_id(k, location): point_xy(p, f"Node {k!r}") for k, p in nodes.items()})
    for identifier in expected:
        if identifier not in nodes.coordinates:
            raise ValueError(f"{location}: unknown endpoint ID {identifier!r}")
    line = line_xy(points, location)
    matched = []
    for end, (x, y) in zip(("start", "end"), (line[0], line[-1])):
        candidates = nodes.matches(x, y, tolerance)
        if len(candidates) != 1:
            raise ValueError(f"{location}: {end} endpoint matches {candidates!r} within {tolerance:g} m")
        matched.append(candidates[0])
    if tuple(matched) == expected:
        return line
    if tuple(reversed(matched)) == expected:
        return line[::-1]
    raise ValueError(f"{location}: endpoint ID mismatch, expected {expected!r}, matched {matched!r}")


def _on_segment(p: XY, a: XY, b: XY) -> bool:
    # Exact predicate on the represented coordinates, not an epsilon-based
    # snap. Fraction is used only in split validation, never routing.
    if not all(min(x, y) <= z <= max(x, y) for x, y, z in zip(a, b, p)):
        return False
    px, py = map(Fraction, p)
    ax, ay = map(Fraction, a)
    bx, by = map(Fraction, b)
    return (px - ax) * (by - ay) == (py - ay) * (bx - ax)


def validate_split(
    original: Sequence[Sequence[object]],
    first: Sequence[Sequence[object]],
    second: Sequence[Sequence[object]],
    *,
    split_point: Sequence[object],
    location: str,
) -> None:
    """Require a strict geometric partition of the directed original line.

    The supplied split point must lie at exactly one interior position. Both
    directed child lines must retain all original vertices, adding only the
    split point if necessary. This is intentionally not a geometry repair or
    a hydraulic length/slope calculation. Typed editing must separately
    validate physical operands, identities and dependent controls.
    """
    line = line_xy(original, location)
    a = line_xy(first, f"{location} first segment")
    b = line_xy(second, f"{location} second segment")
    p = point_xy(split_point, f"{location} split point")
    if p in (line[0], line[-1]):
        raise ValueError(f"{location}: split must be interior to the original reach")
    if any(x == y for x, y in zip(line, line[1:])):
        raise ValueError(f"{location}: original reach has a zero-length segment")
    hits = [i for i, (x, y) in enumerate(zip(line, line[1:])) if _on_segment(p, x, y)]
    vertices = [i for i, vertex in enumerate(line) if vertex == p]
    if len(vertices) == 1 and hits == [vertices[0] - 1, vertices[0]]:
        i = vertices[0]
        if _on_segment(line[i - 1], p, line[i + 1]) or _on_segment(line[i + 1], line[i - 1], p):
            raise ValueError(f"{location}: split touches overlapping original segments")
        expected = line[:i + 1], line[i:]
    elif not vertices and len(hits) == 1:
        i = hits[0] + 1
        expected = (*line[:i], p), (p, *line[i:])
    else:
        raise ValueError(f"{location}: split point is off-line or has ambiguous positions")
    if (a, b) != expected:
        raise ValueError(f"{location}: child geometries must partition the original exactly")


def validate_projected_crs(declarations: Mapping[str, str], *, layers: Sequence[str]) -> None:
    """Require equivalent projected metre CRS declarations for all layers.

    Each declaration is an EPSG authority string or WKT from the caller's
    verified source metadata. VectorLayer cannot expose the source CRS; this
    validates declarations, not an unobservable provider. OGR/OSR is already
    optional at the GIS boundary and is imported only here.
    """
    require_join(declarations, layers, kind="CRS layers")
    if not layers:
        raise ValueError("CRS layers: at least one layer is required")
    try:
        from osgeo import osr
    except ImportError as exc:
        raise RuntimeError("GDAL/OSR Python bindings are required to verify GIS CRS declarations") from exc

    reference = None
    for layer in layers:
        value = declarations[layer]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{layer}: missing CRS declaration")
        srs = osr.SpatialReference()
        try:
            if value.startswith("EPSG:") and value[5:].isascii() and value[5:].isdigit():
                status = srs.ImportFromEPSG(int(value[5:]))
            else:
                status = srs.ImportFromWkt(value)
        except (RuntimeError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{layer}: invalid CRS declaration") from exc
        if status != 0 or not srs.IsProjected() or srs.GetLinearUnits() != 1.0:
            raise ValueError(f"{layer}: requires a valid projected metre CRS")
        srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        if reference is None:
            reference = srs
        elif not reference.IsSame(srs):
            raise ValueError(f"{layer}: CRS differs from the other layers")
