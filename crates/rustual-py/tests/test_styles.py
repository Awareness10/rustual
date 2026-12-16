"""Reading ``widget.styles``: the expected values are what Textual 8.2.8 returns for the same CSS."""

from rustual.app import App, ComposeResult
from rustual.color import Color
from rustual.containers import Vertical
from rustual.css.scalar import Scalar, ScalarOffset, Unit
from rustual.geometry import Spacing
from rustual.widgets import Static


class StyledApp(App):
    CSS = """
    #s {
        width: 50%; height: 1fr; min-width: 10; margin: 1 2; padding: 1; border: round red;
        color: auto 80%; background: blue 50%; text-style: bold italic; offset: 2 3; dock: top;
        layers: a b; layer: a; opacity: 0.5; grid-columns: 1fr 2; hatch: right red;
        keyline: thin green; text-align: center; align: center middle;
        content-align: right bottom; overflow: auto scroll; tint: red 10%; layout: grid;
        grid-size: 3 2; grid-gutter: 1 2;
    }
    #box { color: red; text-style: bold; text-align: center; }
    #ansi { color: ansi_red; background: ansi_blue; }
    #pct { height: 30%; max-height: 50%; offset: 10% 20%; grid-rows: 50% 1fr; }
    """

    def compose(self) -> ComposeResult:
        yield Static("p", id="p")
        yield Static("s", id="s")
        with Vertical(id="box"):
            yield Static("c", id="child")
        yield Static("a", id="ansi")
        yield Static("%", id="pct")


async def test_styles_defaults():
    async with StyledApp().run_test() as pilot:
        st = pilot.app.query_one("#p").styles
        assert st.display == "block"
        assert st.layout is None
        assert st.width is None
        assert st.height == Scalar(1.0, Unit.AUTO, Unit.AUTO)  # Static's DEFAULT_CSS
        assert st.margin == Spacing(0, 0, 0, 0)
        assert not st.border
        assert repr(st.border) == "Edges()"
        assert st.border_top == ("", Color(0, 255, 0))
        assert st.color == Color(255, 255, 255)
        assert repr(st.background) == "Color(0, 0, 0, a=0)"
        assert st.offset == ScalarOffset(Scalar.from_number(0), Scalar.from_number(0))
        assert repr(st.offset) == "<ScalarOffset '0' '0'>"
        assert st.align == ("left", "top")
        assert st.layers == ()
        assert st.hatch is None
        assert st.keyline == ("none", Color(0, 0, 0, 0))
        assert st.text_align == "start"
        assert st.scrollbar_size_vertical == 2
        assert st.transitions == {}
        # Widget's DEFAULT_CSS gives links the theme's values.
        assert repr(st.link_color) == "Color(255, 255, 255, a=0.87)"
        assert not st.has_rule("width")


async def test_styles_from_css():
    async with StyledApp().run_test() as pilot:
        st = pilot.app.query_one("#s").styles
        assert repr(st.layout) == "<grid>"
        assert type(st.layout).__name__ == "GridLayout"
        assert st.width == Scalar(50.0, Unit.WIDTH, Unit.WIDTH)
        assert st.height == Scalar(1.0, Unit.FRACTION, Unit.WIDTH)
        assert st.min_width == Scalar(10.0, Unit.CELLS, Unit.WIDTH)
        assert str(st.width) == "50w"
        assert st.margin == Spacing(1, 2, 1, 2)
        assert st.padding == Spacing(1, 1, 1, 1)
        assert st.border.top == ("round", Color(255, 0, 0))
        assert st.border.spacing == Spacing(1, 1, 1, 1)
        assert st.color == Color(255, 255, 255, 0.8)
        assert repr(st.background) == "Color(0, 0, 255, a=0.5)"
        assert st.tint == Color(255, 0, 0, 0.1)
        assert st.hatch == ("╱", Color(255, 0, 0))
        assert st.keyline == ("thin", Color(0, 128, 0))
        assert st.opacity == 0.5
        assert st.text_style.bold and st.text_style.italic
        assert not st.text_style.underline
        assert st.text_align == "center"
        assert st.content_align == ("right", "bottom")
        assert st.align == ("center", "middle")
        assert st.dock == "top"
        assert repr(st.offset) == "<ScalarOffset '2' '3'>"
        assert st.layer == "a"
        assert st.layers == ("a", "b")
        assert (st.overflow_x, st.overflow_y) == ("auto", "scroll")
        assert (st.grid_size_columns, st.grid_size_rows) == (3, 2)
        assert st.grid_columns == (Scalar(1.0, Unit.FRACTION, Unit.WIDTH), Scalar(2.0, Unit.CELLS, Unit.WIDTH))
        assert (st.grid_gutter_horizontal, st.grid_gutter_vertical) == (1, 2)
        assert st.has_rule("width") and st.has_rule("border") and st.has_rule("offset")
        assert st.get_rule("height") == Scalar(1.0, Unit.FRACTION, Unit.WIDTH)
        assert st.get_rule("max_width", "none") == "none"


async def test_styles_percent_units():
    async with StyledApp().run_test() as pilot:
        st = pilot.app.query_one("#pct").styles
        assert st.height == Scalar(30.0, Unit.HEIGHT, Unit.WIDTH)
        assert st.max_height == Scalar(50.0, Unit.HEIGHT, Unit.WIDTH)
        assert st.offset.x == Scalar(10.0, Unit.PERCENT, Unit.WIDTH)
        assert st.offset.y == Scalar(20.0, Unit.PERCENT, Unit.HEIGHT)
        assert st.grid_rows == (Scalar(50.0, Unit.PERCENT, Unit.HEIGHT), Scalar(1.0, Unit.FRACTION, Unit.HEIGHT))


async def test_styles_not_inherited():
    async with StyledApp().run_test() as pilot:
        # The child renders red, bold and centered, but `styles` reports only its own rules.
        child = pilot.app.query_one("#child").styles
        assert child.color == Color(255, 255, 255)
        assert not child.text_style.bold
        assert child.text_align == "start"
        assert not child.has_rule("color")
        box = pilot.app.query_one("#box").styles
        assert box.color == Color(255, 0, 0)
        assert box.has_rule("color")


async def test_styles_ansi_and_inline():
    async with StyledApp().run_test() as pilot:
        ansi = pilot.app.query_one("#ansi").styles
        assert repr(ansi.color) == "Color(128, 0, 0, ansi=1)"
        assert repr(ansi.background) == "Color(0, 0, 128, ansi=4)"
        widget = pilot.app.query_one("#child")
        widget.styles.width = 10
        widget.styles.background = "red 50%"
        widget.styles.offset = (1, 2)
        widget.styles.padding = (1, 2)
        await pilot.pause()
        assert widget.styles.width == Scalar(10.0, Unit.CELLS, Unit.WIDTH)
        assert widget.styles.background == Color(255, 0, 0, 0.5)
        assert repr(widget.styles.offset) == "<ScalarOffset '1' '2'>"
        assert widget.styles.padding == Spacing(1, 2, 1, 2)
        assert widget.styles.has_rule("width")


def test_styles_before_mount():
    widget = Static("u")
    assert widget.styles.width is None
    assert widget.styles.background == Color(0, 0, 0, 0)
    widget.styles.width = 5
    widget.styles.border = ("heavy", "red")
    assert widget.styles.width == Scalar(5.0, Unit.CELLS, Unit.WIDTH)
    assert widget.styles.border.left == ("heavy", Color(255, 0, 0))
    assert widget.styles.has_rule("width") and not widget.styles.has_rule("height")


def test_styles_unknown_attribute():
    import pytest

    with pytest.raises(AttributeError):
        _ = Static("u").styles.not_a_property


def test_styles_dir_lists_properties():
    names = dir(Static("u").styles)
    assert {"width", "border", "offset", "text_style", "has_rule"} <= set(names)
