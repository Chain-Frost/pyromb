"""Traverse a connected catchment in the legacy model writers' input order."""

import numpy as np

from .attributes.node import Node
from .attributes.reach import Reach
from .catchment import Catchment
from .model import Model


class Traveller:
    """Walk upstream branches in reach order, returning downstream after each branch.

    RORB pauses at confluences to save state before processing the next branch.
    WBNM uses nextAbsolute to omit these intermediate pauses.
    """

    def __init__(self, catchment: Catchment) -> None:
        """Start at the outlet of a connected catchment."""
        if not len(catchment._incidenceMatrixDS):
            raise ValueError("Call Catchment.connect() before constructing a Traveller")
        self._catchment = catchment
        self._colour = np.zeros(len(catchment._incidenceMatrixDS), dtype=int)
        self._us = catchment._incidenceMatrixUS
        self._ds = catchment._incidenceMatrixDS
        self._endSentinel = catchment._endSentinel
        self._start = catchment._out
        self._pos = self.getStart()

    def position(self) -> int:
        """Return the current node index or the end sentinel."""
        return self._pos

    def getStart(self) -> int:
        """Return the outlet index established by Catchment.connect."""
        return self._start

    def getReach(self, i: int) -> Reach:
        """Return the downstream reach of node i, raising KeyError at the outlet."""
        for j, val in enumerate(self._ds[i]):
            if val != self._endSentinel:
                return self._catchment._edges[j]
        raise KeyError

    def getNode(self, i: int) -> Node:
        """Return node i."""
        return self._catchment._vertices[i]

    def top(self, i: int) -> int:
        """Follow the first unvisited upstream branch without advancing the traveller."""
        while i != self._endSentinel:
            for node in self._us[i]:
                if node != self._endSentinel and self._colour[node] == 0:
                    i = int(node)
                    break
            else:
                break
        return i

    def up(self, i: int) -> list[int]:
        """Return the immediate upstream nodes of i in reach order."""
        return [int(node) for node in self._us[i] if node != self._endSentinel]

    def down(self, i: int) -> int:
        """Return the downstream node of i or the end sentinel at the outlet."""
        for node in self._ds[i]:
            if node != self._endSentinel:
                return int(node)
        return self._endSentinel

    def next(self) -> int:
        """Advance one step, pausing at a confluence before changing branches."""
        if self._pos == self._endSentinel:
            return self._pos
        top = self.top(self._pos)
        if top == self._pos:
            self._colour[self._pos] = 1
            self._pos = self.down(self._pos)
        else:
            self._pos = top
        return self._pos

    def nextAbsolute(self) -> int:
        """After next(), advance without pausing at partially visited confluences."""
        if self._pos != self._endSentinel:
            self._colour[self._pos] = 1
            self._pos = self.top(self.down(self._pos))
        return self._pos

    def getVector(self, model: Model) -> str:
        """Generate the control file for the supplied hydrology model."""
        return model.getVector(self)
