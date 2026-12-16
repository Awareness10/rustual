//! Container widgets (port of `textual/containers.py`). Children are given with
//! `.with([...])`: `Horizontal::new().with(compose![Button::new("A"), Button::new("B")])`.

use crate::binding::Binding;
use crate::widget::Widget;

macro_rules! container {
    ($(#[$doc:meta])* $name:ident, [$($type_name:literal),+], $css:literal) => {
        $(#[$doc])*
        #[derive(Debug, Default, Clone)]
        pub struct $name;

        impl $name {
            pub fn new() -> Self {
                $name
            }
        }

        impl Widget for $name {
            fn type_names(&self) -> &'static [&'static str] {
                &[$($type_name),+]
            }

            fn default_css(&self) -> &'static str {
                $css
            }
        }
    };
}

macro_rules! scroll_container {
    ($(#[$doc:meta])* $name:ident, [$($type_name:literal),+], $css:literal) => {
        $(#[$doc])*
        #[derive(Debug, Default, Clone)]
        pub struct $name;

        impl $name {
            pub fn new() -> Self {
                $name
            }
        }

        impl Widget for $name {
            fn type_names(&self) -> &'static [&'static str] {
                &[$($type_name),+]
            }

            fn default_css(&self) -> &'static str {
                $css
            }

            fn can_focus(&self) -> bool {
                true
            }

            // Textual: `ScrollableContainer.ALLOW_MAXIMIZE = False`.
            fn allow_maximize(&self) -> Option<bool> {
                Some(false)
            }

            fn bindings(&self) -> Vec<Binding> {
                scroll_bindings()
            }
        }
    };
}

/// Keyboard bindings shared by scrollable containers (handled by the builtin scroll actions).
pub fn scroll_bindings() -> Vec<Binding> {
    vec![
        Binding::new("up", "scroll_up", "Scroll Up").hidden(),
        Binding::new("down", "scroll_down", "Scroll Down").hidden(),
        Binding::new("left", "scroll_left", "Scroll Left").hidden(),
        Binding::new("right", "scroll_right", "Scroll Right").hidden(),
        Binding::new("home", "scroll_home", "Scroll Home").hidden(),
        Binding::new("end", "scroll_end", "Scroll End").hidden(),
        Binding::new("pageup", "page_up", "Page Up").hidden(),
        Binding::new("pagedown", "page_down", "Page Down").hidden(),
    ]
}

container!(
    /// Expanding container with vertical layout, no scrollbars.
    Container,
    ["Container"],
    "Container { width: 1fr; height: 1fr; layout: vertical; overflow: hidden hidden; }"
);
container!(
    /// Expanding container with vertical layout, no scrollbars.
    Vertical,
    ["Vertical"],
    "Vertical { width: 1fr; height: 1fr; layout: vertical; overflow: hidden hidden; }"
);
container!(
    /// Non-expanding (auto height) vertical container.
    VerticalGroup,
    ["VerticalGroup"],
    "VerticalGroup { width: 1fr; height: auto; layout: vertical; overflow: hidden hidden; }"
);
container!(
    /// Expanding container with horizontal layout, no scrollbars.
    Horizontal,
    ["Horizontal"],
    "Horizontal { width: 1fr; height: 1fr; layout: horizontal; overflow: hidden hidden; }"
);
container!(
    /// Non-expanding (auto height) horizontal container.
    HorizontalGroup,
    ["HorizontalGroup"],
    "HorizontalGroup { width: 1fr; height: auto; layout: horizontal; overflow: hidden hidden; }"
);
container!(
    /// Centers children horizontally.
    Center,
    ["Center"],
    "Center { align-horizontal: center; width: 1fr; height: auto; }"
);
container!(
    /// Aligns children to the right.
    Right,
    ["Right"],
    "Right { align-horizontal: right; width: 1fr; height: auto; }"
);
container!(
    /// Centers children vertically.
    Middle,
    ["Middle"],
    "Middle { align-vertical: middle; width: auto; height: 1fr; }"
);
container!(
    /// Centers children on both axes.
    CenterMiddle,
    ["CenterMiddle"],
    "CenterMiddle { align: center middle; width: 1fr; height: 1fr; }"
);
container!(
    /// Grid layout container (`grid-size`, `grid-columns`, ...).
    Grid,
    ["Grid"],
    "Grid { width: 1fr; height: 1fr; layout: grid; }"
);
/// A grid with auto height whose column count can follow the width (Textual's `ItemGrid`):
/// with [`min_column_width`](Self::min_column_width) it fits as many columns as possible.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ItemGrid {
    /// The smallest permitted column width (`None`: `grid-size` decides the columns).
    pub min_column_width: Option<i32>,
    /// The largest permitted column width.
    pub max_column_width: Option<i32>,
    /// Expand the height of items to the row height (default `true`).
    pub stretch_height: bool,
    /// All rows should have the same number of items.
    pub regular: bool,
}

impl Default for ItemGrid {
    fn default() -> Self {
        ItemGrid {
            min_column_width: None,
            max_column_width: None,
            stretch_height: true,
            regular: false,
        }
    }
}

impl ItemGrid {
    pub fn new() -> Self {
        Self::default()
    }

    /// The smallest permitted column width.
    pub fn min_column_width(mut self, width: i32) -> Self {
        self.min_column_width = Some(width);
        self
    }

    /// The largest permitted column width.
    pub fn max_column_width(mut self, width: i32) -> Self {
        self.max_column_width = Some(width);
        self
    }

    /// Expand the height of items to the row height (default `true`).
    pub fn stretch_height(mut self, stretch: bool) -> Self {
        self.stretch_height = stretch;
        self
    }

    /// All rows should have the same number of items (no remainder in the last row).
    pub fn regular(mut self, regular: bool) -> Self {
        self.regular = regular;
        self
    }

    pub(crate) fn grid_options(&self) -> crate::layout::GridOptions {
        crate::layout::GridOptions {
            min_column_width: self.min_column_width,
            max_column_width: self.max_column_width,
            stretch_height: self.stretch_height,
            regular: self.regular,
        }
    }
}

impl Widget for ItemGrid {
    fn type_names(&self) -> &'static [&'static str] {
        &["ItemGrid"]
    }

    fn default_css(&self) -> &'static str {
        "ItemGrid { width: 1fr; height: auto; layout: grid; }"
    }
}
scroll_container!(
    /// Focusable container with scrollbars on both axes as needed.
    ScrollableContainer,
    ["ScrollableContainer"],
    "ScrollableContainer { width: 1fr; height: 1fr; layout: vertical; overflow: auto auto; }"
);
scroll_container!(
    /// Vertical layout with a vertical scrollbar as needed.
    VerticalScroll, ["VerticalScroll", "ScrollableContainer"],
    "VerticalScroll { width: 1fr; height: 1fr; layout: vertical; overflow-x: hidden; overflow-y: auto; }"
);
scroll_container!(
    /// Horizontal layout with a horizontal scrollbar as needed.
    HorizontalScroll, ["HorizontalScroll", "ScrollableContainer"],
    "HorizontalScroll { width: 1fr; height: 1fr; layout: horizontal; overflow-y: hidden; overflow-x: auto; }"
);
