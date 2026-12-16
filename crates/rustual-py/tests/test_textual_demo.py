"""APIs and behaviour that Textual's own demo (`python -m textual`) relies on."""

import asyncio

from rustual.app import App, ComposeResult
from rustual.containers import Horizontal, ItemGrid, Vertical, VerticalScroll
from rustual.geometry import Offset, Region, Size
from rustual.reactive import reactive
from rustual.screen import Screen
from rustual.widgets import Button, Input, Label, Sparkline, Static


def test_geometry_is_textuals():
    assert Offset(2, 3) * Size(4, 2) == Offset(8, 6)
    assert Offset(1, 1) + (1, 2) == Offset(2, 3)  # noqa: RUF005 (Offset addition, not concatenation)
    assert Offset(0, 0).blend(Offset(10, 4), 0.5) == Offset(5, 2)
    assert Region(0, 0, 10, 5).contains_region(Region(1, 1, 2, 2))
    assert Region(2, 2, 4, 4).intersection(Region(0, 0, 4, 4)) == Region(2, 2, 2, 2)
    from rustual._loop import loop_last

    assert list(loop_last("ab")) == [(False, "a"), (True, "b")]


async def test_subclass_default_css_beats_base_mounted_later():
    # `StarCount(Vertical)` sets `height: 6`; a plain `Vertical` child registers Vertical's
    # `height: 1fr` afterwards, which must not win (Textual's DEFAULT_CSS tie breaker).
    class StarCount(Vertical):
        DEFAULT_CSS = "StarCount { dock: top; height: 6; }"

        def compose(self) -> ComposeResult:
            with Horizontal():
                with Vertical():
                    yield Label("Version")

    class DemoApp(App):
        def compose(self) -> ComposeResult:
            yield StarCount()
            yield Label("below")

    app = DemoApp()
    async with app.run_test(size=(40, 10)) as pilot:
        await pilot.pause()
        assert app.query_one(StarCount).region == Region(0, 0, 40, 6)


async def test_item_grid_fits_columns_to_min_width():
    class GridApp(App):
        def compose(self) -> ComposeResult:
            with ItemGrid(min_column_width=20, regular=True):
                for n in range(4):
                    yield Button(str(n))

    app = GridApp()
    async with app.run_test(size=(60, 20)) as pilot:
        await pilot.pause()
        grid = app.query_one(ItemGrid)
        assert grid.min_column_width == 20 and grid.regular
        # 60 // 20 = 3 columns, reduced to 2 so the rows are regular.
        xs = sorted({b.region.x for b in app.query(Button)})
        assert len(xs) == 2
        grid.regular = False
        await pilot.pause()
        assert len({b.region.x for b in app.query(Button)}) == 3


async def test_notifications_and_tooltips_off_in_run_test_by_default():
    class NotifyApp(App):
        def compose(self) -> ComposeResult:
            yield Label("x")

    app = NotifyApp()
    async with app.run_test() as pilot:
        app.notify("hello")
        await pilot.pause()
        assert "hello" not in pilot.screen_text()
    app = NotifyApp()
    async with app.run_test(notifications=True) as pilot:
        app.notify("hello")
        await pilot.pause()
        assert "hello" in pilot.screen_text()


async def test_anchor_keeps_scroll_at_the_bottom():
    class LogApp(App):
        def compose(self) -> ComposeResult:
            yield VerticalScroll(*[Label(f"line {n}") for n in range(20)])

    app = LogApp()
    async with app.run_test(size=(30, 10)) as pilot:
        scroll = app.query_one(VerticalScroll)
        await pilot.pause()
        scroll.anchor()
        await pilot.pause()
        assert scroll.is_anchored
        assert scroll.scroll_y == scroll.max_scroll_y == 10
        await scroll.mount(Label("more"))
        await pilot.pause()
        assert scroll.scroll_y == scroll.max_scroll_y == 11
        scroll.set_scroll(None, 0)
        await pilot.pause()
        await scroll.mount(Label("again"))
        await pilot.pause()
        assert scroll.scroll_y == 0


async def test_parent_compose_offset_and_tooltip_helpers():
    seen = {}

    class Tile(Vertical):
        position: reactive[Offset] = reactive(Offset)

        def __init__(self, position: Offset) -> None:
            super().__init__()
            self.set_reactive(Tile.position, position)

        def compose(self) -> ComposeResult:
            seen["parent"] = self.parent
            yield Static("tile").with_tooltip("a tile")

        def on_mount(self) -> None:
            self.offset = self.position * Size(4, 2)

        def watch_position(self, position: Offset) -> None:
            self.animate("offset", position * Size(4, 2), duration=0.1)

    class Board(Screen):
        def compose(self) -> ComposeResult:
            yield Tile(Offset(1, 1))

    class TileApp(App):
        MODES = {"board": Board}
        DEFAULT_MODE = "board"

    app = TileApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        tile = app.query_one(Tile)
        assert seen["parent"] is app.screen
        assert app.query_one(Static).tooltip == "a tile"
        assert tile.offset == Offset(4, 2) and tile.region.offset == Offset(4, 2)
        tile.position = Offset(2, 0)
        await pilot.pause(0.3)
        assert tile.offset == Offset(8, 0)


async def test_maximize_visibility_and_mode_check_action():
    class Home(Screen):
        def compose(self) -> ComposeResult:
            yield Button("one", id="one")
            yield Label("x\n" * 30, id="tall")

    class ModeApp(App):
        MODES = {"home": Home}
        DEFAULT_MODE = "home"
        BINDINGS = [("h", "app.switch_mode('home')", "Home")]

        def check_action(self, action, parameters):
            if action == "switch_mode" and parameters and self.current_mode == parameters[0]:
                return None
            return True

    app = ModeApp()
    async with app.run_test(size=(40, 10)) as pilot:
        await pilot.pause()
        button = app.query_one("#one", Button)
        tall = app.query_one("#tall")
        screen = app.screen
        assert screen.can_view_entire(button) and screen.can_view_partial(tall)
        assert not screen.can_view_entire(tall)
        assert not screen.is_maximized and not button.is_scrolling
        assert screen.maximize(button)
        await pilot.pause()
        assert screen.maximized is button and button.is_maximized and button.is_in_maximized_view
        screen.minimize()
        await pilot.pause()
        assert screen.maximized is None
        await pilot.press("h")  # disabled by check_action (already in "home"); must not raise


async def test_data_bind_to_a_builtin_widget_property():
    class Sparks(Vertical):
        data = reactive(list)

        def compose(self) -> ComposeResult:
            yield Sparkline([]).data_bind(Sparks.data)

    class SparkApp(App):
        def compose(self) -> ComposeResult:
            yield Sparks()

    app = SparkApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        app.query_one(Sparks).data = [1.0, 2.0, 3.0]
        await pilot.pause()
        assert app.query_one(Sparkline).data == [1.0, 2.0, 3.0]


def test_suggester_module():
    from rustual.suggester import SuggestFromList

    suggester = SuggestFromList(["England", "Portugal"], case_sensitive=False)
    assert asyncio.run(suggester.get_suggestion("por")) == "Portugal"


async def test_input_suggester_shows_and_accepts_completion() -> None:
    from rustual.suggester import SuggestFromList

    class A(App):
        def compose(self):
            yield Input(suggester=SuggestFromList(["Chad", "Chile", "China"]))

    app = A()
    async with app.run_test(size=(40, 5)) as pilot:
        inp = app.query_one(Input)
        inp.focus()
        await pilot.press("C", "h", "i")
        await pilot.pause()
        assert inp._suggestion == "Chile"
        assert "Chile" in pilot.screen_text()
        await pilot.press("right")
        await pilot.pause()
        assert inp.value == "Chile"
        assert inp.cursor_position == 5
        await pilot.press("backspace", "backspace", "n")
        await pilot.pause()
        assert inp._suggestion == "China"


async def test_keyline_draws_grid_lines() -> None:
    from rustual.color import Color
    from rustual.containers import Grid

    class A(App):
        CSS = "Grid { grid-size: 2; grid-gutter: 1 1; width: 11; height: 7; } Label { width: 1fr; height: 1fr; }"

        def compose(self):
            with Grid():
                for name in "abcd":
                    yield Label(name)

    app = A()
    async with app.run_test(size=(14, 8)) as pilot:
        assert "┌" not in pilot.screen_text()
        app.query_one(Grid).styles.keyline = ("heavy", Color.parse("red"))
        await pilot.pause()
        lines = pilot.screen_text().splitlines()
        assert lines[0].startswith("┏━━━━┳━━━━┓")
        assert lines[1].startswith("┃a   ┃b   ┃")
        assert lines[3].startswith("┣━━━━╋━━━━┫")


async def test_focus_is_per_screen_under_a_modal() -> None:
    from rustual.screen import ModalScreen

    class Dialog(ModalScreen):
        def compose(self) -> ComposeResult:
            yield Button("OK", id="ok")

    class FocusApp(App):
        def compose(self) -> ComposeResult:
            with Vertical(id="box"):
                yield Button("A", id="a")
                yield Button("B", id="b")

    app = FocusApp()
    async with app.run_test() as pilot:
        home = app.screen
        a = app.query_one("#a")
        assert a.has_focus and a.has_pseudo_class("focus")
        await app.push_screen(Dialog())
        await pilot.pause()
        assert app.focused is app.screen.query_one("#ok")
        # As in Textual, the screen beneath keeps its focused widget.
        assert home.focused is a
        assert a.has_focus and a.has_pseudo_classes({"focus", "enabled"})
        assert app.query_one("#box").has_focus_within
        # Focusing a widget there sets that screen's focus, restored when it's on top again.
        home.query_one("#b").focus()
        await pilot.pause()
        assert app.focused is app.screen.query_one("#ok")
        app.pop_screen()
        await pilot.pause()
        assert app.focused is home.query_one("#b")


async def test_app_compose_goes_onto_the_default_screen() -> None:
    seen: list[tuple[str, str]] = []

    class Probe(Static):
        def compose(self) -> ComposeResult:
            seen.append((type(self.parent).__name__, type(self.screen).__name__))
            yield Label("x")

    class Main(Screen):
        pass

    class DefaultApp(App):
        def get_default_screen(self) -> Screen:
            return Main(id="main")

        def compose(self) -> ComposeResult:
            yield Probe()

    app = DefaultApp()
    async with app.run_test():
        assert seen == [("Main", "Main")]
        assert isinstance(app.screen, Main) and app.screen.id == "main"
        assert app.query_one(Probe).parent is app.screen

    class PlainApp(App):
        def compose(self) -> ComposeResult:
            yield Label("x")

    plain = PlainApp()
    async with plain.run_test():
        assert plain.screen.id == "_default"


async def test_allow_maximize() -> None:
    class Card(Static, can_focus=False):
        ALLOW_MAXIMIZE = True

    class MaxApp(App):
        def compose(self) -> ComposeResult:
            with VerticalScroll(id="scroll"):
                yield Card("card", id="card")
                yield Button("B", id="b")

    app = MaxApp()
    async with app.run_test():
        # Textual: `ScrollableContainer.ALLOW_MAXIMIZE = False`; otherwise ALLOW_MAXIMIZE, else
        # whether the widget can take focus.
        assert not app.query_one("#scroll").allow_maximize
        assert app.query_one("#card").allow_maximize
        assert app.query_one("#b").allow_maximize
        assert app.screen.maximize(app.query_one("#card"))
        assert app.screen.maximized is app.query_one("#card")


async def test_pause_lets_asyncio_sleeps_run_on_time() -> None:
    import time

    durations: list[float] = []

    class SleepApp(App):
        async def on_mount(self) -> None:
            self.run_worker(self.ticker())

        async def ticker(self) -> None:
            for _ in range(10):
                t = time.monotonic()
                await asyncio.sleep(0.05)
                durations.append(time.monotonic() - t)

    app = SleepApp()
    async with app.run_test() as pilot:
        await pilot.pause(0.8)
    assert len(durations) == 10
    assert max(durations) < 0.075, durations


async def test_pilot_cells() -> None:
    class CellApp(App):
        CSS = "Label { color: #ff0000; background: #0000ff; text-style: bold; }"

        def compose(self) -> ComposeResult:
            yield Label("hi")

    app = CellApp()
    async with app.run_test(size=(10, 2)) as pilot:
        row = pilot._cells()[0]
        assert row[0] == ("h", "#FF0000", "#0000FF", 1)
        assert row[1][0] == "i"
