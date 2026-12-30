"""Shared, bounded formatting primitives for the existing RORB_GE writer.

Profile recognition is not permission to author every computational feature.
The fixed-column limits are those of the retained PyRomb writer, not claimed
native maxima for later dialects. No function here accesses the filesystem.
"""

from __future__ import annotations

import math
import ntpath
import re
from collections.abc import Mapping, Sequence
from decimal import Decimal
from enum import StrEnum
from pathlib import PureWindowsPath

from ..resources import rorb
from .output_selection import validate_station_name
from .transfer_graphics import (
    GRAPHICAL_TRANSFER_COORDINATE_SPEC,
    GRAPHICAL_TRANSFER_SCHEMA,
    GraphicalTransferFields,
)

Point = tuple[float, float]
Field = str | int | float | Decimal


class CatgProfile(StrEnum):
    """Explicit graphical header and background-record variant."""

    GE_002 = "002"
    GE_645 = "6.45"
    GE_645_FF = "6.45/F F"
    GE_652_TF = "6.52/T F"
    GE_652_TT = "6.52/T T"

    @property
    def version(self) -> str:
        """Return the file version, independently of the computational mode."""
        return self.value.split("/", 1)[0]

    @property
    def flags(self) -> str:
        """Return the observed two-flag record prefix."""
        return self.value.split("/", 1)[1] if "/" in self.value else "T F"

    @property
    def max_midpoints(self) -> int:
        """Return the bounded coordinate continuation count, not the GUI limit."""
        if self is CatgProfile.GE_652_TT:
            return 5
        if self is CatgProfile.GE_645_FF:
            return 2
        return 1

    @property
    def requires_annotated_controls(self) -> bool:
        """Identify profiles needing explicit native computation bindings."""
        return self in (CatgProfile.GE_645_FF, CatgProfile.GE_652_TF, CatgProfile.GE_652_TT)


def validate_text(value: str, what: str, *, maximum: int | None = None) -> str:
    """Accept only single-record printable ASCII text, without silent stripping."""
    if (
        not isinstance(value, str)
        or value != value.strip()
        or any(not 32 <= ord(char) <= 126 for char in value)
        or (maximum is not None and len(value) > maximum)
    ):
        raise ValueError(f"{what} must be printable ASCII without surrounding whitespace or field overflow")
    return value


def validate_title(title: str) -> str:
    """Reject empty titles and text that could impersonate a graphical section."""
    validate_text(title, "Catchment title")
    if not title or title.startswith(("#", "C #", "RORB_GE", "END RORB_GE", "C RORB_GE", "C END RORB_GE")):
        raise ValueError("Catchment title is empty or resembles a reserved graphical record")
    return title


def graphical_name(value: str, what: str, width: int) -> str:
    """Reserve one separator column in a left-aligned fixed-width name field."""
    validate_text(value, what, maximum=width - 1)
    if "," in value or any(char.isspace() for char in value):
        raise ValueError(f"{what} cannot contain commas or whitespace")
    return f" {value}"


def validate_unique_names(names: Sequence[str], what: str) -> None:
    """Reject ambiguous nonempty display labels within one graphical entity kind."""
    seen: set[str] = set()
    for name in names:
        if not name:
            continue
        key = name.casefold()
        if key in seen:
            raise ValueError(f"Duplicate {what} display label {name!r}")
        seen.add(key)


def validate_decimal_places(value: Decimal, places: int, what: str) -> None:
    """Refuse loss of physical precision without context-dependent quantization."""
    if not value.is_finite():
        raise ValueError(f"{what} must be finite")
    if value:
        _, digits, exponent = value.as_tuple()
        if isinstance(exponent, int) and exponent < -places:
            extra = -places - exponent
            if extra > len(digits) or any(digits[-extra:]):
                raise ValueError(f"{what} cannot fit the RORB_GE graphical {places}-decimal field")


def attached_print_record(label: str) -> str:
    """Render an evidenced node attachment, distinct from generic comments."""
    try:
        validate_station_name(label)
    except ValueError as exc:
        raise ValueError(f"Physical print label: {exc}") from exc
    return f"C {label}\n"


def checked_field(value: Field, spec: str, what: str) -> str:
    """Format one existing schema field, reserving a separator and exact width."""
    match = re.fullmatch(r"[<>](\d+)(?:d|\.(\d+)f)?", spec)
    if match is None:
        raise ValueError(f"Unsupported graphical format for {what}: {spec!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{what} must be finite")
    if isinstance(value, Decimal) and not value.is_finite():
        raise ValueError(f"{what} must be finite")
    width = int(match[1])
    # Refuse enormous Decimal exponents before formatting could allocate a huge string.
    if isinstance(value, Decimal) and value and match[2] is not None:
        if value.adjusted() + 1 > width - 1 - int(match[2]) - 1:
            raise ValueError(f"{what} exceeds the graphical field width")
        validate_decimal_places(value, int(match[2]), what)
    try:
        result = format(value, spec)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid graphical field {what}") from exc
    if (
        len(result) != width
        or not result.startswith(" ")
        or any(not 32 <= ord(char) <= 126 for char in result)
    ):
        raise ValueError(f"{what} cannot fit the {width}-column graphical field width with a separator")
    return result


def fixed_record(fields: Mapping[str, Field], schema: Mapping[str, str], *, section: str) -> str:
    """Serialize one record in schema order, refusing missing or extra fields."""
    if fields.keys() != schema.keys():
        raise ValueError(f"{section} graphical record does not match its field schema")
    return "C" + "".join(checked_field(fields[name], spec, f"{section}.{name}") for name, spec in schema.items())


def normalize_points(
    points: Sequence[Point], *, preserve_aspect: bool = True, scale: float = 90.0, shift: float = 2.5
) -> tuple[Point, ...]:
    """Normalize a drawing, including bend points; never touch physical values.

    Independent-axis scaling is retained only for the historical GIS writer.
    Coincident drawings are placed at the origin of the drawing frame. For
    very large finite coordinates, pre-scaling prevents an overflowing extent.
    """
    if not math.isfinite(scale) or scale <= 0 or not math.isfinite(shift) or not math.isfinite(scale + shift):
        raise ValueError("Invalid graphical scale or shift")
    if any(not math.isfinite(x) or not math.isfinite(y) for x, y in points):
        raise ValueError("Graphical coordinates must be finite")
    if not points:
        return ()
    xs, ys = zip(*points, strict=True)
    lo_x, lo_y = min(xs), min(ys)
    dx, dy = max(xs) - lo_x, max(ys) - lo_y
    if not math.isfinite(dx) or not math.isfinite(dy):
        divisor = max(abs(value) for point in points for value in point)
        xs = tuple(x / divisor for x in xs)
        ys = tuple(y / divisor for y in ys)
        lo_x, lo_y = min(xs), min(ys)
        dx, dy = max(xs) - lo_x, max(ys) - lo_y
    if preserve_aspect:
        dx = dy = max(dx, dy)
    return tuple(
        ((x - lo_x) / dx * scale + shift if dx else shift, (y - lo_y) / dy * scale + shift if dy else shift)
        for x, y in zip(xs, ys, strict=True)
    )


def coordinate_records(points: Sequence[Point], profile: CatgProfile, x_spec: str, y_spec: str) -> str:
    """Write one X-vector and one Y-vector matching the declared midpoint count."""
    if not 1 <= len(points) <= profile.max_midpoints:
        raise ValueError(f"{profile.value} permits 1–{profile.max_midpoints} evidenced midpoint records")
    return "\n".join(_axis_records(points, x_spec, y_spec, section="reach")) + "\n"


def _axis_records(
    points: Sequence[Point], x_spec: str, y_spec: str, *, section: str, prefix: str = "C"
) -> tuple[str, str]:
    """Format X/Y vectors using the evidenced width and leading record separator."""
    return (
        prefix + "".join(checked_field(x, x_spec, f"{section}.x") for x, _ in points),
        prefix + "".join(checked_field(y, y_spec, f"{section}.y") for _, y in points),
    )


def graphical_transfer_section(
    fields: Sequence[GraphicalTransferFields],
    *,
    profile: CatgProfile,
    node_positions: Mapping[int, Point],
) -> str:
    """Format the bounded native transfer section from F's validated field payloads.

    This is shared record serialization, not public CATG admission: the
    computational transfer order, source spans, asset contract and physical
    binding must still be validated by the family owner and canonical reader.
    All coordinates must already be normalized together by the drawing owner.
    The one- or two-record bound and explicit three-point axes reflect the
    captured editor witnesses, not a native maximum.
    """
    if profile is not CatgProfile.GE_652_TF:
        raise ValueError("Graphical transfer records are evidenced only for GE 6.52 T F")
    if len(fields) not in (1, 2) or any(not isinstance(item, GraphicalTransferFields) for item in fields):
        raise ValueError("Expected one or two evidenced typed graphical transfer records")
    if sorted(item.graphical_ordinal for item in fields) != list(range(1, len(fields) + 1)):
        raise ValueError("Graphical transfer ordinals must be unique and consecutive")
    if len({item.transfer_id for item in fields}) != len(fields) or len({
        item.control_ordinal for item in fields
    }) != len(fields):
        raise ValueError("Duplicate physical transfer ID or computational control ordinal")
    schema = dict(GRAPHICAL_TRANSFER_SCHEMA)
    parts = ["C #INFLOW/OUTFLOW", "C" + checked_field(len(fields), ">7", "transfer count")]
    for item in sorted(fields, key=lambda record: record.graphical_ordinal):
        values: dict[str, Field] = dict(item.header)
        if len(values) != len(item.header) or values.keys() != schema.keys():
            raise ValueError("Graphical transfer header disagrees with its evidenced field schema")
        if values["id"] != item.graphical_ordinal:
            raise ValueError("Graphical transfer header ordinal disagrees with its binding")
        upstream, downstream = values["upstream"], values["downstream"]
        direction = values["direction"]
        if (type(upstream) is not int or type(downstream) is not int
                or type(direction) is not int or direction not in (0, 1)):
            raise ValueError("Invalid graphical transfer direction or endpoint ordinal")
        internal = downstream if direction == 1 else upstream
        external = upstream if direction == 1 else downstream
        if external != 0 or internal <= 0 or internal not in node_positions:
            raise ValueError("Graphical transfer requires one external end and an existing physical node")
        if (len(item.points) != 3
                or item.points[2 if direction == 1 else 0] != node_positions[internal]):
            raise ValueError("Graphical transfer axis endpoint does not match its physical node coordinates")
        name = values["name"]
        if not isinstance(name, str):
            raise ValueError("Graphical transfer location label must be text")
        validate_station_name(name)
        values["name"] = " " + name
        parts.append(fixed_record(values, schema, section="transfer"))
        parts.extend(_axis_records(
            item.points, GRAPHICAL_TRANSFER_COORDINATE_SPEC, GRAPHICAL_TRANSFER_COORDINATE_SPEC,
            section="transfer", prefix="C ",
        ))
    return "\n".join(parts) + "\n"


def _reserved_windows_component(part: str) -> bool:
    """Use the standard Windows path rules available on each supported Python."""
    isreserved = getattr(ntpath, "isreserved", None)
    if isreserved is not None:
        return bool(isreserved(part))
    return PureWindowsPath(part).is_reserved()


def background_record(profile: CatgProfile, reference: str | None = None) -> str:
    """Render a bounded explicit opaque WMF reference, never resolve or copy it.

    Only the observed absolute-drive form is admitted for 6.52 T T. Portable
    relative references, UNC paths, alternative flags and asset copying are
    intentionally not inferred from the native image-display capability.
    """
    if not isinstance(profile, CatgProfile):
        raise ValueError("Unknown graphical profile")
    if profile is not CatgProfile.GE_652_TT:
        if reference is not None:
            raise ValueError("Background reference requires the explicit GE 6.52 T T profile")
        return "C  " + "  ".join(profile.flags.split()) + "\n"
    if reference is None:
        raise ValueError("GE 6.52 T T requires an explicit WMF reference")
    validate_text(reference, "Background reference")
    if not re.fullmatch(r"[A-Za-z]:\\[^<>:\"|?*/]+\.wmf", reference):
        raise ValueError("Background reference must be an absolute Windows drive WMF path")
    path = PureWindowsPath(reference)
    raw_parts = reference[3:].split("\\")
    if (
        not path.is_absolute()
        or any(not part or part in (".", "..") or part.endswith((" ", ".")) for part in raw_parts)
        or any(_reserved_windows_component(part) for part in raw_parts)
    ):
        raise ValueError("Unsafe background reference path")
    return f"C  T  T {reference}\n"


def graphical_header(title: str, profile: CatgProfile, *, reference: str | None = None) -> str:
    """Render the common header with an explicit title and zero counted comments.

    Nonzero comment-section and family payload encodings require independent
    native record evidence. The 6.45 T F default remains byte-compatible for
    the original REACH title.
    """
    validate_title(title)
    background = background_record(profile, reference)
    if profile is CatgProfile.GE_645:
        return rorb.GRAPHICAL_HEADER.replace("REACH\n", f"{title}\n", 1).replace(
            "\nC REACH\n", f"\nC {title}\n", 1
        )
    version_notice = ""
    if profile in (CatgProfile.GE_652_TF, CatgProfile.GE_652_TT):
        version_notice = (
            "C WARNING - DO NOT EDIT THIS FILE OUTSIDE RORB TO ENSURE BOTH GRAPHICAL AND "
            "CATCHMENT DATA ARE COMPATIBLE WITH EACH OTHER\n"
            "C THIS FILE CANNOT BE OPENED IN EARLIER VERSIONS OF RORB GE - CURRENT VERSION IS v6.52\n"
        )
    return (
        f"{title}\nC RORB_GE {profile.version}\n{version_notice}C\nC {title}\nC\n"
        "C #FILE COMMENTS\nC   0\nC\nC #SUB-AREA AREA COMMENTS\nC   0\nC\n"
        "C #IMPERVIOUS FRACTION COMMENTS\nC   0\nC\nC #BACKGROUND IMAGE\n"
        f"{background}C\n"
    )
