import io
import os
import json
import base64
from typing import List, Optional, Dict, Tuple, Set

from PIL import Image, ImageTk

from config import (GRID, MAX_LAYERS, MAX_TEXTURES, UNDO_LIMIT, HOTBAR_SLOTS, HOTBAR_CELL, TEXTURES_DIR)


FlatState = Tuple[Optional[int], ...]
MapState = Dict[str, object]
RemapResult = Tuple[int, Dict[int, int], Set[int]]
LoadResult = Tuple[int, List[str]]


class Layer:
    __slots__ = ("size", "grid")

    def __init__(self, size: int = GRID) -> None:
        self.size: int = size
        self.grid: List[List[Optional[int]]] = [
            [None] * size for _ in range(size)]

    def clear(self) -> None:
        n = self.size
        self.grid = [[None] * n for _ in range(n)]

    def get_state(self) -> FlatState:
        return tuple(c for row in self.grid for c in row)

    def set_state(self, flat: FlatState) -> None:
        n = self.size
        self.grid = [list(flat[i:i + n]) for i in range(0, n * n, n)]


class Map:
    def __init__(self, size: int = GRID) -> None:
        self.size: int = size
        self.layers: List[Layer] = [Layer(size)]
        self.visible: List[bool] = [True]

    def add_layer(self) -> bool:
        if len(self.layers) >= MAX_LAYERS:
            return False
        self.layers.append(Layer(self.size))
        self.visible.append(True)
        return True

    def remove_layer(self, idx: int) -> bool:
        if len(self.layers) <= 1 or not (0 <= idx < len(self.layers)):
            return False
        del self.layers[idx]
        del self.visible[idx]
        return True

    def num_layers(self) -> int:
        return len(self.layers)

    def get_state(self) -> MapState:
        return {
            "layers": tuple(l.get_state() for l in self.layers),
            "visible": tuple(self.visible),
        }

    def set_state(self, state: MapState) -> None:
        self.layers = []
        for g in state["layers"]:
            l = Layer(self.size)
            l.set_state(g)
            self.layers.append(l)
        n = len(self.layers)
        vis = list(state.get("visible", ()))
        if len(vis) < n:
            vis += [True] * (n - len(vis))
        elif len(vis) > n:
            vis = vis[:n]
        self.visible = vis


class UndoMgr:
    __slots__ = ("undo", "redo", "limit")

    def __init__(self, limit: int = UNDO_LIMIT) -> None:
        self.undo: List[MapState] = []
        self.redo: List[MapState] = []
        self.limit: int = limit

    def can_undo(self) -> bool:
        return bool(self.undo)

    def can_redo(self) -> bool:
        return bool(self.redo)

    def save(self, state: MapState) -> None:
        self.undo.append(state)
        if len(self.undo) > self.limit:
            del self.undo[0]
        self.redo.clear()

    def undo_op(self, cur: MapState) -> Optional[MapState]:
        if not self.undo:
            return None
        self.redo.append(cur)
        return self.undo.pop()

    def redo_op(self, cur: MapState) -> Optional[MapState]:
        if not self.redo:
            return None
        self.undo.append(cur)
        return self.redo.pop()


class TexMgr:
    def __init__(self) -> None:
        self.names: List[str] = []
        self.pil_images: List[Image.Image] = []
        self.photos: List[ImageTk.PhotoImage] = []
        self.hotbar_photos: List[Optional[ImageTk.PhotoImage]] = (
            [None] * HOTBAR_SLOTS)
        self.hotbar_map: List[int] = [-1] * HOTBAR_SLOTS
        self.selected: int = 0
        self.cell_size: int = 0
        self._hotbar_cache: Dict[int, ImageTk.PhotoImage] = {}
        self._count_icon_cache: Dict[Tuple[int, int], ImageTk.PhotoImage] = {}
        self._tile_cache: Dict[Tuple[int, int], Image.Image] = {}

    def get_tile(self, idx: int, size: int) -> Optional[Image.Image]:
        key = (idx, size)
        tile = self._tile_cache.get(key)
        if tile is not None:
            return tile
        if not (0 <= idx < len(self.pil_images)):
            return None
        try:
            img = self.pil_images[idx].convert("RGBA").resize(
                (size, size), Image.NEAREST)
            bg = Image.new("RGBA", (size, size), self.empty_color)
            bg.paste(img, (0, 0), img)
            if len(self._tile_cache) > 4000:
                self._tile_cache.clear()
            self._tile_cache[key] = bg
            return bg
        except Exception:
            return None

    def _make_hotbar_photo(self, idx: int) -> Optional[ImageTk.PhotoImage]:
        if not (0 <= idx < len(self.pil_images)):
            return None
        p = self._hotbar_cache.get(idx)
        if p is not None:
            return p
        try:
            p = ImageTk.PhotoImage(
                self.pil_images[idx].resize(
                    (HOTBAR_CELL, HOTBAR_CELL), Image.NEAREST))
            self._hotbar_cache[idx] = p
            return p
        except Exception:
            return None

    def get_count_icon(self, idx: int, size: int = 24
                       ) -> Optional[ImageTk.PhotoImage]:
        if not (0 <= idx < len(self.pil_images)):
            return None
        key = (idx, size)
        p = self._count_icon_cache.get(key)
        if p is not None:
            return p
        try:
            p = ImageTk.PhotoImage(
                self.pil_images[idx].resize((size, size), Image.NEAREST))
            self._count_icon_cache[key] = p
            return p
        except Exception:
            return None

    def _save_png(self, img: Image.Image, src: str) -> Optional[str]:
        try:
            os.makedirs(TEXTURES_DIR, exist_ok=True)
            base = os.path.splitext(os.path.basename(src))[0] + ".png"
            img.save(os.path.join(TEXTURES_DIR, base), format="PNG")
            return base
        except Exception:
            return None

    def _rebuild_hotbar(self) -> None:
        self.hotbar_photos = [None] * HOTBAR_SLOTS
        for i in range(HOTBAR_SLOTS):
            idx = self.hotbar_map[i]
            if 0 <= idx < len(self.pil_images):
                self.hotbar_photos[i] = self._make_hotbar_photo(idx)
        self.ensure_selected()

    def ensure_selected(self) -> None:
        if not (0 <= self.selected < HOTBAR_SLOTS):
            self.selected = 0
        idx = (self.hotbar_map[self.selected]
               if 0 <= self.selected < len(self.hotbar_map) else -1)
        if not (0 <= idx < len(self.pil_images)):
            for i in range(HOTBAR_SLOTS):
                j = self.hotbar_map[i]
                if 0 <= j < len(self.pil_images):
                    self.selected = i
                    return
            self.selected = 0

    def first_empty_slot(self) -> Optional[int]:
        for i in range(HOTBAR_SLOTS):
            idx = self.hotbar_map[i]
            if idx < 0 or idx >= len(self.pil_images):
                return i
        return None

    def assign_hotbar(self, slot: int, tex_idx: int) -> None:
        if 0 <= slot < HOTBAR_SLOTS and 0 <= tex_idx < len(self.pil_images):
            self.hotbar_map[slot] = tex_idx
            self.hotbar_photos[slot] = self._make_hotbar_photo(tex_idx)
            self.ensure_selected()

    def clear_hotbar_slot(self, slot: int) -> None:
        if 0 <= slot < HOTBAR_SLOTS:
            self.hotbar_map[slot] = -1
            self.hotbar_photos[slot] = None
            self.ensure_selected()

    def clear_hotbar_all(self) -> None:
        self.hotbar_map = [-1] * HOTBAR_SLOTS
        self._rebuild_hotbar()

    def current_texture_index(self) -> Optional[int]:
        if 0 <= self.selected < HOTBAR_SLOTS:
            idx = self.hotbar_map[self.selected]
            if 0 <= idx < len(self.pil_images):
                return idx
        return None

    def load_files(self, files: List[str], cell_size: int,
                   save: bool = True) -> LoadResult:
        self.cell_size = cell_size
        remaining = MAX_TEXTURES - len(self.pil_images)
        loaded = 0
        failed: List[str] = []
        for f in files[:remaining]:
            try:
                img = Image.open(f).convert("RGBA")
                self.pil_images.append(img)
                self.photos.append(ImageTk.PhotoImage(
                    img.resize((cell_size, cell_size), Image.NEAREST)))
                if save:
                    saved = self._save_png(img, f)
                    self.names.append(
                        saved if saved else os.path.basename(f))
                else:
                    self.names.append(os.path.basename(f))
                loaded += 1
            except Exception:
                failed.append(os.path.basename(f))
        self._rebuild_hotbar()
        return loaded, failed

    def load_from_folder(self, cell_size: int) -> LoadResult:
        files: List[str] = []
        try:
            if os.path.isdir(TEXTURES_DIR):
                files = sorted(
                    os.path.join(TEXTURES_DIR, f)
                    for f in os.listdir(TEXTURES_DIR)
                    if f.lower().endswith(
                        (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")))
        except Exception:
            files = []
        if not files:
            return 0, []
        return self.load_files(files, cell_size, save=False)

    def delete_all_from_folder(self) -> RemapResult:
        old_count = len(self.pil_images)
        removed = 0
        try:
            if os.path.isdir(TEXTURES_DIR):
                for f in os.listdir(TEXTURES_DIR):
                    p = os.path.join(TEXTURES_DIR, f)
                    if os.path.isfile(p) and f.lower().endswith(
                            (".png", ".jpg", ".jpeg", ".bmp",
                             ".gif", ".webp")):
                        try:
                            os.remove(p)
                            removed += 1
                        except Exception:
                            pass
        except Exception:
            pass
        self.reset()
        return removed, {}, set(range(old_count))

    def delete_textures(self, indices: List[int]) -> RemapResult:
        idxs = sorted({i for i in indices if 0 <= i < len(self.pil_images)})
        if not idxs:
            return 0, {}, set()
        deleted: Set[int] = set(idxs)
        for i in idxs:
            name = self.names[i] if i < len(self.names) else None
            if name:
                try:
                    p = os.path.join(TEXTURES_DIR, name)
                    if os.path.exists(p):
                        os.remove(p)
                except Exception:
                    pass
        old_to_new: Dict[int, int] = {}
        nxt = 0
        for old in range(len(self.pil_images)):
            if old in deleted:
                continue
            old_to_new[old] = nxt
            nxt += 1
        self.pil_images = [img for i, img in enumerate(self.pil_images)
                           if i not in deleted]
        self.names = [nm for i, nm in enumerate(self.names)
                      if i not in deleted]
        self.photos = [ph for i, ph in enumerate(self.photos)
                       if i not in deleted]
        new_map = [-1] * HOTBAR_SLOTS
        for slot, old in enumerate(self.hotbar_map):
            if old >= 0 and old not in deleted:
                new_map[slot] = old_to_new.get(old, -1)
        self.hotbar_map = new_map
        self._hotbar_cache.clear()
        self._count_icon_cache.clear()
        self._tile_cache.clear()
        self._rebuild_hotbar()
        return len(idxs), old_to_new, deleted

    def export_data(self) -> List[Dict[str, str]]:
        data: List[Dict[str, str]] = []
        for i, img in enumerate(self.pil_images):
            try:
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                data.append({
                    "name": (self.names[i] if i < len(self.names)
                             else "texture_%d" % (i + 1)),
                    "data": base64.b64encode(buf.getvalue()).decode("ascii"),
                })
            except Exception:
                continue
        return data

    def load_from_data(self, textures_data: List[Dict[str, str]],
                       cell_size: int,
                       hotbar_data: Optional[List[int]] = None) -> None:
        self.names = []
        self.pil_images = []
        self.photos = []
        self.hotbar_photos = [None] * HOTBAR_SLOTS
        self.cell_size = cell_size
        self._hotbar_cache.clear()
        self._count_icon_cache.clear()
        self._tile_cache.clear()
        for t in textures_data:
            try:
                img = Image.open(io.BytesIO(
                    base64.b64decode(t["data"]))).convert("RGBA")
                self.pil_images.append(img)
                self.photos.append(ImageTk.PhotoImage(
                    img.resize((cell_size, cell_size), Image.NEAREST)))
                self.names.append(t.get("name", "texture"))
            except Exception:
                continue
        self.hotbar_map = [-1] * HOTBAR_SLOTS
        if (isinstance(hotbar_data, list)
                and len(hotbar_data) == HOTBAR_SLOTS):
            for i, v in enumerate(hotbar_data):
                if type(v) is int and 0 <= v < len(self.pil_images):
                    self.hotbar_map[i] = v
        else:
            for i in range(min(HOTBAR_SLOTS, len(self.pil_images))):
                self.hotbar_map[i] = i
        self.selected = 0
        self._rebuild_hotbar()

    def resize_all(self, cell_size: int) -> None:
        if cell_size == self.cell_size and self.photos:
            return
        self.cell_size = cell_size
        self.photos = []
        for img in self.pil_images:
            try:
                self.photos.append(ImageTk.PhotoImage(
                    img.resize((cell_size, cell_size), Image.NEAREST)))
            except Exception:
                pass

    def reset(self) -> None:
        self.names = []
        self.pil_images = []
        self.photos = []
        self.hotbar_photos = [None] * HOTBAR_SLOTS
        self.hotbar_map = [-1] * HOTBAR_SLOTS
        self.selected = 0
        self.cell_size = 0
        self._hotbar_cache.clear()
        self._count_icon_cache.clear()
        self._tile_cache.clear()


class FileMgr:
    def __init__(self, blueprint_dir: str, screenshot_dir: str) -> None:
        self.blueprint_dir: str = blueprint_dir
        self.screenshot_dir: str = screenshot_dir

    def save_blueprint(self, filename: str, map_obj: Map,
                       tex_mgr: TexMgr) -> str:
        data = {
            "grid": GRID,
            "layer_count": map_obj.num_layers(),
            "layers": [[list(row) for row in l.grid]
                       for l in map_obj.layers],
            "visible": map_obj.visible[:],
            "textures": tex_mgr.export_data(),
            "hotbar": tex_mgr.hotbar_map[:],
        }
        path = os.path.join(self.blueprint_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        return path

    def load_blueprint(self, filename: str) -> Dict:
        with open(os.path.join(self.blueprint_dir, filename),
                  "r", encoding="utf-8") as f:
            return json.load(f)

    def list_blueprints(self) -> List[str]:
        try:
            return sorted(f for f in os.listdir(self.blueprint_dir)
                          if f.endswith(".json"))
        except Exception:
            return []

    def delete_blueprint(self, filename: str) -> bool:
        path = os.path.join(self.blueprint_dir, filename)
        if os.path.exists(path):
            os.remove(path)
            return True
        return False

    def list_screenshots(self) -> List[str]:
        try:
            return sorted(f for f in os.listdir(self.screenshot_dir)
                          if f.endswith(".png"))
        except Exception:
            return []

    def delete_screenshot(self, filename: str) -> bool:
        path = os.path.join(self.screenshot_dir, filename)
        if os.path.exists(path):
            os.remove(path)
            return True
        return False