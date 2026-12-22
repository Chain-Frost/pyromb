"""Layer-local candidate lookup for point and polygon envelopes."""

from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from itertools import accumulate

# OGR order. A node is a zero-width, zero-height envelope.
Envelope = tuple[float, float, float, float]


class EnvelopeIndex:
    """Search the longer axis, preserving provider order for ambiguous hits.

    A prefix maximum retains long envelopes spanning shorter neighbours.
    This only narrows candidates. Callers still apply their exact predicate.
    """

    def __init__(self, envelopes: Iterable[Envelope]) -> None:
        """Index validated projected XY envelopes in provider order."""
        self._boxes = tuple(envelopes)
        self._axis = 0
        if not self._boxes:
            return
        width = max(b[1] for b in self._boxes) - min(b[0] for b in self._boxes)
        height = max(b[3] for b in self._boxes) - min(b[2] for b in self._boxes)
        axis = self._axis = 2 if height > width else 0
        self._order = sorted(range(len(self._boxes)), key=lambda i: self._boxes[i][axis])
        self._starts = [self._boxes[i][axis] for i in self._order]
        self._ends = list(accumulate((self._boxes[i][axis + 1] for i in self._order), max))

    def candidates(self, x: float, y: float, tolerance: float = 0.0) -> list[int]:
        """Return indices whose envelopes touch the inclusive search square."""
        if not self._boxes:
            return []
        origin = y if self._axis else x
        # Subtract coordinates as in the endpoint distance test. Adding the
        # tolerance to the origin instead can round a boundary inward.
        first = bisect_left(self._ends, -tolerance, key=lambda end: end - origin)
        last = bisect_right(self._starts, tolerance, key=lambda start: start - origin)
        hits = []
        for i in self._order[first:last]:
            west, east, south, north = self._boxes[i]
            if west - x <= tolerance and x - east <= tolerance and south - y <= tolerance and y - north <= tolerance:
                hits.append(i)
        return sorted(hits)
