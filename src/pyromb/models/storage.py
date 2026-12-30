"""Typed fixed-storage operands for the existing ordered CATG writer."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise
from typing import Literal

_ZERO = Decimal(0)


class UnsupportedStorageError(ValueError):
    """Storage representation outside the evidenced authoring profile."""


def _number(value: Decimal, name: str, *, positive: bool = False,
            nonnegative: bool = False, terminated: bool = False) -> None:
    if type(value) is not Decimal or not value.is_finite():
        raise ValueError(f"{name} must be a finite Decimal")
    if (positive and value <= 0) or (nonnegative and value < 0):
        raise ValueError(f"{name} is outside its permitted domain")
    if terminated and value == -99:
        raise UnsupportedStorageError(f"{name} conflicts with the native -99 terminator")


def _text(value: str, name: str, *, maximum: int | None = None) -> None:
    if (not isinstance(value, str) or not value or value != value.strip()
            or any(not 32 <= ord(c) <= 126 or c == "," for c in value)
            or value in ("0", "C") or value.startswith("C ")
            or (maximum is not None and len(value) > maximum)):
        raise ValueError(f"{name} must be nonempty safe ASCII text within the native field limit")


def _pairs(pairs: tuple[tuple[Decimal, Decimal], ...], name: str) -> None:
    if type(pairs) is not tuple or not 2 <= len(pairs) <= 50_000:
        raise ValueError(f"{name} requires 2 to 50000 ordered pairs in a tuple")
    for pair in pairs:
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError(f"{name} requires two operands per knot")
        for value in pair:
            _number(value, name, terminated=True)


@dataclass(frozen=True, slots=True)
class ParametricDischarge:
    """Flag 0: ks (native hours-based convention), ms (dimensionless)."""

    ks: Decimal
    ms: Decimal

    def __post_init__(self) -> None:
        """Validate native parametric coefficients."""
        _number(self.ks, "Storage ks", positive=True)
        _number(self.ms, "Storage ms", positive=True)


@dataclass(frozen=True, slots=True)
class TabulatedDischarge:
    """Flag 1: ordered (storage m³, discharge m³/s) knots."""

    pairs: tuple[tuple[Decimal, Decimal], ...]

    def __post_init__(self) -> None:
        """Validate the ordered storage-discharge knots."""
        _pairs(self.pairs, "Storage-discharge table")
        if (self.pairs[0][0] < 0 or self.pairs[0][1] != 0
                or any(s0 > s1 or q0 >= q1 for (s0, q0), (s1, q1) in pairwise(self.pairs))
                or self.pairs[-2][0] == self.pairs[-1][0]):
            raise ValueError("S-Q table needs nondecreasing nonnegative S, strictly increasing Q from zero, "
                             "and a positive terminal storage interval")


@dataclass(frozen=True, slots=True)
class ElevationStorageTable:
    """Flag 1: ordered (elevation m, signed storage m³) knots."""

    pairs: tuple[tuple[Decimal, Decimal], ...]

    def __post_init__(self) -> None:
        """Validate the ordered elevation-storage knots."""
        _pairs(self.pairs, "Elevation-storage table")
        if any(h0 >= h1 or s0 > s1 for (h0, s0), (h1, s1) in pairwise(self.pairs)):
            raise ValueError("H-S table needs strictly increasing H and nondecreasing S")

    def _volume_at(self, elevation: Decimal) -> Fraction:
        """Exact interpolation solely for validating initial-state operands."""
        if not self.pairs[0][0] <= elevation <= self.pairs[-1][0]:
            raise ValueError("Initial or outlet elevation is outside the H-S table")
        for (h0, s0), (h1, s1) in pairwise(self.pairs):
            if h0 <= elevation <= h1:
                return Fraction(s0) + (Fraction(elevation) - Fraction(h0)) * (
                    Fraction(s1) - Fraction(s0)) / (Fraction(h1) - Fraction(h0))
        raise ValueError("Elevation is outside the H-S table")


@dataclass(frozen=True, slots=True)
class ElevationStorageFormula:
    """Flag 2: S = a(H - H0)**b, metres and m³."""

    a: Decimal
    b: Decimal
    zero_storage_elevation_m: Decimal

    def __post_init__(self) -> None:
        """Validate native formula coefficients and datum."""
        _number(self.a, "H-S coefficient", positive=True)
        _number(self.b, "H-S exponent", positive=True)
        _number(self.zero_storage_elevation_m, "Zero-storage elevation", terminated=True)


@dataclass(frozen=True, slots=True)
class VolumeDrawdown:
    """Positive volume deficit in m³, rendered as a negative operand."""

    volume_m3: Decimal

    def __post_init__(self) -> None:
        """Validate the positive drawdown magnitude."""
        _number(self.volume_m3, "Drawdown volume", positive=True)


@dataclass(frozen=True, slots=True)
class InitialElevation:
    """Positive initial elevation in metres on the common datum."""

    elevation_m: Decimal

    def __post_init__(self) -> None:
        """Validate the native initial elevation."""
        _number(self.elevation_m, "Initial elevation", positive=True)
        if self.elevation_m < Decimal("1e-10"):
            raise UnsupportedStorageError("Initial elevation below 1e-10 m is outside the reader profile")


@dataclass(frozen=True, slots=True)
class WeirOutlet:
    """One free spillway, crest elevation and length in metres."""

    crest_m: Decimal
    length_m: Decimal

    def __post_init__(self) -> None:
        """Validate spillway dimensions."""
        _number(self.crest_m, "Weir crest elevation", terminated=True)
        _number(self.length_m, "Weir length", positive=True)


@dataclass(frozen=True, slots=True)
class PipeGroup:
    """A group of identical circular pipes; length/diameter/invert in m, slope in percent."""

    length_m: Decimal
    slope_percent: Decimal
    invert_m: Decimal
    count: int
    diameter_m: Decimal

    def __post_init__(self) -> None:
        """Validate circular pipe group operands."""
        _number(self.length_m, "Pipe length", positive=True)
        _number(self.slope_percent, "Pipe slope in percent", positive=True)
        _number(self.invert_m, "Pipe invert elevation", terminated=True)
        _number(self.diameter_m, "Pipe diameter", positive=True)
        if type(self.count) is not int or self.count < 1:
            raise ValueError("Pipe count must be a positive integer")

    def _record(self) -> str:
        return f"{self.length_m},{self.slope_percent},{self.invert_m},{self.count},{self.diameter_m}"


@dataclass(frozen=True, slots=True)
class FreeWeirDischarge:
    """Flag 3: ordered free spillways with one common discharge coefficient."""

    weirs: tuple[WeirOutlet, ...]
    coefficient: Decimal

    def __post_init__(self) -> None:
        """Validate shared spillway data and ordering."""
        if type(self.weirs) is not tuple or not self.weirs:
            raise UnsupportedStorageError("At least one spillway is required; pipe-only storage is unsupported")
        if len(self.weirs) > 100 or any(not isinstance(w, WeirOutlet) for w in self.weirs):
            raise ValueError("Use 1 to 100 typed spillways")
        _number(self.coefficient, "Shared weir coefficient", positive=True)
        if any(w.crest_m < self.weirs[0].crest_m for w in self.weirs):
            raise ValueError("Lowest weir crest must be first; source order is not sorted automatically")

    def _operands(self) -> tuple[str, ...]:
        return tuple(str(value) for w in self.weirs for value in (w.crest_m, w.length_m))


@dataclass(frozen=True, slots=True)
class CombinedDischarge:
    """Flag 2: shared spillway definition and ordered circular pipe groups.

    The native format has one weir coefficient and shared entrance and
    bend losses; it cannot encode independent losses per pipe group.
    """

    spillways: FreeWeirDischarge
    pipes: tuple[PipeGroup, ...]
    entrance_loss: Decimal
    bend_loss: Decimal

    def __post_init__(self) -> None:
        """Validate the shared hydraulic outlet operands."""
        if not isinstance(self.spillways, FreeWeirDischarge):
            raise UnsupportedStorageError(
                "Combined storage requires actual spillways; pipe-only storage is unsupported"
            )
        if type(self.pipes) is not tuple or not 1 <= len(self.pipes) <= 100:
            raise ValueError("Use 1 to 100 pipe groups for combined discharge")
        if any(not isinstance(p, PipeGroup) for p in self.pipes):
            raise ValueError("Each pipe group must be a typed PipeGroup")
        _number(self.entrance_loss, "Shared entrance loss", nonnegative=True)
        _number(self.bend_loss, "Shared bend loss", nonnegative=True)
        invert = self.pipes[0].invert_m
        if any(p.invert_m < invert for p in self.pipes):
            raise ValueError("Lowest pipe invert must be first")
        if invert > self.spillways.weirs[0].crest_m:
            raise ValueError("Lowest pipe invert must not exceed the lowest spillway crest")


@dataclass(frozen=True, slots=True)
class CatgStorage:
    """Fixed-storage identity and operands, attached by the ordered operation.

    Datum identifies the caller's vertical reference, not a native field.
    """

    identifier: str
    name: str
    discharge: ParametricDischarge | TabulatedDischarge | FreeWeirDischarge | CombinedDischarge
    elevation_storage: ElevationStorageTable | ElevationStorageFormula | None = None
    initial: VolumeDrawdown | InitialElevation | None = None
    datum: str | None = None

    def __post_init__(self) -> None:
        """Validate storage identity and cross-field consistency."""
        _text(self.identifier, "Storage identifier")
        _text(self.name, "Storage name", maximum=28)
        if not isinstance(self.discharge, (
            ParametricDischarge, TabulatedDischarge, FreeWeirDischarge, CombinedDischarge,
        )):
            raise UnsupportedStorageError("Unsupported fixed-storage discharge relationship")
        relation = self.elevation_storage
        if relation is not None:
            if not isinstance(relation, (ElevationStorageTable, ElevationStorageFormula)):
                raise UnsupportedStorageError("Unsupported elevation-storage relationship")
            if self.datum is None:
                raise ValueError("An explicit common vertical datum is required with H-S data")
            _text(self.datum, "Vertical datum")
        elif self.datum is not None:
            raise ValueError("A datum without elevation-storage data is not encoded")
        initial = self.initial
        if initial is not None and not isinstance(initial, (VolumeDrawdown, InitialElevation)):
            raise ValueError("Use a typed initial elevation or volume drawdown")
        if isinstance(self.discharge, (FreeWeirDischarge, CombinedDischarge)):
            self._validate_outlets(self.discharge)
            return
        cease = self.discharge.pairs[0][0] if isinstance(self.discharge, TabulatedDischarge) else _ZERO
        if isinstance(initial, InitialElevation):
            if not isinstance(relation, ElevationStorageTable):
                raise UnsupportedStorageError("Fixed S-Q initial elevation requires an evidenced H-S table")
            if relation._volume_at(initial.elevation_m) >= Fraction(cease):
                raise ValueError("Initial elevation must be below cease-to-flow storage")
        elif isinstance(initial, VolumeDrawdown):
            if isinstance(relation, ElevationStorageFormula):
                raise UnsupportedStorageError("Fixed S-Q formula H-S with drawdown is not qualified")
            if isinstance(relation, ElevationStorageTable):
                target = Fraction(cease) - Fraction(initial.volume_m3)
                if not Fraction(relation.pairs[0][1]) <= target <= Fraction(relation.pairs[-1][1]):
                    raise ValueError("Drawdown is outside the supplied H-S storage domain")

    def _validate_outlets(self, discharge: FreeWeirDischarge | CombinedDischarge) -> None:
        relation = self.elevation_storage
        if not isinstance(relation, (ElevationStorageTable, ElevationStorageFormula)):
            raise ValueError("Hydraulic outlets require explicit elevation-storage data and datum")
        spillways = discharge.spillways if isinstance(discharge, CombinedDischarge) else discharge
        crests = tuple(w.crest_m for w in spillways.weirs)
        inverts = tuple(p.invert_m for p in discharge.pipes) if isinstance(discharge, CombinedDischarge) else ()
        start = inverts[0] if inverts else crests[0]
        initial = self.initial
        if isinstance(relation, ElevationStorageFormula):
            if relation.zero_storage_elevation_m > start:
                raise ValueError("Outlet elevations are below the formula datum")
            if isinstance(initial, InitialElevation):
                if not relation.zero_storage_elevation_m <= initial.elevation_m < start:
                    raise ValueError("Initial elevation must be at/above formula datum and below cease-to-flow")
            # Volume drawdown can extend below the formula domain: #393
            # preserves the signed deficit and omits undefined elevations.
            return
        minimum, maximum = relation.pairs[0][0], relation.pairs[-1][0]
        if not minimum <= start or any(h >= maximum for h in (*crests, *inverts)):
            raise ValueError("H-S table must cover all outlets and extend above their elevations")
        cease = relation._volume_at(start)
        if cease < 0:
            raise ValueError("Storage at the lowest outlet must be nonnegative")
        if any(h1 > start and s0 == s1 for (_, s0), (h1, s1) in pairwise(relation.pairs)):
            raise UnsupportedStorageError("Outlet table must have increasing storage above cease-to-flow")
        if isinstance(initial, InitialElevation):
            level = initial.elevation_m
            if isinstance(discharge, FreeWeirDischarge):
                # #412: native free-weir below-table initial elevation uses
                # the first table volume without changing the source token.
                level = max(level, minimum)
            if relation._volume_at(level) >= cease:
                raise ValueError("Initial elevation must represent storage below cease-to-flow")
        elif isinstance(initial, VolumeDrawdown):
            target = cease - Fraction(initial.volume_m3)
            if target < Fraction(relation.pairs[0][1]):
                raise ValueError("Drawdown is outside the supplied H-S storage domain")

    @property
    def discharge_flag(self) -> Literal[0, 1, 2, 3]:
        """Native discharge relationship selector; no caller-supplied flag can conflict."""
        if isinstance(self.discharge, ParametricDischarge):
            return 0
        if isinstance(self.discharge, TabulatedDischarge):
            return 1
        if isinstance(self.discharge, CombinedDischarge):
            return 2
        return 3

    @property
    def elevation_flag(self) -> Literal[0, 1, 2]:
        """Native elevation-storage relationship selector."""
        if self.elevation_storage is None:
            return 0
        if isinstance(self.elevation_storage, ElevationStorageTable):
            return 1
        return 2

    @property
    def initial_operand(self) -> Decimal:
        """Native signed drawdown/initial-level token; never a derived trial state."""
        if isinstance(self.initial, VolumeDrawdown):
            return self.initial.volume_m3.copy_negate()
        if isinstance(self.initial, InitialElevation):
            return self.initial.elevation_m
        return _ZERO

    def records(self) -> tuple[str, ...]:
        """Native name and computational operand records, without code or label."""
        initial = self.initial_operand
        discharge = self.discharge
        lines = [self.name]
        if isinstance(discharge, ParametricDischarge):
            lines.append(f"0,{initial},{discharge.ks},{discharge.ms},-99")
        elif isinstance(discharge, TabulatedDischarge):
            lines.append(f"1,{initial},{len(discharge.pairs)}")
            lines.extend(f"{s},{q}" for s, q in discharge.pairs)
            lines[-1] += ",-99"
        elif isinstance(discharge, FreeWeirDischarge):
            lines.append(f"3,{initial},{len(discharge.weirs)}")
            lines.append(",".join((*discharge._operands(), str(discharge.coefficient), "-99")))
        elif isinstance(discharge, CombinedDischarge):
            spillways = discharge.spillways
            lines.append(f"2,{initial},{len(spillways.weirs)}")
            lines.append(",".join((*spillways._operands(), str(spillways.coefficient),
                                   str(discharge.entrance_loss), str(discharge.bend_loss),
                                   str(len(discharge.pipes)))))
            lines.extend(p._record() for p in discharge.pipes)
            lines[-1] += ",-99"
        else:
            raise UnsupportedStorageError("Unsupported fixed-storage discharge relationship")
        relation = self.elevation_storage
        if relation is None:
            lines.append("0,-99")
        elif isinstance(relation, ElevationStorageFormula):
            lines.append(f"2,{relation.a},{relation.b},{relation.zero_storage_elevation_m},-99")
        elif isinstance(relation, ElevationStorageTable):
            lines.append(f"1,{len(relation.pairs)}")
            lines.extend(f"{h},{s}" for h, s in relation.pairs)
            lines[-1] += ",-99"
        return tuple(lines)
