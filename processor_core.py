import tkinter as tk
from typing import List, Tuple, Set, Optional, Callable, Dict
from PIL import Image, ImageTk, ImageDraw
import lang
from config import GRID, CELL, MIN_SCALE, MAX_SCALE, bresenham

Cell = Tuple[int, int]
Rect = Tuple[int, int, int, int]
ClipData = Tuple[int, int, List[List[Optional[int]]]]
ChangeCb = Optional[Callable[[int, int], None]]
DeltaCb = Optional[Callable[[Optional[int], Optional[int]], None]]


def _notify(on_change, on_delta, x, y, old, new):
    if on_change: on_change(x, y)
    if on_delta: on_delta(old, new)


def _write(layer, x, y, new, on_change, on_delta):
    grid = layer.grid
    old = grid[y][x]
    if old != new:
        grid[y][x] = new
        if new is not None:
            layer.empty = False
        _notify(on_change, on_delta, x, y, old, new)


def shape_cells(tool: str, a: Cell, b: Cell, filled: bool):
    """Returns iterable of cells. 'line' returns a generator."""
    if tool == "line":
        return bresenham(a[0], a[1], b[0], b[1])
    if tool == "rect":
        return rect_cells(a, b, filled)
    if tool == "circle":
        return circle_cells(a, b, filled)
    return []


def rect_cells(a: Cell, b: Cell, filled: bool) -> List[Cell]:
    x1, y1 = min(a[0], b[0]), min(a[1], b[1])
    x2, y2 = max(a[0], b[0]), max(a[1], b[1])
    if filled:
        return [(x, y) for y in range(y1, y2 + 1) for x in range(x1, x2 + 1)]
    cells = []
    for x in range(x1, x2 + 1):
        cells.append((x, y1))
        if y2 != y1: cells.append((x, y2))
    for y in range(y1 + 1, y2):
        cells.append((x1, y))
        if x2 != x1: cells.append((x2, y))
    return cells


def circle_cells(a: Cell, b: Cell, filled: bool) -> List[Cell]:
    x1, y1 = min(a[0], b[0]), min(a[1], b[1])
    x2, y2 = max(a[0], b[0]), max(a[1], b[1])
    r = min(x2 - x1 + 1, y2 - y1 + 1) // 2
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    if r == 0:
        return [((x1 + x2) // 2, (y1 + y2) // 2)]
    if filled:
        rr = r * r
        return [(x, y) for y in range(y1, y2 + 1) for x in range(x1, x2 + 1)
                if (x - cx) ** 2 + (y - cy) ** 2 <= rr]
    cxi, cyi = int(round(cx)), int(round(cy))
    pts = set()
    x, y, err = r, 0, 0
    while x >= y:
        for dx, dy in ((x, y), (y, x), (-y, x), (-x, y),
                       (-x, -y), (-y, -x), (y, -x), (x, -y)):
            pts.add((cxi + dx, cyi + dy))
        y += 1
        if err <= 0: err += 2 * y + 1
        if err > 0: x -= 1; err -= 2 * x + 1
    return list(pts)


def apply_shape(layer, cells, tex_idx: Optional[int], erase: bool,
                on_change: ChangeCb = None, on_delta: DeltaCb = None) -> Set[Cell]:
    grid = layer.grid
    touched = set()
    if erase:
        new_val, want = None, lambda old: old is not None
    elif tex_idx is not None:
        new_val, want = tex_idx, lambda old: old is None
    else:
        return touched
    for x, y in cells:
        if 0 <= x < GRID and 0 <= y < GRID:
            old = grid[y][x]
            if want(old):
                grid[y][x] = new_val
                touched.add((x, y))
                _notify(on_change, on_delta, x, y, old, new_val)
    if touched and new_val is not None:
        layer.empty = False
    return touched


def flood_fill(layer, x: int, y: int, tex_idx: Optional[int],
               on_change: ChangeCb = None, on_delta: DeltaCb = None) -> None:
    grid = layer.grid
    target = grid[y][x]
    if target == tex_idx:
        return
    stack, visited = [(x, y)], set()
    while stack:
        cx, cy = stack.pop()
        if (cx, cy) in visited or not (0 <= cx < GRID and 0 <= cy < GRID):
            continue
        if grid[cy][cx] != target:
            continue
        visited.add((cx, cy))
        grid[cy][cx] = tex_idx
        _notify(on_change, on_delta, cx, cy, target, tex_idx)
        stack.extend(((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)))
    if visited and tex_idx is not None:
        layer.empty = False


def fill_rect(layer, rect: Rect, tex_idx: int,
              on_change: ChangeCb = None, on_delta: DeltaCb = None) -> None:
    x1, y1, x2, y2 = rect
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            _write(layer, x, y, tex_idx, on_change, on_delta)


def clear_rect(layer, rect: Rect, on_change: ChangeCb = None,
               on_delta: DeltaCb = None) -> None:
    x1, y1, x2, y2 = rect
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            _write(layer, x, y, None, on_change, on_delta)


def copy_rect(layer, rect: Rect) -> ClipData:
    x1, y1, x2, y2 = rect
    w, h = x2 - x1 + 1, y2 - y1 + 1
    grid = layer.grid
    return (w, h, [[grid[y1 + dy][x1 + dx] for dx in range(w)]
                   for dy in range(h)])


def paste_data(layer, x0: int, y0: int, data: ClipData,
               on_change: ChangeCb = None, on_delta: DeltaCb = None) -> None:
    w, h, cells = data
    for dy in range(h):
        for dx in range(w):
            nx, ny = x0 + dx, y0 + dy
            if 0 <= nx < GRID and 0 <= ny < GRID:
                _write(layer, nx, ny, cells[dy][dx], on_change, on_delta)


def eyedrop_cell(layer, x: int, y: int) -> Optional[int]:
    return layer.grid[y][x]


def find_hotbar_slot(tex_mgr, tex_idx: int) -> Optional[int]:
    for i, idx in enumerate(tex_mgr.hotbar_map):
        if idx == tex_idx:
            return i
    return None


def remap_map_textures(map_obj, old_to_new: Dict[int, int],
                       deleted: Set[int]) -> bool:
    changed = False
    for layer in map_obj.layers:
        for row in layer.grid:
            for x, v in enumerate(row):
                if v is None:
                    continue
                if v in deleted:
                    row[x] = None; changed = True
                else:
                    nv = old_to_new.get(v, v)
                    if nv != v:
                        row[x] = nv; changed = True
    return changed


def count_blocks(map_obj) -> Dict[int, int]:
    counts: Dict[int, int] = {}
    for layer in map_obj.layers:
        for row in layer.grid:
            for v in row:
                if v is not None:
                    counts[v] = counts.get(v, 0) + 1
    return counts


def _render(pil_images, cell_size, get_tex, bg, grid_color=None):
    size = GRID * cell_size
    img = Image.new("RGBA", (size, size), bg)
    for y in range(GRID):
        for x in range(GRID):
            val = get_tex(x, y)
            if val is not None and 0 <= val < len(pil_images):
                t = pil_images[val].convert("RGBA").resize(
                    (cell_size, cell_size), Image.NEAREST)
                img.paste(t, (x * cell_size, y * cell_size), t)
    if grid_color is not None:
        draw = ImageDraw.Draw(img)
        for i in range(GRID + 1):
            pos = i * cell_size
            draw.line([(pos, 0), (pos, size)], fill=grid_color)
            draw.line([(0, pos), (size, pos)], fill=grid_color)
    return img.convert("RGB")


def render_composite(map_obj, pil_images, cell_size: int,
                     bg: str = "#ffffff", grid_color=None) -> Image.Image:
    layers, vis = map_obj.layers, map_obj.visible
    def get_tex(x, y):
        for i in range(len(layers) - 1, -1, -1):
            if vis[i] and not layers[i].empty:
                v = layers[i].grid[y][x]
                if v is not None:
                    return v
        return None
    return _render(pil_images, cell_size, get_tex, bg, grid_color)


def render_layer(layer, pil_images, cell_size: int,
                 bg: str = "#ffffff", grid_color=None) -> Image.Image:
    return _render(pil_images, cell_size, lambda x, y: layer.grid[y][x],
                   bg, grid_color)


class DrawingEngine:
    def __init__(self, editor) -> None:
        self.editor = editor
        self.active = False
        self.last_cell: Optional[Cell] = None
        self.stroke_start: Optional[Cell] = None
        self._shape_backup: Optional[Dict[Cell, Optional[int]]] = None
        self._preview_cells: Set[Cell] = set()
        self._composite_base: Optional[Image.Image] = None
        self._canvas_photo = None
        self._canvas_image_id = None
        self._grid_lines: List[int] = []
        self._sel_rect: Optional[int] = None
        self._show_grid = True
        self._last_zoom_x = self._last_zoom_y = 0.0
        self.pan_start = None

    def _count_delta(self, old, new):
        if old == new:
            return
        c = self.editor._counts
        if old is not None:
            cur = c.get(old, 0) - 1
            if cur <= 0: c.pop(old, None)
            else: c[old] = cur
        if new is not None:
            c[new] = c.get(new, 0) + 1

    def _cell_tex(self, x, y):
        layers = self.editor.map.layers
        if not self.editor._composite:
            return layers[self.editor.current].grid[y][x]
        vis = self.editor.map.visible
        for i in range(len(layers) - 1, -1, -1):
            if vis[i] and not layers[i].empty:
                v = layers[i].grid[y][x]
                if v is not None:
                    return v
        return None

    def build_canvas(self):
        c = self.editor.ui.canvas
        c.delete("all")
        self._canvas_image_id = self._canvas_photo = self._sel_rect = None
        self._grid_lines = []
        self._full_render()
        self._render_to_canvas()
        self._create_grid_lines()
        self.draw_sel()

    def _full_render(self):
        size = GRID * CELL
        bg = self.editor.ui.theme["EMPTY"]
        img = Image.new("RGBA", (size, size), bg)
        tex = self.editor.tex

        if self.editor._composite:
            layers_iter = [l for i, l in enumerate(self.editor.map.layers)
                           if self.editor.map.visible[i]]
        else:
            layers_iter = [self.editor.map.layers[self.editor.current]]

        top = [[None] * GRID for _ in range(GRID)]
        for layer in layers_iter:
            if layer.empty:
                continue
            grid = layer.grid
            for y in range(GRID):
                row = grid[y]
                top_row = top[y]
                for x in range(GRID):
                    v = row[x]
                    if v is not None:
                        top_row[x] = v

        for y in range(GRID):
            top_row = top[y]
            for x in range(GRID):
                v = top_row[x]
                if v is not None:
                    tile = tex.get_tile(v, CELL)
                    if tile:
                        img.paste(tile, (x * CELL, y * CELL))
        self._composite_base = img

    def _render_to_canvas(self):
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        if cp_x == CELL and cp_y == CELL:
            img = self._composite_base
        else:
            img = self._composite_base.resize(
                (max(1, int(round(GRID * cp_x))),
                 max(1, int(round(GRID * cp_y)))), Image.NEAREST)
        self._canvas_photo = ImageTk.PhotoImage(img)
        c = self.editor.ui.canvas
        if self._canvas_image_id is None:
            self._canvas_image_id = c.create_image(
                cam.offset_x, cam.offset_y, anchor="nw", image=self._canvas_photo)
        else:
            c.itemconfig(self._canvas_image_id, image=self._canvas_photo)
            c.coords(self._canvas_image_id, cam.offset_x, cam.offset_y)
        self._last_zoom_x, self._last_zoom_y = cp_x, cp_y

    def _grid_coords(self):
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        ox, oy = cam.offset_x, cam.offset_y
        xs = [ox + x * cp_x for x in range(GRID + 1)]
        ys = [oy + y * cp_y for y in range(GRID + 1)]
        return xs, ys, ox, oy, cp_x, cp_y

    def _create_grid_lines(self):
        c = self.editor.ui.canvas
        xs, ys, ox, oy, cp_x, cp_y = self._grid_coords()
        col = self.editor.ui.theme["GRID_LINE"]
        self._grid_lines = (
            [c.create_line(x, oy, x, oy + GRID * cp_y, fill=col) for x in xs]
            + [c.create_line(ox, y, ox + GRID * cp_x, y, fill=col) for y in ys])
        self._show_grid = self.editor.ui.grid_var.get()
        if not self._show_grid:
            for lid in self._grid_lines:
                c.itemconfig(lid, state="hidden")

    def _update_grid_lines(self):
        if not self._grid_lines:
            return
        c = self.editor.ui.canvas
        xs, ys, ox, oy, cp_x, cp_y = self._grid_coords()
        for i, x in enumerate(xs):
            c.coords(self._grid_lines[i], x, oy, x, oy + GRID * cp_y)
        base = GRID + 1
        for i, y in enumerate(ys):
            c.coords(self._grid_lines[base + i], ox, y, ox + GRID * cp_x, y)

    def on_zoom(self):
        cam = self.editor.cam
        if cam.cell_px_x == self._last_zoom_x and cam.cell_px_y == self._last_zoom_y:
            return
        self._render_to_canvas()
        self._update_grid_lines()
        self.draw_sel()

    def _blit_canvas_region(self, bx1, by1, bx2, by2):
        if self._canvas_photo is None:
            return
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        sub = self._composite_base.crop(
            (bx1 * CELL, by1 * CELL, (bx2 + 1) * CELL, (by2 + 1) * CELL))
        dst_x0, dst_y0 = int(round(bx1 * cp_x)), int(round(by1 * cp_y))
        w = max(1, int(round((bx2 + 1) * cp_x)) - dst_x0)
        h = max(1, int(round((by2 + 1) * cp_y)) - dst_y0)
        if sub.size != (w, h):
            sub = sub.resize((w, h), Image.NEAREST)
        sub_photo = ImageTk.PhotoImage(sub)
        try:
            self.editor.ui.canvas.tk.call(
                str(self._canvas_photo), "copy", str(sub_photo), "-to", dst_x0, dst_y0)
        except tk.TclError:
            pass

    def _update_cells(self, cells):
        if not cells or self._composite_base is None:
            return
        tex, empty = self.editor.tex, self.editor.ui.theme["EMPTY"]
        bx1 = by1 = GRID
        bx2 = by2 = -1
        for x, y in cells:
            tex_idx = self._cell_tex(x, y)
            x0, y0 = x * CELL, y * CELL
            tile = tex.get_tile(tex_idx, CELL) if tex_idx is not None else None
            if tile:
                self._composite_base.paste(tile, (x0, y0))
            else:
                self._composite_base.paste(empty, (x0, y0, x0 + CELL, y0 + CELL))
            bx1 = min(bx1, x); bx2 = max(bx2, x)
            by1 = min(by1, y); by2 = max(by2, y)
        self._blit_canvas_region(bx1, by1, bx2, by2)

    def redraw_cell(self, x, y):
        self._update_cells({(x, y)})

    def patch_cell(self, x, y, _=None):
        self.redraw_cell(x, y)

    def _batch_update(self, cells):
        self._update_cells(cells)

    def redraw(self):
        if self._canvas_image_id is None:
            self.build_canvas()
            return
        self._full_render()
        self._render_to_canvas()
        self.draw_sel()

    def _draw_sel_rect(self, rect):
        c = self.editor.ui.canvas
        if self._sel_rect is not None:
            try: c.delete(self._sel_rect)
            except tk.TclError: pass
            self._sel_rect = None
        if rect is None:
            return
        x1, y1, x2, y2 = rect
        cam = self.editor.cam
        cp_x, cp_y, ox, oy = cam.cell_px_x, cam.cell_px_y, cam.offset_x, cam.offset_y
        self._sel_rect = c.create_rectangle(
            ox + x1 * cp_x, oy + y1 * cp_y,
            ox + (x2 + 1) * cp_x, oy + (y2 + 1) * cp_y,
            outline=self.editor.ui.theme["ACCENT"], width=2, dash=(4, 2))

    def draw_sel(self):
        self._draw_sel_rect(self.editor.sel.rect)

    def preview_sel(self, start, cur):
        self._draw_sel_rect((
            min(start[0], cur[0]), min(start[1], cur[1]),
            max(start[0], cur[0]), max(start[1], cur[1])))

    def clear_sel(self):
        self.editor.sel.clear()
        self._draw_sel_rect(None)

    def paint(self, x, y, tex_idx):
        layer = self.editor.map.layers[self.editor.current]
        old = layer.grid[y][x]
        if self.editor.erase_mode:
            if old is not None:
                layer.grid[y][x] = None
                self._count_delta(old, None)
                self.redraw_cell(x, y)
        elif tex_idx is not None and old is None:
            layer.grid[y][x] = tex_idx
            layer.empty = False
            self._count_delta(None, tex_idx)
            self.redraw_cell(x, y)

    def apply_shape(self, cells, tex_idx):
        cells = list(cells)
        layer = self.editor.map.layers[self.editor.current]
        if self._shape_backup is None:
            self._shape_backup = {}
        for x, y in cells:
            if 0 <= x < GRID and 0 <= y < GRID and (x, y) not in self._shape_backup:
                self._shape_backup[(x, y)] = layer.grid[y][x]
        touched = apply_shape(layer, cells, tex_idx, self.editor.erase_mode,
                              None, self._count_delta)
        self._preview_cells |= touched

    def _shape_restore(self):
        if not self._shape_backup:
            return
        layer = self.editor.map.layers[self.editor.current]
        for (x, y), bak in self._shape_backup.items():
            cur = layer.grid[y][x]
            if cur != bak:
                layer.grid[y][x] = bak
                if bak is not None:
                    layer.empty = False
                self._count_delta(cur, bak)

    def flood_fill(self, x, y, tex_idx):
        layer = self.editor.map.layers[self.editor.current]
        touched = set()
        flood_fill(layer, x, y, tex_idx,
                   lambda cx, cy: touched.add((cx, cy)), self._count_delta)
        if touched:
            self._batch_update(touched)

    def eyedrop(self, x, y):
        val = eyedrop_cell(self.editor.map.layers[self.editor.current], x, y)
        if val is None:
            return self.editor._log(lang.t("msg.empty_cell"))
        slot = find_hotbar_slot(self.editor.tex, val)
        if slot is None:
            return self.editor._log(lang.t("msg.tex_not_in_hotbar"))
        self.editor.tex.selected = slot
        self.editor._sync_textures()
        self.editor._status()

    def stamp_at(self, x, y):
        self.editor.undo.save(self.editor.map.get_state())
        layer = self.editor.map.layers[self.editor.current]
        touched = set()
        paste_data(layer, x, y, self.editor.clipboard,
                   lambda cx, cy: touched.add((cx, cy)), self._count_delta)
        if touched:
            self._batch_update(touched)

    def toggle_grid(self):
        self._show_grid = self.editor.ui.grid_var.get()
        state = "normal" if self._show_grid else "hidden"
        for lid in self._grid_lines:
            self.editor.ui.canvas.itemconfig(lid, state=state)

    def toggle_comp(self):
        self.editor._composite = self.editor.ui.composite_var.get()
        self.redraw()

    def on_press(self, e):
        cell = self.editor.cam.cell_at(e.x, e.y)
        if not self.editor.draw_mode:
            if cell is None:
                return
            if (self.editor.sel.rect is not None
                    and self.editor.sel.contains(*cell)):
                self.clear_sel()
                self.editor._status()
                return
            self.editor.sel.begin(cell)
            self.preview_sel(cell, cell)
            return
        if cell is None:
            return
        tool = self.editor.draw_tool
        if tool == "eyedrop":
            return self.eyedrop(*cell)
        if tool == "stamp":
            if self.editor.clipboard is None:
                return self.editor._log(lang.t("msg.nothing_to_stamp"))
            self.stamp_at(*cell)
            return self.editor._refresh_counts()
        tex_idx = None if self.editor.erase_mode else self.editor.tex.current_texture_index()
        if not self.editor.erase_mode and tex_idx is None:
            return self.editor._log(lang.t("msg.no_texture"))
        if tool == "fill":
            self.editor.undo.save(self.editor.map.get_state())
            self.flood_fill(cell[0], cell[1], tex_idx)
            return self.editor._refresh_counts()
        self.editor.undo.save(self.editor.map.get_state())
        self.active, self.last_cell, self.stroke_start = True, cell, cell
        if tool == "brush":
            self.paint(*cell, tex_idx)
        else:
            self._shape_backup = None
            self._preview_cells = set()
            self.apply_shape(
                shape_cells(tool, cell, cell, self.editor.ui.fill_var.get()), tex_idx)

    def on_drag(self, e):
        if not self.editor.draw_mode:
            if self.editor.sel.start is not None:
                self.preview_sel(self.editor.sel.start,
                                 self.editor.cam.clamp_cell(e.x, e.y))
            return
        if not self.active:
            return
        cell = self.editor.cam.cell_at(e.x, e.y)
        if cell is None:
            self.last_cell = None
            return
        tool = self.editor.draw_tool
        if tool == "brush":
            tex_idx = None if self.editor.erase_mode else self.editor.tex.current_texture_index()
            if self.last_cell is not None:
                for x, y in bresenham(*self.last_cell, *cell):
                    self.paint(x, y, tex_idx)
            else:
                self.paint(*cell, tex_idx)
            self.last_cell = cell
            return
        old_preview = self._preview_cells
        self._shape_restore()
        self._preview_cells = set()
        tex_idx = None if self.editor.erase_mode else self.editor.tex.current_texture_index()
        self.apply_shape(
            shape_cells(tool, self.stroke_start, cell,
                        self.editor.ui.fill_var.get()), tex_idx)
        if old_preview or self._preview_cells:
            self._batch_update(old_preview | self._preview_cells)

    def on_release(self, e):
        if self.editor.draw_mode:
            if self.active:
                self.active = False
                self.last_cell = None
                self.stroke_start = None
                self._shape_backup = None
                self._preview_cells = set()
                self.editor._refresh_counts()
        else:
            if self.editor.sel.start is None:
                return
            self.editor.sel.finish(self.editor.cam.clamp_cell(e.x, e.y))
            self.draw_sel()
            self.editor._status()

    def on_pan_start(self, e):
        self.pan_start = (e.x, e.y)
        self.editor.ui.canvas.config(cursor="fleur")

    def on_pan_drag(self, e):
        if self.pan_start is None:
            return
        dx, dy = e.x - self.pan_start[0], e.y - self.pan_start[1]
        self.editor.ui.canvas.move("all", dx, dy)
        self.editor.cam.offset_x += dx
        self.editor.cam.offset_y += dy
        self.pan_start = (e.x, e.y)

    def on_pan_end(self, e):
        self.pan_start = None
        self.editor.ui.canvas.config(cursor="crosshair")


class Camera:
    __slots__ = ("grid_size", "base_cell_x", "base_cell_y", "scale",
                 "cell_px_x", "cell_px_y", "offset_x", "offset_y")

    def __init__(self, grid_size=GRID, cell_size=CELL):
        self.grid_size = grid_size
        self.base_cell_x = self.base_cell_y = float(cell_size)
        self.scale = 1.0
        self.cell_px_x = self.cell_px_y = float(cell_size)
        self.offset_x = self.offset_y = 0.0

    def cell_at(self, x, y):
        if self.cell_px_x <= 0 or self.cell_px_y <= 0:
            return None
        cx = int((x - self.offset_x) // self.cell_px_x)
        cy = int((y - self.offset_y) // self.cell_px_y)
        return (cx, cy) if 0 <= cx < self.grid_size and 0 <= cy < self.grid_size else None

    def clamp_cell(self, x, y):
        if self.cell_px_x <= 0 or self.cell_px_y <= 0:
            return (0, 0)
        cx = max(0, min(self.grid_size - 1, int((x - self.offset_x) // self.cell_px_x)))
        cy = max(0, min(self.grid_size - 1, int((y - self.offset_y) // self.cell_px_y)))
        return (cx, cy)

    def zoom_at(self, factor, mx, my):
        new_scale = max(MIN_SCALE, min(MAX_SCALE, self.scale * factor))
        if abs(new_scale - self.scale) < 1e-6:
            return False
        old_x, old_y = self.cell_px_x, self.cell_px_y
        new_x = max(1.0, self.base_cell_x * new_scale)
        new_y = max(1.0, self.base_cell_y * new_scale)
        gx = (mx - self.offset_x) / old_x
        gy = (my - self.offset_y) / old_y
        self.offset_x, self.offset_y = mx - gx * new_x, my - gy * new_y
        self.scale, self.cell_px_x, self.cell_px_y = new_scale, new_x, new_y
        return True

    def reset(self):
        self.scale = 1.0
        self.cell_px_x, self.cell_px_y = self.base_cell_x, self.base_cell_y
        self.offset_x = self.offset_y = 0.0


class Selection:
    __slots__ = ("rect", "start")

    def __init__(self):
        self.rect = self.start = None

    def begin(self, cell):
        self.start, self.rect = cell, None

    def finish(self, cell):
        if self.start is None:
            return
        self.rect = (min(self.start[0], cell[0]), min(self.start[1], cell[1]),
                     max(self.start[0], cell[0]), max(self.start[1], cell[1]))
        self.start = None

    def clear(self):
        self.rect = self.start = None

    def contains(self, x, y):
        if self.rect is None:
            return False
        x1, y1, x2, y2 = self.rect
        return x1 <= x <= x2 and y1 <= y <= y2