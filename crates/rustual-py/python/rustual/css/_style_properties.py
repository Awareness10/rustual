"""Value types of style properties (Textual's ``textual.css._style_properties``)."""

from __future__ import annotations

from typing import Any, NamedTuple

from ..geometry import Spacing


class Edges(NamedTuple):
    """The four edges of a border or outline: ``(type, Color)`` each (``type`` is ``""`` for none)."""

    top: tuple[str, Any]
    right: tuple[str, Any]
    bottom: tuple[str, Any]
    left: tuple[str, Any]

    def __bool__(self) -> bool:
        (top, _), (right, _), (bottom, _), (left, _) = self
        return bool(top or right or bottom or left)

    def __repr__(self) -> str:
        parts = [f"{name}={edge!r}" for name, edge in zip(self._fields, self, strict=True) if edge[0]]
        return f"Edges({', '.join(parts)})"

    @property
    def spacing(self) -> Spacing:
        """The spacing the edges take (1 for each edge with a border)."""
        (top, _), (right, _), (bottom, _), (left, _) = self
        return Spacing(1 if top else 0, 1 if right else 0, 1 if bottom else 0, 1 if left else 0)
