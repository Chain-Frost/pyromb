"""Typed CATG channel transfers; no numerical routing or STM generation."""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from decimal import Context, Decimal, InvalidOperation
from pathlib import Path
from typing import Literal


def _token(value: Decimal, name: str, *, signed: bool = False) -> str:
    if (not isinstance(value, Decimal) or not value.is_finite()
            or (not signed and value < 0) or not math.isfinite(float(value))):
        raise ValueError(f"{name} requires a finite Decimal in the supported sign domain")
    if signed and value == -99:
        raise ValueError(f"{name} cannot equal the native -99 record terminator")
    if value and float(value) == 0:
        raise ValueError(f"{name} underflows the reader's floating point domain")
    return str(value)


def _location(label: str) -> None:
    if (not isinstance(label, str) or not 1 <= len(label) <= 28
            or label != label.strip() or not label.isascii()
            or any(not 32 <= ord(c) <= 126 for c in label) or "," in label
            or label == "C" or label.startswith("C ")):
        raise ValueError("Transfer location requires a non-comment ASCII label of 1–28 characters")
    try:
        # Recognising nonnumeric labels must neither depend on nor set caller flags.
        Decimal(label, context=Context(traps=[InvalidOperation]))
    except InvalidOperation:
        return
    raise ValueError("Transfer location cannot be a numeric record")


@dataclass(frozen=True, slots=True)
class CatgPrescribedAsset:
    """Explicit binding to one existing STM series, in its native order.

    Clock increments are inclusive, zero-based, on the supplied STM grid.
    The digest identifies the whole original STM, not a generated series.
    """
    filename: str
    sha256: str
    series_ordinal: int
    label: str
    start_increment: int
    finish_increment: int

    def __post_init__(self) -> None:
        if (not isinstance(self.filename, str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.stm", self.filename,
                                re.ASCII | re.IGNORECASE) is None
                or self.filename.split(".")[0].upper() in
                {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                 *(f"LPT{i}" for i in range(1, 10))}):
            raise ValueError("Prescribed asset must be a portable STM basename")
        if not isinstance(self.sha256, str) or re.fullmatch(r"[0-9a-f]{64}", self.sha256) is None:
            raise ValueError("Prescribed asset requires an exact lowercase SHA-256")
        if type(self.series_ordinal) is not int or self.series_ordinal < 1:
            raise ValueError("Prescribed series ordinal must be a positive integer")
        _location(self.label)
        if (type(self.start_increment) is not int or type(self.finish_increment) is not int
                or not 0 <= self.start_increment < self.finish_increment <= 1_000_000):
            raise ValueError("Prescribed series needs an inclusive clock with at least two increments")


def stage_prescribed_asset(asset: CatgPrescribedAsset, source: str | Path,
                           directory: str | Path) -> Path:
    """Copy explicitly selected bytes to a new file; verify digest before writing.

    The destination directory must already exist. No file discovery or STM edits.
    """
    if not isinstance(asset, CatgPrescribedAsset):
        raise ValueError("Expected a typed prescribed asset")
    data = Path(source).read_bytes()
    if hashlib.sha256(data).hexdigest() != asset.sha256:
        raise ValueError("Prescribed STM SHA-256 mismatch")
    root = Path(directory)
    target = root / asset.filename
    if any(entry.name.casefold() == target.name.casefold() for entry in root.iterdir()):
        raise FileExistsError(target)
    with target.open("xb") as stream:
        stream.write(data)
    return target


@dataclass(frozen=True, slots=True)
class CatgTransferFormula:
    """Native a,b,c,d parameters; a and b in m³/s, c in compatible units, d dimensionless."""
    a: Decimal
    b: Decimal
    c: Decimal
    d: Decimal

    def __post_init__(self) -> None:
        for name in ("a", "b", "c", "d"):
            _token(getattr(self, name), f"Formula {name}", signed=name == "b")


@dataclass(frozen=True, slots=True)
class CatgTransferTable:
    """Strictly increasing incoming Q / requested D pairs, both in m³/s."""
    pairs: tuple[tuple[Decimal, Decimal], ...]

    def __post_init__(self) -> None:
        if (not isinstance(self.pairs, tuple) or not 2 <= len(self.pairs) <= 50_000
                or any(not isinstance(pair, tuple) or len(pair) != 2 for pair in self.pairs)):
            raise ValueError("Transfer table requires 2–50000 immutable Q/D pairs")
        for q, d in self.pairs:
            _token(q, "Table discharge")
            _token(d, "Table transfer")
        if self.pairs[0][1] != 0 or any(
            left[0] >= right[0] for left, right in zip(self.pairs, self.pairs[1:])
        ):
            raise ValueError("Transfer table requires zero first D and strictly increasing Q")


@dataclass(frozen=True, slots=True)
class CatgStoredHydrograph:
    """Flag 2: recover the explicitly identified prior native transfer series."""
    native_id: int

    def __post_init__(self) -> None:
        if type(self.native_id) is not int or not 1 <= self.native_id <= 1_000_000:
            raise ValueError("Stored hydrograph requires a positive native ID")


@dataclass(frozen=True, slots=True)
class CatgDiversionPaths:
    """Physical branches, from the split node to one explicit downstream rejoin."""
    main_reach_ids: tuple[str, ...]
    effluent_reach_ids: tuple[str, ...]
    rejoin_node_id: str

    def __post_init__(self) -> None:
        for path in (self.main_reach_ids, self.effluent_reach_ids):
            if (not isinstance(path, tuple) or not path
                    or any(not isinstance(r, str) or not r or r != r.strip() for r in path)
                    or len(set(path)) != len(path)):
                raise ValueError("Each diversion branch requires distinct ordered physical reach IDs")
        if set(self.main_reach_ids).intersection(self.effluent_reach_ids):
            raise ValueError("Main and effluent diversion paths must be disjoint")
        if (not isinstance(self.rejoin_node_id, str) or not self.rejoin_node_id
                or self.rejoin_node_id != self.rejoin_node_id.strip()):
            raise ValueError("Diversion requires an explicit rejoin node ID")


TransferDefinition = CatgPrescribedAsset | CatgTransferFormula | CatgTransferTable | CatgStoredHydrograph


@dataclass(frozen=True, slots=True)
class CatgTransfer:
    """Transfer with explicit physical/ordered reach membership.

    Type 1 adds and type 0 withdraws; type -1 continues on the effluent.
    Magnitudes are not signed.
    Count zero is concentrated, positive is capped at the remaining routed
    reaches, -1 is all remaining. Supply the exact effective population.
    """
    identifier: str
    direction: Literal[-1, 0, 1]
    location_label: str
    definition: TransferDefinition
    reach_count: int = 0
    reach_ids: tuple[str, ...] = ()
    store_id: int = 0
    diversion: CatgDiversionPaths | None = None

    def __post_init__(self) -> None:
        if (not isinstance(self.identifier, str) or not self.identifier
                or self.identifier != self.identifier.strip()):
            raise ValueError("Transfer requires a stable identifier")
        if type(self.direction) is not int or self.direction not in (-1, 0, 1):
            raise ValueError("Transfer direction must be -1, 0 or 1")
        _location(self.location_label)
        if not isinstance(self.definition, (CatgPrescribedAsset, CatgTransferFormula, CatgTransferTable, CatgStoredHydrograph)):
            raise ValueError("Expected a supported typed transfer definition")
        if type(self.reach_count) is not int or not -1 <= self.reach_count <= 1_000_000:
            raise ValueError("Transfer reach count must be 0, -1 or positive within the reader bound")
        if (not isinstance(self.reach_ids, tuple)
                or any(not isinstance(item, str) or not item or item != item.strip() for item in self.reach_ids)
                or len(set(self.reach_ids)) != len(self.reach_ids)
                or bool(self.reach_count) != bool(self.reach_ids)):
            raise ValueError("Distributed transfer requires distinct explicit ordered reach IDs")

        if type(self.store_id) is not int or not 0 <= self.store_id <= 1_000_000:
            raise ValueError("Stored hydrograph ID must be zero or a supported positive integer")
        if isinstance(self.definition, CatgStoredHydrograph) and (self.store_id or self.diversion):
            raise ValueError("Flag 2 retrieves an existing ID; it cannot also define or split a series")
        if self.reach_count and (self.store_id or self.direction == -1 or self.diversion):
            raise ValueError("Distributed transfers cannot store a series or select a diversion branch")
        if self.diversion is not None and (
            not isinstance(self.diversion, CatgDiversionPaths)
            or self.direction not in (-1, 0) or not self.store_id
        ):
            raise ValueError("Diversion requires a concentrated withdrawal and explicit stored ID")
        if self.direction == -1 and self.diversion is None:
            raise ValueError("Effluent-first requires explicit main/effluent diversion paths")

    @property
    def flag(self) -> Literal[0, 1, 2, 3]:
        if isinstance(self.definition, CatgPrescribedAsset):
            return 0
        if isinstance(self.definition, CatgTransferFormula):
            return 1
        if isinstance(self.definition, CatgStoredHydrograph):
            return 2
        return 3


@dataclass(frozen=True, slots=True)
class CatgTransferBinding:
    """Stable physical transfer and diagnostics, separate from ordinary print IDs."""
    control_ordinal: int
    node_id: str
    transfer: CatgTransfer
    diagnostic_sites: tuple[tuple[str, str], ...]
    source_ids: tuple[str, ...] = ()


def transfer_records(code: int, transfer: CatgTransfer) -> tuple[str, ...]:
    """Encode only the evidenced headless code 9/19 operand grammar."""
    if type(code) is not int or code not in (9, 19) or not isinstance(transfer, CatgTransfer):
        raise ValueError("Transfer operand requires native code 9 or 19")
    definition = transfer.definition
    native_id = definition.native_id if isinstance(definition, CatgStoredHydrograph) else transfer.store_id
    header = f"{code},{transfer.flag},{transfer.reach_count},{transfer.direction},{native_id}"
    if isinstance(definition, (CatgPrescribedAsset, CatgStoredHydrograph)):
        return (header + ",-99",)
    if isinstance(definition, CatgTransferFormula):
        fields = tuple(_token(getattr(definition, name), name, signed=name == "b")
                       for name in ("a", "b", "c", "d"))
        return (header, transfer.location_label, ",".join((*fields, "-99")))
    # Whole Q/D pairs, at most four pairs per physical record.
    rows = [",".join(_token(value, "Table value") for pair in definition.pairs[i:i + 4] for value in pair)
            for i in range(0, len(definition.pairs), 4)]
    rows[-1] += ",-99"
    return (header, transfer.location_label, str(len(definition.pairs)), *rows)
