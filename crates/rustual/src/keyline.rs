//! Grid keylines (Textual's `Canvas` / `Layout.render_keyline`): box-drawing rectangles one cell
//! outside each visible child of a container with `keyline`, joined where they meet.

use crate::dom::{Dom, NodeId};
use rustual_css::{Display, Keyline, KeylineType, Visibility};
use rustual_render::{Canvas, Color, Region};
use std::collections::HashMap;

/// Box-drawing character for `(top, right, bottom, left)` line types (0 none, 1 thin, 2 heavy,
/// 3 double), indexed `top * 64 + right * 16 + bottom * 4 + left` (Textual `BOX_CHARACTERS`).
#[rustfmt::skip]
const BOX_CHARACTERS: [&str; 256] = [
    " ", "╴", "╸", "╸", "╷", "┐", "┑", "╕", "╻", "┒", "┓", "╕", "╻", "╖", "╖", "╗",
    "╶", "─", "╾", "╼", "┌", "┬", "┭", "╤", "┎", "┰", "┱", "┱", "╓", "╥", "╥", "╥",
    "╺", "╼", "━", "━", "┍", "┮", "┯", "┯", "┏", "┲", "┳", "╦", "╒", "╥", "╥", "╦",
    "╺", "╾", "╾", "═", "╒", "╤", "╤", "╤", "╒", "╤", "╤", "╤", "╔", "╦", "╦", "╦",
    "╵", "┘", "┙", "╛", "│", "┤", "┥", "╡", "╽", "┧", "┪", "┪", "╽", "┧", "┪", "┪",
    "└", "┴", "┵", "┵", "├", "┼", "┽", "┽", "┟", "╁", "╅", "╅", "┟", "╁", "╅", "╅",
    "┕", "┶", "┷", "╧", "┝", "┾", "┿", "┿", "┢", "╆", "╈", "╈", "┢", "╆", "╈", "╈",
    "╘", "╧", "╧", "╧", "╞", "╬", "╪", "╪", "╟", "┾", "┾", "╪", "╞", "╆", "╆", "╈",
    "╹", "┚", "┛", "╛", "╿", "┦", "┩", "┩", "┃", "┨", "┫", "╢", "║", "╢", "╢", "╢",
    "┖", "┸", "┹", "┹", "┞", "╀", "╃", "╃", "┠", "╂", "╉", "╉", "╟", "╫", "╫", "╫",
    "┗", "┺", "┻", "┻", "┡", "╄", "╇", "╇", "┣", "╊", "╋", "╬", "╠", "╬", "╬", "╬",
    "╚", "╩", "╩", "╩", "╞", "╬", "╬", "╬", "╞", "╬", "╬", "╬", "╠", "╬", "╬", "╬",
    "╹", "╜", "╜", "╝", "╿", "┦", "┦", "┩", "║", "╢", "╢", "╣", "║", "╢", "╢", "╣",
    "╙", "╨", "╨", "╩", "╟", "╬", "╬", "╬", "╟", "╬", "╬", "╬", "╟", "╫", "╫", "╉",
    "╙", "╨", "╨", "╩", "╟", "╬", "╬", "╬", "╟", "╬", "╬", "╬", "╟", "╫", "╫", "╬",
    "╚", "╩", "╩", "╩", "╠", "╄", "╄", "╇", "╠", "╬", "╬", "╬", "╠", "╊", "╬", "╬",
];

type Quad = [u8; 4];

fn box_char(q: Quad) -> &'static str {
    BOX_CHARACTERS[q[0] as usize * 64 + q[1] as usize * 16 + q[2] as usize * 4 + q[3] as usize]
}

/// Textual `combine_quads`: the new quad's lines win where it has one.
fn combine(a: Quad, b: Quad) -> Quad {
    std::array::from_fn(|i| if b[i] != 0 { b[i] } else { a[i] })
}

/// Line quads of a canvas `width` x `height`, keyed by cell.
struct Lines {
    width: i32,
    height: i32,
    cells: HashMap<(i32, i32), Quad>,
}

impl Lines {
    fn put(&mut self, x: i32, y: i32, q: Quad) {
        let cell = self.cells.entry((x, y)).or_insert([0; 4]);
        *cell = combine(*cell, q);
    }

    fn horizontal(&mut self, x: i32, y: i32, length: i32, t: u8) {
        if y < 0 || y >= self.height {
            return;
        }
        let right = x + length - 1;
        let (lo, hi) = (x.max(0), (x + length).min(self.width));
        let in_range = |v: i32| v >= lo && v < hi;
        if in_range(x) {
            self.put(x, y, [0, t, 0, 0]);
        }
        if in_range(right) {
            self.put(right, y, [0, 0, 0, t]);
        }
        for bx in (x + 1).max(0)..(x + length - 1).min(self.width) {
            self.put(bx, y, [0, t, 0, t]);
        }
    }

    fn vertical(&mut self, x: i32, y: i32, length: i32, t: u8) {
        if x < 0 || x >= self.width {
            return;
        }
        let bottom = y + length - 1;
        let (lo, hi) = (y.max(0), (y + length).min(self.height));
        let in_range = |v: i32| v >= lo && v < hi;
        if in_range(y) {
            self.put(x, y, [0, 0, t, 0]);
        }
        if in_range(bottom) {
            self.put(x, bottom, [t, 0, 0, 0]);
        }
        for by in (y + 1).max(0)..(y + length - 1).min(self.height) {
            self.put(x, by, [t, 0, t, 0]);
        }
    }

    fn rectangle(&mut self, r: Region, t: u8) {
        self.horizontal(r.x, r.y, r.width, t);
        self.horizontal(r.x, r.y + r.height - 1, r.width, t);
        self.vertical(r.x, r.y, r.height, t);
        self.vertical(r.x + r.width - 1, r.y, r.height, t);
    }
}

/// Draw the keylines of container `id` into its content region (within `clip`), in
/// `base_bg + keyline.color` (Textual composites the color over the base background).
pub(crate) fn paint(
    canvas: &mut Canvas,
    dom: &Dom,
    id: NodeId,
    keyline: Keyline,
    content: Region,
    clip: Region,
    base_bg: Color,
) {
    let t = match keyline.line {
        KeylineType::None => return,
        KeylineType::Thin => 1,
        KeylineType::Heavy => 2,
        KeylineType::Double => 3,
    };
    let mut lines = Lines {
        width: content.width,
        height: content.height,
        cells: HashMap::new(),
    };
    for &child in dom.children(id) {
        let Some(node) = dom.get(child) else { continue };
        // Textual draws around every child with `visible` (displayed, not `visibility: hidden`),
        // including ones scrolled out of view.
        if node.styles.get_display() == Display::None
            || node.styles.get_visibility() == Visibility::Hidden
            || node.layout.region.width == 0 && node.layout.region.height == 0
        {
            continue;
        }
        let r = node.layout.region;
        lines.rectangle(
            Region::new(
                r.x - content.x - 1,
                r.y - content.y - 1,
                r.width + 2,
                r.height + 2,
            ),
            t,
        );
    }
    let fg = base_bg.composite(keyline.color);
    let area = content.intersection(&clip);
    for ((x, y), quad) in lines.cells {
        let (sx, sy) = (content.x + x, content.y + y);
        if !area.contains(sx, sy) {
            continue;
        }
        if let Some(c) = canvas.get_mut(sx, sy) {
            c.symbol.replace_range(.., box_char(quad));
            c.fg = fg;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn box_characters_combine_like_textual() {
        assert_eq!(box_char([0, 1, 1, 0]), "┌");
        assert_eq!(box_char([1, 1, 1, 1]), "┼");
        assert_eq!(box_char(combine([0, 1, 0, 1], [1, 0, 1, 0])), "┼");
        assert_eq!(box_char([2, 2, 2, 2]), "╋");
        assert_eq!(box_char([3, 3, 3, 3]), "╬");
    }
}
