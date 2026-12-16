//! Behaviours found by comparing Textual's demo with rustual cell by cell: per-screen focus,
//! overlay screens, backgrounds from the ancestor chain, `line-pad`, maximize rules, the
//! default screen and float color math.

use rustual::css::SelectorNode;
use rustual::prelude::*;
use rustual::render::Attrs;
use rustual::screen::Screen;
use rustual::widgets::{Select, Static, VerticalScroll};

fn id_of(p: &Pilot, sel: &str) -> NodeId {
    p.query(sel)[0]
}

fn pseudo(p: &Pilot, sel: &str, name: &str) -> bool {
    p.dom().node_ref(id_of(p, sel)).has_pseudo_class(name)
}

struct Root;

impl Widget for Root {
    fn compose(&mut self) -> Vec<Child> {
        compose![Child::from(Vertical::new())
            .id("box")
            .with([Button::new("A").id("a"), Button::new("B").id("b")]),]
    }
}

fn modal() -> Child {
    Child::from(Screen::new()).with([Button::new("M").id("m")])
}

#[tokio::test]
async fn focus_is_per_screen_under_a_modal() {
    let mut p = App::new(Root).test(Size::new(40, 10)).await;
    let a = id_of(&p, "#a");
    p.with_ctx(None, |ctx| ctx.focus(a));
    p.pause().await;
    p.with_ctx(None, |ctx| {
        ctx.push_modal(modal());
    });
    p.pause().await;
    assert_eq!(p.focused_id().as_deref(), Some("m"));
    // The screen beneath keeps its focused widget, as in Textual.
    assert!(pseudo(&p, "#a", "focus"));
    assert!(pseudo(&p, "#box", "focus-within"));
    assert!(!pseudo(&p, "#b", "focus"));
    // Focusing a widget of the screen beneath makes it that screen's focus (restored on pop),
    // without taking focus from the top screen.
    let b = id_of(&p, "#b");
    p.with_ctx(None, |ctx| ctx.focus(b));
    p.pause().await;
    assert_eq!(p.focused_id().as_deref(), Some("m"));
    assert!(pseudo(&p, "#b", "focus"));
    p.with_ctx(None, |ctx| ctx.pop_screen());
    p.pause().await;
    assert_eq!(p.focused_id().as_deref(), Some("b"));
}

struct SelectRoot;

impl Widget for SelectRoot {
    fn compose(&mut self) -> Vec<Child> {
        let select = Select::new([("Alpha", 1), ("Beta", 2)]).id("sel");
        compose![Child::from(Vertical::new()).id("box").with([select])]
    }
}

#[tokio::test]
async fn select_overlay_takes_focus_within_the_select() {
    let mut p = App::new(SelectRoot).test(Size::new(30, 12)).await;
    let sel = id_of(&p, "#sel");
    p.with_ctx(None, |ctx| ctx.focus(sel));
    p.pause().await;
    assert!(pseudo(&p, "#sel", "focus"));
    p.press(&["enter"]).await;
    assert_eq!(p.screen_count(), 2);
    // Textual mounts the overlay as the Select's child and focuses it: the Select loses
    // `:focus` but keeps `:focus-within` (as do its ancestors).
    assert!(!pseudo(&p, "#sel", "focus"));
    assert!(pseudo(&p, "#sel", "focus-within"));
    assert!(pseudo(&p, "#box", "focus-within"));
    // Options are padded inside their highlight (`.option-list--option { padding: 0 1 }`):
    // border, list padding, option padding, then the text.
    let text = p.screen_text();
    let line = text
        .lines()
        .find(|l| l.contains("Alpha") && !l.contains('▼') && !l.contains('▲'))
        .expect("an overlay line");
    let border = line.find('▊').expect("overlay border");
    let start = line.find("Alpha").unwrap();
    // ▊ + list padding + option padding (Textual: border at column 38, text at 41).
    assert_eq!(line[border..start].chars().count(), 3, "{line:?}");
    p.press(&["escape"]).await;
    assert_eq!(p.screen_count(), 1);
    assert!(pseudo(&p, "#sel", "focus"));
}

struct Dim;

impl Widget for Dim {
    fn compose(&mut self) -> Vec<Child> {
        compose![Static::new("x")
            .id("dimmed")
            .style("text-style: dim; color: #ffffff; background: #000000;")]
    }
}

#[tokio::test]
async fn dim_text_is_resolved_before_a_modal_dims_the_screen() {
    let mut p = App::new(Dim).test(Size::new(10, 3)).await;
    p.with_ctx(None, |ctx| {
        ctx.push_modal(Child::from(Screen::new()).style("background: #000000 50%;"));
    });
    p.pause().await;
    let cell = p.canvas().get(0, 0).unwrap().clone();
    // dim: 0 + (255 - 0) * 0.66 = 168, then half way towards black: 84.
    assert_eq!(cell.fg, Color::rgb(84, 84, 84));
    assert!(!cell.attrs.contains(Attrs::DIM));
}

struct Translucent;

impl Widget for Translucent {
    fn compose(&mut self) -> Vec<Child> {
        compose![Static::new("").style("height: 1fr; background: #ff0000;")]
    }
}

#[tokio::test]
async fn translucent_widget_background_comes_from_its_ancestors() {
    let mut p = App::new(Translucent).test(Size::new(20, 6)).await;
    p.with_ctx(None, |ctx| {
        ctx.push_modal(
            Child::from(Screen::new())
                .style("background: #000000 50%;")
                .with([Static::new("")
                    .id("panel")
                    .style("width: 4; height: 2; background: #ffffff 50%;")]),
        );
    });
    p.pause().await;
    let canvas = p.canvas();
    // Under the modal the red screen is dimmed...
    assert_eq!(canvas.get(10, 4).unwrap().bg, Color::rgb(127, 0, 0));
    // ...but the panel composites over its ancestors' colors, not over the red drawn beneath,
    // as Textual's `background_colors` does: App ($background #121212) → screen (#000 50%:
    // 9) → panel (#fff 50%: 132).
    let bg = canvas.get(0, 0).unwrap().bg;
    assert_eq!((bg.r, bg.g, bg.b), (132, 132, 132), "{bg:?}");
}

struct LinePad;

impl Widget for LinePad {
    fn compose(&mut self) -> Vec<Child> {
        compose![Static::new("ab cd").id("t").style(
            "width: 5; height: auto; line-pad: 1; color: #ffffff; background: #000000; \
             text-style: reverse;"
        )]
    }
}

#[tokio::test]
async fn line_pad_wraps_narrower_and_pads_with_the_line_style() {
    let mut p = App::new(LinePad).test(Size::new(10, 4)).await;
    let text = p.screen_text();
    let lines: Vec<&str> = text.lines().collect();
    // Wrapped at 5 - 2 = 3 columns, each line padded by one cell per side.
    assert_eq!(lines[0].trim_end(), " ab");
    assert_eq!(lines[1].trim_end(), " cd");
    let r = p.dom().get(id_of(&p, "#t")).unwrap().layout.region;
    assert_eq!(r.height, 2);
    // The pads take the base style (a reversed line covers them).
    let canvas = p.canvas();
    let pad = canvas.get(0, 0).unwrap();
    assert!(pad.attrs.contains(Attrs::REVERSE), "{pad:?}");
}

struct MaxRoot;

impl Widget for MaxRoot {
    fn compose(&mut self) -> Vec<Child> {
        compose![
            Child::from(VerticalScroll::new())
                .id("scroll")
                .style("background: #202020;")
                .with([Input::new().id("go").style("width: 10;")]),
            Footer::new(),
        ]
    }
    fn bindings(&self) -> Vec<Binding> {
        vec![Binding::new("f2", "maximize", "Maximize")]
    }
}

#[tokio::test]
async fn scroll_containers_may_not_be_maximized() {
    let mut p = App::new(MaxRoot).test(Size::new(30, 8)).await;
    let scroll = id_of(&p, "#scroll");
    assert!(!rustual::screens::allow_maximize(p.dom(), scroll));
    p.with_ctx(None, |ctx| ctx.focus(scroll));
    p.press(&["f2"]).await;
    assert_eq!(p.maximized(), None);
}

#[tokio::test]
async fn maximized_widget_sits_on_its_ancestors_background() {
    let mut p = App::new(MaxRoot).test(Size::new(30, 8)).await;
    let go = id_of(&p, "#go");
    p.with_ctx(None, |ctx| ctx.focus(go));
    p.press(&["f2"]).await;
    assert_eq!(p.maximized(), Some(go));
    let r = p.dom().get(go).unwrap().layout.region;
    // The input's tall border edge is drawn in its parent's color: the (unpainted)
    // VerticalScroll's #202020, not the screen beneath.
    let canvas = p.canvas();
    let edge = canvas.get(r.x, r.y + 1).unwrap();
    assert_eq!(edge.symbol, "▊");
    assert_eq!(edge.fg, Color::rgb(0x20, 0x20, 0x20), "{edge:?}");
}

struct DefaultScreenRoot;

impl Widget for DefaultScreenRoot {
    fn compose(&mut self) -> Vec<Child> {
        compose![Label::new("hi").id("hi")]
    }
}

#[tokio::test]
async fn default_screen_hosts_the_root_compose() {
    let p = App::new(DefaultScreenRoot)
        .default_screen(|| Child::from(Screen::new()).id("main"))
        .test(Size::new(10, 3))
        .await;
    let hi = id_of(&p, "#hi");
    let screen = p.dom().screen_of(hi).unwrap();
    assert_eq!(p.dom().get(screen).unwrap().css_id.as_deref(), Some("main"));
    assert_eq!(p.active_screen(), Some(screen));
}

#[test]
fn colors_blend_in_double_precision_like_textual() {
    // Textual (float64): #A0A3A6 + Color(18, 18, 18, 0.6) == #4A4C4D; f32 math gave #4A4B4D.
    let c = Color::rgb(0xA0, 0xA3, 0xA6).composite(Color::rgba(18, 18, 18, 0.6));
    assert_eq!((c.r, c.g, c.b), (0x4A, 0x4C, 0x4D));
}

struct Labels;

impl Widget for Labels {
    fn compose(&mut self) -> Vec<Child> {
        compose![
            Static::new("x")
                .id("boxed")
                .style("width: 12; height: 3; border: round #ff0000; color: #00ff00;")
                .border_title("T"),
            Child::from(Vertical::new())
                .id("tinted")
                .style("height: 2; background: #000000; background-tint: #ffffff 50%;")
                .with([Static::new("c").id("child")]),
        ]
    }
}

#[tokio::test]
async fn border_label_defaults_to_the_border_color() {
    let mut p = App::new(Labels).test(Size::new(20, 6)).await;
    let canvas = p.canvas();
    let (x, y) = (0..12)
        .map(|x| (x, 0))
        .find(|&(x, y)| canvas.get(x, y).unwrap().symbol == "T")
        .expect("title");
    // Textual: the label's base style is the border's (`Style(foreground=border_color)`),
    // not the widget's text color.
    assert_eq!(canvas.get(x, y).unwrap().fg, Color::rgb(255, 0, 0));
}

#[tokio::test]
async fn background_tint_shows_through_transparent_children() {
    let mut p = App::new(Labels).test(Size::new(20, 6)).await;
    let child = p.dom().get(id_of(&p, "#child")).unwrap().layout.region;
    let canvas = p.canvas();
    // #000 tinted 50% towards #fff, also behind the child (Textual tints in
    // `background_colors`, which children inherit).
    assert_eq!(
        canvas.get(child.x, child.y).unwrap().bg,
        Color::rgb(127, 127, 127)
    );
}
