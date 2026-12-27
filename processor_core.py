import tkinter as tk
from typing import List, Tuple, Set, Optional, Callable, Dict
from PIL import Image, ImageTk
import lang
from config import GRID, CELL, MIN_SCALE, MAX_SCALE, bresenham


Cell = Tuple[int, int]
Rect = Tuple[int, int, int, int]
ClipData = Tuple[int, int, List[List[Optional[int]]]]
ChangeCb = Optional[Callable[[int, int], None]]
DeltaCb = Optional[Callable[[Optional[int], Optional[int]], None]]


def shape_cells(tool: str, a: Cell, b: Cell, filled: bool) -> List[Cell]:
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
    cells: List[Cell] = []
    if filled:
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                cells.append((x, y))
    else:
        for x in range(x1, x2 + 1):
            cells.append((x, y1))
            if y2 != y1:
                cells.append((x, y2))
        for y in range(y1 + 1, y2):
            cells.append((x1, y))
            if x2 != x1:
                cells.append((x2, y))
    return cells


def circle_cells(a: Cell, b: Cell, filled: bool) -> List[Cell]:
    x1, y1 = min(a[0], b[0]), min(a[1], b[1])
    x2, y2 = max(a[0], b[0]), max(a[1], b[1])
    w = x2 - x1 + 1
    h = y2 - y1 + 1
    r = min(w, h) // 2
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    if r == 0:
        return [((x1 + x2) // 2, (y1 + y2) // 2)]
    if filled:
        cells: List[Cell] = []
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    cells.append((x, y))
        return cells
    cxi = int(round(cx))
    cyi = int(round(cy))
    cells_set: Set[Cell] = set()
    x, y = r, 0
    err = 0
    while x >= y:
        for dx, dy in [(x, y), (y, x), (-y, x), (-x, y),
                       (-x, -y), (-y, -x), (y, -x), (x, -y)]:
            cells_set.add((cxi + dx, cyi + dy))
        y += 1
        if err <= 0:
            err += 2 * y + 1
        if err > 0:
            x -= 1
            err -= 2 * x + 1
    return list(cells_set)


def apply_shape(layer, cells: List[Cell], tex_idx: Optional[int], erase: bool,
                on_change: ChangeCb = None,
                on_delta: DeltaCb = None) -> Set[Cell]:
    touched: Set[Cell] = set()
    grid = layer.grid
    for x, y in cells:
        if not (0 <= x < GRID and 0 <= y < GRID):
            continue
        old = grid[y][x]
        if erase:
            if old is not None:
                touched.add((x, y))
                grid[y][x] = None
                if on_change:
                    on_change(x, y)
                if on_delta:
                    on_delta(old, None)
        else:
            if old is None and tex_idx is not None:
                touched.add((x, y))
                grid[y][x] = tex_idx
                if on_change:
                    on_change(x, y)
                if on_delta:
                    on_delta(None, tex_idx)
    return touched


def flood_fill(layer, x: int, y: int, tex_idx: Optional[int],
               on_change: ChangeCb = None,
               on_delta: DeltaCb = None) -> None:
    grid = layer.grid
    target = grid[y][x]
    if target == tex_idx:
        return
    stack: List[Cell] = [(x, y)]
    visited: Set[Cell] = set()
    while stack:
        cx, cy = stack.pop()
        if (cx, cy) in visited or not (0 <= cx < GRID and 0 <= cy < GRID):
            continue
        if grid[cy][cx] != target:
            continue
        visited.add((cx, cy))
        grid[cy][cx] = tex_idx
        if on_change:
            on_change(cx, cy)
        if on_delta:
            on_delta(target, tex_idx)
        stack.extend(((cx + 1, cy), (cx - 1, cy),
                      (cx, cy + 1), (cx, cy - 1)))


def fill_rect(layer, rect: Rect, tex_idx: int,
              on_change: ChangeCb = None,
              on_delta: DeltaCb = None) -> None:
    x1, y1, x2, y2 = rect
    grid = layer.grid
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            old = grid[y][x]
            if old != tex_idx:
                grid[y][x] = tex_idx
                if on_change:
                    on_change(x, y)
                if on_delta:
                    on_delta(old, tex_idx)


def clear_rect(layer, rect: Rect, on_change: ChangeCb = None,
               on_delta: DeltaCb = None) -> None:
    x1, y1, x2, y2 = rect
    grid = layer.grid
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            old = grid[y][x]
            if old is not None:
                grid[y][x] = None
                if on_change:
                    on_change(x, y)
                if on_delta:
                    on_delta(old, None)


def copy_rect(layer, rect: Rect) -> ClipData:
    x1, y1, x2, y2 = rect
    w = x2 - x1 + 1
    h = y2 - y1 + 1
    grid = layer.grid
    data = [[grid[y1 + dy][x1 + dx] for dx in range(w)]
            for dy in range(h)]
    return (w, h, data)


def paste_data(layer, x0: int, y0: int, data: ClipData,
               on_change: ChangeCb = None,
               on_delta: DeltaCb = None) -> None:
    w, h, cells = data
    grid = layer.grid
    for dy in range(h):
        for dx in range(w):
            nx, ny = x0 + dx, y0 + dy
            if 0 <= nx < GRID and 0 <= ny < GRID:
                old = grid[ny][nx]
                new = cells[dy][dx]
                if old != new:
                    grid[ny][nx] = new
                    if on_change:
                        on_change(nx, ny)
                    if on_delta:
                        on_delta(old, new)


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
            for x in range(len(row)):
                v = row[x]
                if v is None:
                    continue
                if v in deleted:
                    row[x] = None
                    changed = True
                else:
                    nv = old_to_new.get(v, v)
                    if nv != v:
                        row[x] = nv
                        changed = True
    return changed


def count_blocks(map_obj) -> Dict[int, int]:
    counts: Dict[int, int] = {}
    for layer in map_obj.layers:
        for row in layer.grid:
            for v in row:
                if v is not None:
                    counts[v] = counts.get(v, 0) + 1
    return counts


def render_composite(map_obj, pil_images, cell_size: int) -> Image.Image:
    size = GRID * cell_size
    img = Image.new("RGB", (size, size))
    layers = map_obj.layers
    vis = map_obj.visible
    for y in range(GRID):
        for x in range(GRID):
            for i in range(len(layers) - 1, -1, -1):
                if not vis[i]:
                    continue
                val = layers[i].grid[y][x]
                if val is not None and 0 <= val < len(pil_images):
                    t = pil_images[val].convert("RGBA").resize(
                        (cell_size, cell_size), Image.NEAREST)
                    img.paste(t, (x * cell_size, y * cell_size), t)
                    break
    return img


def render_layer(layer, pil_images, cell_size: int) -> Image.Image:
    size = GRID * cell_size
    img = Image.new("RGB", (size, size))
    for y in range(GRID):
        for x in range(GRID):
            val = layer.grid[y][x]
            if val is not None and 0 <= val < len(pil_images):
                t = pil_images[val].convert("RGBA").resize(
                    (cell_size, cell_size), Image.NEAREST)
                img.paste(t, (x * cell_size, y * cell_size), t)
    return img


class DrawingEngine:

    def __init__(self, editor) -> None:
        self.editor = editor
        self.active: bool = False
        self.last_cell: Optional[Cell] = None
        self.stroke_start: Optional[Cell] = None
        self._shape_backup: Optional[List[List[Optional[int]]]] = None
        self._preview_cells: Set[Cell] = set()

        self._composite_base: Optional[Image.Image] = None
        self._canvas_photo: Optional[ImageTk.PhotoImage] = None
        self._canvas_image_id: Optional[int] = None
        self._grid_lines: List[int] = []
        self._sel_rect: Optional[int] = None
        self._empty_tiles: Dict[int, Image.Image] = {}
        self._show_grid: bool = True
        self._last_zoom_x: float = 0.0
        self._last_zoom_y: float = 0.0
        self.pan_start: Optional[Tuple[int, int]] = None

    def _empty_tile(self, size: int) -> Image.Image:
        t = self._empty_tiles.get(size)
        if t is None:
            t = Image.new("RGBA", (size, size),
                          self.editor.ui.theme["EMPTY"])
            self._empty_tiles[size] = t
        return t

    def _count_delta(self, old: Optional[int], new: Optional[int]) -> None:
        if old == new:
            return
        c = self.editor._counts
        if old is not None:
            cur = c.get(old, 0) - 1
            if cur <= 0:
                c.pop(old, None)
            else:
                c[old] = cur
        if new is not None:
            c[new] = c.get(new, 0) + 1

    def _ensure_base(self) -> None:
        if self._composite_base is None:
            size = GRID * CELL
            self._composite_base = Image.new(
                "RGBA", (size, size), self.editor.ui.theme["EMPTY"])

    def _cell_tex(self, x: int, y: int) -> Optional[int]:
        layers = self.editor.map.layers
        if not self.editor._composite:
            return layers[self.editor.current].grid[y][x]
        vis = self.editor.map.visible
        for i in range(len(layers) - 1, -1, -1):
            if not vis[i]:
                continue
            v = layers[i].grid[y][x]
            if v is not None:
                return v
        return None

    def build_canvas(self) -> None:
        c = self.editor.ui.canvas
        c.delete("all")
        self._canvas_image_id = None
        self._canvas_photo = None
        self._sel_rect = None
        self._grid_lines = []

        self._ensure_base()
        self._full_render()
        self._render_to_canvas()
        self._create_grid_lines()
        self.draw_sel()
        self._last_zoom_x = self.editor.cam.cell_px_x
        self._last_zoom_y = self.editor.cam.cell_px_y

    def _full_render(self) -> None:
        self._ensure_base()
        size = GRID * CELL
        empty = self.editor.ui.theme["EMPTY"]
        img = Image.new("RGBA", (size, size), empty)
        tex = self.editor.tex
        for y in range(GRID):
            for x in range(GRID):
                tex_idx = self._cell_tex(x, y)
                if tex_idx is not None:
                    tile = tex.get_tile(tex_idx, CELL)
                    if tile:
                        img.paste(tile, (x * CELL, y * CELL))
        self._composite_base = img

    def _render_to_canvas(self) -> None:
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        target_w = max(1, int(round(GRID * cp_x)))
        target_h = max(1, int(round(GRID * cp_y)))
        if cp_x == CELL and cp_y == CELL:
            img = self._composite_base
        else:
            img = self._composite_base.resize(
                (target_w, target_h), Image.NEAREST)
        self._canvas_photo = ImageTk.PhotoImage(img)
        c = self.editor.ui.canvas
        ox, oy = cam.offset_x, cam.offset_y
        if self._canvas_image_id is None:
            self._canvas_image_id = c.create_image(
                ox, oy, anchor="nw", image=self._canvas_photo)
        else:
            c.itemconfig(self._canvas_image_id, image=self._canvas_photo)
            c.coords(self._canvas_image_id, ox, oy)
        self._last_zoom_x = cp_x
        self._last_zoom_y = cp_y

    def _create_grid_lines(self) -> None:
        c = self.editor.ui.canvas
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        ox, oy = cam.offset_x, cam.offset_y
        line_color = self.editor.ui.theme["GRID_LINE"]
        for x in range(GRID + 1):
            lid = c.create_line(ox + x * cp_x, oy, ox + x * cp_x,
                                oy + GRID * cp_y, fill=line_color)
            self._grid_lines.append(lid)
        for y in range(GRID + 1):
            lid = c.create_line(ox, oy + y * cp_y, ox + GRID * cp_x,
                                oy + y * cp_y, fill=line_color)
            self._grid_lines.append(lid)
        self._show_grid = self.editor.ui.grid_var.get()
        if not self._show_grid:
            for lid in self._grid_lines:
                c.itemconfig(lid, state="hidden")

    def _update_grid_lines(self) -> None:
        if not self._grid_lines:
            return
        c = self.editor.ui.canvas
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        ox, oy = cam.offset_x, cam.offset_y
        idx = 0
        for x in range(GRID + 1):
            c.coords(self._grid_lines[idx],
                     ox + x * cp_x, oy, ox + x * cp_x, oy + GRID * cp_y)
            idx += 1
        for y in range(GRID + 1):
            c.coords(self._grid_lines[idx],
                     ox, oy + y * cp_y, ox + GRID * cp_x, oy + y * cp_y)
            idx += 1

    def on_zoom(self) -> None:
        cam = self.editor.cam
        if (cam.cell_px_x == self._last_zoom_x
                and cam.cell_px_y == self._last_zoom_y):
            return
        self._render_to_canvas()
        self._update_grid_lines()
        self.draw_sel()

    def _blit_canvas_region(self, bx1: int, by1: int,
                            bx2: int, by2: int) -> None:
        if self._canvas_photo is None:
            return
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        src = (bx1 * CELL, by1 * CELL,
               (bx2 + 1) * CELL, (by2 + 1) * CELL)
        sub = self._composite_base.crop(src)
        dst_x0 = int(round(bx1 * cp_x))
        dst_y0 = int(round(by1 * cp_y))
        dst_x1 = int(round((bx2 + 1) * cp_x))
        dst_y1 = int(round((by2 + 1) * cp_y))
        w = max(1, dst_x1 - dst_x0)
        h = max(1, dst_y1 - dst_y0)
        if sub.size != (w, h):
            sub = sub.resize((w, h), Image.NEAREST)
        sub_photo = ImageTk.PhotoImage(sub)
        try:
            self.editor.ui.canvas.tk.call(
                str(self._canvas_photo), "copy", str(sub_photo),
                "-to", dst_x0, dst_y0)
        except tk.TclError:
            pass

    def patch_cell(self, x: int, y: int, tex_idx: Optional[int]) -> None:
        if self._composite_base is None:
            return
        empty = self.editor.ui.theme["EMPTY"]
        x0, y0 = x * CELL, y * CELL
        if tex_idx is not None:
            base_tile = self.editor.tex.get_tile(tex_idx, CELL)
            if base_tile:
                self._composite_base.paste(base_tile, (x0, y0))
            else:
                self._composite_base.paste(
                    empty, (x0, y0, x0 + CELL, y0 + CELL))
        else:
            self._composite_base.paste(
                empty, (x0, y0, x0 + CELL, y0 + CELL))
        self._blit_canvas_region(x, y, x, y)

    def _batch_update(self, cells: Set[Cell]) -> None:
        if not cells or self._composite_base is None:
            return
        tex = self.editor.tex
        empty = self.editor.ui.theme["EMPTY"]
        bx1 = by1 = GRID
        bx2 = by2 = -1
        for (x, y) in cells:
            tex_idx = self._cell_tex(x, y)
            x0, y0 = x * CELL, y * CELL
            if tex_idx is not None:
                tile = tex.get_tile(tex_idx, CELL)
                if tile:
                    self._composite_base.paste(tile, (x0, y0))
                else:
                    self._composite_base.paste(
                        empty, (x0, y0, x0 + CELL, y0 + CELL))
            else:
                self._composite_base.paste(
                    empty, (x0, y0, x0 + CELL, y0 + CELL))
            if x < bx1:
                bx1 = x
            if x > bx2:
                bx2 = x
            if y < by1:
                by1 = y
            if y > by2:
                by2 = y
        self._blit_canvas_region(bx1, by1, bx2, by2)

    def redraw_cell(self, x: int, y: int) -> None:
        self.patch_cell(x, y, self._cell_tex(x, y))

    def redraw(self) -> None:
        if self._canvas_image_id is None:
            self.build_canvas()
            return
        self._full_render()
        self._render_to_canvas()
        self.draw_sel()

    def draw_sel(self) -> None:
        c = self.editor.ui.canvas
        if self._sel_rect is not None:
            try:
                c.delete(self._sel_rect)
            except tk.TclError:
                pass
            self._sel_rect = None
        if self.editor.sel.rect is None:
            return
        x1, y1, x2, y2 = self.editor.sel.rect
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        ox, oy = cam.offset_x, cam.offset_y
        accent = self.editor.ui.theme["ACCENT"]
        self._sel_rect = c.create_rectangle(
            ox + x1 * cp_x, oy + y1 * cp_y,
            ox + (x2 + 1) * cp_x, oy + (y2 + 1) * cp_y,
            outline=accent, width=2, dash=(4, 2))

    def preview_sel(self, start: Cell, cur: Cell) -> None:
        c = self.editor.ui.canvas
        if self._sel_rect is not None:
            try:
                c.delete(self._sel_rect)
            except tk.TclError:
                pass
            self._sel_rect = None
        x1 = min(start[0], cur[0])
        y1 = min(start[1], cur[1])
        x2 = max(start[0], cur[0])
        y2 = max(start[1], cur[1])
        cam = self.editor.cam
        cp_x, cp_y = cam.cell_px_x, cam.cell_px_y
        ox, oy = cam.offset_x, cam.offset_y
        accent = self.editor.ui.theme["ACCENT"]
        self._sel_rect = c.create_rectangle(
            ox + x1 * cp_x, oy + y1 * cp_y,
            ox + (x2 + 1) * cp_x, oy + (y2 + 1) * cp_y,
            outline=accent, width=2, dash=(4, 2))

    def clear_sel(self) -> None:
        self.editor.sel.clear()
        if self._sel_rect is not None:
            try:
                self.editor.ui.canvas.delete(self._sel_rect)
            except tk.TclError:
                pass
            self._sel_rect = None

    def paint(self, x: int, y: int, tex_idx: Optional[int]) -> None:
        layer = self.editor.map.layers[self.editor.current]
        row = layer.grid[y]
        old = row[x]
        if self.editor.erase_mode:
            if old is not None:
                row[x] = None
                self._count_delta(old, None)
                self.redraw_cell(x, y)
        else:
            if tex_idx is not None and old is None:
                row[x] = tex_idx
                self._count_delta(None, tex_idx)
                self.redraw_cell(x, y)

    def apply_shape(self, cells: List[Cell], tex_idx: Optional[int]) -> None:
        layer = self.editor.map.layers[self.editor.current]
        touched = apply_shape(layer, cells, tex_idx,
                              self.editor.erase_mode, None,
                              self._count_delta)
        self._preview_cells |= touched

    def flood_fill(self, x: int, y: int, tex_idx: Optional[int]) -> None:
        layer = self.editor.map.layers[self.editor.current]
        touched: Set[Cell] = set()
        def collect(cx: int, cy: int) -> None:
            touched.add((cx, cy))
        flood_fill(layer, x, y, tex_idx, collect, self._count_delta)
        if touched:
            self._batch_update(touched)

    def eyedrop(self, x: int, y: int) -> None:
        layer = self.editor.map.layers[self.editor.current]
        val = eyedrop_cell(layer, x, y)
        if val is None:
            self.editor._log(lang.t("msg.empty_cell"))
            return
        slot = find_hotbar_slot(self.editor.tex, val)
        if slot is not None:
            self.editor.tex.selected = slot
            self.editor._sync_textures()
            self.editor._status()
            return
        self.editor._log(lang.t("msg.tex_not_in_hotbar"))

    def stamp_at(self, x: int, y: int) -> None:
        self.editor.undo.save(self.editor.map.get_state())
        layer = self.editor.map.layers[self.editor.current]
        paste_data(layer, x, y, self.editor.clipboard,
                   self.redraw_cell, self._count_delta)

    def toggle_grid(self) -> None:
        self._show_grid = self.editor.ui.grid_var.get()
        state = "normal" if self._show_grid else "hidden"
        for lid in self._grid_lines:
            self.editor.ui.canvas.itemconfig(lid, state=state)

    def toggle_comp(self) -> None:
        self.editor._composite = self.editor.ui.composite_var.get()
        self.redraw()

    def on_press(self, e: tk.Event) -> None:
        cell = self.editor.cam.cell_at(e.x, e.y)

        if not self.editor.draw_mode:
            if cell is None:
                return
            if (self.editor.sel.rect is not None
                    and self.editor.sel.contains(cell[0], cell[1])):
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
            self.eyedrop(cell[0], cell[1])
            return

        if tool == "stamp":
            if self.editor.clipboard is None:
                self.editor._log(lang.t("msg.nothing_to_stamp"))
                return
            self.stamp_at(cell[0], cell[1])
            self.editor._refresh_counts()
            return

        tex_idx = (None if self.editor.erase_mode
                   else self.editor.tex.current_texture_index())

        if tool == "fill":
            if not self.editor.erase_mode and tex_idx is None:
                self.editor._log(lang.t("msg.no_texture"))
                return
            self.editor.undo.save(self.editor.map.get_state())
            self.flood_fill(cell[0], cell[1], tex_idx)
            self.editor._refresh_counts()
            return

        if not self.editor.erase_mode and tex_idx is None:
            self.editor._log(lang.t("msg.no_texture"))
            return

        self.editor.undo.save(self.editor.map.get_state())
        self.active = True
        self.last_cell = cell
        self.stroke_start = cell

        if tool == "brush":
            self.paint(cell[0], cell[1], tex_idx)
        else:
            layer = self.editor.map.layers[self.editor.current]
            self._shape_backup = [row[:] for row in layer.grid]
            self._preview_cells = set()
            filled = self.editor.ui.fill_var.get()
            cells = shape_cells(tool, cell, cell, filled)
            self.apply_shape(cells, tex_idx)

    def on_drag(self, e: tk.Event) -> None:
        if not self.editor.draw_mode:
            if self.editor.sel.start is not None:
                cell = self.editor.cam.clamp_cell(e.x, e.y)
                self.preview_sel(self.editor.sel.start, cell)
            return

        if not self.active:
            return

        cell = self.editor.cam.cell_at(e.x, e.y)
        if cell is None:
            self.last_cell = None
            return

        tool = self.editor.draw_tool

        if tool == "brush":
            tex_idx = (None if self.editor.erase_mode
                       else self.editor.tex.current_texture_index())
            if self.last_cell is not None:
                for x, y in bresenham(self.last_cell[0], self.last_cell[1],
                                      cell[0], cell[1]):
                    self.paint(x, y, tex_idx)
            else:
                self.paint(cell[0], cell[1], tex_idx)
            self.last_cell = cell
            return

        old_preview = self._preview_cells
        layer = self.editor.map.layers[self.editor.current]
        for (x, y) in old_preview:
            cur = layer.grid[y][x]
            bak = self._shape_backup[y][x]
            if cur != bak:
                self._count_delta(cur, bak)
        for y in range(GRID):
            layer.grid[y][:] = self._shape_backup[y]
        self._preview_cells = set()

        tex_idx = (None if self.editor.erase_mode
                   else self.editor.tex.current_texture_index())
        filled = self.editor.ui.fill_var.get()
        cells = shape_cells(tool, self.stroke_start, cell, filled)
        self.apply_shape(cells, tex_idx)
        if old_preview or self._preview_cells:
            self._batch_update(old_preview | self._preview_cells)

    def on_release(self, e: tk.Event) -> None:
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
            cell = self.editor.cam.clamp_cell(e.x, e.y)
            self.editor.sel.finish(cell)
            self.draw_sel()
            self.editor._status()

    def on_pan_start(self, e: tk.Event) -> None:
        self.pan_start = (e.x, e.y)
        self.editor.ui.canvas.config(cursor="fleur")

    def on_pan_drag(self, e: tk.Event) -> None:
        if self.pan_start is None:
            return
        dx = e.x - self.pan_start[0]
        dy = e.y - self.pan_start[1]
        self.editor.ui.canvas.move("all", dx, dy)
        self.editor.cam.offset_x += dx
        self.editor.cam.offset_y += dy
        self.pan_start = (e.x, e.y)

    def on_pan_end(self, e: tk.Event) -> None:
        self.pan_start = None
        self.editor.ui.canvas.config(cursor="crosshair")

class Camera:
    __slots__ = ("grid_size", "base_cell_x", "base_cell_y", "scale",
                 "cell_px_x", "cell_px_y", "offset_x", "offset_y")

    def __init__(self, grid_size=GRID, cell_size=CELL):
        self.grid_size = grid_size
        self.base_cell_x = float(cell_size)
        self.base_cell_y = float(cell_size)
        self.scale = 1.0
        self.cell_px_x = float(cell_size)
        self.cell_px_y = float(cell_size)
        self.offset_x = 0.0
        self.offset_y = 0.0

    def cell_at(self, x, y):
        cp_x, cp_y = self.cell_px_x, self.cell_px_y
        if cp_x <= 0 or cp_y <= 0:
            return None
        cx = int((x - self.offset_x) // cp_x)
        cy = int((y - self.offset_y) // cp_y)
        if 0 <= cx < self.grid_size and 0 <= cy < self.grid_size:
            return cx, cy
        return None

    def clamp_cell(self, x, y):
        cp_x, cp_y = self.cell_px_x, self.cell_px_y
        if cp_x <= 0 or cp_y <= 0:
            return (0, 0)
        cx = max(0, min(self.grid_size - 1,
                        int((x - self.offset_x) // cp_x)))
        cy = max(0, min(self.grid_size - 1,
                        int((y - self.offset_y) // cp_y)))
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
        self.offset_x = mx - gx * new_x
        self.offset_y = my - gy * new_y
        self.scale = new_scale
        self.cell_px_x = new_x
        self.cell_px_y = new_y
        return True

    def reset(self):
        self.scale = 1.0
        self.cell_px_x = self.base_cell_x
        self.cell_px_y = self.base_cell_y
        self.offset_x = 0.0
        self.offset_y = 0.0


class Selection:
    __slots__ = ("rect", "start")

    def __init__(self):
        self.rect = None
        self.start = None

    def begin(self, cell):
        self.start = cell
        self.rect = None

    def finish(self, cell):
        if self.start is None:
            return False
        x1 = min(self.start[0], cell[0])
        y1 = min(self.start[1], cell[1])
        x2 = max(self.start[0], cell[0])
        y2 = max(self.start[1], cell[1])
        self.rect = (x1, y1, x2, y2)
        self.start = None
        return True

    def clear(self):
        self.rect = None
        self.start = None

    def contains(self, x, y):
        if self.rect is None:
            return False
        x1, y1, x2, y2 = self.rect
        return x1 <= x <= x2 and y1 <= y <= y2