import io, os, json, base64
from collections import OrderedDict
from typing import List, Optional, Dict, Tuple, Set
from PIL import Image, ImageTk
from config import (GRID, MAX_LAYERS, MAX_TEXTURES, UNDO_LIMIT,
                    HOTBAR_SLOTS, HOTBAR_CELL, TEXTURES_DIR)

EMPTY_CELL = 255

FlatState = Optional[bytes]
MapState = Dict[str, object]
RemapResult = Tuple[int, Dict[int, int], Set[int]]
LoadResult = Tuple[int, List[str]]


class Layer:
    __slots__ = ("width", "height", "grid", "empty")

    def __init__(self, width: int = GRID, height: int = GRID):
        self.width = width
        self.height = height
        self.grid = [[None] * width for _ in range(height)]
        self.empty = True

    def clear(self):
        self.grid = [[None] * self.width for _ in range(self.height)]
        self.empty = True

    def get_state(self) -> FlatState:
        if self.empty:
            return None
        data = bytearray(self.width * self.height)
        i = 0
        has = False
        for row in self.grid:
            for c in row:
                if c is None:
                    data[i] = EMPTY_CELL
                else:
                    data[i] = c
                    has = True
                i += 1
        if not has:
            self.empty = True
            return None
        return bytes(data)

    def set_state(self, flat: FlatState):
        if flat is None:
            self.grid = [[None] * self.width for _ in range(self.height)]
            self.empty = True
            return
        w, h = self.width, self.height
        self.grid = [[None if flat[y * w + x] == EMPTY_CELL else flat[y * w + x]
                      for x in range(w)] for y in range(h)]
        self.empty = False


class Map:
    def __init__(self, width: int = GRID, height: int = GRID):
        self.width = width
        self.height = height
        self.layers = [Layer(width, height)]
        self.visible = [True]

    def add_layer(self) -> bool:
        if len(self.layers) >= MAX_LAYERS:
            return False
        self.layers.append(Layer(self.width, self.height))
        self.visible.append(True)
        return True

    def remove_layer(self, idx: int) -> bool:
        if len(self.layers) <= 1 or not (0 <= idx < len(self.layers)):
            return False
        del self.layers[idx]; del self.visible[idx]
        return True

    def num_layers(self) -> int:
        return len(self.layers)

    def resize(self, new_w: int, new_h: int):
        self.width = new_w
        self.height = new_h
        for layer in self.layers:
            old_grid = layer.grid
            old_w, old_h = layer.width, layer.height
            new_grid = [[None] * new_w for _ in range(new_h)]
            cw = min(old_w, new_w)
            ch = min(old_h, new_h)
            for y in range(ch):
                src_row = old_grid[y]
                dst_row = new_grid[y]
                for x in range(cw):
                    dst_row[x] = src_row[x]
            layer.width = new_w
            layer.height = new_h
            layer.grid = new_grid
            layer.empty = not any(c is not None for row in new_grid for c in row)

    def get_state(self) -> MapState:
        return {"layers": tuple(l.get_state() for l in self.layers),
                "visible": tuple(self.visible),
                "width": self.width,
                "height": self.height}

    def set_state(self, state: MapState):
        w = int(state.get("width", GRID))
        h = int(state.get("height", GRID))
        self.width, self.height = w, h
        self.layers = []
        for g in state["layers"]:
            l = Layer(w, h)
            l.set_state(g)
            self.layers.append(l)
        n = len(self.layers)
        vis = list(state.get("visible", ())) + [True] * n
        self.visible = vis[:n]


class UndoMgr:
    __slots__ = ("undo", "redo", "limit")

    def __init__(self, limit: int = UNDO_LIMIT):
        self.undo: List[MapState] = []
        self.redo: List[MapState] = []
        self.limit = limit

    def can_undo(self): return bool(self.undo)
    def can_redo(self): return bool(self.redo)

    def save(self, state: MapState):
        self.undo.append(state)
        if len(self.undo) > self.limit:
            del self.undo[0]
        self.redo.clear()

    def undo_op(self, cur: MapState) -> Optional[MapState]:
        if not self.undo: return None
        self.redo.append(cur)
        return self.undo.pop()

    def redo_op(self, cur: MapState) -> Optional[MapState]:
        if not self.redo: return None
        self.undo.append(cur)
        return self.redo.pop()


class TexMgr:
    def __init__(self):
        self.names: List[str] = []
        self.pil_images: List[Image.Image] = []
        self.photos: List[ImageTk.PhotoImage] = []
        self.hotbar_photos: List[Optional[ImageTk.PhotoImage]] = [None] * HOTBAR_SLOTS
        self.hotbar_map: List[int] = [-1] * HOTBAR_SLOTS
        self.selected = 0
        self.cell_size = 0
        self.empty_color = "#ffffff"
        self._hotbar_cache: Dict[int, ImageTk.PhotoImage] = {}
        self._count_icon_cache: Dict[Tuple[int, int], ImageTk.PhotoImage] = {}
        self._tile_cache: "OrderedDict[Tuple[int, int], Image.Image]" = OrderedDict()
        self._tile_cache_max = 10000

    def _img_ok(self, idx: int) -> bool:
        return 0 <= idx < len(self.pil_images)

    def _make_photo(self, img: Image.Image, size: int) -> ImageTk.PhotoImage:
        return ImageTk.PhotoImage(img.resize((size, size), Image.NEAREST))

    def get_tile(self, idx: int, size: int) -> Optional[Image.Image]:
        key = (idx, size)
        tile = self._tile_cache.get(key)
        if tile is not None:
            self._tile_cache.move_to_end(key)
            return tile
        if not self._img_ok(idx):
            return None
        try:
            img = self.pil_images[idx].convert("RGBA").resize((size, size), Image.NEAREST)
            bg = Image.new("RGBA", (size, size), self.empty_color)
            bg.paste(img, (0, 0), img)
            self._tile_cache[key] = bg
            if len(self._tile_cache) > self._tile_cache_max:
                self._tile_cache.popitem(last=False)
            return bg
        except Exception:
            return None

    def _make_hotbar_photo(self, idx: int) -> Optional[ImageTk.PhotoImage]:
        if not self._img_ok(idx): return None
        p = self._hotbar_cache.get(idx)
        if p is not None: return p
        try:
            p = self._make_photo(self.pil_images[idx], HOTBAR_CELL)
            self._hotbar_cache[idx] = p
            return p
        except Exception:
            return None

    def get_count_icon(self, idx: int, size: int = 24) -> Optional[ImageTk.PhotoImage]:
        if not self._img_ok(idx): return None
        key = (idx, size)
        p = self._count_icon_cache.get(key)
        if p is not None: return p
        try:
            p = self._make_photo(self.pil_images[idx], size)
            self._count_icon_cache[key] = p
            return p
        except Exception:
            return None

    def _save_png(self, img: Image.Image, src: str) -> Optional[str]:
        try:
            os.makedirs(TEXTURES_DIR, exist_ok=True)
            base = os.path.splitext(os.path.basename(src))[0]
            target = os.path.join(TEXTURES_DIR, base + ".png")
            i = 2
            while os.path.exists(target):
                target = os.path.join(TEXTURES_DIR, f"{base}_{i}.png")
                i += 1
            img.save(target, format="PNG")
            return os.path.basename(target)
        except Exception:
            return None

    def _rebuild_hotbar(self):
        self.hotbar_photos = [
            self._make_hotbar_photo(self.hotbar_map[i])
            if self._img_ok(self.hotbar_map[i]) else None
            for i in range(HOTBAR_SLOTS)]
        self.ensure_selected()

    def ensure_selected(self):
        if not (0 <= self.selected < HOTBAR_SLOTS):
            self.selected = 0
        if not self._img_ok(self.hotbar_map[self.selected]):
            for i in range(HOTBAR_SLOTS):
                if self._img_ok(self.hotbar_map[i]):
                    self.selected = i
                    return
            self.selected = 0

    def first_empty_slot(self) -> Optional[int]:
        for i in range(HOTBAR_SLOTS):
            if not self._img_ok(self.hotbar_map[i]):
                return i
        return None

    def assign_hotbar(self, slot: int, tex_idx: int):
        if 0 <= slot < HOTBAR_SLOTS and self._img_ok(tex_idx):
            self.hotbar_map[slot] = tex_idx
            self.hotbar_photos[slot] = self._make_hotbar_photo(tex_idx)
            self.ensure_selected()

    def clear_hotbar_slot(self, slot: int):
        if 0 <= slot < HOTBAR_SLOTS:
            self.hotbar_map[slot] = -1
            self.hotbar_photos[slot] = None
            self.ensure_selected()

    def clear_hotbar_all(self):
        self.hotbar_map = [-1] * HOTBAR_SLOTS
        self._rebuild_hotbar()

    def current_texture_index(self) -> Optional[int]:
        if 0 <= self.selected < HOTBAR_SLOTS:
            idx = self.hotbar_map[self.selected]
            if self._img_ok(idx):
                return idx
        return None

    def load_files(self, files: List[str], cell_size: int, save: bool = True) -> LoadResult:
        self.cell_size = cell_size
        remaining = MAX_TEXTURES - len(self.pil_images)
        loaded, failed = 0, []
        for f in files[:remaining]:
            try:
                img = Image.open(f).convert("RGBA")
                self.pil_images.append(img)
                self.photos.append(self._make_photo(img, cell_size))
                name = self._save_png(img, f) if save else None
                self.names.append(name or os.path.basename(f))
                loaded += 1
            except Exception:
                failed.append(os.path.basename(f))
        self._rebuild_hotbar()
        return loaded, failed

    def load_from_folder(self, cell_size: int) -> LoadResult:
        exts = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
        try:
            files = sorted(os.path.join(TEXTURES_DIR, f)
                           for f in os.listdir(TEXTURES_DIR)
                           if f.lower().endswith(exts)) if os.path.isdir(TEXTURES_DIR) else []
        except Exception:
            files = []
        return self.load_files(files, cell_size, save=False) if files else (0, [])

    def delete_all_from_folder(self) -> RemapResult:
        old_count = len(self.pil_images)
        removed = 0
        exts = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
        try:
            if os.path.isdir(TEXTURES_DIR):
                for f in os.listdir(TEXTURES_DIR):
                    p = os.path.join(TEXTURES_DIR, f)
                    if os.path.isfile(p) and f.lower().endswith(exts):
                        try:
                            os.remove(p); removed += 1
                        except Exception:
                            pass
        except Exception:
            pass
        self.reset()
        return removed, {}, set(range(old_count))

    def delete_textures(self, indices: List[int]) -> RemapResult:
        idxs = sorted({i for i in indices if self._img_ok(i)})
        if not idxs:
            return 0, {}, set()
        deleted = set(idxs)
        for i in idxs:
            name = self.names[i] if i < len(self.names) else None
            if name:
                try:
                    p = os.path.join(TEXTURES_DIR, name)
                    if os.path.exists(p): os.remove(p)
                except Exception:
                    pass
        old_to_new = {}
        nxt = 0
        for old in range(len(self.pil_images)):
            if old not in deleted:
                old_to_new[old] = nxt; nxt += 1
        self.pil_images = [img for i, img in enumerate(self.pil_images) if i not in deleted]
        self.names = [nm for i, nm in enumerate(self.names) if i not in deleted]
        self.photos = [ph for i, ph in enumerate(self.photos) if i not in deleted]
        self.hotbar_map = [
            old_to_new[old] if old >= 0 and old not in deleted else -1
            for old in self.hotbar_map]
        for c in (self._hotbar_cache, self._count_icon_cache, self._tile_cache):
            c.clear()
        self._rebuild_hotbar()
        return len(idxs), old_to_new, deleted

    def export_data(self) -> List[Dict[str, str]]:
        data = []
        for i, img in enumerate(self.pil_images):
            try:
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                data.append({
                    "name": self.names[i] if i < len(self.names) else f"texture_{i+1}",
                    "data": base64.b64encode(buf.getvalue()).decode("ascii")})
            except Exception:
                continue
        return data

    def load_from_data(self, textures_data: List[Dict[str, str]], cell_size: int,
                       hotbar_data: Optional[List[int]] = None):
        self.names, self.pil_images, self.photos = [], [], []
        self.hotbar_photos = [None] * HOTBAR_SLOTS
        self.cell_size = cell_size
        for c in (self._hotbar_cache, self._count_icon_cache, self._tile_cache):
            c.clear()
        for t in textures_data:
            try:
                img = Image.open(io.BytesIO(base64.b64decode(t["data"]))).convert("RGBA")
                self.pil_images.append(img)
                self.photos.append(self._make_photo(img, cell_size))
                self.names.append(t.get("name", "texture"))
            except Exception:
                continue
        self.hotbar_map = [-1] * HOTBAR_SLOTS
        if isinstance(hotbar_data, list) and len(hotbar_data) == HOTBAR_SLOTS:
            for i, v in enumerate(hotbar_data):
                if type(v) is int and self._img_ok(v):
                    self.hotbar_map[i] = v
        else:
            for i in range(min(HOTBAR_SLOTS, len(self.pil_images))):
                self.hotbar_map[i] = i
        self.selected = 0
        self._rebuild_hotbar()

    def resize_all(self, cell_size: int):
        if cell_size == self.cell_size and self.photos:
            return
        self.cell_size = cell_size
        self.photos = []
        for img in self.pil_images:
            try:
                self.photos.append(self._make_photo(img, cell_size))
            except Exception:
                pass

    def reset(self):
        self.names, self.pil_images, self.photos = [], [], []
        self.hotbar_photos = [None] * HOTBAR_SLOTS
        self.hotbar_map = [-1] * HOTBAR_SLOTS
        self.selected = 0
        self.cell_size = 0
        for c in (self._hotbar_cache, self._count_icon_cache, self._tile_cache):
            c.clear()


class FileMgr:
    def __init__(self, blueprint_dir: str, screenshot_dir: str):
        self.blueprint_dir = blueprint_dir
        self.screenshot_dir = screenshot_dir

    def save_blueprint(self, filename: str, map_obj: Map, tex_mgr: TexMgr) -> str:
        data = {
            "width": map_obj.width,
            "height": map_obj.height,
            "layer_count": map_obj.num_layers(),
            "layers": [[list(row) for row in l.grid] for l in map_obj.layers],
            "visible": map_obj.visible[:],
            "textures": tex_mgr.export_data(),
            "hotbar": tex_mgr.hotbar_map[:]}
        path = os.path.join(self.blueprint_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        return path

    def load_blueprint(self, filename: str) -> Dict:
        with open(os.path.join(self.blueprint_dir, filename), "r", encoding="utf-8") as f:
            return json.load(f)

    def list_blueprints(self) -> List[str]:
        try:
            return sorted(f for f in os.listdir(self.blueprint_dir) if f.endswith(".json"))
        except Exception:
            return []

    def delete_blueprint(self, filename: str) -> bool:
        p = os.path.join(self.blueprint_dir, filename)
        if os.path.exists(p):
            os.remove(p); return True
        return False

    def list_screenshots(self) -> List[str]:
        try:
            return sorted(f for f in os.listdir(self.screenshot_dir) if f.endswith(".png"))
        except Exception:
            return []

    def delete_screenshot(self, filename: str) -> bool:
        p = os.path.join(self.screenshot_dir, filename)
        if os.path.exists(p):
            os.remove(p); return True
        return False