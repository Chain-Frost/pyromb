from __future__ import annotations

import json
import math
import os
from collections.abc import Sequence
from copy import copy
from dataclasses import dataclass, replace
from decimal import Decimal, DecimalException
from typing import Literal

from .. import resources
from ..core.attributes.basin import Basin
from ..core.attributes.confluence import Confluence
from ..core.attributes.reach import Reach, ReachType
from ..core.traveller import Traveller
from ..core.model import Model
from .ge_format import (
    CatgProfile,
    Point,
    attached_print_record,
    background_record,
    checked_field,
    coordinate_records,
    fixed_record,
    graphical_header,
    graphical_name,
    graphical_transfer_section,
    normalize_points,
    validate_decimal_places,
    validate_text,
    validate_title,
    validate_unique_names,
)
from .output_selection import (
    graphical_output_fields,
    graphical_print_flag,
    validate_interstation_names,
    validate_station_name,
)
from .storage import CatgStorage
from .storage_graphics import storage_annotated_rows, storage_graphic_rows
from .transfer_graphics import GraphicalTransferFields
from .catg_transfers import CatgPrescribedAsset, CatgStoredHydrograph, CatgTransfer, transfer_records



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
    physical_print_label: str | None = None
    raw_excess: bool = False
    terminal_excess: Literal[0, 7] = 0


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
    additional_midpoints: tuple[Point, ...] = ()
    # Translated links retain inactive editor length/type/slope fields.
    translation_increments: int | None = None
    translation_print: bool = False


@dataclass(frozen=True)
class _AnnotatedRoute:
    """Binding derived from checked native ordinal and physical source records."""

    reach: OrderedReach
    node: OrderedNode

    def label(self, code: int) -> str:
        """Write the native reach/source annotation using actual bound ordinals."""
        name = graphical_name(self.reach.name, "Graphical reach name", 9).strip()
        prefix = f"Reach {self.reach.identifier}"
        if code in (1, 2):
            source = graphical_name(self.node.name, "Graphical source name", 3).strip()
            if not source:
                raise ValueError("Annotated routes require an explicit source label")
            prefix += f" node {self.node.identifier} Sub-area {source},"
        if code == 1:
            description = "Generate rainfall excess h'graph and route downstream"
        elif code == 2:
            description = "Generate rainfall excess h'graph, add to running h'graph, and route downstream"
        elif code == 5:
            description = "Route running h'graph downstream"
        else:
            raise ValueError("Uncharacterised annotated reach control")
        return f"{prefix} Reach {name} - {description}"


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
        validate_decimal_places(value, places, what)
    return str(value)


def _ordered_label(value: str, what: str) -> str:
    validate_text(value, what)
    if "," in value:
        raise ValueError(f"{what} cannot contain commas")
    return value


def _ordered_print_location(value: str, *, dummy: bool = False) -> str:
    """Check a following physical location record without interpreting it as a control."""
    label = _ordered_label(value, "Physical print-location label")
    if label == "0" or label == "C" or label.startswith(("C ", "C\t")):
        raise ValueError("The physical print-location record cannot be a zero terminator or comment")
    if dummy:
        validate_station_name(label)
    return label


def _ordered_graphical_name(value: str, what: str, width: int) -> str:
    """Reserve a leading field separator and reject fixed-column overflow."""
    return graphical_name(value, what, width)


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
        _annotated_routes: tuple[_AnnotatedRoute, ...] = (),
        _unprinted_outlet: bool = False,
        graphical_translation: bool = False,
    ) -> str:
        """Render ordered records without reconstructing their order from drawing XY."""
        if len(areas_km2) != len(impervious_fractions):
            raise ValueError("One impervious fraction is required for each ordered source area")
        if any(not isinstance(a, Decimal) or not a.is_finite() or a <= 0 for a in areas_km2):
            raise ValueError("Source area must be a finite positive Decimal")
        area_free = not areas_km2
        if area_free and (
            explicit_reach_types or not controls or controls[0].code != 9
            or any(record.code not in (3, 4, 5, 6, 7, 8, 9, 16, 18) for record in controls)
            or any(not isinstance(record.transfer, CatgTransfer) or record.transfer.direction != 1
                   or record.transfer.reach_count or record.transfer.store_id
                   or not isinstance(record.transfer.definition, CatgPrescribedAsset)
                   for record in controls if record.code == 9)
        ):
            raise ValueError("Area-free ordered controls require the prescribed-only headless profile")
        mode = _reach_header(explicit_reach_types, reach_header)
        natural_reaches = all(record.reach_type is ReachType.NATURAL for record in controls)
        annotated = bool(_annotated_routes)
        if _unprinted_outlet and not annotated:
            raise ValueError("An unprinted outlet requires explicit annotated graph binding")
        if annotated and (explicit_reach_types or mode != 1 or len(_annotated_routes) != sum(
            record.code in (1, 2, 5) for record in controls
        ) or any(record.code not in (1, 2, 3, 4, 5, 6, 7, 9, 16, 19, "7.1", "7.2") for record in controls)):
            raise ValueError("Annotated routes require the bounded implicit-natural ordinary control sequence")
        lines = [str(mode)]
        running = False
        stack_depth = 0
        total_reaches = sum(record.code in (1, 2, 5, 11, 12, 15) for record in controls)
        distributed_end = 0
        stored_ids: set[int] = set()
        previous_asset: CatgPrescribedAsset | None = None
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
            # Legacy adjacent code-1 sources accumulate. Only code 3 clears the running branch.
            if not running and code not in (1, 11, 9, 19):
                raise ValueError(f"Control {code} requires a running hydrograph")
            if code in (9, 19):
                if explicit_reach_types:
                    raise ValueError("Graphical transfer records are not characterised")
                if record.length_km is not None or record.physical_print or label:
                    raise ValueError("Transfer controls cannot carry ordinary reach or print operands")
                transfer = record.transfer
                if not isinstance(transfer, CatgTransfer):
                    raise ValueError("Expected a typed transfer operand")
                definition = transfer.definition
                if isinstance(definition, CatgStoredHydrograph):
                    if definition.native_id not in stored_ids:
                        raise ValueError("Unresolved stored hydrograph ID")
                    if transfer.direction == 1 and not transfer.reach_count:
                        running = True
                elif transfer.store_id:
                    if transfer.store_id in stored_ids:
                        raise ValueError("Duplicate stored hydrograph ID")
                    stored_ids.add(transfer.store_id)
                if isinstance(definition, CatgPrescribedAsset):
                    expected_series = 1 if previous_asset is None else previous_asset.series_ordinal + 1
                    if definition.series_ordinal != expected_series:
                        raise ValueError("Prescribed STM series must be consumed in native order")
                    if previous_asset is not None and (definition.filename, definition.sha256) != (
                        previous_asset.filename, previous_asset.sha256
                    ):
                        raise ValueError("All prescribed series must bind the same explicit STM asset")
                    previous_asset = definition
                if transfer.reach_count:
                    # Only the typed model knows the physical IDs. Check ordinal coverage here.
                    if reaches < distributed_end:
                        raise ValueError("Distributed transfer reach populations overlap")
                    count = transfer.reach_count
                    distributed_end = total_reaches if count == -1 else min(total_reaches, reaches + count)
                    if distributed_end == reaches or len(transfer.reach_ids) != distributed_end - reaches:
                        raise ValueError("Distributed transfer requires the effective remaining reach population")
                elif area_free:
                    running = True
                elif not running:
                    raise ValueError("Concentrated transfer requires a running hydrograph")
                lines.extend(transfer_records(code, transfer))
                continue
            if code in (6, 16):
                if explicit_reach_types:
                    raise ValueError("Nonempty graphical storage encoding is not yet supported")
                if not isinstance(record.storage, CatgStorage) or record.length_km is not None or record.physical_print:
                    raise ValueError("Storage requires typed operands and no reach or physical-print operand")
                if annotated:
                    lines.append(f"{code}, Storage")
                    lines.extend(storage_annotated_rows(record.storage))
                else:
                    lines.append(f"{code}, {label}" if label else str(code))
                    lines.extend(record.storage.records())
                continue
            if code in (1, 2, 5, 11, 12, 15):
                if record.physical_print:
                    raise ValueError(f"Control {code} cannot carry a physical print label")
                operands = _reach_operands(
                    record.reach_type, record.length_km, record.slope_percent,
                    graphical=explicit_reach_types or annotated,
                )
                if mode and mode != record.reach_type.value:
                    raise ValueError("Homogeneous reach header disagrees with the physical reach type")
                if mode == 1 and code == 2 and explicit_reach_types:
                    raise ValueError("Code 2 needs the characterised explicit-reach encoding")
                tokens = (str(code), *((str(record.reach_type.value),) if mode == 0 else ()),
                          *operands, "-99")
                if annotated:
                    if label:
                        raise ValueError("Annotated route labels derive from explicit node/reach bindings; independent labels are refused")
                    lines.append(", ".join((*tokens, _annotated_routes[reaches].label(code))))
                elif explicit_reach_types:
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
                if explicit_reach_types and not graphical_translation:
                    raise ValueError("Graphical translation requires a validated link binding")
                if record.physical_print:
                    raise ValueError("Translation cannot carry a physical print operand")
                shift = validate_translation_increments(record.translation_increments)
                lines.append(f"{code},{shift},-99" + (f", {label}" if label else ""))
            elif code in (3, 4, 14):
                if record.physical_print:
                    raise ValueError(f"Control {code} cannot carry print operands")
                if code == 3:
                    stack_depth += 1
                    running = False
                elif not stack_depth:
                    raise ValueError(f"Control {code} requires a stored hydrograph")
                else:
                    stack_depth -= 1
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
        if stack_depth:
            raise ValueError("Ordered controls leave unjoined stored hydrographs")
        if (
            sources != len(areas_km2)
            or (not reaches and not (area_free and any(record.code in (6, 16) for record in controls)))
            or prints < 1
            or (controls[-1].code not in (1, 2, 5) if _unprinted_outlet
                else controls[-1].code not in (7, "7.1"))
            or (controls[0].code == 11 and (prints != 1 or controls[-1].code != 7))
        ):
            raise ValueError("Ordered control/source/print counts are inconsistent")
        if any(record.code == "7.2" for record in controls):
            validate_interstation_names(
                tuple(record.physical_print for record in controls if record.code in (7, "7.2")),
                named_outlet=controls[-1].code == 7,
            )
        if area_free:
            if impervious_table not in (None, "none"):
                raise ValueError("Area-free ordered controls cannot carry a per-source impervious table")
            return "\n".join((*lines, "0")) + "\n"
        lines.extend(("0", resources.rorb.AREA_TABLE_HEADER.rstrip("\n")))
        area_tokens = [*(
            checked_field(a, ">33.5f", "Source area").strip() if annotated else _ordered_number(a, "Source area")
            for a in areas_km2
        ), "-99"]
        lines.append(self._makeTable(area_tokens, "area_table"))
        lines.append(resources.rorb.FI_TABLE_HEADER.rstrip("\n"))
        for fraction in impervious_fractions:
            _ordered_number(fraction, "Impervious fraction")
            if fraction > 1:
                raise ValueError("Impervious fractions must be in [0, 1]")
        station_fi = annotated and _station_layout(tuple(c.code for c in controls)) == "dummy"
        explicit_fi = explicit_reach_types and mode == 0
        table = impervious_table
        if table is None:
            table = "per-source" if explicit_fi or (station_fi and any(impervious_fractions)) else "none"
        if table not in ("none", "per-source"):
            raise ValueError("Unknown impervious table mode")
        if table == "per-source":
            if not (explicit_fi or station_fi):
                raise ValueError("Per-source impervious tables require the characterised explicit reach profile")
            fraction_tokens = [
                checked_field(f, ">13.5f", "Impervious fraction").strip() if station_fi else str(f)
                for f in impervious_fractions
            ] + ["-99"]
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

@dataclass(frozen=True)
class _StorageDrawing:
    """Native ordinal references resolved by the ordered control walk."""

    storage: CatgStorage
    code: int
    inlet: int
    outlet: int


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

    def build(
        self,
        *,
        title: str = "REACH",
        version: str | None = None,
        preserve_aspect: bool = False,
        profile: CatgProfile | None = None,
        background_reference: str | None = None,
        _storage_edges: tuple[_StorageDrawing, ...] = (),
        transfer_rows: tuple[GraphicalTransferFields, ...] = (),
    ) -> str:
        """Build a fresh graphical block without mutating the raw drawing.

        The old version argument remains supported. Annotated profiles require
        matching computational bindings supplied by the typed authoring owner;
        this low-level block does not validate those computational semantics.
        """
        if profile is None:
            if version is None or version == "6.45":
                profile = CatgProfile.GE_645
            elif version == "002":
                profile = CatgProfile.GE_002
            else:
                raise ValueError(f"Unknown graphical export version {version!r}")
        elif version is not None and version != profile.version:
            raise ValueError("Graphical version and explicit profile disagree")
        drawing = copy(self)
        drawing._nodeVector = [dict(row) for row in self._nodeVector]
        drawing._reachVector = [dict(row) for row in self._reachVector]
        drawing._replaceIDTags(drawing._nodeVector)
        drawing._replaceIDTags(drawing._reachVector)
        drawing._validate_references()
        rows = drawing._normalizeCoordinates(preserve_aspect=preserve_aspect, transfer_rows=transfer_rows)
        transfer_section = graphical_transfer_section(
            rows, profile=profile, node_positions={r["id"]: (r["x"], r["y"]) for r in drawing._nodeVector},
        ) if rows else ""
        return (
            graphical_header(title, profile, reference=background_reference)
            + drawing._generateNodeString()
            + f"{resources.rorb.LEADING_TOKEN}\n"
            + drawing._generateReachString(profile)
            + drawing._graphical_tail(_storage_edges, transfer_section)
        )

    def _graphical_tail(self, edges: tuple[_StorageDrawing, ...], transfer_section: str) -> str:
        if transfer_section:
            if edges:
                raise ValueError("Combined graphical storage and transfers require separate evidence")
            return "C\nC #STORAGES\nC      0\nC\n" + transfer_section + "C\nC END RORB_GE\nC\n"
        if not edges:
            return resources.rorb.GRAPHICAL_TAIL
        nodes = {node["id"]: node for node in self._nodeVector}
        lines = ["C", "C #STORAGES", f"C{len(edges):7}"]
        for ordinal, edge in enumerate(edges, 1):
            # Schematic icon only. Use the midpoint of the already normalised
            # physical endpoints. Never turn the edge into a routing reach.
            start, end = nodes[edge.inlet], nodes[edge.outlet]
            lines.extend(storage_graphic_rows(
                edge.storage, ordinal, edge.inlet, edge.outlet,
                x=(start["x"] + end["x"]) / 2, y=(start["y"] + end["y"]) / 2, code=edge.code,
            ))
        return "\n".join((*lines, "C", "C #INFLOW/OUTFLOW", "C      0", "C", "C END RORB_GE", "C", ""))

    def _replaceIDTags(self, vector: list) -> None:
        """Resolve only typed legacy identity tags, never unrelated display values."""
        for row in vector:
            for key in ("id", "us", "ds"):
                if key not in row:
                    continue
                value = row[key]
                if isinstance(value, tuple):
                    if value not in self._idMap:
                        raise ValueError(f"Unknown graphical identity {value!r}")
                    row[key] = self._idMap[value]

    def _normalizeCoordinates(
        self, scale: float = 90.0, shift: float = 2.5, *, preserve_aspect: bool = False,
        transfer_rows: tuple[GraphicalTransferFields, ...] = (),
    ) -> tuple[GraphicalTransferFields, ...]:
        """Normalize schematic coordinates only, including every reach midpoint."""
        points = [(row["x"], row["y"]) for row in self._nodeVector]
        for row in self._reachVector:
            points.extend(((row["x"], row["y"]), *row.get("additional_midpoints", ())))
        points.extend(point for item in transfer_rows for point in item.points)
        transformed = iter(normalize_points(points, preserve_aspect=preserve_aspect, scale=scale, shift=shift))
        for row in self._nodeVector:
            row["x"], row["y"] = next(transformed)
        for row in self._reachVector:
            row["x"], row["y"] = next(transformed)
            if "additional_midpoints" in row:
                row["additional_midpoints"] = tuple(next(transformed) for _ in row["additional_midpoints"])

        return tuple(replace(item, points=(next(transformed), next(transformed), next(transformed)))
                     for item in transfer_rows)

    def _validate_references(self) -> None:
        """Check native ordinal domains and references, independently of display labels."""
        for kind, rows in (("node", self._nodeVector), ("reach", self._reachVector)):
            ids = [row["id"] for row in rows]
            if any(type(identifier) is not int for identifier in ids) or sorted(ids) != list(range(1, len(rows) + 1)):
                raise ValueError(f"Graphical {kind} IDs must be unique consecutive native ordinals")
        nodes = {row["id"] for row in self._nodeVector}
        for row in self._nodeVector:
            if type(row["ds"]) is not int or (row["ds"] != 0 and row["ds"] not in nodes):
                raise ValueError("Graphical node downstream reference is not a native node ordinal")
        for row in self._reachVector:
            if any(type(row[key]) is not int or row[key] not in nodes for key in ("us", "ds")):
                raise ValueError("Graphical reach endpoint is not a native node ordinal")

    def _generateNodeString(self) -> str:
        """Format checked node rows in the existing resource-schema order."""
        schema = self._formattingOptions["node"]
        validate_unique_names(tuple(row["name"].strip() for row in self._nodeVector), "node")
        count = checked_field(len(self._nodeVector), ">7", "node count")
        parts = [resources.rorb.NODE_HEADER, f"C{count}\n"]
        for row in self._nodeVector:
            fields = {key: value for key, value in row.items() if key != "physical_print_label"}
            attachment = row.get("physical_print_label")
            if attachment is not None and row["print"] not in (70, 71, 72):
                raise ValueError("An attached physical label requires native print flag 70/71/72")
            parts.extend((fixed_record(fields, schema, section="node"), "\n",
                          attached_print_record(attachment) if attachment is not None else "C\n"))
        return "".join(parts)

    def _generateReachString(self, profile: CatgProfile = CatgProfile.GE_645) -> str:
        """Format checked reach rows and the corresponding X/Y continuation records."""
        formatting = self._formattingOptions["reach"]
        schema = {name: spec for name, spec in formatting.items() if name not in ("x", "y")}
        validate_unique_names(tuple(row["name"].strip() for row in self._reachVector), "reach")
        count = checked_field(len(self._reachVector), ">7", "reach count")
        parts = [resources.rorb.REACH_HEADER, f"C{count}\n"]
        for row in self._reachVector:
            points = ((row["x"], row["y"]), *row.get("additional_midpoints", ()))
            fields = {key: value for key, value in row.items() if key not in ("x", "y", "additional_midpoints")}
            if fields["npoints"] != len(points):
                raise ValueError("Graphical reach midpoint count does not match the supplied coordinates")
            parts.extend((
                fixed_record(fields, schema, section="reach"), "\n",
                coordinate_records(points, profile, formatting["x"], formatting["y"]),
            ))
        return "".join(parts)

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
            ds_name = ("node", ds_node.name)

            # Order according to the column order in the control vector.
            data = {
                'id': ("node", node.name),
                'x': x,
                'y': y,
                'icon': 1,
                'basin': int(isinstance(node, Basin)),
                'end': int(node.isOut) if isinstance(node, Confluence) else 0,
                'ds': ds_name,
                'name': graphical_name(str(node.name), "Graphical node name", 3),
                'area': node.area if isinstance(node, Basin) else 0,
                'fi': node.fi if isinstance(node, Basin) else 0,
                'print': prnt,
                'excess': 0,
                'comment': 0
            }

            if data["id"] in self._idMap:
                raise ValueError(f"Duplicate graphical node identity {node.name!r}")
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
                'id': ("reach", reach.name),
                'name': graphical_name(str(reach.name), "Graphical reach name", 9),
                'us': ("node", traveller.getNode(pos).name),
                'ds': ("node", traveller.getNode(traveller.down(pos)).name),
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

            if data["id"] in self._idMap:
                raise ValueError(f"Duplicate graphical reach identity {reach.name!r}")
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


def _station_layout(codes: tuple[OrderedCode, ...]) -> str | None:
    """GE 6.52 T F gauge witness in seed or editor branch order."""
    for station, terminal, layout in (("7.1", "7.1", "actual"), ("7.2", 7, "dummy")):
        if codes in (
            (1, station, 5, 3, 1, 2, station, 5, 4, 2, terminal),
            (1, 2, station, 5, 3, 1, station, 5, 4, 2, terminal),
        ):
            return layout
    return None


def _validate_ordered_print_nodes(
    controls: Sequence[OrderedControl], nodes: Sequence[OrderedNode], reaches: Sequence[OrderedReach],
    *, annotated: bool = False, unprinted_outlet: bool = False, station_layout: str | None = None,
) -> tuple[_StorageDrawing, ...]:
    """Validate output binding and resolve directed storage edges while walking the controls."""
    edges: list[_StorageDrawing] = []
    terminal_actual = any(control.code == "7.1" for control in controls) if annotated else False
    terminal_flag = 0 if unprinted_outlet else 71 if terminal_actual else 70
    points = {}
    for node in nodes:
        flag = _effective_print_flag(node)
        allowed = (0, 70, 71, 72) if annotated else (0, 70)
        if type(flag) is not int or flag not in allowed or (node.outlet and flag != terminal_flag):
            raise ValueError("Graphical node print flags disagree with the selected physical outlet/profile")
        if flag:
            points[node.identifier] = node
    count = sum(control.code in (7, "7.1", "7.2") for control in controls)
    if len(points) != count:
        raise ValueError("Graphical print count differs from the ordinary code-7 vector")
    # Single-print drawings can use a short node name and a different
    # physical print label. They still need a consistent directed network.
    single_legacy = not annotated and count == 1
    if not annotated:
        if any(node.outlet != (node.downstream == 0) for node in nodes):
            raise ValueError("Only the graphical outlet may have downstream ordinal zero")
        if {r.upstream for r in reaches} != {n.identifier for n in nodes if not n.outlet}:
            raise ValueError("Every non-terminal graphical node requires exactly one downstream reach")
        sources = tuple(node.identifier for node in nodes if node.source)
        source_ids = set(sources)
        if tuple(r.upstream for r in reaches if r.upstream in source_ids) != sources:
            raise ValueError("Graphical source order disagrees with the ordered reach endpoints")
    names = [
        node.physical_print_label if annotated else node.name for node in points.values()
        if _effective_print_flag(node) != 71
    ]
    if any(node.source for node in points.values()) or any(not name for name in names) or len(set(names)) != len(names):
        raise ValueError("Graphical prints require distinct named non-source nodes")
    if annotated and station_layout is None and count not in (1, 2):
        raise ValueError("Annotated ordinary profile supports one or two print nodes")
    if unprinted_outlet and count != 1:
        raise ValueError("Unprinted outlet requires exactly one intermediate ordinary print")
    if not annotated and count > 1 and len({reach.length_km for reach in reaches}) != len(reaches):
        raise ValueError("Multiple graphical prints require unique reach lengths in this profile")
    by_id = {node.identifier: node for node in nodes}
    current: int | None = None
    stack: list[int] = []
    reach_iter = iter(reaches)
    for control in controls:
        code = control.code
        if code in (1, 2, 5, 8, 18):
            reach = next(reach_iter)
            start = by_id.get(reach.upstream)
            if (start is None or start.downstream != reach.downstream
                    or start.source != (code in (1, 2))
                    or (code == 1 and current is not None)
                    or (code != 1 and current != reach.upstream)):
                raise ValueError("Computational route disagrees with its graphical endpoints or source role")
            current = reach.downstream
        elif code in (6, 16):
            if current is None or not isinstance(control.storage, CatgStorage):
                raise ValueError("Storage needs a running hydrograph and typed operands")
            storage = control.storage
            if any(edge.storage.identifier == storage.identifier for edge in edges):
                raise ValueError("Duplicate storage identifier")
            inlet = by_id.get(current)
            outlet = by_id.get(inlet.downstream) if inlet is not None else None
            if (inlet is None or outlet is None or inlet.source or inlet.outlet or outlet.source or outlet.outlet
                    or current == outlet.identifier or any(r.upstream == current for r in reaches)
                    or any(edge.inlet == current for edge in edges) or control.label):
                raise ValueError("Storage must replace a distinct interior edge between non-source nodes")
            edges.append(_StorageDrawing(storage, int(code), current, outlet.identifier))
            current = outlet.identifier
        elif code == 3:
            if current is None:
                raise ValueError("Graphical store requires a running hydrograph")
            stack.append(current)
            current = None
        elif code == 4:
            if current is None or not stack or stack.pop() != current:
                raise ValueError("Graphical join requires both branches at the same node")
        elif code in (7, "7.1", "7.2"):
            point = points.pop(current, None) if current is not None else None
            if point is None or _effective_print_flag(point) != graphical_print_flag(code):
                raise ValueError("Control code does not bind its graphical print flag and physical node")
            label = point.physical_print_label if annotated else point.name
            if code == "7.1":
                if control.physical_print:
                    raise ValueError("Actual station name belongs to STM, not the computational CATG")
            elif not single_legacy and label != control.physical_print:
                raise ValueError("Code-7 location does not match the graphical print node label")
    if points or stack or current != next(node.identifier for node in nodes if node.outlet):
        raise ValueError("Graphical control vector does not close at its outlet")
    validate_unique_names(tuple(edge.storage.name for edge in edges), "storage")
    if len(edges) == 2 and (
        [(edge.storage.discharge_flag, edge.code) for edge in edges] != [(0, 16), (1, 6)]
        or any(edge.storage.elevation_storage is not None for edge in edges)
    ):
        raise ValueError("Two-storage drawings require distinct parametric then tabulated basins without H-S")
    return tuple(edges)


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
    profile: CatgProfile | None = None,
    background_reference: str | None = None,
    unprinted_outlet: bool = False,
    _transfer_rows: tuple[GraphicalTransferFields, ...] = (),
) -> str:
    """Public ordered RORB_GE writer, independent of GIS traversal.

    Graphical XY is display-only. Physical lengths come exclusively from the
    ordered controls and explicit graphical-reach length fields. No generated
    control is inferred from normalized display coordinates.
    """
    title = validate_title(_ordered_label(title, "Catchment title"))
    if profile is None:
        profile = CatgProfile.GE_645 if explicit_reach_types else CatgProfile.GE_002
    if not isinstance(profile, CatgProfile):
        raise ValueError("Unknown graphical profile")
    annotated = profile.requires_annotated_controls
    background_record(profile, background_reference)
    if annotated and (explicit_reach_types or _reach_header(explicit_reach_types, reach_header) != 1):
        raise ValueError("The annotated profile requires implicit natural reach mode 1")
    if type(unprinted_outlet) is not bool:
        raise ValueError("Unprinted outlet selection must be boolean")
    if unprinted_outlet and profile not in (CatgProfile.GE_652_TF, CatgProfile.GE_652_TT):
        raise ValueError("Unprinted outlet requires GE 6.52 T F or T T")
    allowed_controls = (1, 2, 3, 4, 5, 7, "7.1") if profile is CatgProfile.GE_652_TT else (1, 2, 3, 4, 5, 7)
    station_layout = None
    if profile is CatgProfile.GE_652_TF and any(c.code in ("7.1", "7.2") for c in controls):
        station_layout = _station_layout(tuple(c.code for c in controls))
        if station_layout is None or unprinted_outlet or any(n.raw_excess or n.terminal_excess for n in nodes):
            raise ValueError("GE 6.52 T F requires three actual gauges or two dummy gauges and an ordinary "
                             "outlet in the witnessed branch layout without excess selections")
        if station_layout == "actual" and any(n.physical_print_label is not None for n in nodes):
            raise ValueError("GE 6.52 T F actual gauges require blank graphical labels")
        allowed_controls = (*allowed_controls, "7.1", "7.2")
    storage_count = sum(c.code in (6, 16) for c in controls)
    if storage_count and (nodes or reaches or explicit_reach_types):
        codes = tuple(c.code for c in controls)
        if (profile is not CatgProfile.GE_652_TF or unprinted_outlet
                or codes not in ((1, 6, 5, 7), (1, 16, 5, 7), (1, 16, 3, 1, 4, 6, 5, 7))
                or any(n.raw_excess or n.terminal_excess for n in nodes)):
            raise ValueError("Unsupported graphical storage profile or control sequence")
        allowed_controls = (1, 3, 4, 5, 6, 7, 16)
    if _transfer_rows:
        if profile is not CatgProfile.GE_652_TF:
            raise ValueError("Graphical transfers require GE 6.52 T F")
        allowed_controls = (*allowed_controls, 9, 19)
    if annotated and (not nodes or not reaches or any(c.code not in allowed_controls for c in controls)):
        raise ValueError("Annotated authoring requires explicit evidenced graphical nodes, reaches and controls")
    if annotated:
        prints = tuple(c.code for c in controls if c.code in (7, "7.1", "7.2"))
        if station_layout is None and "7.1" in prints and (
            profile is not CatgProfile.GE_652_TT or prints != ("7.1",)
            or controls[-1].code != "7.1" or unprinted_outlet
        ):
            raise ValueError("GE 6.52 T T requires a single terminal actual gauge")
        if unprinted_outlet and (prints != (7,) or controls[-1].code not in (1, 2, 5)):
            raise ValueError("Unprinted outlet requires one intermediate ordinary print and final routing")
    if profile is CatgProfile.GE_002 and explicit_reach_types:
        raise ValueError("GE 002 ordered authoring does not support explicit reach types")
    translations = [control for control in controls if control.code in (8, 18)]
    graphical_translation = bool((nodes or reaches) and translations)
    if graphical_translation:
        if (profile is not CatgProfile.GE_645 or not explicit_reach_types
                or _reach_header(explicit_reach_types, reach_header) != 0
                or len(areas_km2) != 1 or len(translations) != 1
                or any(control.code not in (1, 5, 7, 8, 18) for control in controls)
                or any(control.label for control in translations)
                or tuple(c.code for c in controls if c.code == 7) != (7,)
                or controls[-1].code != 7):
            raise ValueError("Graphical translation is bounded to one link in a mixed single-source serial tree with one terminal print")
    if (nodes or reaches) and sum(c.transfer is not None for c in controls) != len(_transfer_rows):
        raise ValueError("Nonempty graphical transfer records require typed drawing bindings")
    def build_vector(annotations: tuple[_AnnotatedRoute, ...] = ()) -> str:
        return VectorBlock().build_ordered(
            controls, areas_km2, impervious_fractions, explicit_reach_types=explicit_reach_types,
            reach_header=reach_header, impervious_table=impervious_table, _annotated_routes=annotations,
            _unprinted_outlet=unprinted_outlet, graphical_translation=graphical_translation,
        )

    # Preserve established legacy diagnostic ordering; annotated records need the
    # actual validated drawing bindings before the vector can be constructed.
    vector = None if annotated else build_vector()
    if not areas_km2 and not nodes and not reaches and profile is CatgProfile.GE_002:
        # The characterised prescribed-only source has the compact empty header.
        return f"{title}\nC RORB_GE 002\nC END RORB_GE\n" + (vector if vector is not None else build_vector())
    if not nodes and not reaches and profile is CatgProfile.GE_002:
        return (
            f"{title}\nC RORB_GE 002\nC #NODES\nC 0\nC #REACHES\nC 0\n"
            "C #STORAGES\nC 0\nC #INFLOW/OUTFLOW\nC 0\nC END RORB_GE\nC\n" + (vector if vector is not None else build_vector())
        )
    if not nodes or not reaches or len(reaches) + storage_count != len(nodes) - 1:
        raise ValueError("Edited RORB_GE 6.45 requires explicit ordered graphical nodes and reaches")
    if [n.identifier for n in nodes] != list(range(1, len(nodes) + 1)):
        raise ValueError("Graphical node IDs must be consecutive and source ordered")
    if [r.identifier for r in reaches] != list(range(1, len(reaches) + 1)):
        raise ValueError("Graphical reach IDs must be consecutive and source ordered")
    if any(not node.source and (node.area_km2 != 0 or node.impervious_fraction != 0) for node in nodes):
        raise ValueError("Non-source nodes require zero area and zero impervious fraction")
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
    link_controls = [
        control for control in controls
        if control.code in (1, 2, 5) or (graphical_translation and control.code in (8, 18))
    ]
    if len(link_controls) != len(reaches):
        raise ValueError("Graphical reach order or count disagrees with ordered controls")
    for reach, control in zip(reaches, link_controls, strict=True):
        if type(reach.translation_print) is not bool:
            raise ValueError("Graphical translation print selection must be boolean")
        if control.code in (8, 18):
            shift = validate_translation_increments(reach.translation_increments)
            if shift != control.translation_increments or reach.translation_print != (control.code == 18):
                raise ValueError("Graphical translation shift/print fields disagree with ordered control")
        elif reach.translation_increments is not None or reach.translation_print:
            raise ValueError("Graphical translation fields require a corresponding ordered translation control")
        elif (reach.length_km, reach.reach_type, reach.slope_percent) != (
            control.length_km, control.reach_type, control.slope_percent
        ):
            raise ValueError("Graphical reach order, physical length, type or slope disagrees with ordered controls")
    if graphical_translation:
        # Explicit directed ordering; neither display geometry nor equal lengths bind a shift.
        outlet_id = next((node.identifier for node in nodes if node.outlet), None)
        by_id = {node.identifier: node for node in nodes}
        running = source_nodes[0].identifier
        visited = {running}
        for reach, control in zip(reaches, link_controls, strict=True):
            if (reach.upstream != running or reach.downstream not in by_id
                    or reach.downstream in visited or by_id[running].downstream != reach.downstream):
                raise ValueError("Graphical translation requires a consistent directed serial link order")
            if control.code in (8, 18) and (reach.upstream == source_nodes[0].identifier
                                           or reach.downstream == outlet_id):
                raise ValueError("Graphical translation must replace an interior non-source routing link")
            running = reach.downstream
            visited.add(running)
        if running != outlet_id or visited != set(by_id) or by_id[running].downstream != 0:
            raise ValueError("Graphical translation link order must terminate at the actual outlet")
    if sum(n.outlet for n in nodes) != 1:
        raise ValueError("Exactly one graphical outlet is required")
    storage_edges = _validate_ordered_print_nodes(
        controls, nodes, reaches, annotated=annotated, unprinted_outlet=unprinted_outlet,
        station_layout=station_layout,
    )
    ids = {n.identifier for n in nodes}
    annotations: tuple[_AnnotatedRoute, ...] = ()
    if annotated:
        by_id = {node.identifier: node for node in nodes}
        if any(r.upstream not in by_id or r.downstream not in by_id for r in reaches):
            raise ValueError("Annotated reach has an invalid node reference")
        if any(r.reach_type is not ReachType.NATURAL or r.slope_percent is not None for r in reaches):
            raise ValueError("Annotated profile currently requires natural reaches without a slope operand")
        if any(n.impervious_fraction != 0 and (not n.source or station_layout != "dummy") for n in nodes):
            raise ValueError("Annotated profile requires zero impervious fraction outside dummy station sources")
        if any((n.outlet != (n.downstream == 0)) or (n.outlet and n.source) for n in nodes):
            raise ValueError("Annotated terminal must be a non-source node with downstream ordinal zero")
        if any((n.area_km2 <= 0 if n.source else n.area_km2 != 0) for n in nodes):
            raise ValueError("Annotated source areas must be positive and non-source areas zero")
        if tuple(r.upstream for r, ctrl in zip(reaches, route_controls, strict=True) if ctrl.code in (1, 2)) != tuple(
            n.identifier for n in source_nodes
        ):
            raise ValueError("Annotated computational source order does not match graphical source ordinals")
        if profile is CatgProfile.GE_652_TF:
            raw_selected = any(n.raw_excess for n in source_nodes)
            terminal = next(node for node in nodes if node.outlet)
            if unprinted_outlet and raw_selected:
                raise ValueError("Combined raw-excess selection and unprinted terminal is not characterised")
            if not raw_selected and not storage_edges and not _transfer_rows and station_layout is None:
                if terminal.terminal_excess != 7:
                    raise ValueError("GE 6.52 T F requires explicitly selected raw excess or explicit terminal excess 7 in this bounded writer")
                if sum(_effective_print_flag(n) != 0 for n in nodes) != (1 if unprinted_outlet else 2):
                    raise ValueError("GE 6.52 T F with terminal excess 7 and no raw excess requires "
                                     + ("one intermediate print" if unprinted_outlet else "two ordinary prints"))
            if any(not n.name for n in nodes if not n.outlet) or any(not r.name for r in reaches):
                raise ValueError("GE 6.52 T F requires named nonterminal nodes and reaches")
        elif any(r.name for r in reaches):
            raise ValueError("The evidenced F F / T T profile requires blank graphical reach names")
        annotations = tuple(_AnnotatedRoute(r, by_id[r.upstream]) for r in reaches)
    excess_flags: dict[int, int] = {}
    for node in nodes:
        if (
            not math.isfinite(node.x) or not math.isfinite(node.y)
            or type(node.downstream) is not int
            or (node.downstream != 0 and node.downstream not in ids)
        ):
            raise ValueError(f"Graphical node {node.identifier} has invalid XY or downstream reference")
        _ordered_number(node.area_km2, "Graphical node area", places=6)
        _ordered_number(node.impervious_fraction, "Graphical node impervious fraction", places=6)
        if node.impervious_fraction > 1:
            raise ValueError("Graphical node impervious fraction exceeds 1")
        _ordered_graphical_name(node.name, "Graphical node name", 3)
        if type(node.raw_excess) is not bool or (node.raw_excess and (
            profile is not CatgProfile.GE_652_TF or not node.source
        )):
            raise ValueError("Raw excess requires an explicitly selected GE 6.52 T F source node")
        if type(node.terminal_excess) is not int or node.terminal_excess not in (0, 7) or (
            node.terminal_excess and (profile is not CatgProfile.GE_652_TF or not node.outlet)
        ):
            raise ValueError("Terminal excess 7 requires the GE 6.52 T F physical outlet")
        flag = _effective_print_flag(node)
        if type(flag) is not int or flag not in (0, 70, 71, 72):
            raise ValueError("Invalid graphical print flag")
        code = {0: None, 70: 7, 71: "7.1", 72: "7.2"}[flag]
        excess_flags[node.identifier] = (
            graphical_output_fields(code, source=node.source, outlet=node.outlet,
                                    raw_excess=node.raw_excess,
                                    terminal_excess=node.terminal_excess).excess_flag if annotated else 0
        )
        if node.physical_print_label is not None:
            if not annotated or flag not in (70, 71, 72):
                raise ValueError("Attached physical print label requires an annotated printed node")
            attached_print_record(node.physical_print_label)
    for reach in reaches:
        if (reach.upstream not in ids or reach.downstream not in ids
                or not math.isfinite(reach.x) or not math.isfinite(reach.y)):
            raise ValueError(f"Graphical reach {reach.identifier} has invalid endpoints or XY")
        _reach_operands(reach.reach_type, reach.length_km, reach.slope_percent, graphical=True)
        _ordered_graphical_name(reach.name, "Graphical reach name", 9)
        if not isinstance(reach.additional_midpoints, tuple) or any(
            not isinstance(point, tuple) or len(point) != 2 or any(
                type(value) not in (int, float) or not math.isfinite(value) for value in point
            ) for point in reach.additional_midpoints
        ):
            raise ValueError("Additional reach midpoints must be finite coordinate pairs in a tuple")
        if len(reach.additional_midpoints) + 1 > profile.max_midpoints:
            raise ValueError(f"{profile.value} permits at most {profile.max_midpoints} evidenced midpoint records")
    if vector is None:
        vector = build_vector(annotations)
    graphics = GraphicsBlock()
    graphics._nodeVector = [{
        "id": n.identifier, "x": n.x, "y": n.y, "icon": 1.0, "basin": int(n.source),
        "end": int(n.outlet), "ds": n.downstream, "name": _ordered_graphical_name(n.name, "Graphical node name", 3),
        "area": n.area_km2, "fi": n.impervious_fraction,
        "print": _effective_print_flag(n), "excess": excess_flags[n.identifier], "comment": 0,
        **({"physical_print_label": n.physical_print_label} if n.physical_print_label is not None else {}),
    } for n in nodes]
    graphics._reachVector = [{
        "id": r.identifier, "name": _ordered_graphical_name(r.name, "Graphical reach name", 9), "us": r.upstream,
        "ds": r.downstream, "translation": r.translation_increments or 0, "type": r.reach_type.value,
        "print": int(r.translation_print),
        "length": r.length_km, "slope": r.slope_percent if r.slope_percent is not None else 0.0,
        "npoints": 1 + len(r.additional_midpoints), "comment": 0,
        "x": r.x, "y": r.y, "additional_midpoints": r.additional_midpoints,
    } for r in reaches]
    return graphics.build(title=title, profile=profile, preserve_aspect=True,
                          background_reference=background_reference, _storage_edges=storage_edges,
                          transfer_rows=_transfer_rows) + vector

