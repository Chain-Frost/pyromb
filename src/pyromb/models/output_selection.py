"""Native output-selection semantics shared by the typed CATG and GE writer.

This module does not serialize records or admit a whole graphical dialect.
The profile-specific graph/control/record population checks remain with the
existing ordered writer and shared CatgProfile contract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

GraphicalPrintFlag = Literal[0, 70, 71, 72]
GraphicalExcessFlag = Literal[0, 1, 7]


def validate_station_name(label: str) -> None:
    """Require an explicit safe native physical station record (1–28 chars)."""
    if (
        not isinstance(label, str)
        or not label
        or label != label.strip()
        or len(label) > 28
        or not label.isascii()
        or not label.isprintable()
        or "," in label
        or label in ("0", "C")
        or label.startswith(("C ", "#", "RORB_GE", "END RORB_GE"))
    ):
        raise ValueError("Station name must be 1–28 printable ASCII characters and not a reserved record")
    if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?", label.split()[0]):
        raise ValueError("Station name cannot begin with a numeric token")


def validate_interstation_names(names: tuple[str, ...], *, named_outlet: bool) -> None:
    """Check CATG site identities for dummy gauges before binding DESIGN inputs.

    PyRORB checks all ordinary and dummy locations together. Actual gauge
    names come from STM, so the last CATG label need not be the outlet.
    """
    seen: set[str] = set()
    for index, name in enumerate(names):
        if not name or len(name) > 28 or name != " ".join(name.split()):
            raise ValueError("Interstation site names require 1–28 characters with single spaces")
        key = name.casefold()
        if key in seen:
            raise ValueError(f"Duplicate interstation site name {name!r} ignoring case")
        if key == "catchment outlet" and not (named_outlet and index == len(names) - 1):
            raise ValueError("Catchment Outlet is reserved for the terminal interstation site")
        seen.add(key)


def graphical_print_flag(code: int | str | None) -> GraphicalPrintFlag:
    """Map an ordinary/station control to its observed native node print flag.

    None is an explicit absence of a print, not a code-7 record with a blank
    name. Diagnostic controls, float codes and other strings are refused.
    """
    if code is None:
        return 0
    if type(code) is int and code == 7:
        return 70
    if type(code) is str:
        if code == "7.1":
            return 71
        if code == "7.2":
            return 72
    raise ValueError(f"Control {code!r} is not an ordinary or station print")


@dataclass(frozen=True, slots=True)
class GraphicalOutputFields:
    """Bounded node fields; physical/control identities are supplied separately."""

    print_flag: GraphicalPrintFlag
    excess_flag: GraphicalExcessFlag


def graphical_output_fields(
    code: int | str | None,
    *,
    source: bool,
    outlet: bool,
    raw_excess: bool = False,
    terminal_excess: Literal[0, 7] = 0,
) -> GraphicalOutputFields:
    """Bind one node's output fields without selecting or inferring a profile.

    The raw-excess CSV flag 1 belongs only to a source. The observed terminal
    excess field 7 is distinct and explicit; do not infer it from an absent
    terminal print. Ordinary/actual/dummy node flags do not encode diagnostics.
    The annotated profile owner must independently check its exact supported
    population, physical/control binding and any attached label.
    """
    if any(type(value) is not bool for value in (source, outlet, raw_excess)):
        raise ValueError("Source, outlet and raw-excess selections must be boolean")
    if type(terminal_excess) is not int or terminal_excess not in (0, 7):
        raise ValueError("Terminal excess field must be explicit 0 or 7")
    flag = graphical_print_flag(code)
    if source and outlet:
        raise ValueError("A bounded terminal node cannot be a runoff source")
    if source and flag:
        raise ValueError("Annotated ordinary/station print requires a non-source physical node")
    if raw_excess and not source:
        raise ValueError("Raw rainfall-excess flag 1 requires a source node")
    if terminal_excess and not outlet:
        raise ValueError("Terminal excess field 7 requires the physical outlet")
    if outlet and flag == 72:
        raise ValueError("Terminal dummy gauge is not characterised")
    return GraphicalOutputFields(flag, 1 if raw_excess else terminal_excess)
