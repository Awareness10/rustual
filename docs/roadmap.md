# Roadmap

Where rustual is heading: full parity with Python Textual 8.2.8, and production readiness.
Per-feature status lives in [`features.md`](../features.md); releases follow
[`RELEASING.md`](../RELEASING.md). Items are sized **S** (hours), **M** (a day) or **L** (several days).

Latest release: **v0.7.0** on [PyPI](https://pypi.org/project/rustual-py/),
[crates.io](https://crates.io/crates/rustual) and [GitHub](https://github.com/Awareness10/rustual/releases).

## Next up

Textual's own example apps run unchanged with only the imports swapped: 11 of the 15 are in the
side-by-side `rustual-examples`, and `color_command` and `breakpoints` now pass in tests too (`dictionary`
and `mother` need a web API / an LLM). Textual's demo now runs too (see below).

- [ ] **Example parity** (S): add `color_command`, `breakpoints` and `dictionary` to `rustual-examples`.
- [x] **Textual's demo** (L): `python -m textual`'s `DemoApp` runs with the imports swapped; the home,
  projects, game, widgets and code screens match Textual's as text (and closely in SVG screenshots).
  Left over: a few colors are off by a couple of units (disabled `Button` text), and `self.parent` inside an
  `App`'s own `compose()` is the app, not the default screen.
- [x] **Demo interactions** (M): maximize, tab switching, game start/moves, Select, theme switch and
  the command palette match Textual cell for cell (per-screen focus, overlay owners, f64 colors,
  `line-pad`, backgrounds from the ancestor chain).
- [ ] **CSS leftovers** (S): `expand`, `pointer` (mouse cursor shapes via OSC 22).
- [ ] **Snapshot testing** (M): SVG snapshot compare helper (`pilot.assert_snapshot("name")` storing
  baselines), like pytest-textual-snapshot.
- [ ] **`@click` links** (S): `link-*-hover` styles; `@mouse.down` / `@mouse.up` handlers.
- [ ] **Screens & modes** (S): `remove_mode`, modes from screen names; unknown screen/mode names should be
  reported (currently return `None`/`false`).
- [ ] **Loading** (S): refuse programmatic focus of loading widgets (Textual does); block their bindings.
- [ ] **Screenshots** (S): local-time filenames and default to the Downloads folder like Textual.
- [ ] **Command palette** (S): busy indicator while searches run; delay "No matches found" like Textual.
- [ ] **Mouse** (S): `MouseCapture` / `MouseRelease` events; click chain as an event field.
- [ ] **Animations** (S): first frame lands one frame late; colour `speed`; animated thumb drag;
  transitions from/to `auto` and `fr` sizes jump instead of animating.
- [ ] **Docks** (S): document (or optionally fix) that multiple widgets docked to the same edge overlap,
  as in Textual — this has already tripped up one example.
- [ ] **Scrolling helpers** (S): `scroll_to_widget(top=True)` / `scroll_visible(top=..)`, 3-cell margin when
  keeping a cursor visible (Textual), `center_scroll`.
- [ ] **Reactive-style ergonomics** (M): optional `Reactive<T>` helper with watch/validate/compute callbacks,
  to reduce hand-written setter boilerplate.
- [ ] **Performance** (M): incremental restyle/relayout (dirty flags) for very large DOMs; currently the
  whole tree is restyled every frame (~2 ms per frame at 1000 widgets in release, acceptable for now).

## Widgets

- [ ] **TextArea** (M): autocomplete suggestions, more themes, 3-cell scroll margin.
- [ ] **Syntax highlighting** (L): Markdown fences, TextArea and the `Syntax` renderable use a line-based
  keyword highlighter (python, rust, js, json, toml); replace with tree-sitter (or syntect) for multi-line
  constructs and more languages.
- [ ] **Markdown** (M): streaming / incremental `append` (`MarkdownStream`), horizontal scrolling in code
  fences, custom block classes (`parser_factory`).
- [ ] **DataTable** (S): re-measure row heights on column changes; wrap long cells in auto-height rows.
- [ ] **Button** (S): the focus style (`b reverse`) should cover the padded label like Textual (an empty
  label shows one reversed cell; visible in `calculator` and `five_by_five`).
- [ ] **Select** (S): render the dropdown as an overlay instead of a modal screen (after `overlay: screen`).
- [ ] **ListView** (S): `-hovered` class semantics instead of `:hover` (which also matches descendants).
- [ ] **Footer** (S): clickable group descriptions.
- [ ] **Pretty** (S): per-container expansion like Rich (instead of all-or-nothing), indent guides.
- [ ] **DirectoryTree** (S): load directories in a worker for slow filesystems.
- [ ] **Welcome** (S): render the welcome text with the Markdown widget.
- [ ] **Renderables** (S): `Syntax` indent guides and `line_range`; more rich renderables when needed (`Rule`,
  `Tree`, `Align` with vertical alignment); renderables in tooltips and as `Widget::render` content.
- [ ] **Static** (S): empty content should still be one line tall with `height: auto` (Textual measures
  `""` as one line); visible in `code_browser`, where Textual's empty `#code` row is not hatched.
- [ ] **Placeholder** (S): per-app color cycling counter like Textual.

## Python bindings

- [ ] **Widget API gaps** (M): `scripts/api_coverage.py` lists every missing public name (62% of module and 66%
  of class names are present); see also the per-widget notes in [`features.md`](../features.md) (e.g. TextArea `register_language`,
  DataTable per-row updates, Tree label styling, reactive-style watchers on widget properties such as
  `Checkbox.value`, TabPane `Disabled`/`Enabled` messages).
- [ ] **`render_line` / Line API** (M): Python `ScrollView` subclasses rendering strips per line.
- [x] **`styles` read access** (S): `widget.styles.<prop>` returns the widget's own value (CSS rules + inline,
  not inherited) or Textual's default, in Textual's types (`Color`, `Scalar`, `Spacing`, `Edges`, ...).
- [ ] **`App.suspend()`** (M): run another program in the terminal (`with app.suspend():`); the run loop must
  drop its input stream meanwhile, or crossterm's reader thread takes the program's keystrokes.
- [ ] **Compatibility leftovers** (S each), from `scripts/usage_coverage.py` (most used first):
  `textual.strip.Strip` (see `render_line`), custom TextArea themes (`TextAreaTheme`, `register_theme`),
  `Content.stylize`, `textual.scroll_view.ScrollView` subclasses, `App.active_bindings` (`ActiveBinding`),
  `App.refresh_css`, `Color.from_rich_color`, `CommandPalette.Opened` / `Closed` / `OptionHighlighted`,
  `Click.style`, `Matcher.fuzzy_search`, `Input.cursor_blink`, `from textual.app import events`,
  `textual.style.Style`, `MarkdownStream`.
- [ ] **`App.save_screenshot` / `export_screenshot`** (S): Textual's screenshot methods are missing on the
  Python `App` (only the `screenshot` action and `pilot.export_svg()` exist).
- [ ] **asyncio wake-ups on macOS / Windows** (S): only Linux watches the loop's selector (epoll) to
  wake the app on I/O; macOS (kqueue) and Windows (proactor loop) poll pending tasks every 10 ms.
- [ ] **Type stubs** (S): a `_native.pyi` stub (the package already ships `py.typed`).
- [ ] **Python CI on Windows/macOS** (S): the Python test suite runs on Linux only (release wheels are
  smoke-tested on all platforms).

## Docs & examples

- [ ] **Guide** (M): port the essential parts of Textual's guide (app basics, CSS, layout, events, actions,
  screens, workers, testing) to Rust idioms.
- [ ] **Bundled examples** (S): more demos in `rustual.demo` (the `rustual-py` launcher), e.g. ports
  of Textual's calculator and five-by-five.
