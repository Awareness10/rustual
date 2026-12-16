//! Grid layout: port of `layouts/grid.py`.
//!
//! - `grid-size: <columns> [<rows>]` (rows 0 = as many as needed).
//! - `grid-columns` / `grid-rows` repeat cyclically; default `1fr` columns, rows `1fr`
//!   (or `auto` when the container has auto height / no height).
//! - `auto` columns/rows take the max content size of the single-span cells in them.
//! - `grid-gutter`: as in Textual, `grid_gutter_horizontal` separates *rows* and
//!   `grid_gutter_vertical` separates *columns*.
//! - Children fill cells row by row, skipping cells occupied by earlier spans.

use super::arrange::{is_absolute, resolve_offset, Placement};
use super::box_model::{floor, resolve_scalar, resolve_tracks, LayoutCx};
use crate::dom::NodeId;
use rustual_css::{Dimension, Scalar};
use rustual_render::{Offset, Region, Size, Spacing};
use std::collections::HashMap;

/// Options of a grid set by its widget (Textual's `GridLayout` attributes, set by `ItemGrid`
/// in `pre_layout`).
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub(crate) struct GridOptions {
    pub min_column_width: Option<i32>,
    pub max_column_width: Option<i32>,
    pub stretch_height: bool,
    pub regular: bool,
}

fn repeat_scalars(scalars: &[Scalar], count: usize) -> Vec<Scalar> {
    if scalars.is_empty() {
        return vec![Scalar::fr(1.0); count];
    }
    scalars.iter().copied().cycle().take(count).collect()
}

pub(crate) fn arrange(
    cx: &LayoutCx,
    parent: NodeId,
    children: &[NodeId],
    size: Size,
    greedy: bool,
) -> Vec<Placement> {
    let styles = cx.styles(parent);
    let viewport = cx.viewport;
    let parent_auto_height = matches!(styles.height, Some(h) if h.is_auto());
    let row_scalars: Vec<Scalar> = match &styles.grid_rows {
        Some(r) if !r.is_empty() => r.clone(),
        _ if size.height != 0 && !parent_auto_height => vec![Scalar::fr(1.0)],
        _ => vec![Scalar::AUTO],
    };
    let column_scalars: Vec<Scalar> = match &styles.grid_columns {
        Some(c) if !c.is_empty() => c.clone(),
        _ => vec![Scalar::fr(1.0)],
    };
    let (gutter_horizontal, gutter_vertical) = styles.get_grid_gutter();
    let (size_columns, size_rows) = styles.get_grid_size();
    let mut table_columns = size_columns.max(1);
    let options = cx
        .dom
        .widget::<crate::widgets::ItemGrid>(parent)
        .map(|g| g.grid_options())
        .unwrap_or_default();
    let mut size = size;
    let child_count = children.len() as i32;
    if let Some(max) = options.max_column_width.filter(|m| *m > 0) {
        let width = (size.width / max).min(child_count).max(1) * max;
        size = Size::new(width, size.height);
    }
    if let Some(min) = options.min_column_width {
        table_columns =
            ((size.width + gutter_horizontal) / (min + gutter_horizontal).max(1)).max(1);
        table_columns = table_columns.min(child_count).max(1);
        if options.regular {
            while child_count % table_columns != 0 && table_columns > 1 {
                table_columns -= 1;
            }
        }
    }
    let stretch_height = options.stretch_height && children.len() > 1;
    // Keylines are drawn in a one cell border and in the gutters (Textual: shrink by (2, 2),
    // offset by (1, 1), and count the gutters as margin).
    let keyline = styles.get_keyline().is_some();
    let (offset, gutter_spacing) = if keyline {
        size = Size::new((size.width - 2).max(0), (size.height - 2).max(0));
        let spacing = Spacing {
            top: gutter_vertical,
            right: gutter_horizontal,
            bottom: gutter_vertical,
            left: gutter_horizontal,
        };
        ((1, 1), Some(spacing))
    } else {
        ((0, 0), None)
    };

    // Place cells.
    let mut cell_map: HashMap<(i32, i32), NodeId> = HashMap::new();
    let mut cells: Vec<(NodeId, i32, i32, i32, i32)> = Vec::new();
    let mut coord_index: i32 = 0;
    let coord = |i: i32| (i % table_columns, i / table_columns);
    let mut row = 0;
    for &child in children {
        let st = cx.styles(child);
        let column_span = st.column_span.unwrap_or(1).max(1);
        let row_span = st.row_span.unwrap_or(1).max(1);
        loop {
            let (column, r) = coord(coord_index);
            row = r;
            let free = (column..column + column_span)
                .all(|c| (r..r + row_span).all(|rr| !cell_map.contains_key(&(c, rr))));
            if free {
                for c in column..column + column_span {
                    for rr in r..r + row_span {
                        cell_map.insert((c, rr), child);
                    }
                }
                cells.push((child, column, r, column_span - 1, row_span - 1));
                break;
            }
            coord_index += 1;
        }
        coord_index += 1;
    }

    let mut column_scalars = repeat_scalars(&column_scalars, table_columns as usize);
    let table_rows = if size_rows != 0 { size_rows } else { row + 1 };
    let mut row_scalars = repeat_scalars(&row_scalars, table_rows.max(0) as usize);

    let width_limits = |id: NodeId, width: i32| -> i32 {
        let st = cx.styles(id);
        let mut width = width;
        if let Some(m) = st.min_width {
            width = width
                .max(resolve_scalar(&m, Dimension::Width, size, viewport, width as f64) as i32);
        }
        if let Some(m) = st.max_width {
            width = width
                .min(resolve_scalar(&m, Dimension::Width, size, viewport, width as f64) as i32);
        }
        width
    };
    let height_limits = |id: NodeId, height: i32| -> i32 {
        let st = cx.styles(id);
        let mut height = height;
        if let Some(m) = st.min_height {
            height = height
                .max(resolve_scalar(&m, Dimension::Height, size, viewport, height as f64) as i32);
        }
        if let Some(m) = st.max_height {
            height = height
                .min(resolve_scalar(&m, Dimension::Height, size, viewport, height as f64) as i32);
        }
        height
    };

    // Auto columns.
    for (column, scalar) in column_scalars.iter_mut().enumerate() {
        if !scalar.is_auto() {
            continue;
        }
        let mut width = 0;
        for r in 0..row_scalars.len() as i32 {
            if let Some(&w) = cell_map.get(&(column as i32, r)) {
                let st = cx.styles(w);
                if st.column_span.unwrap_or(1) != 1 {
                    continue;
                }
                width = width.max(width_limits(
                    w,
                    cx.content_width(w, size) + st.gutter().width(),
                ));
            }
        }
        *scalar = Scalar::cells(width as f64);
    }

    let columns = resolve_tracks(
        &column_scalars,
        size.width,
        gutter_vertical,
        size,
        viewport,
        Dimension::Width,
    );

    // Auto rows.
    for (r, scalar) in row_scalars.iter_mut().enumerate() {
        if !scalar.is_auto() {
            continue;
        }
        let mut height = 0;
        for column in 0..column_scalars.len() as i32 {
            if let Some(&w) = cell_map.get(&(column, r as i32)) {
                let st = cx.styles(w);
                if st.row_span.unwrap_or(1) != 1 {
                    continue;
                }
                let column_width = columns[column as usize].1;
                let g = st.gutter();
                let h = cx.content_height(w, size, column_width - g.width()) + g.height();
                height = height.max(height_limits(w, h));
            }
        }
        *scalar = Scalar::cells(height as f64);
    }

    let rows = resolve_tracks(
        &row_scalars,
        size.height,
        gutter_horizontal,
        size,
        viewport,
        Dimension::Height,
    );

    let mut placements = Vec::with_capacity(cells.len());
    if columns.is_empty() || rows.is_empty() {
        return placements;
    }
    let max_column = columns.len() - 1;
    let max_row = rows.len() - 1;
    for (id, column, r, column_span, row_span) in cells {
        if r as usize > max_row {
            break;
        }
        let x = columns[column as usize].0;
        let y = rows[r as usize].0;
        let (x2, cell_width) = columns[max_column.min((column + column_span) as usize)];
        let (y2, cell_height) = rows[max_row.min((r + row_span) as usize)];
        let cell_size = Size::new(cell_width + x2 - x, cell_height + y2 - y);
        let bm = cx.box_model(
            id,
            cell_size,
            cell_size.width as f64,
            cell_size.height as f64,
            true,
            greedy,
        );
        let mut box_height = bm.height;
        if stretch_height && box_height <= cell_size.height as f64 {
            box_height = cell_size.height as f64;
        }
        let full = Region::new(
            x,
            y,
            floor(bm.width + bm.margin.width() as f64),
            floor(box_height + bm.margin.height() as f64),
        );
        // `crop_size(cell_size).shrink(margin)`
        let region = Region::new(
            full.x,
            full.y,
            full.width.min(cell_size.width),
            full.height.min(cell_size.height),
        )
        .shrink(bm.margin)
        .translate(Offset::new(offset.0, offset.1));
        let st = cx.styles(id);
        let margin = match gutter_spacing {
            None => bm.margin,
            Some(g) => Spacing {
                top: bm.margin.top.max(g.top),
                right: bm.margin.right.max(g.right),
                bottom: bm.margin.bottom.max(g.bottom),
                left: bm.margin.left.max(g.left),
            },
        };
        placements.push(Placement {
            node: id,
            region,
            offset: resolve_offset(cx, st, cell_size),
            margin,
            z: 0,
            fixed: false,
            absolute: is_absolute(st),
        });
    }
    placements
}
