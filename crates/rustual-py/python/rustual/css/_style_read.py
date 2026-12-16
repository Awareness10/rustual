"""Reading ``widget.styles.<property>``: the widget's own value (its CSS rules and inline styles,
not inherited ones) in Textual's types, else Textual's default for the property."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .._bridge import native
from ..color import Color
from ..geometry import Spacing
from ._style_properties import Edges
from .scalar import NULL_SCALAR, Scalar, ScalarOffset, Unit

_SYMBOL_UNIT = {
    "": Unit.CELLS,
    "fr": Unit.FRACTION,
    "%": Unit.PERCENT,
    "w": Unit.WIDTH,
    "h": Unit.HEIGHT,
    "vw": Unit.VIEW_WIDTH,
    "vh": Unit.VIEW_HEIGHT,
}

_WIDTHS = frozenset({"width", "min_width", "max_width"})
_HEIGHTS = frozenset({"height", "min_height", "max_height"})
_SCALARS = _WIDTHS | _HEIGHTS
_COLORS = frozenset(
    {
        "color",
        "background",
        "background_tint",
        "tint",
        "border_title_color",
        "border_subtitle_color",
        "border_title_background",
        "border_subtitle_background",
        "scrollbar_color",
        "scrollbar_color_hover",
        "scrollbar_color_active",
        "scrollbar_background",
        "scrollbar_background_hover",
        "scrollbar_background_active",
        "scrollbar_corner_color",
        "link_color",
        "link_background",
        "link_color_hover",
        "link_background_hover",
    }
)
_TEXT_STYLES = frozenset(
    {"text_style", "border_title_style", "border_subtitle_style", "link_style", "link_style_hover"}
)
_EDGES = frozenset(f"{kind}_{side}" for kind in ("border", "outline") for side in ("top", "right", "bottom", "left"))

_NO_EDGE = ("", Color(0, 255, 0))
_TRANSPARENT = Color(0, 0, 0, 0)

# Textual's defaults (a fresh `textual.css.styles.Styles`).
DEFAULTS: dict[str, Any] = {
    "display": "block",
    "visibility": "visible",
    "layout": None,
    "position": "relative",
    "width": None,
    "height": None,
    "min_width": None,
    "min_height": None,
    "max_width": None,
    "max_height": None,
    "box_sizing": "border-box",
    "margin": Spacing(0, 0, 0, 0),
    "padding": Spacing(0, 0, 0, 0),
    "border_title_align": "left",
    "border_subtitle_align": "right",
    "border_title_color": Color(255, 255, 255, 0),
    "border_subtitle_color": Color(255, 255, 255, 0),
    "border_title_background": _TRANSPARENT,
    "border_subtitle_background": _TRANSPARENT,
    "color": Color(255, 255, 255),
    "background": _TRANSPARENT,
    "background_tint": _TRANSPARENT,
    "tint": _TRANSPARENT,
    "hatch": None,
    "keyline": ("none", _TRANSPARENT),
    "opacity": 1.0,
    "text_opacity": 1.0,
    "line_pad": 0,
    "text_align": "start",
    "text_wrap": "wrap",
    "text_overflow": "fold",
    "content_align_horizontal": "left",
    "content_align_vertical": "top",
    "align_horizontal": "left",
    "align_vertical": "top",
    "dock": "none",
    "layer": "",
    "layers": (),
    "overflow_x": "hidden",
    "overflow_y": "hidden",
    "scrollbar_gutter": "auto",
    "scrollbar_size_vertical": 2,
    "scrollbar_size_horizontal": 1,
    "scrollbar_color": Color(255, 0, 255, ansi=13),
    "scrollbar_color_hover": Color(128, 128, 0, ansi=3),
    "scrollbar_color_active": Color(255, 255, 0, ansi=11),
    "scrollbar_corner_color": Color(102, 102, 102),
    "scrollbar_background": Color(85, 85, 85),
    "scrollbar_background_hover": Color(68, 68, 68),
    "scrollbar_background_active": Color(0, 0, 0),
    "scrollbar_visibility": "visible",
    "grid_size_columns": 1,
    "grid_size_rows": 0,
    "grid_columns": None,
    "grid_rows": None,
    "grid_gutter_horizontal": 0,
    "grid_gutter_vertical": 0,
    "column_span": 1,
    "row_span": 1,
    "link_color": _TRANSPARENT,
    "link_background": _TRANSPARENT,
    "link_color_hover": _TRANSPARENT,
    "link_background_hover": _TRANSPARENT,
    "transitions": {},
    "split": "none",
    "overlay": "none",
    "constrain_x": "none",
    "constrain_y": "none",
    "expand": "greedy",
    "pointer": "default",
}

#: Every property name `styles` can read.
PROPERTIES = frozenset(DEFAULTS) | _EDGES | _TEXT_STYLES | {"border", "outline", "offset", "align", "content_align"}


class Layout:
    """``styles.layout``: the layout (Textual returns its layout object; ``name`` is its CSS name)."""

    name = ""

    def __repr__(self) -> str:
        return f"<{self.name}>"

    def __str__(self) -> str:
        return self.name

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Layout):
            return other.name == self.name
        return other == self.name

    def __hash__(self) -> int:
        return hash(self.name)


class VerticalLayout(Layout):
    name = "vertical"


class HorizontalLayout(Layout):
    name = "horizontal"


class GridLayout(Layout):
    name = "grid"


class StreamLayout(Layout):
    name = "stream"


_LAYOUTS = {cls.name: cls for cls in (VerticalLayout, HorizontalLayout, GridLayout, StreamLayout)}


def _text_style(flags: dict[str, bool] | None) -> Any:
    flags = flags or {}
    try:
        from rich.style import Style
    except ImportError:  # rich is optional: a plain object with the same flags
        from types import SimpleNamespace

        names = ("bold", "dim", "italic", "underline", "strike", "reverse", "blink")
        return SimpleNamespace(**{n: flags.get(n) for n in names})
    return Style(**flags)


def _color(value: Any) -> Color:
    if value[0] == "auto":  # `auto <alpha>%`: Textual reports white at that alpha
        return Color(255, 255, 255, value[1])
    r, g, b, a, ansi = value
    return Color(r, g, b, a, ansi)


def _scalar(value: tuple[float, str], name: str) -> Scalar:
    number, symbol = value
    if symbol == "auto":
        return Scalar(1.0, Unit.AUTO, Unit.AUTO)
    unit = _SYMBOL_UNIT[symbol]
    if unit is Unit.PERCENT and name in _WIDTHS:
        return Scalar(number, Unit.WIDTH, Unit.WIDTH)
    if unit is Unit.PERCENT and name in _HEIGHTS:
        return Scalar(number, Unit.HEIGHT, Unit.WIDTH)
    percent_unit = Unit.HEIGHT if name in ("offset_y", "grid_rows") else Unit.WIDTH
    return Scalar(number, unit, percent_unit)


Raw = Callable[[str], Any]


def has_rule(node: int, name: str) -> bool:
    """Whether the widget's own rules or inline styles set the property (or part of it)."""
    return _has_rule(lambda prop: native.style_value(node, prop), name)


def has_rule_css(css: str, name: str) -> bool:
    """Like :func:`has_rule` for inline CSS not applied yet."""
    return _has_rule(lambda prop: native.parse_style_value(css, prop), name)


def read(node: int, name: str) -> Any:
    """The value of style property `name` for the widget at `node`."""
    return _read(lambda prop: native.style_value(node, prop), name)


def read_css(css: str, name: str) -> Any:
    """Like :func:`read` for inline CSS not applied yet (a widget before it is mounted)."""
    return _read(lambda prop: native.parse_style_value(css, prop), name)


def _has_rule(_raw: Raw, name: str) -> bool:
    if name in ("border", "outline"):
        return any(_raw(f"{name}_{side}") is not None for side in ("top", "right", "bottom", "left"))
    if name == "offset":
        return _raw("offset_x") is not None or _raw("offset_y") is not None
    if name in ("align", "content_align"):
        return any(_raw(f"{name}_{axis}") is not None for axis in ("horizontal", "vertical"))
    return _raw(name) is not None


def _read(_raw: Raw, name: str) -> Any:
    if name in ("border", "outline"):
        return Edges(*(_read(_raw, f"{name}_{side}") for side in ("top", "right", "bottom", "left")))
    if name == "offset":
        x, y = _raw("offset_x"), _raw("offset_y")
        if x is None and y is None:
            return NULL_SCALAR
        zero = Scalar.from_number(0)
        return ScalarOffset(
            _scalar(x, "offset_x") if x is not None else zero,
            _scalar(y, "offset_y") if y is not None else zero,
        )
    if name in ("align", "content_align"):
        return (_read(_raw, f"{name}_horizontal"), _read(_raw, f"{name}_vertical"))
    value = _raw(name)
    if name in _TEXT_STYLES:
        return _text_style(value)
    if value is None:
        if name in _EDGES:
            return _NO_EDGE
        return DEFAULTS.get(name)
    if name in _COLORS:
        return _color(value)
    if name in _SCALARS:
        return _scalar(value, name)
    if name in ("grid_columns", "grid_rows"):
        return tuple(_scalar(v, name) for v in value)
    if name in _EDGES:
        kind, color = value
        return (kind, _color(color))
    if name in ("hatch", "keyline"):
        return (value[0], _color(value[1]))
    if name in ("margin", "padding"):
        return Spacing(*value)
    if name == "layout":
        return _LAYOUTS[value]()
    if name == "layers":
        return tuple(value)
    return value
