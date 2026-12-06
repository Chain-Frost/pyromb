from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, DecimalException
from typing import Literal

from .. import resources
from ..core.attributes.basin import Basin
from ..core.attributes.confluence import Confluence
from ..core.attributes.reach import Reach, ReachType
from ..core.traveller import Traveller
from ..core.model import Model
from .storage import CatgStorage
from .catg_transfers import CatgPrescribedAsset, CatgTransfer, transfer_records



OrderedCode = int | Literal["7.1", "7.2"]
ImperviousTableMode = Literal["none", "per-source"]


@dataclass(frozen=True)
class OrderedControl:
    """A native control, in the already-validated computation sequence."""

    code: OrderedCode
    length_km: Decimal | None = None
    label: str = ""
    physical_print: str = ""
    reach_type: ReachType = ReachType.NATURAL
    slope_percent: Decimal | None = None
    translation_increments: int | None = None
    storage: CatgStorage | None = None
    transfer: CatgTransfer | None = None


@dataclass(frozen=True)
class OrderedNode:
    """Graphical metadata only; XY coordinates are never physical reach lengths."""

    identifier: int
    name: str
    x: float
    y: float
    downstream: int
    source: bool
    outlet: bool
    area_km2: Decimal = Decimal(0)
    impervious_fraction: Decimal = Decimal(0)
    print_flag: int | None = None


@dataclass(frozen=True)
class OrderedReach:
    """A native graphical reach with an independently supplied physical length."""

    identifier: int
    name: str
    upstream: int
    downstream: int
    x: float
    y: float
    length_km: Decimal
    reach_type: ReachType = ReachType.NATURAL
    slope_percent: Decimal | None = None


# CMD 6.44 reads a signed integer number of calculation increments.
MAX_TRANSLATION_INCREMENTS = 16_777_216


def native_slope_percent(slope_m_per_m: Decimal) -> Decimal:
    """Convert an explicit m/m slope to native percent without context rounding."""
    if not isinstance(slope_m_per_m, Decimal) or not slope_m_per_m.is_finite() or slope_m_per_m < 0:
        raise ValueError("Reach slope must be a finite nonnegative Decimal in m/m")
    sign, digits, exponent = slope_m_per_m.as_tuple()
    assert isinstance(exponent, int)
    try:
        return Decimal((sign, digits, exponent + 2))
    except DecimalException as exc:
        raise ValueError("Reach slope cannot be represented in native percent") from exc


def _reach_header(explicit_reach_types: bool, reach_header: int | None) -> int:
    mode = (0 if explicit_reach_types else 1) if reach_header is None else reach_header
    if type(mode) is not int or mode not in (0, 1, 2, 3, 4):
        raise ValueError("Reach header must be 0 (mixed) or a homogeneous type 1–4")
    return mode


def validate_translation_increments(value: int | None) -> int:
    """Refuse fractional, out-of-range and native-unqualified zero shifts."""
    if type(value) is not int or abs(value) > MAX_TRANSLATION_INCREMENTS:
        raise ValueError("Translation requires a signed integer increment count within ±16777216")
    if value == 0:
        raise ValueError("Zero translation is not native-qualified; omit the control instead")
    return value


def _reach_operands(
    reach_type: ReachType, length_km: Decimal | None, slope_percent: Decimal | None,
    *, graphical: bool,
) -> tuple[str, ...]:
    if not isinstance(reach_type, ReachType):
        raise ValueError("Unknown ordinary reach type; use ReachType")
    if not isinstance(length_km, Decimal) or not length_km.is_finite() or length_km <= 0:
        raise ValueError("Route control requires a positive finite Decimal physical length in kilometres")
    if graphical and length_km.adjusted() > 10:
        raise ValueError("Reach length exceeds the native graphical field width")
    length = _ordered_number(length_km, "Physical reach length", places=3 if graphical else None)
    if reach_type in (ReachType.UNLINED, ReachType.LINED):
        if not isinstance(slope_percent, Decimal) or not slope_percent.is_finite() or slope_percent < 0:
            raise ValueError("Unlined/lined reaches require a finite nonnegative Decimal native slope in percent")
        if graphical and slope_percent.adjusted() > 10:
            raise ValueError("Reach slope exceeds the native graphical field width")
        slope = _ordered_number(slope_percent, "Native reach slope percent", places=3 if graphical else None)
        return length, slope
    if slope_percent is not None:
        raise ValueError("Natural/drowned reaches do not take a native slope operand")
    return (length,)


def _legacy_reach(traveller: Traveller, pos: int) -> Reach | None:
    """Only the actual outlet of the connected catchment can terminate traversal."""
    node = traveller.getNode(pos)
    downstream = traveller.down(pos)
    outlet = isinstance(node, Confluence) and node.isOut and pos == traveller._catchment._out
    if outlet:
        if downstream != traveller._endSentinel:
            raise ValueError(f"Outlet {node.name!r} unexpectedly has a downstream link")
        return None
    if downstream == traveller._endSentinel:
        raise ValueError(f"Non-outlet node {node.name!r} has no downstream reach")
    return traveller.getReach(pos)


def _legacy_reach_operands(reach: Reach) -> tuple[str, ...]:
    """Use physical GIS metres and explicit m/m slopes, not drawing coordinates."""
    if not isinstance(reach.type, ReachType):
        raise ValueError(f"Reach {reach.name!r} has an unknown ordinary reach type")
    length = reach.length() / 1000
    if not math.isfinite(length) or length <= 0 or Decimal(f"{length:.3f}") <= 0:
        raise ValueError(f"Reach {reach.name!r} requires a positive representable length in km")
    if not math.isfinite(reach.slope) or reach.slope < 0:
        raise ValueError(f"Reach {reach.name!r} requires a finite nonnegative slope in m/m")
    operands = (f"{length:.3f}",)
    if reach.type in (ReachType.UNLINED, ReachType.LINED):
        slope = native_slope_percent(Decimal(str(reach.slope)))
        if slope.adjusted() > 10:
            raise ValueError(f"Reach {reach.name!r} slope exceeds graphical field width")
        operands += (_ordered_number(slope, "Native reach slope percent", places=3),)
    return operands


def _ordered_number(value: Decimal, what: str, *, places: int | None = None) -> str:
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise ValueError(f"{what} must be a finite nonnegative Decimal")
    if places is not None:
        # Exact precision check without ambient Decimal-context rounding,
        # including tiny values with large negative exponents.
        _, digits, exponent = value.as_tuple()
        assert isinstance(exponent, int)
        excess = max(0, -exponent - places)
        if excess and any(digits[-excess:]):
            raise ValueError(f"{what} cannot fit the RORB_GE graphical {places}-decimal field")
    return str(value)


def _ordered_label(value: str, what: str) -> str:
    if not isinstance(value, str) or value != value.strip() or any(c in value for c in (",", "\r", "\n", "\x00")):
        raise ValueError(f"{what} cannot contain commas, record delimiters or surrounding whitespace")
    return value


def _ordered_print_location(value: str, *, dummy: bool = False) -> str:
    """Check a following physical location record without interpreting it as a control."""
    label = _ordered_label(value, "Physical print-location label")
    if label == "0" or label == "C" or label.startswith(("C ", "C\t")):
        raise ValueError("The physical print-location record cannot be a zero terminator or comment")
    if dummy:
        if not label or len(label) > 28 or not label.isascii() or not label.isprintable():
            raise ValueError("Code 7.2 requires a printable ASCII dummy station name of 1–28 characters")
        if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?", label.split()[0]):
            raise ValueError("Code 7.2 station name cannot begin with a numeric token")
    return label


def _ordered_graphical_name(value: str, what: str, width: int) -> str:
    """Reserve a leading field separator and reject fixed-column overflow."""
    _ordered_label(value, what)
    if not value.isascii() or len(value) + 1 > width:
        raise ValueError(f"{what} must be ASCII and at most {width - 1} characters")
    return f" {value}"


class VectorBlock():
    """Builds the vector block for the RORB control file.
    """

    def __init__(self) -> None:
        self._storedHydro: list[int] = []
        self._runningHydro: bool = False
        self._stateVector = []
        self._controlVector = []

        resources_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'resources')
        with open(os.path.join(resources_dir, 'formatting.json'), 'r') as f:
            self._formattingOptions = json.load(f)

    def step(self, traveller: Traveller) -> None:
        """ 
        Calculate action to take at the current step and store it in the VectorBlock's state.
        
        Step is to be used at every update of the Traveller. The RORB control vector 
        is then built from the VectorBlock's state after the catchment has been traversed.

        Parameters
        ----------
        traveller : Traveller
            The traveller for the catchment being built. 
        """
        self._state(traveller)
        self._control(self._stateVector[-1], traveller)

    def build(self, traveller: Traveller) -> str:
        """ 
        Builds the vector block string.
        
        Parameters
        ----------
        traveller: Traveller
            The traveller that traversed the catchment.
            
        Returns:
        -------
        str
            The vector block string to be used in the .catg file 
        """
        vectorStr = "0\n"                   # Start with code 0, reach types are specified in the control block.
        for s in self._controlVector:
            vectorStr += f"{s}\n"
        vectorStr += f"{self._subAreaStr(self._stateVector, traveller)}\n{self._fracImpStr(self._stateVector, traveller)}\n"
        return vectorStr


    def build_ordered(
        self,
        controls: Sequence[OrderedControl],
        areas_km2: Sequence[Decimal],
        impervious_fractions: Sequence[Decimal],
        *,
        explicit_reach_types: bool,
        reach_header: int | None = None,
        impervious_table: ImperviousTableMode | None = None,
    ) -> str:
        """Render ordered records without reconstructing their order from drawing XY."""
        if len(areas_km2) != len(impervious_fractions):
            raise ValueError("One impervious fraction is required for each ordered source area")
        area_free = not areas_km2
        if area_free and (
            explicit_reach_types or not controls or controls[0].code != 9
            or any(record.code not in (3, 4, 5, 6, 7, 8, 9, 16, 18) for record in controls)
            or any(record.transfer is None or record.transfer.direction != 1
                   or record.transfer.reach_count or record.transfer.store_id
                   or not isinstance(record.transfer.definition, CatgPrescribedAsset)
                   for record in controls if record.code == 9)
        ):
            raise ValueError("Area-free ordered controls require the prescribed-only headless profile")
        mode = _reach_header(explicit_reach_types, reach_header)
        natural_reaches = all(record.reach_type is ReachType.NATURAL for record in controls)
        lines = [str(mode)]
        running = False
        sources = 0
        reaches = 0
        prints = 0
        for index, record in enumerate(controls):
            code = record.code
            if not (type(code) is int and code in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 14, 15, 16, 18, 19)
                    or type(code) is str and code in ("7.1", "7.2")):
                raise ValueError(f"Unsupported ordered RORB control code {code!r}")
            if explicit_reach_types and code in (11, 12, 14, 15, "7.1", "7.2"):
                raise ValueError(f"Control {code} requires an evidenced implicit natural graphical profile")
            if code == "7.1" and not natural_reaches:
                raise ValueError("Actual station code 7.1 requires natural reaches in GE 002; "
                                 "authoring with non-natural reaches lacks native evidence")
            if code == 11 and index != 0:
                raise ValueError("Code 11 is characterised only as the first source")
            label = _ordered_label(record.label, f"Control {code} label")
            if code not in (8, 18) and record.translation_increments is not None:
                raise ValueError("Only controls 8/18 carry a translation increment count")
            if code not in (1, 2, 5, 11, 12, 15) and (
                record.length_km is not None or record.slope_percent is not None
                or record.reach_type is not ReachType.NATURAL
            ):
                raise ValueError(f"Control {code} cannot carry reach operands")
            if (code in (6, 16)) != (record.storage is not None):
                raise ValueError("Only code 6/16 may carry storage operands; these codes require one")
            if (code in (9, 19)) != (record.transfer is not None):
                raise ValueError("Code 9/19 requires exactly one typed transfer operand")
            if code in (9, 19):
                if explicit_reach_types:
                    raise ValueError("Graphical transfer records are not characterised")
                if record.length_km is not None or record.physical_print or label:
                    raise ValueError("Transfer controls cannot carry ordinary reach or print operands")
                if record.transfer is None:
                    raise ValueError("Missing transfer operand")
                lines.extend(transfer_records(code, record.transfer))
                running = True
                continue
            if code in (6, 16):
                if explicit_reach_types:
                    raise ValueError("Nonempty graphical storage encoding is not yet supported")
                if not isinstance(record.storage, CatgStorage) or record.length_km is not None or record.physical_print:
                    raise ValueError("Storage requires typed operands and no reach or physical-print operand")
                lines.append(f"{code}, {label}" if label else str(code))
                lines.extend(record.storage.records())
                continue
            if code in (1, 2, 5, 11, 12, 15):
                if record.physical_print:
                    raise ValueError(f"Control {code} cannot carry a physical print label")
                operands = _reach_operands(
                    record.reach_type, record.length_km, record.slope_percent,
                    graphical=explicit_reach_types,
                )
                if mode and mode != record.reach_type.value:
                    raise ValueError("Homogeneous reach header disagrees with the physical reach type")
                if mode == 1 and code == 2 and explicit_reach_types:
                    raise ValueError("Code 2 needs the characterised explicit-reach encoding")
                tokens = (str(code), *((str(record.reach_type.value),) if mode == 0 else ()),
                          *operands, "-99")
                if explicit_reach_types:
                    if label:
                        raise ValueError(f"RORB_GE 6.45 cannot encode an independent code-{code} label")
                    lines.append(",".join(tokens))
                else:
                    lines.append(", ".join((*tokens, label)))
                reaches += 1
                if code in (1, 2, 11, 12):
                    sources += 1
                if code in (1, 11):
                    running = True
            elif code in (8, 18):
                if explicit_reach_types:
                    raise ValueError("Graphical translation bindings are not yet native-qualified")
                if record.physical_print or not running:
                    raise ValueError("Translation requires a running hydrograph and no physical print operand")
                shift = validate_translation_increments(record.translation_increments)
                lines.append(f"{code},{shift},-99" + (f", {label}" if label else ""))
            elif code in (3, 4, 14):
                if record.physical_print:
                    raise ValueError(f"Control {code} cannot carry print operands")
                if code == 3:
                    running = False
                lines.append(f"{code}, {label}" if label else str(code))
            else:
                if record.length_km is not None:
                    raise ValueError(f"Control {code} cannot carry a reach")
                lines.append(f"{code}, {label}" if label else str(code))
                if code == "7.1":
                    if record.physical_print:
                        raise ValueError("Code 7.1 has no CATG location record; the station name belongs to STM")
                else:
                    lines.append(_ordered_print_location(record.physical_print, dummy=code == "7.2"))
                prints += 1
        if (
            sources != len(areas_km2)
            or (not reaches and not (area_free and any(record.code in (6, 16) for record in controls)))
            or prints < 1
            or controls[-1].code not in (7, "7.1")
            or (controls[0].code == 11 and (prints != 1 or controls[-1].code != 7))
        ):
            raise ValueError("Ordered control/source/print counts are inconsistent")
        if area_free:
            if impervious_table not in (None, "none"):
                raise ValueError("Area-free ordered controls cannot carry a per-source impervious table")
            return "\n".join((*lines, "0")) + "\n"
        lines.extend(("0", resources.rorb.AREA_TABLE_HEADER.rstrip("\n")))
        area_tokens = [*(_ordered_number(a, "Source area") for a in areas_km2), "-99"]
        lines.append(self._makeTable(area_tokens, "area_table"))
        lines.append(resources.rorb.FI_TABLE_HEADER.rstrip("\n"))
        for fraction in impervious_fractions:
            _ordered_number(fraction, "Impervious fraction")
            if fraction > 1:
                raise ValueError("Impervious fractions must be in [0, 1]")
        table = ("per-source" if explicit_reach_types and mode == 0 else "none") if impervious_table is None else impervious_table
        if table not in ("none", "per-source"):
            raise ValueError("Unknown impervious table mode")
        if table == "per-source":
            if not explicit_reach_types or mode != 0:
                raise ValueError("Per-source impervious tables require the characterised explicit reach profile")
            fraction_tokens = [*(str(f) for f in impervious_fractions), "-99"]
            lines.extend(("1", self._makeTable(fraction_tokens, "fi_table")))
        else:
            if any(f != 0 for f in impervious_fractions):
                raise ValueError("Zero impervious table flag cannot discard nonzero per-source fractions")
            lines.append("0, -99")
        return "\n".join(lines) + "\n"

    def _state(self, traveller: Traveller) -> None:
        """Store the current state of the traveller within the catchment at each time step.

        This is necessary to know so that the correct control code can be returned.

        Control codes:
        - 1: If there is no running hydrograph and the node is a sub-area, set the running hydrograph.
        - 2: If there is a running hydrograph and the node is a sub-area and has no other visitable upstream reaches.
        - 3: If there is a running hydrograph and the node has other visitable upstream reaches, push node index onto stored hydrograph stack, set the running hydrograph to zero, and move to the most upstream point on that reach.
        - 4: If the node has a stored hydrograph and there is a running hydrograph, pop the stored hydrograph from the stack.
        - 5: If there is a running hydrograph and the node is not a sub-area and does not have upstream and there is nothing stored.

        Parameters
        ----------
        traveller : Traveller
            The traveller traversing this catchment.
        """
        i = traveller._pos
        up = traveller.top(i)

        if i == traveller._endSentinel:
            ret = (0, i)
        elif (self._runningHydro == False) and (isinstance(traveller._catchment._vertices[i], Basin)):
            self._runningHydro = True
            traveller.next()
            ret = (1, i)
        elif (self._storedHydro) and (self._storedHydro[-1] == i) and (self._runningHydro):
            self._storedHydro.pop()
            ret = (4, i)
        elif (self._runningHydro) and (isinstance(traveller._catchment._vertices[i], Basin)) and (up == i):
            traveller.next()
            ret = (2, i)
        elif (self._runningHydro) and (up != i):
            self._storedHydro.append(i)
            self._runningHydro = False
            traveller.next()
            ret = (3, i)
        elif (self._runningHydro) and (isinstance(traveller._catchment._vertices[i], Confluence)) and (up == i):
            traveller.next()
            ret = (5, i)

        self._stateVector.append(ret)

    def _control(self, code: tuple, traveller: Traveller) -> None:
        """Format a control vector string according to the RORB manual Table 5-1 p.52 (version 6).

        Parameters
        ----------
        code : tuple
            A coded tuple with:

            [0] - The command code.
            [1] - The position of the traveller when the command code was created.

        traveller : Traveller
            The traveller traversing this catchment.
        """
        if code[0] in (1, 2, 5):
            reach = _legacy_reach(traveller, code[1])
            if reach is None:
                ret = "7\n\n0"
            else:
                operands = _legacy_reach_operands(reach)
                ret = ",".join((str(code[0]), str(reach.type.value), *operands, "-99"))
        elif code[0] in (3, 4):
            ret = str(code[0])
        else:
            raise ValueError(f"Unexpected legacy control {code[0]!r}; terminate only at the actual outlet")

        self._controlVector.append(ret)

    def _subAreaStr(self, code: tuple, traveller: Traveller) -> str:
        """Format the subarea string according to the RORB manual.

        Parameters
        ----------
        code : tuple
            A coded tuple with:

            [0] - The command code.
            [1] - The position of the traveller when the command code was created.

        traveller : Traveller
            The traveller traversing this catchment.

        Returns:
        -------
        str
            A subarea string for the control file.
        """
        areaStr = ""
        for c in code:
            if (c[0] == 1) or (c[0] == 2):
                areaStr += f"{traveller._catchment._vertices[c[1]].area:{self._formattingOptions['area_table']['percision']}},"
        areaStr += '-99'

        values = areaStr.split(',')
        formatted_values = (
            f"{resources.rorb.AREA_TABLE_HEADER}"
            f"{self._makeTable(values, 'area_table')}"
        )

        return formatted_values

    def _fracImpStr(self, code: list, traveller: Traveller) -> str:
        """Format the fraction impervious string according to the RORB manual.

        Parameters
        ----------
        code : tuple
            A coded tuple with:

            [0] - The command code.
            [1] - The position of the traveller when the command code was created.

        traveller : Traveller
            The traveller traversing this catchment.

        Returns:
        -------
        str
            A fraction impervious string for the control file.
        """
        fStr = f"{resources.rorb.FI_TABLE_HEADER} 1,"
        for c in code:
            if (c[0] == 1) or (c[0] == 2):
                fStr += f"{traveller._catchment._vertices[c[1]].fi:{self._formattingOptions['fi_table']['percision']}},"
        fStr += ' -99'

        values = fStr.split(',')
        formatted_values = (
            f"{values[0]} ,\n"
            f"{self._makeTable(values[1:], 'fi_table')}"
        )

        return formatted_values

    def _makeTable(self, value: list, table: str) -> str:
        """Format a table string according to the RORB manual.

        Parameters
        ----------
        value : list
            A list of values to be formatted.
        table : str
            The name of the table to be formatted.

        Returns:
        -------
        str
            A formatted table string for the control file.
        """
        formatted_values = ""
        for i, val in enumerate(value[:-1]):
            if (i % 5 == 0) and (i != 0):
                formatted_values += f"\n{val:{self._formattingOptions[table]['column_width']}},"
            else:
                formatted_values += f"{val:{self._formattingOptions[table]['column_width']}},"
        formatted_values += f"\n{value[-1]}"

        return formatted_values

    @property
    def state(self):
        return (self._stateVector)

    @state.setter
    def state(self):
        raise AttributeError('State vector is generated not set')

class GraphicsBlock():
    """Builds the graphics block for the RORB control file.
    """

    def __init__(self) -> None:
        self._idMap = {}
        self._nodeVector = []
        self._reachVector = []
        self._nodeID = self._idGenerator()
        self._reachID = self._idGenerator()

        resources_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'resources')
        with open(os.path.join(resources_dir, 'formatting.json'), 'r') as f:
            self._formattingOptions = json.load(f)

    def step(self, code: tuple, traveller: Traveller) -> None:
        """Determine graphical information at each catchment position while travelling.

        Parameters
        ----------
        code : Tuple[int, int]
            A coded tuple with:

            [0] - The command code.
            [1] - The position of the traveller when the command code was created.

        traveller : Traveller
            The traveller traversing this catchment.
        """
        self._nodeDisplay(code, traveller)
        self._reachDisplay(code, traveller)

    def build(self, *, title: str = "REACH", version: str = "6.45", preserve_aspect: bool = False) -> str:
        """Build the graphical block string for the .catg file.
        
        Returns:
        -------
        str
            The graphical block string for the .catg file.
        """
        self._replaceIDTags(self._nodeVector)
        self._replaceIDTags(self._reachVector)
        self._normalizeCoordinates(preserve_aspect=preserve_aspect)
        if version == "6.45":
            header = resources.rorb.GRAPHICAL_HEADER.replace("REACH\n", f"{title}\n", 1)
        elif version == "002":
            header = (
                f"{title}\nC RORB_GE 002\nC\nC {title}\nC\n"
                "C #FILE COMMENTS\nC   0\nC\nC #SUB-AREA AREA COMMENTS\nC   0\nC\n"
                "C #IMPERVIOUS FRACTION COMMENTS\nC   0\nC\nC #BACKGROUND IMAGE\nC  T  F\nC\n"
            )
        else:
            raise ValueError(f"Unknown graphical export version {version!r}")

        graphicalStr = (
            f"{header}"
            f"{self._generateNodeString()}"
            f"{resources.rorb.LEADING_TOKEN}\n"
            f"{self._generateReachString()}"
            f"{resources.rorb.GRAPHICAL_TAIL}"
        )

        return graphicalStr

    def _replaceIDTags(self, vector: list) -> None:
        """Replace the ID tags in the vector with the ID generated by the ID generator.
        
        Parameters
        ----------
        vector : list
            The vector to replace the ID tags in.
        """
        for i, row in enumerate(vector):
            for k, v in row.items():
                if v in self._idMap:
                    vector[i][k] = self._idMap[v]

    def _normalizeCoordinates(self, scale: float = 90.0, shift: float = 2.5, *, preserve_aspect: bool = False) -> None:
        """Normalize the coordinates of the catchment to fit within the RORB GE window.

        Parameters
        ----------
        scale : float
            The scale factor to apply to the coordinates.
        shift : float
            The shift factor to apply to the coordinates.
        """
        if not self._nodeVector:
            return
        xs = [row["x"] for row in self._nodeVector]
        ys = [row["y"] for row in self._nodeVector]
        min_x, min_y = min(xs), min(ys)
        range_x, range_y = max(xs) - min_x, max(ys) - min_y
        shared = max(range_x, range_y)
        if shared <= 0:
            raise ValueError("Graphical node coordinate extent must be nondegenerate")
        denom_x = shared if preserve_aspect else range_x
        denom_y = shared if preserve_aspect else range_y
        for row in (*self._nodeVector, *self._reachVector):
            row["x"] = (row["x"] - min_x) / denom_x * scale + shift if denom_x else shift
            row["y"] = (row["y"] - min_y) / denom_y * scale + shift if denom_y else shift

    def _generateNodeString(self) -> str:
        """Generates the display information string for the nodes.

        Returns:
            A formated display string of the node data, compatible with RORB GE.
        """
        nodeStr = resources.rorb.NODE_HEADER
        nodeStr += f"{resources.rorb.LEADING_TOKEN}{len(self._nodeVector):>7}\n"

        for row in self._nodeVector:
            nodeStr += resources.rorb.LEADING_TOKEN
            for item in row:
                nodeStr += f"{row[item]:{self._formattingOptions['node'][item]}}"
            nodeStr += f"\n{resources.rorb.LEADING_TOKEN}\n"

        return nodeStr

    def _generateReachString(self) -> str:
        """Generates the display information string for the reaches.

        Returns:
            A formated display string of the reach data, compatible with RORB GE.
        """
        reachStr = resources.rorb.REACH_HEADER
        reachStr += f"{resources.rorb.LEADING_TOKEN}{len(self._reachVector):>7}\n"

        for row in self._reachVector:
            reachStr += resources.rorb.LEADING_TOKEN
            for item in row:
                if (item == 'x') or (item == 'y'):
                    reachStr += f"\n{resources.rorb.LEADING_TOKEN}"
                reachStr += f"{row[item]:{self._formattingOptions['reach'][item]}}"
            reachStr += "\n"

        return reachStr

    def _nodeDisplay(self, code: tuple, traveller: Traveller) -> None:
        """Add display information for a node to the node vector.

        The node vector holds the ordered information (in order of travel) for each node in the catchment.

        Parameters
        ----------
        code : Tuple[int, int]
            A coded tuple with:

            [0] - The command code.
            [1] - The position of the node to be displayed.

        traveller : Traveller
            The traveller traversing this catchment.
        """
        pos = code[1]
        if code[0] in (1, 2, 5):
            node = traveller.getNode(pos)
            x, y = node.coordinates()
            prnt = 70 if isinstance(node, Confluence) and node.isOut else 0

            ds_node = traveller.getNode(traveller.down(pos))
            ds_name = f"<{ds_node.name}>"

            # Order according to the column order in the control vector.
            data = {
                'id': f"<{node.name}>",
                'x': x,
                'y': y,
                'icon': 1,
                'basin': int(isinstance(node, Basin)),
                'end': int(node.isOut) if isinstance(node, Confluence) else 0,
                'ds': ds_name,
                'name': f" {node.name}",
                'area': node.area if isinstance(node, Basin) else 0,
                'fi': node.fi if isinstance(node, Basin) else 0,
                'print': prnt,
                'excess': 0,
                'comment': 0
            }

            self._idMap[data['id']] = next(self._nodeID)
            self._nodeVector.append(data)

    def _reachDisplay(self, code: tuple, traveller: Traveller) -> None:
        """Add display information for a reach to the reach vector.

        The reach vector holds the ordered information (in order of travel) for each reach in the catchment.

        Parameters
        ----------
        code : Tuple[int, int]
            A coded tuple with:

            [0] - The command code.
            [1] - The position of the reach to be displayed.

        traveller : Traveller
            The traveller traversing this catchment.
        """
        pos = code[1]
        if code[0] in (1, 2, 5):
            reach = _legacy_reach(traveller, pos)
            if reach is None:
                return
            operands = _legacy_reach_operands(reach)
            ep = reach.getEnd().coordinates()
            sp = reach.getStart().coordinates()
            x = (ep[0] - sp[0]) / 2 + sp[0]
            y = (ep[1] - sp[1]) / 2 + sp[1]

            # Order according to the column order in the control vector.
            data = {
                'id': f"<{reach.name}>",
                'name': f" {reach.name}",
                'us': f"<{traveller.getNode(pos).name}>",
                'ds': f"<{traveller.getNode(traveller.down(pos)).name}>",
                'translation': 0,
                'type': reach.type.value,
                'print': 0,
                'length': reach.length() / 1000,
                'slope': Decimal(operands[1]) if len(operands) == 2 else reach.slope,
                'npoints': 1,
                'comment': 0,
                'x': x,
                'y': y,
            }

            self._idMap[data['id']] = next(self._reachID)
            self._reachVector.append(data)


    @staticmethod
    def _idGenerator():
        """Generate a unique ID for each node and reach in the catchment.
        """
        i = 0
        while True:
            i += 1
            yield i

class RORB(Model):
    """Create a RORB GE control vector for input to the RORB runoff routing model.
    """

    def __init__(self):
        pass

    def getVector(self, traveller: Traveller) -> str:
        traveller.next()
        vectorBlock = VectorBlock()
        graphicBlock = GraphicsBlock()

        while(traveller._pos != traveller._endSentinel):
            vectorBlock.step(traveller)
            graphicBlock.step(vectorBlock.state[-1], traveller)

        return graphicBlock.build() + vectorBlock.build(traveller)

def _effective_print_flag(node: OrderedNode) -> int:
    return (70 if node.outlet else 0) if node.print_flag is None else node.print_flag


def _validate_ordered_print_nodes(
    controls: Sequence[OrderedControl], nodes: Sequence[OrderedNode], reaches: Sequence[OrderedReach]
) -> None:
    """Validate the bounded non-annotated 6.45 ordinary multi-print binding."""
    points = {}
    for node in nodes:
        flag = _effective_print_flag(node)
        if type(flag) is not int or flag not in (0, 70) or (node.outlet and flag != 70):
            raise ValueError("GE 6.45 supports only node print flags 0/70 with a printed outlet")
        if flag == 70:
            points[node.identifier] = node
    count = sum(control.code == 7 for control in controls)
    if len(points) != count:
        raise ValueError("Graphical print count differs from the ordinary code-7 vector")
    if count == 1:
        return  # Preserve the historical single-print caller contract.
    names = [node.name for node in points.values()]
    if any(node.source or not node.name for node in points.values()) or len(set(names)) != count:
        raise ValueError("Multiple graphical prints require distinct named non-source nodes")
    if len({reach.length_km for reach in reaches}) != len(reaches):
        raise ValueError("Multiple graphical prints require unique reach lengths in this profile")
    by_id = {node.identifier: node for node in nodes}
    current: int | None = None
    stack: list[int] = []
    reach_iter = iter(reaches)
    for control in controls:
        code = control.code
        if code in (1, 2, 5):
            reach = next(reach_iter)
            start = by_id.get(reach.upstream)
            if (start is None or start.downstream != reach.downstream
                    or start.source != (code in (1, 2))
                    or (code == 1 and current is not None)
                    or (code != 1 and current != reach.upstream)):
                raise ValueError("Computational route disagrees with its graphical endpoints or source role")
            current = reach.downstream
        elif code == 3:
            if current is None:
                raise ValueError("Graphical store requires a running hydrograph")
            stack.append(current)
            current = None
        elif code == 4:
            if current is None or not stack or stack.pop() != current:
                raise ValueError("Graphical join requires both branches at the same node")
        elif code == 7:
            point = points.pop(current, None) if current is not None else None
            if point is None or point.name != control.physical_print:
                raise ValueError("Code-7 location does not match the graphical print node label")
    if points or stack or current != next(node.identifier for node in nodes if node.outlet):
        raise ValueError("Graphical multi-print vector does not close at its outlet")


def render_ordered_catg(
    title: str,
    controls: Sequence[OrderedControl],
    areas_km2: Sequence[Decimal],
    impervious_fractions: Sequence[Decimal],
    *,
    explicit_reach_types: bool,
    nodes: Sequence[OrderedNode] = (),
    reaches: Sequence[OrderedReach] = (),
    reach_header: int | None = None,
    impervious_table: ImperviousTableMode | None = None,
) -> str:
    """Public ordered RORB_GE writer, independent of GIS traversal.

    Graphical XY is display-only. Physical lengths come exclusively from the
    ordered controls and explicit graphical-reach length fields. No generated
    control is inferred from normalized display coordinates.
    """
    title = _ordered_label(title, "Catchment title")
    if not title:
        raise ValueError("Catchment title cannot be empty")
    if (nodes or reaches) and any(control.code in (8, 18) for control in controls):
        raise ValueError("Graphical translation bindings are not yet native-qualified")
    if (nodes or reaches or explicit_reach_types) and any(control.code in (6, 16) for control in controls):
        raise ValueError("Nonempty graphical storage encoding is not yet supported")
    if (nodes or reaches) and any(control.transfer is not None for control in controls):
        raise ValueError("Nonempty graphical transfer records are not characterised")
    vector = VectorBlock().build_ordered(controls, areas_km2, impervious_fractions,
                                         explicit_reach_types=explicit_reach_types,
                                         reach_header=reach_header, impervious_table=impervious_table)
    if not areas_km2 and not nodes and not reaches and not explicit_reach_types:
        # The characterised prescribed-only source has the compact empty header.
        return f"{title}\nC RORB_GE 002\nC END RORB_GE\n" + vector
    if not nodes and not reaches and not explicit_reach_types:
        return (
            f"{title}\nC RORB_GE 002\nC #NODES\nC 0\nC #REACHES\nC 0\n"
            "C #STORAGES\nC 0\nC #INFLOW/OUTFLOW\nC 0\nC END RORB_GE\nC\n" + vector
        )
    if not nodes or not reaches or len(reaches) != len(nodes) - 1:
        raise ValueError("Edited RORB_GE 6.45 requires explicit ordered graphical nodes and reaches")
    if [n.identifier for n in nodes] != list(range(1, len(nodes) + 1)):
        raise ValueError("Graphical node IDs must be consecutive and source ordered")
    if [r.identifier for r in reaches] != list(range(1, len(reaches) + 1)):
        raise ValueError("Graphical reach IDs must be consecutive and source ordered")
    source_nodes = [node for node in nodes if node.source]
    if (
        len(source_nodes) != len(areas_km2)
        or any(
            node.area_km2 != area or node.impervious_fraction != fraction
            for node, area, fraction in zip(source_nodes, areas_km2, impervious_fractions, strict=True)
        )
    ):
        raise ValueError("Graphical source order, area or FI disagrees with ordered computational sources")
    route_controls = [control for control in controls if control.code in (1, 2, 5)]
    if (
        len(route_controls) != len(reaches)
        or any(
            (reach.length_km, reach.reach_type, reach.slope_percent)
            != (control.length_km, control.reach_type, control.slope_percent)
            for reach, control in zip(reaches, route_controls, strict=True)
        )
    ):
        raise ValueError("Graphical reach order, physical length, type or slope disagrees with ordered controls")
    if sum(n.outlet for n in nodes) != 1:
        raise ValueError("Exactly one graphical outlet is required")
    _validate_ordered_print_nodes(controls, nodes, reaches)
    ids = {n.identifier for n in nodes}
    for node in nodes:
        if not math.isfinite(node.x) or not math.isfinite(node.y) or node.downstream not in (*ids, 0):
            raise ValueError(f"Graphical node {node.identifier} has invalid XY or downstream reference")
        _ordered_number(node.area_km2, "Graphical node area", places=6)
        _ordered_number(node.impervious_fraction, "Graphical node impervious fraction", places=6)
        if node.impervious_fraction > 1:
            raise ValueError("Graphical node impervious fraction exceeds 1")
        _ordered_graphical_name(node.name, "Graphical node name", 3)
    for reach in reaches:
        if (reach.upstream not in ids or reach.downstream not in ids
                or not math.isfinite(reach.x) or not math.isfinite(reach.y)):
            raise ValueError(f"Graphical reach {reach.identifier} has invalid endpoints or XY")
        _reach_operands(reach.reach_type, reach.length_km, reach.slope_percent, graphical=True)
        _ordered_graphical_name(reach.name, "Graphical reach name", 9)
    graphics = GraphicsBlock()
    graphics._nodeVector = [{
        "id": n.identifier, "x": n.x, "y": n.y, "icon": 1.0, "basin": int(n.source),
        "end": int(n.outlet), "ds": n.downstream, "name": _ordered_graphical_name(n.name, "Graphical node name", 3),
        "area": n.area_km2, "fi": n.impervious_fraction,
        "print": _effective_print_flag(n), "excess": 0, "comment": 0,
    } for n in nodes]
    graphics._reachVector = [{
        "id": r.identifier, "name": _ordered_graphical_name(r.name, "Graphical reach name", 9), "us": r.upstream,
        "ds": r.downstream, "translation": 0, "type": r.reach_type.value, "print": 0,
        "length": r.length_km, "slope": r.slope_percent if r.slope_percent is not None else 0.0,
        "npoints": 1, "comment": 0,
        "x": r.x, "y": r.y,
    } for r in reaches]
    return graphics.build(title=title, version="6.45" if explicit_reach_types else "002",
                          preserve_aspect=True) + vector

