"""Connect catchment nodes and reaches after validating their identifiers and topology."""

import math
from collections.abc import Sequence
from numbers import Number
from typing import SupportsFloat, cast

import numpy as np
from numpy.typing import NDArray

from .attributes.basin import Basin
from .attributes.confluence import Confluence
from .attributes.node import Node
from .attributes.reach import Reach
from .gis._spatial import EnvelopeIndex


def _coordinate(value: float) -> float:
    """Promote fixed-width scalars before subtracting or comparing distances."""
    if isinstance(value, np.integer):
        return int(value)
    return float(value) if isinstance(value, np.floating) else value


class Catchment:
    """Describe water flow through the catchment and its entities.

    Parameters
    ----------
    confluences : list[Confluence]
        The Confluences in the catchment
    basins : list[Basin]
        The Basins in the catchment
    reaches: list[Reach]
        The Reaches in the catchment
    """

    @staticmethod
    def _validate_identifiers(
        confluences: Sequence[Confluence], basins: Sequence[Basin], reaches: Sequence[Reach]
    ) -> None:
        """Enforce one global namespace across model nodes and reaches."""
        names: set[str] = set()
        categories: tuple[tuple[str, Sequence[Node | Reach]], ...] = (
            ("Confluence", confluences),
            ("Basin", basins),
            ("Reach", reaches),
        )
        for category, elements in categories:
            for i, element in enumerate(elements):
                raw: object = element.name
                if isinstance(raw, Number) and not isinstance(raw, int):
                    try:
                        finite = math.isfinite(cast(SupportsFloat, raw))
                    except (TypeError, ValueError, OverflowError):
                        finite = False
                    if not finite:
                        raise ValueError(
                            f"{category} feature {i} has an invalid identifier"
                        )
                value = str(raw).strip() if raw is not None else ""
                if not value:
                    raise ValueError(f"{category} feature {i} has an empty identifier")
                if value in names:
                    raise ValueError(
                        f"Duplicate model identifier {value!r} at {category} feature {i}"
                    )
                names.add(value)

    def __init__(
        self, confluences: list[Confluence] = [], basins: list[Basin] = [], reaches: list[Reach] = []
    ) -> None:
        """Store model entities after checking their global identifier namespace."""
        self._validate_identifiers(confluences, basins, reaches)
        self._edges: list[Reach] = reaches
        self._vertices: list[Node] = [*confluences, *basins]
        self._incidenceMatrixDS: list[list[int]] | NDArray[np.int_] = []
        self._incidenceMatrixUS: list[list[int]] | NDArray[np.int_] = []
        self._out = 0
        self._endSentinel = -1

    def _validate_topology(self, tolerance: float) -> tuple[int, list[tuple[int, int, int]]]:
        """Return the outlet and (upstream, downstream, reach) indices for a validated tree."""
        if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)):
            raise ValueError("Connection tolerance must be a finite non-negative number")
        try:
            finite_tolerance = math.isfinite(tolerance)
        except OverflowError as exc:
            raise ValueError("Connection tolerance must be a finite non-negative number") from exc
        if not finite_tolerance or tolerance < 0:
            raise ValueError("Connection tolerance must be a finite non-negative number")
        if not self._vertices or not self._edges:
            raise ValueError("Catchment must contain nodes and reaches")

        outlets = [
            i for i, node in enumerate(self._vertices)
            if isinstance(node, Confluence) and node.isOut
        ]
        if len(outlets) != 1:
            raise ValueError(f"Catchment must have exactly one outlet; found {len(outlets)}")

        coordinates = [(_coordinate(x), _coordinate(y)) for x, y in (n.coordinates() for n in self._vertices)]
        for node, (x, y) in zip(self._vertices, coordinates):
            if not math.isfinite(x) or not math.isfinite(y):
                raise ValueError(f"Node {node.name!r} has non-finite coordinates")
        node_index = EnvelopeIndex((x, x, y, y) for x, y in coordinates)
        adjacency: list[list[tuple[int, int]]] = [[] for _ in self._vertices]

        for reach_index, edge in enumerate(self._edges):
            for index, vertex in enumerate(edge.toVector()):
                if not all(math.isfinite(value) for value in vertex.coordinates()):
                    raise ValueError(
                        f"Reach {edge.name!r} vertex {index} has non-finite coordinates"
                    )
            endpoints = (edge.getStart(), edge.getEnd())
            indexes = []
            for direction, point in zip(("start", "end"), endpoints):
                x, y = map(_coordinate, point.coordinates())
                matches = [
                    idx for idx in node_index.candidates(x, y, tolerance)
                    if math.hypot(x - coordinates[idx][0], y - coordinates[idx][1]) <= tolerance
                ]
                if not matches:
                    distances = [math.hypot(x - vx, y - vy) for vx, vy in coordinates]
                    nearest = min(range(len(distances)), key=distances.__getitem__)
                    raise ValueError(
                        f"Reach {edge.name!r} {direction} endpoint ({x}, {y}) "
                        f"is not snapped within {tolerance:g} CRS units; "
                        f"nearest node {self._vertices[nearest].name!r} "
                        f"is {distances[nearest]:g} units away"
                    )
                if len(matches) != 1:
                    candidates = [
                        (self._vertices[idx].name, math.hypot(x - coordinates[idx][0], y - coordinates[idx][1]))
                        for idx in matches
                    ]
                    raise ValueError(
                        f"Reach {edge.name!r} {direction} endpoint is ambiguous: "
                        f"matches nodes (name, distance) {candidates!r} "
                        f"within {tolerance:g} CRS units"
                    )
                indexes.append(matches[0])

            start, end = indexes
            if start == end:
                raise ValueError(
                    f"Reach {edge.name!r} connects node "
                    f"{self._vertices[start].name!r} to itself"
                )
            adjacency[start].append((end, reach_index))
            adjacency[end].append((start, reach_index))

        # Each edge of a tree points from a newly reached node to its parent,
        # irrespective of digitising direction. Preserve the input column index.
        outlet_index = outlets[0]
        visited = {outlet_index}
        pending = [outlet_index]
        oriented: list[tuple[int, int, int]] = []
        while pending:
            current = pending.pop()
            for neighbour, reach_index in adjacency[current]:
                if neighbour not in visited:
                    visited.add(neighbour)
                    pending.append(neighbour)
                    oriented.append((neighbour, current, reach_index))

        if len(visited) != len(self._vertices):
            missing = [
                node.name for idx, node in enumerate(self._vertices)
                if idx not in visited
            ]
            raise ValueError(
                f"Disconnected catchment: nodes not connected to outlet: {missing!r}"
            )
        if len(self._edges) != len(self._vertices) - 1:
            raise ValueError(
                "Catchment must be a tree: cycle or parallel reaches detected "
                f"({len(self._vertices)} nodes, {len(self._edges)} reaches); "
                f"reach IDs: {[edge.name for edge in self._edges]!r}"
            )
        return outlet_index, oriented

    def connect(self, tolerance: float = 1e-6) -> tuple[NDArray[np.int_], NDArray[np.int_]]:
        """Return downstream and upstream incidence matrices in node and reach input order."""
        outlet, oriented = self._validate_topology(tolerance)
        shape = (len(self._vertices), len(self._edges))
        downstream = np.full(shape, self._endSentinel, dtype=int)
        upstream = np.full(shape, self._endSentinel, dtype=int)
        for source, target, reach in oriented:
            downstream[source, reach] = target
            upstream[target, reach] = source
        self._out = outlet
        self._incidenceMatrixDS = downstream
        self._incidenceMatrixUS = upstream
        return downstream, upstream
