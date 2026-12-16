//! `keyline` (Textual): box-drawing lines around and between the children of a grid.

use rustual::prelude::*;

struct Demo;
impl Widget for Demo {
    fn compose(&mut self) -> Vec<Child> {
        compose![Grid::new().id("grid").with(compose![
            Static::new("a").id("a"),
            Static::new("b").id("b"),
            Static::new("c").id("c"),
            Static::new("d").id("d"),
        ])]
    }
}

const CSS: &str = "
Screen { background: black; }
#grid { grid-size: 2; grid-gutter: 1 1; width: 11; height: 7; keyline: thin white 50%; }
Static { height: 1fr; }
";

#[tokio::test]
async fn keylines_frame_and_separate_grid_cells() {
    let mut pilot = App::new(Demo).css(CSS).test(Size::new(14, 8)).await;
    assert!(pilot.css_errors().is_empty(), "{:?}", pilot.css_errors());
    let text = pilot.screen_text();
    let rows: Vec<&str> = text.lines().collect();
    // The grid is inset by one cell; the gutters hold the shared lines (Textual's layout).
    assert!(rows[0].starts_with("┌────┬────┐"), "{text}");
    assert!(rows[1].starts_with("│a   │b   │"), "{text}");
    assert!(rows[3].starts_with("├────┼────┤"), "{text}");
    assert!(rows[4].starts_with("│c   │d   │"), "{text}");
    assert!(rows[6].starts_with("└────┴────┘"), "{text}");
    // Lines are drawn in `base background + color` (white at 50% over black).
    let c = pilot.canvas();
    assert_eq!(c.get(0, 0).unwrap().fg.hex(), "#7F7F7F");
    // `keyline: none` (the default) draws nothing.
    pilot
        .with::<Grid, _>("#grid", |_, ctx| {
            ctx.set_style(ctx.id(), "keyline: none;").unwrap();
        })
        .await;
    assert!(!pilot.screen_text().contains('┌'));
}
