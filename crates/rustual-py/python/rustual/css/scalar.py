"""CSS scalars: a number with a unit (``10``, ``50%``, ``1fr``, ``auto``, ``25w``, ``50vh``).

Textual's ``textual.css.scalar``, as returned by ``widget.styles.width`` and friends.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from enum import Enum, unique
from fractions import Fraction
from functools import lru_cache
from typing import NamedTuple

from ..geometry import Offset, Size, clamp


class ScalarError(Exception):
    """Base class for exceptions raised by the Scalar class."""


class ScalarResolveError(ScalarError):
    """Raised for errors resolving scalars (unlikely to occur in practice)."""


class ScalarParseError(ScalarError):
    """Raised when a scalar couldn't be parsed from a string."""


@unique
class Unit(Enum):
    """Enumeration of the various units inherited from CSS."""

    CELLS = 1
    FRACTION = 2
    PERCENT = 3
    WIDTH = 4
    HEIGHT = 5
    VIEW_WIDTH = 6
    VIEW_HEIGHT = 7
    AUTO = 8


UNIT_SYMBOL = {
    Unit.CELLS: "",
    Unit.FRACTION: "fr",
    Unit.PERCENT: "%",
    Unit.WIDTH: "w",
    Unit.HEIGHT: "h",
    Unit.VIEW_WIDTH: "vw",
    Unit.VIEW_HEIGHT: "vh",
}

SYMBOL_UNIT = {v: k for k, v in UNIT_SYMBOL.items()}

_MATCH_SCALAR = re.compile(r"^(-?\d+\.?\d*)(fr|%|w|h|vw|vh)?$").match
_FRACTION_ONE = Fraction(1)


def _resolve_cells(value: float, size: Size, viewport: Size, fraction_unit: Fraction) -> Fraction:
    return Fraction(value)


def _resolve_fraction(value: float, size: Size, viewport: Size, fraction_unit: Fraction) -> Fraction:
    return fraction_unit * Fraction(value)


def _resolve_width(value: float, size: Size, viewport: Size, fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(size.width, 100)


def _resolve_height(value: float, size: Size, viewport: Size, fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(size.height, 100)


def _resolve_view_width(value: float, size: Size, viewport: Size, fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(viewport.width, 100)


def _resolve_view_height(value: float, size: Size, viewport: Size, fraction_unit: Fraction) -> Fraction:
    return Fraction(value) * Fraction(viewport.height, 100)


RESOLVE_MAP = {
    Unit.CELLS: _resolve_cells,
    Unit.FRACTION: _resolve_fraction,
    Unit.WIDTH: _resolve_width,
    Unit.HEIGHT: _resolve_height,
    Unit.VIEW_WIDTH: _resolve_view_width,
    Unit.VIEW_HEIGHT: _resolve_view_height,
}


def get_symbols(units: Iterable[Unit]) -> list[str]:
    """Get symbols for an iterable of units."""
    return [UNIT_SYMBOL[unit] for unit in units]


class Scalar(NamedTuple):
    """A numeric value and a unit."""

    value: float
    unit: Unit
    percent_unit: Unit

    def __str__(self) -> str:
        value, unit, _ = self
        if unit == Unit.AUTO:
            return "auto"
        return f"{int(value) if value.is_integer() else value}{self.symbol}"

    @property
    def is_cells(self) -> bool:
        """Check if the Scalar is explicit cells."""
        return self.unit == Unit.CELLS

    @property
    def is_percent(self) -> bool:
        """Check if the Scalar is a percentage unit."""
        return self.unit == Unit.PERCENT

    @property
    def is_fraction(self) -> bool:
        """Check if the unit is a fraction."""
        return self.unit == Unit.FRACTION

    @property
    def cells(self) -> int | None:
        """The value in cells, or ``None`` for another unit."""
        value, unit, _ = self
        return int(value) if unit == Unit.CELLS else None

    @property
    def fraction(self) -> int | None:
        """The fraction value, or ``None`` for another unit."""
        value, unit, _ = self
        return int(value) if unit == Unit.FRACTION else None

    @property
    def symbol(self) -> str:
        """The symbol of this unit."""
        return UNIT_SYMBOL[self.unit]

    @property
    def is_auto(self) -> bool:
        """Check if this is an auto unit."""
        return self.unit == Unit.AUTO

    @classmethod
    def from_number(cls, value: float) -> Scalar:
        """A scalar in cells."""
        return cls(float(value), Unit.CELLS, Unit.WIDTH)

    @classmethod
    @lru_cache(maxsize=1024)
    def parse(cls, token: str, percent_unit: Unit = Unit.WIDTH) -> Scalar:
        """Parse a string (e.g. ``"3.14fr"``) into a Scalar.

        Raises:
            ScalarParseError: If the value is not a valid scalar.
        """
        if token.lower() == "auto":
            return cls(1.0, Unit.AUTO, Unit.AUTO)
        match = _MATCH_SCALAR(token)
        if match is None:
            raise ScalarParseError(f"{token!r} is not a valid scalar")
        value, unit_name = match.groups()
        return cls(float(value), SYMBOL_UNIT[unit_name or ""], percent_unit)

    @lru_cache(maxsize=4096)  # noqa: B019 (as in Textual: scalars are immutable and few)
    def resolve(self, size: Size, viewport: Size, fraction_unit: Fraction | None = None) -> Fraction:
        """Resolve the scalar into cells, for a container `size` and a `viewport`.

        Raises:
            ScalarResolveError: If the unit can't be resolved (``auto``).
        """
        value, unit, percent_unit = self
        if unit == Unit.PERCENT:
            unit = percent_unit
        try:
            return RESOLVE_MAP[unit](value, size, viewport, fraction_unit or _FRACTION_ONE)
        except KeyError:
            raise ScalarResolveError(f"expected dimensions; found {str(self)!r}") from None

    def copy_with(
        self,
        value: float | None = None,
        unit: Unit | None = None,
        percent_unit: Unit | None = None,
    ) -> Scalar:
        """A copy of this Scalar, with values optionally changed."""
        return Scalar(
            value if value is not None else self.value,
            unit if unit is not None else self.unit,
            percent_unit if percent_unit is not None else self.percent_unit,
        )


class ScalarOffset(NamedTuple):
    """An offset of two scalars (``styles.offset``)."""

    x: Scalar
    y: Scalar

    @classmethod
    def null(cls) -> ScalarOffset:
        """A null scalar offset (0, 0)."""
        return NULL_SCALAR

    @classmethod
    def from_offset(cls, offset: tuple[int, int]) -> ScalarOffset:
        """A scalar offset from an offset in cells."""
        x, y = offset
        return cls(Scalar(x, Unit.CELLS, Unit.WIDTH), Scalar(y, Unit.CELLS, Unit.HEIGHT))

    def __bool__(self) -> bool:
        x, y = self
        return bool(x.value or y.value)

    def __repr__(self) -> str:
        return f"<ScalarOffset {str(self.x)!r} {str(self.y)!r}>"

    def resolve(self, size: Size, viewport: Size) -> Offset:
        """Resolve the offset into cells, for a container `size` and a `viewport`."""
        x, y = self
        return Offset(round(x.resolve(size, viewport)), round(y.resolve(size, viewport)))


NULL_SCALAR = ScalarOffset(Scalar.from_number(0), Scalar.from_number(0))


def percentage_string_to_float(string: str) -> float:
    """Convert a percentage string (``"20%"``) to a float (``0.2``)."""
    string = string.strip()
    if string.endswith("%"):
        return clamp(float(string[:-1]) / 100.0, 0.0, 1.0)
    return float(string)
