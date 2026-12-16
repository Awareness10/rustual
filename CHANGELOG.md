# Changelog

All notable changes to rustual (the Rust crates and the `rustual-py` Python package, which share
one version). The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project uses [Semantic Versioning](https://semver.org/). Releases are made with
`scripts/release.py` (see [`RELEASING.md`](RELEASING.md)).

## Unreleased

### Added
- `Ctx::call_after_refresh`: call a closure once after the next layout, when sizes are known.

### Fixed
- Python: `call_after_refresh` ran on the next loop pass, often before the first layout (every
  size still 0×0); it now runs after the next layout, as in Textual.
- The app and its screens get a `Resize` with the terminal size at startup, as in Textual
  (before, `App.on_resize` only ran when the terminal was resized).
- Python: `Static.render()` returned `""`; it now returns the content as Textual does (markup
  parsed into `Content`). Static still draws natively.

## 0.8.0 - 2026-12-16

### Added
- `scripts/usage_coverage.py`: usage-weighted API coverage. It scans popular Textual apps and
  Textual's examples and docs (statically, with type inference for `self`, `query_one(T)`,
  annotations and Textual's return types) and reports the share of the Textual names they use
  that work in rustual-py, with the missing ones ranked by how many apps use them.
- Python: `widget.styles.<property>` reads styles as Textual does: the widget's own CSS rules
  and inline styles (inherited values don't count), else the property's default, in Textual's
  types: `Color` (now with `ansi` / `auto` and Textual's repr), `Scalar` / `ScalarOffset`
  (new `rustual.css.scalar`, a port of Textual's), `Spacing`, `Edges` for `border` / `outline`,
  `(type, Color)` edges, layout objects (`<grid>`), rich `Style` for `text_style` and friends,
  `(h, v)` tuples for `align` / `content_align`. `styles.has_rule()` / `get_rule()`; before
  mounting, the inline styles set so far are read the same way. Unknown names raise
  `AttributeError` (they returned `None`); `dir(widget.styles)` lists the properties.
- Textual's demo (`python -m textual`) runs on rustual-py with only its imports changed; its home,
  projects, game, widgets and code screens render like Textual's.
- `keyline: <none|thin|heavy|double> [<color>] [<alpha>%]` (was parsed and ignored): a grid with
  keylines is inset by one cell and draws box-drawing lines around and between its children,
  joined where they meet, as in Textual.
- `Input` completion suggestions: `Input::suggester(..)` with the `Suggester` trait (also
  implemented for closures) and `SuggestFromList`; the rest of the suggestion is shown faded
  (`input--suggestion`) while focused, and `right` at the end accepts it. Python:
  `Input(suggester=...)` with Textual's `Suggester` / `SuggestFromList` (`rustual.suggester`,
  async `get_suggestion`, cache, `SuggestionReady`).
- `Log(highlight=True)` highlights lines with Rich's `ReprHighlighter` (it was accepted and
  ignored).
- `line-pad: <n>` (was parsed and ignored): text wraps `2 * n` cells narrower and each line is
  padded with `n` cells in the line's style on both sides, as in Textual (`Button` uses
  `line-pad: 1`, so a focused button's reverse style covers its padding).
- `App::default_screen(factory)` and Python's `App.get_default_screen()` (Textual's): the screen
  the root's / app's `compose()` goes onto, made first; the default is `Screen(id="_default")` in
  Python.
- `Ctx::push_overlay`: a modal screen that is part of the widget pushing it (as Textual mounts
  overlays such as `Select`'s list as the widget's children); focus inside it is focus within
  that widget.
- `Dom::screen_focus` / `Dom::focus_for` / `Dom::focus_within`, `RenderCtx::component_padding`,
  `RenderCtx::markup_class_style`, `widget::tinted_background`, `widget::text_style_over` and a
  public `screens::allow_maximize`.
- Python: `Widget.has_pseudo_class` / `has_pseudo_classes`, `Widget.allow_maximize`, and
  `ALLOW_MAXIMIZE` on Python classes is honoured (it was ignored: only `can_focus` counted).
- `ItemGrid` options from Textual: `min_column_width`, `max_column_width`, `stretch_height`,
  `regular` (Rust builders and fields, Python keyword arguments and properties).
- `Ctx::anchor` / `release_anchor` / `is_anchored` / `is_scrolling` and Python's
  `Widget.anchor()` / `release_anchor()` / `is_anchored`: an anchored container stays scrolled to
  the bottom as content grows, until the user scrolls up (and again once back at the bottom).
- `App::notifications(bool)` / `App::tooltips(bool)`; Python's `run_test(notifications=False,
  tooltips=False)` defaults now match Textual (no toasts or tooltips in tests unless asked for).
- Python: `rustual.geometry` is Textual's (`Offset`, `Size`, `Region`, `Spacing` with all their
  operators); `rustual.suggester`; `rustual._loop`; `Widget.with_tooltip`, `offset`,
  `set_scroll`, `is_maximized`, `is_in_maximized_view`; `Screen.maximized`, `maximize(widget,
  container=...)`, `minimize()`, `can_view_entire`, `can_view_partial`; `App.current_mode` in
  `check_action`; `data_bind` to native widget properties (e.g. `Sparkline.data`);
  `Color.css`.

### Changed
- `scripts/api_coverage.py` counts each name once, under the Textual class that defines it
  (`Screen` no longer recounts `Widget`'s names, and a name inherited by several widgets counts
  once), measures `widget.styles` and `textual.css.scalar`, and lists names that exist but only
  partly match (stubs, missing parameters, a property for a method).
- `%` in `offset` and `grid-rows` / `grid-columns` stays `Unit::Percent` (resolved along the
  property's axis), as in Textual, instead of becoming `w` / `h`.
- `Styles::link_color` / `link_color_hover` are `ColorValue`s: `auto` (Textual's `$link-color` is
  `auto 87%`) contrasts with the background as for `color`, instead of becoming transparent.
  `Widget`'s default CSS sets the `link-*` properties from the theme, as Textual's does.
- `Node::inherited` records which inherited properties (`INHERITED_PROPERTIES`) a node takes from
  its parent rather than setting itself (`Styles::inherit_from_tracked`).
- `DEFAULT_CSS` of a subclass beats its base classes' whatever the order the classes are first
  used, as in Textual (each class gets a tie breaker from its depth in the MRO).
- `opacity` is cumulative over ancestors and fades backgrounds and borders the way Textual does.
- Python: a Rich renderable in an auto-width widget is as wide as its `__rich_measure__` says
  (like Textual's `measure`), so e.g. a `Static(Syntax(...))` with long lines scrolls
  horizontally instead of being clipped to the container.
- Python: `self.parent` works inside `compose()` of a screen or widget; for the widgets an app
  composes it is the default screen (as in Textual), and `self.screen` works there too.
- Focus is per screen, as in Textual: under a pushed screen, the screen beneath keeps its focused
  widget for `:focus` / `:focus-within`, `has_focus` and `Screen.focused`, and focusing a widget
  there makes it that screen's focus (restored when it is on top again) instead of taking focus
  from the top screen.
- Colors and CSS numbers use double precision like Textual's Python floats, so blended colors no
  longer come out a unit off.
- Backgrounds follow Textual's `background_colors`: `background-tint` is applied in the ancestor
  chain (children show the tinted color), a translucent widget background composites over its
  ancestors' colors rather than over what is drawn beneath (e.g. a dimmed screen under a modal),
  and a maximized widget sits on its ancestors' background.
- Text colors with alpha resolve over the background actually painted (also for markup classes
  such as Markdown's `code_inline`, which use Textual's partial style), and border titles and
  subtitles default to the border color instead of the text color.
- `dim` text is resolved to a color before a translucent screen above dims it, as Textual's
  filters do.
- `Select`'s list pads each option inside its highlight (`.option-list--option { padding: 0 1 }`)
  and takes focus from the `Select`, which keeps `:focus-within`.
- `VerticalScroll` / `HorizontalScroll` / `ScrollableContainer` may not be maximized (Textual's
  `ALLOW_MAXIMIZE = False`).
- Python: `Pilot.pause(delay)` sleeps on asyncio, so workers' `asyncio.sleep` calls wake on time
  during a test (they were up to ~30 ms late each).

### Fixed
- Python: a `Color` assigned to an inline style (e.g. `styles.keyline = ("thin", color)`) is
  written as CSS (it was turned into `r g b a`).

## 0.7.0 - 2026-10-19

### Added
- `AppHandle` runs code on the app thread from other threads and tasks, in order with the
  messages sent before it: `call_later(|ctx| ..)`, `call_on::<W>(node, |w, ctx| ..)`,
  `call(..).await` (async workers) and `call_from_thread(..)` (blocking, Textual's
  `App.call_from_thread`); also `post_message_no_bubble` and `is_running`.
- `App::max_fps` (default `TEXTUAL_FPS`, else 60, as in Textual): the terminal is redrawn at most
  that often, and changes arriving faster are merged into the next frame.
- `App::auto_focus` and `Widget::auto_focus` (Textual's `App.AUTO_FOCUS` / `Screen.AUTO_FOCUS`):
  a selector for the widget focused when a screen activates, or none. Python apps now honour both
  class variables (the first focusable widget always got focus before).
- `TimerId::to_raw` / `TimerId::from_raw`.
- `TEXTUAL_THEME` sets the default theme in Rust apps too, as in Textual (an unknown name falls
  back to `textual-dark`), so `TEXTUAL_SCREENSHOT` can capture any theme.
- A waves example: four sparklines streaming at 60 fps, colored only from theme variables, so
  `t` (next theme) recolors everything. `cargo run -p rustual --example waves`, and
  `rustual-py waves` in Python (also runs unchanged under Textual).
- `scripts/screenshots.py` regenerates the README gallery; the monitor and the task form are now
  shown in the `nord` and `catppuccin-latte` themes, and the waves example in `tokyo-night` and
  `solarized-light`.
- A live JSON form, kept as a regression test for workers and `post_message`: JSON received over
  TCP is written into input fields at 60 Hz (or faster), received by a thread or an asyncio /
  tokio worker that hands each object to the UI with `post_message`. In Rust
  (`cargo run -p rustual --example live_json`), and in `crates/rustual-py/tests/live_json/` for Python Textual
  and rustual-py (the two files differ only in their imports), with a stdlib feeder and benchmark
  numbers.

### Changed
- SVG screenshots (`to_svg`, `TEXTUAL_SCREENSHOT`, the `screenshot` action) draw block elements
  (`▁`..`█`, half blocks, shades) and box-drawing lines (light, heavy, double, rounded) as exact
  vector shapes instead of font glyphs: sparklines, bars and borders no longer show gaps between
  rows or seams between columns, at any zoom. The README gallery is regenerated with it.
- `rustual-css`: `Styles::border_title_color` / `border_subtitle_color` are `Option<ColorValue>`
  (were `Option<Color>`), so they can hold `auto [N%]`.
- The run loop handles every message and call already queued by other threads (up to 1024)
  before it draws, and draws at most `max_fps` frames a second; due timers fire on time even
  while events or messages keep it busy.
- Removing a widget cancels its workers (Rust and Python), as in Textual.
- `Pilot::wait` handles messages sent through an `AppHandle` as they arrive instead of at the end
  of the wait.
- Python: `post_message` from another thread no longer waits for the app thread: the message is
  queued (in order) like in Textual, and dropped if its target is removed meanwhile.
- Python: `App.call_from_thread` awaits async callbacks and returns their result, and raises
  `RuntimeError` when called on the app thread or while the app isn't running (Textual's
  behaviour; it used to run the callback directly and return a task for async ones).

### Fixed
- Python: the `rich` extra no longer installs `pytest-cov`.
- Border subtitles are aligned to the right by default, as in Textual (they were on the left).
- `border-title-color` / `border-subtitle-color: auto [N%]` (e.g. `$text-muted`) gave invisible
  labels; they now use a contrasting text color, as in Textual.
- Python: the asyncio loop of `App.run()` was polled every 10 ms, so `await asyncio.sleep(1/60)`
  loops ran at 50 Hz and socket reads waited ~5 ms. It now wakes when its next timer is due and,
  on Linux, as soon as I/O is ready (a watcher thread polls the loop's epoll descriptor).
- Python: every `set_timer` / `call_later` left an entry in a process-wide timer table.

## 0.6.0 - 2026-10-19

### Added
- `rustual::validation`, a port of `textual.validation`: `Validator`, `ValidationResult`,
  `Failure` and the `Number`, `Integer`, `Length`, `Regex`, `Function` and `Url` validators.
  Values are read as Python reads them (`float()` / `int()` with digits of any script,
  `urllib.parse` for URLs), and failure descriptions match Textual's word for word; 5,800
  goldens generated with Textual (`scripts/validation_golden.py`) check both packages.
- `Input` / `MaskedInput` validators in Rust: `.validator(...)` / `.validators(...)`,
  `.validate_on([ValidateOn::...])`, `.valid_empty(...)`, `validate_value()`, runtime setters;
  `input::Changed` / `Submitted` / `Blurred` carry the `validation_result`. As in Textual,
  `InputType::Integer` / `Number` validate with `Integer` / `Number` when no validators are given,
  and `MaskedInput`'s template is an implicit validator ("Value does not match template!").

### Changed
- `Input::validate` / `MaskedInput::validate` return `Option<ValidationResult>` instead of `bool`;
  the Input messages have a new `validation_result` field.
- An `Input` with an initial value validates it and posts `input::Changed` when mounted, as in
  Textual.
- `MaskedInput`'s `valid_empty` exempts an empty value from the validators, not from the template
  (Textual's behaviour), and `matches_template` ignores characters past the template.

### Fixed
- Python: `rustual.validation` now matches Textual exactly (`Regex.NoResults`, the default
  `describe_failure`, `failure(failures=[])`, flags with compiled patterns), and `Input` validates
  like Textual's: `validate_on` keeps only known triggers, `integer` / `number` inputs get an
  `Integer()` / `Number()` validator, inputs without validators still get `-valid`, `is_valid`
  follows the validators, and setting `valid_empty` re-validates. An unknown `type` raises
  `ValueError` as in Textual.

## 0.5.2 - 2026-10-19

### Fixed
- The command palette's "Keys" command always offered to show the help panel in Python apps,
  even when it was shown: the system commands looked at the palette's own screen. They now
  describe the screen the palette was invoked from (also for "Maximize" / "Minimize"), and, as in
  Textual, "Keys" hides the panel when that screen has a `HelpPanel` (a stand-alone `KeyPanel`
  from `app.show_keys` no longer turns it into a "hide" that did nothing).

## 0.5.1 - 2026-10-17

### Fixed
- A terminal resize while the app was starting was lost, so the app kept its initial size (e.g.
  the right-hand pane in `rustual-examples`' `compare.sh`, which tmux resizes on attach).
- Python: Rich `Text` labels and content lost their styles when they used theme style names
  (`ReprHighlighter`'s `repr.str`, `repr.number`, ...): the raw markup was shown instead (Textual's
  `json_tree` example). These names are now resolved like Textual does, with standard colors
  following the ANSI theme.
- Markup tags with words that aren't styles (`[foo]x[/foo]`, `[on $unknown]`) are kept as tags
  with no effect, as in Textual, instead of making the whole string literal text.
- The command palette was empty in Python apps run in a terminal (`uv run -m rustual`, any app
  with `App.run()`): hits that a search delivered while the palette was still handling the query
  (Python's event loop runs it inline outside tests) were dropped. Hits delivered synchronously
  from a Rust `command_search` hook were lost the same way.
- "No matches found" in the command palette is centred, as in Textual.
- DirectoryTree: the cursor starts on the root (so a focused tree highlights its guides, as in
  Textual) and the loaded root is labelled with the folder name (`./` shows an empty label).
- Bindings to Textual's character key names other than single characters (`slash`,
  `question_mark`, `minus`, `full_stop`, ...) didn't fire when the key was typed in a terminal
  (e.g. the `tasks` demo's `/` filter); they only worked from `pilot.press`.
- The `rustual-py` launcher no longer flashes back to the shell when opening or closing an
  example: the terminal stays on the alternate screen until the launcher exits.

### Changed
- The command palette's system commands are Textual's (Theme, Quit, Keys, Maximize / Minimize,
  Screenshot): the extra "Focus next", "Focus previous" and "Toggle dark mode" are gone (tab /
  shift+tab and the `toggle_dark` action still work).

## 0.5.0 - 2026-10-16

### Added
- `layout: stream` (Textual's stream layout for long lists: full-width, auto-height children);
  child regions match Textual 8.2.8 exactly. Python `Widget.virtual_size`.
- The README gallery shows the new example apps.
- Realistic example apps: `tasks` (task manager with modal forms, validation, filtering, palette
  commands, saving), `monitor` (live process monitor with sparklines, sorting, breakpoints) and
  `chat` (a streaming Markdown chat in a `layout: stream` log), with tests run by `cargo test`.
  Python: `tasks`, `monitor` and `chat` demos in the `rustual-py` launcher, which also run
  unchanged under Textual (with identical screens).
- `Widget::check_consume_key` (Python `check_consume_key`), as in Textual: bindings for keys the
  focused widget would consume (printable keys in `Input`, `MaskedInput`, `TextArea`, `Select`)
  are neither shown in the footer nor run. `rustual::binding::key_to_character`.

### Removed
- The small single-feature examples (`dashboard`, `editor`, `form`, `hello`, `markdown`, `modes`,
  `navigator`, `palette`, `readme`, `renderables`, `table`, `widgets_extra`) and Python demos
  (`content`, `counter`, `data`, `forms`, `stopwatch`, `workers`), in favour of the `tasks`,
  `monitor` and `chat` apps (the README's example stays covered by `tests/readme.rs`); Textual's
  stopwatch tutorial remains as a Python test.

### Fixed
- Footer key labels match Textual (`^q`, `del`, `pgdn`, `?`, `shift+^p`, ...); `shift+a` is its
  own key; a custom binding replaces the built-in one for the same key in place (so a shown
  `ctrl+q` comes first, as in Textual), and binding precedence follows Textual's
  `Screen.active_bindings`. Python subclass `BINDINGS` replace base bindings by key.
- Modal screens stop the binding chain as in Textual: only priority bindings reach the app from
  inside a modal (before, e.g. `e` in a dialog could run the app's `e` binding). A footer beneath a
  modal keeps showing its own screen's bindings.
- A modal whose `type_names` already include `ModalScreen` didn't get the translucent background.
- `$variable` colors with `auto` values (such as `$text-muted`) in widget markup, and DataTable
  column widths for cells with `$variable` markup.
- Markdown table column widths now match Textual's (extra width shared in proportion to the
  columns, shrinking down to each column's longest word); words too long for a column end with
  "…" instead of breaking across lines.
- `pilot.press("question_mark")` (and other named keys) now types the character, as Textual's.
- The Python `Pilot` (`press`, `click`, `pause`, ...) could return while an animation such as
  smooth scrolling was still running (when frames were fast); it now waits for animations, like
  Textual's.

## 0.4.0 - 2026-10-16

### Added
- `hatch` CSS (`hatch: right $panel`, `hatch: "x" red 50%`, `hatch: none`) and Python
  `styles.hatch = ("cross", "red")`: hatched backgrounds as in Textual. A maximized widget's screen is
  now hatched around it, like Textual's.
- Rich-style renderables for Rust (`rustual::renderables`): ports of rich's `Table`, `Panel`,
  `Columns`, `Padding` and `Group`, plus `Syntax` (keyword highlighting, line numbers, highlighted
  lines, word wrap). Their layout matches rich 15 line for line. Show them with
  `Static::renderable` / `update_renderable` or `RichLog::write_renderable`; see the `renderables`
  example.
- ANSI themes `ansi-dark` / `ansi-light` (Textual's, with identical variables) that use the
  terminal's own colors: `ansi_*` / `ansi_default` colors are written as ANSI codes, `:ansi` /
  `:nocolor` pseudo-classes and the widgets' `:ansi` rules apply. `App::ansi_color` /
  `ctx.set_ansi_color` (Python `App(ansi_color=...)`, `app.ansi_color`) choose native ANSI colors
  or truecolor; `NO_COLOR` removes colors (`App::no_color`). `Theme::ansi` / Python `Theme(ansi=True)`.
- Command palette search hooks (`App::command_search`, `Ctx::add_command_hits`): hits delivered
  later (e.g. from async work), merged by score as they arrive; `App::system_commands(false)`.
  Python: `rustual.command` (`Provider`, `Hit`, `DiscoveryHit`, `SimpleProvider`,
  `CommandPalette`), `App.COMMANDS` / `Screen.COMMANDS`, `get_system_commands` / `SystemCommand`,
  `search_commands`, `fuzzy.Matcher`. Textual's `color_command` example runs unchanged.
- Breakpoints: `App::horizontal_breakpoints` / `vertical_breakpoints`, per-screen
  `Ctx::set_screen_breakpoints` (Python `HORIZONTAL_BREAKPOINTS` / `VERTICAL_BREAKPOINTS` on apps
  and screens).
- `DescendantFocus` / `DescendantBlur` and `ScreenResume` / `ScreenSuspend` events; per-screen
  titles (`Ctx::set_screen_title`, Python `Screen.title` / `TITLE`); runtime bindings (`Ctx::bind`);
  `Ctx::widget_style`, `Ctx::clear_notifications`.
- Python compatibility with real Textual apps (found by scanning 9 popular ones): `log`
  (`TEXTUAL_LOG` / `logging`), `lazy`, `getters`, `cache`, `design.ColorSystem`,
  `theme.BUILTIN_THEMES`, `markup.escape`, `types`, `errors`, `dom`, `timer`, `notifications`,
  `_color_constants`, `InvalidThemeError`, `rich_style` / `get_component_rich_style`, `data_bind`,
  `set_reactive`, `bind`, `clear_notifications`, `set_keymap`, `get_key_display`, `@dataclass`
  messages.
- `Header::time_format` / `set_time_format` (Python `Header(time_format=...)`, `header.time_format`):
  strftime formats for the header clock (default `%X`).

### Changed
- `ansi_*` colors are the terminal's own colors (`Color::ansi`): `ansi_default` is no longer
  transparent, and without native ANSI colors they are shown with Textual's terminal themes
  (MONOKAI / ALABASTER) instead of fixed RGB values. `Color` has a new `ansi` field.
- `dim` text is drawn as a color blended towards the background (like Textual) unless ANSI
  colors are native.
- The header clock shows the local time (it was UTC), like Textual. `clock_utc_offset` still pins a
  fixed offset. rustual now depends on `chrono` for time zones and formatting.

### Fixed
- Python `Content.from_markup(...).plain` / `str()` returned the markup instead of the text.

## 0.3.0 - 2026-10-15

### Added
- `rustual-py` command and `python -m rustual`: a launcher for the bundled example apps
  (stopwatch, counter, forms, data, content, workers). Try it without installing: `uvx rustual-py`.
  The examples moved from `crates/rustual-py/examples/` into the package (`rustual.demo`).

### Changed
- `ToDo.md` is now [`docs/roadmap.md`](docs/roadmap.md), with a "Next up" section.

### Fixed
- A worker that outlives its app (e.g. a thread still running after exit) no longer reports its
  failure into the next app.

## 0.2.0 - 2026-10-15

First release published to PyPI and crates.io.

### Added
- Python: `Widget.prevent()`, `auto_refresh`, `rustual.color` (`Color`, `Gradient`),
  `rustual.renderables.gradient` (`LinearGradient`, `VerticalGradient`), `rustual.highlight`
  (theme-aware syntax highlighting), `rustual.signal`, `App.current_theme`,
  `App.theme_changed_signal`, `MarkdownViewer.navigator`, `RenderableType`; containers accept
  `can_focus` / `can_focus_children`; `DataTable[...]` / `Tree[...]` are subscriptable.
- Footer shows the command palette key (`^p palette`) docked right, like Textual
  (`show_command_palette`).
- Core: message suppression scopes (`Ctx::prevent_messages`), read-only DOM access in
  `check_action`, `Dom::active_screen`.
- All documentation examples are compiled doc-tests; rustdoc is warning-free and checked in CI.
- crates.io metadata, a README and LICENSE per crate; CI runs a publish dry run.

### Changed
- Footer bindings are ordered like Textual 8 (focused widget first, then screen and app).
- A Tree's cursor starts on the first line (posting `NodeHighlighted`), as in Textual.
- Widgets with a transparent background paint their ancestors' background colour instead of
  showing what the parent drew underneath (Textual's opaque-widget behaviour).
- Python `Key` events use Textual's key names for punctuation (`plus`, `equals_sign`, ...).
- `Widget::check_action` takes a `&Dom` argument.

### Fixed
- Startup auto-focus no longer overrides focus set by a screen pushed from the app's `on_mount`.
- Setting `App.title` / `sub_title` / `theme` inside `compose()` no longer raises.
- Rich renderables returned from `render()` are measured at their natural height.

## 0.1.0 - 2026-10-15

First release: Python wheels for Linux (glibc and musl), Windows and macOS on GitHub releases.
