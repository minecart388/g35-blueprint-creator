import os
import json
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Optional, Set, Dict, Tuple, List
from config import (GRID, CELL, MAX_LAYERS, MAX_TEXTURES, ZOOM_STEP, UNDO_LIMIT, BLUEPRINT_DIR, SCREENSHOT_DIR, SAVE_DIR, HOTBAR_SLOTS)
import theme
import lang
from core import Layer, Map, UndoMgr, TexMgr, FileMgr
from editor_ui import EditorUI
from hotbar import HotbarConfigWindow
from processor_core import (
    DrawingEngine, Camera, Selection, fill_rect, clear_rect, copy_rect, paste_data,
    remap_map_textures, count_blocks, render_composite, render_layer,
)


class ToolManager:
    def __init__(self, editor) -> None:
        self.editor = editor
        self.tool: str = "brush"

    def set_tool(self, tool: str) -> None:
        self.tool = tool
        self.editor.draw_tool = tool
        th = self.editor.theme
        for t, btn in self.editor.ui.tool_btns.items():
            if t == tool:
                btn.config(relief="sunken",
                           bg=th["TOOL_ACTIVE_BG"],
                           fg=th["TOOL_ACTIVE_FG"],
                           activebackground=th["TOOL_ACTIVE_BG"],
                           activeforeground=th["TOOL_ACTIVE_FG"])
            else:
                btn.config(relief="raised",
                           bg=th["BTN_BG"],
                           fg=th["TEXT"],
                           activebackground=th["BTN_ACTIVE_BG"],
                           activeforeground=th["TEXT"])
        self.editor._status()

    def get_tool_name(self) -> str:
        return self.tool


class G35:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.iconbitmap("icon.ico")
        root.resizable(False, False)
        root.geometry("1320x780")

        self._current_theme_name: str = "Default"
        self._theme_map: Dict[str, dict] = {}
        self.theme = theme.DEFAULT_THEME
        self._load_settings()

        root.title(lang.t("window.title"))

        self.map = Map(GRID)
        self.cam = Camera(GRID, CELL)
        self.tex = TexMgr()
        self.tex.empty_color = self.theme["EMPTY"]
        self.tex.load_from_folder(int(round(self.cam.cell_px_x)))
        self.undo = UndoMgr(UNDO_LIMIT)
        self.file = FileMgr(BLUEPRINT_DIR, SCREENSHOT_DIR)
        self.sel = Selection()

        self.current: int = 0
        self.draw_mode: bool = False
        self.erase_mode: bool = False
        self._syncing: bool = False
        self._composite: bool = True
        self.draw_tool: str = "brush"
        self.clipboard: Optional[Tuple[int, int, List[List[Optional[int]]]]] = None
        self._counts: Dict[int, int] = {}
        self._counts_dirty: bool = True

        self.tool_manager = ToolManager(self)
        self._build_all(preserve=False)
        root.after(10, self._fit)

    def _load_settings(self) -> None:
        path = os.path.join(SAVE_DIR, "settings.json")
        lang_code = "en"
        theme_name = "Default"
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                lang_code = data.get("lang", "en") or "en"
                theme_name = data.get("theme", "Default") or "Default"
            except Exception:
                pass
        lang.load(lang_code)
        if theme_name != "Default":
            names = ["Default"]
            for name, data, fn in theme.list_presets():
                base = name
                i = 2
                while base in names:
                    base = "%s (%d)" % (name, i)
                    i += 1
                if base == theme_name:
                    self._current_theme_name = base
                    self.theme = theme.load_preset_dict(data)
                    break
                names.append(base)

    def _save_settings(self) -> None:
        path = os.path.join(SAVE_DIR, "settings.json")
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"theme": self._current_theme_name,
                           "lang": lang.current()}, f, ensure_ascii=False)
        except Exception:
            pass

    def _build_all(self, preserve: bool) -> None:
        old_grid = old_fill = old_msg = old_count = None
        if preserve:
            old_grid = self.ui.grid_var.get()
            old_fill = self.ui.fill_var.get()
            old_msg = self.ui.msg_var.get()
            old_count = self.ui.count_var.get()
            for w in self.root.winfo_children():
                w.destroy()

        theme.apply_style(self.root, self.theme)
        self.root.configure(bg=self.theme["BG"])

        self.ui = EditorUI(self.root, self.theme)
        self.drawing = DrawingEngine(self)
        self._bind()

        if preserve:
            self.ui.grid_var.set(old_grid)
            self.ui.fill_var.set(old_fill)
            self.ui.msg_var.set(old_msg)
            self.ui.count_var.set(old_count)
        self.ui.composite_var.set(self._composite)

        self._refresh_presets()
        self.ui.theme_var.set(self._current_theme_name)
        self.ui.lang_var.set(lang.current())

        self.tool_manager.set_tool(self.draw_tool)
        th = self.theme
        if self.draw_mode:
            self.ui.draw_btn.config(relief="sunken",
                                    bg=th["TOOL_ACTIVE_BG"],
                                    fg=th["TOOL_ACTIVE_FG"],
                                    activebackground=th["TOOL_ACTIVE_BG"],
                                    activeforeground=th["TOOL_ACTIVE_FG"])
        else:
            self.ui.draw_btn.config(relief="raised",
                                    bg=th["BTN_BG"], fg=th["TEXT"],
                                    activebackground=th["BTN_ACTIVE_BG"],
                                    activeforeground=th["TEXT"])
        if self.erase_mode:
            self.ui.erase_btn.config(relief="sunken",
                                     bg=th["TOOL_ACTIVE_BG"],
                                     fg=th["TOOL_ACTIVE_FG"],
                                     activebackground=th["TOOL_ACTIVE_BG"],
                                     activeforeground=th["TOOL_ACTIVE_FG"])
        else:
            self.ui.erase_btn.config(relief="raised",
                                     bg=th["BTN_BG"], fg=th["TEXT"],
                                     activebackground=th["BTN_ACTIVE_BG"],
                                     activeforeground=th["TEXT"])

        self.ui.show_hotbar(self.draw_mode)
        self.drawing.build_canvas()
        self._sync_layers()
        self._sync_textures()
        self._sync_bp()
        self._sync_ss()
        self._status()
        self._refresh_counts()

    def _refresh_presets(self) -> None:
        presets = theme.list_presets()
        self._theme_map = {}
        names = ["Default"]
        for name, data, fn in presets:
            base = name
            i = 2
            while base in names:
                base = "%s (%d)" % (name, i)
                i += 1
            self._theme_map[base] = theme.load_preset_dict(data)
            names.append(base)
        self.ui.theme_combo["values"] = names

    def _on_theme_select(self, e=None) -> None:
        name = self.ui.theme_var.get()
        if name == self._current_theme_name:
            return
        if name == "Default":
            td = theme.DEFAULT_THEME
        elif name in self._theme_map:
            td = self._theme_map[name]
        else:
            return
        self._apply_theme(td, name)

    def _on_refresh_click(self) -> None:
        self._refresh_presets()
        name = self.ui.theme_var.get()
        if name == "Default":
            td = theme.DEFAULT_THEME
        elif name in self._theme_map:
            td = self._theme_map[name]
        else:
            return
        self._apply_theme(td, name)

    def _apply_theme(self, td: dict, name: str) -> None:
        self._current_theme_name = name
        self.theme = td
        self.tex.empty_color = td["EMPTY"]
        self.tex._tile_cache.clear()
        self._save_settings()
        self._build_all(preserve=True)

    def _on_lang_select(self, e=None) -> None:
        code = self.ui.lang_var.get()
        if code == lang.current():
            return
        if not lang.load(code):
            return
        self._save_settings()
        self._build_all(preserve=True)

    def _bind(self) -> None:
        u = self.ui
        u.theme_combo.bind("<<ComboboxSelected>>", self._on_theme_select)
        u.theme_refresh_btn.config(command=self._on_refresh_click)
        u.lang_combo.bind("<<ComboboxSelected>>", self._on_lang_select)

        u.draw_btn.config(command=self._toggle_draw)
        u.erase_btn.config(command=self._toggle_erase)
        u.undo_btn.config(command=self._undo)
        u.redo_btn.config(command=self._redo)
        u.grid_check.config(command=self.drawing.toggle_grid)
        u.composite_check.config(command=self.drawing.toggle_comp)
        u.bp_save_btn.config(command=self._save_bp)
        u.bp_load_btn.config(command=self._load_bp)
        u.bp_del_btn.config(command=self._del_bp)
        u.ss_save_btn.config(command=self._save_ss)
        u.ss_del_btn.config(command=self._del_ss)
        u.count_ok_btn.config(command=self._set_count)
        u.add_layer_btn.config(command=self._add_layer)
        u.rem_layer_btn.config(command=self._del_layer)
        u.clear_layer_btn.config(command=self._clear_layer)
        u.clear_all_btn.config(command=self._clear_all)
        u.load_tex_btn.config(command=self._load_tex)
        u.replace_hotbar_btn.config(command=self._open_hotbar)
        u.reset_btn.config(command=self._fit)
        u.count_entry.bind("<Return>", lambda e: self._set_count())
        u.layer_combo.bind("<<ComboboxSelected>>", self._on_layer)

        for i, slot in enumerate(u.hotbar_slots):
            slot.bind("<Button-1>", lambda e, idx=i: self._pick_tex(idx))

        c = u.canvas
        c.bind("<Button-1>", self.drawing.on_press)
        c.bind("<B1-Motion>", self.drawing.on_drag)
        c.bind("<ButtonRelease-1>", self.drawing.on_release)
        c.bind("<ButtonPress-3>", self.drawing.on_pan_start)
        c.bind("<B3-Motion>", self.drawing.on_pan_drag)
        c.bind("<ButtonRelease-3>", self.drawing.on_pan_end)
        c.bind("<MouseWheel>", self._wheel)
        c.bind("<Button-4>", self._wheel)
        c.bind("<Button-5>", self._wheel)

        for tool_key, btn in u.tool_btns.items():
            btn.config(command=lambda k=tool_key: self.tool_manager.set_tool(k))
        u.sel_fill_btn.config(command=self._fill_selection)
        u.sel_clear_btn.config(command=self._clear_selection)
        u.sel_copy_btn.config(command=self._copy_selection)
        u.sel_cut_btn.config(command=self._cut_selection)
        u.sel_paste_btn.config(command=self._paste_selection)

        self.root.bind_all("<Key>", self._on_key)

    def _on_key(self, e: tk.Event) -> None:
        if not self.draw_mode:
            return
        f = self.root.focus_get()
        if isinstance(f, (tk.Entry, ttk.Entry, ttk.Combobox)):
            return
        if e.char and e.char.isdigit() and e.char != "0":
            idx = int(e.char) - 1
            if 0 <= idx < HOTBAR_SLOTS:
                self._pick_tex(idx)

    def _open_hotbar(self) -> None:
        HotbarConfigWindow(self.root, self.tex,
                           self._on_hotbar_changed,
                           self._on_textures_changed,
                           self.theme)

    def _on_hotbar_changed(self) -> None:
        self._sync_textures()
        self._status()

    def _on_textures_changed(self, old_to_new: Optional[Dict[int, int]] = None,
                             deleted: Optional[Set[int]] = None) -> None:
        if old_to_new or deleted:
            remap_map_textures(self.map, old_to_new or {}, deleted or set())
            self.undo.undo.clear()
            self.undo.redo.clear()
            self._counts_dirty = True
        self._sync_textures()
        self.drawing.redraw()
        self._refresh_counts()
        self._status()

    def _wheel(self, e: tk.Event) -> None:
        if self.drawing.pan_start is not None:
            return
        delta = getattr(e, "delta", 0)
        num = getattr(e, "num", 0)
        if delta > 0 or num == 4:
            factor = ZOOM_STEP
        elif delta < 0 or num == 5:
            factor = 1 / ZOOM_STEP
        else:
            return
        if not self.cam.zoom_at(factor, e.x, e.y):
            return
        self.drawing.on_zoom()
        self._status()

    def _fit(self) -> None:
        self.root.update_idletasks()
        c = self.ui.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w <= 1 or h <= 1:
            return
        self.cam.base_cell_x = w / GRID
        self.cam.base_cell_y = h / GRID
        self.cam.scale = 1.0
        self.cam.cell_px_x = self.cam.base_cell_x
        self.cam.cell_px_y = self.cam.base_cell_y
        self.cam.offset_x = 0.0
        self.cam.offset_y = 0.0
        self.drawing.build_canvas()
        self._status()

    def _toggle_draw(self) -> None:
        self.draw_mode = not self.draw_mode
        th = self.theme
        if self.draw_mode:
            self.ui.draw_btn.config(relief="sunken",
                                    bg=th["TOOL_ACTIVE_BG"],
                                    fg=th["TOOL_ACTIVE_FG"],
                                    activebackground=th["TOOL_ACTIVE_BG"],
                                    activeforeground=th["TOOL_ACTIVE_FG"])
            self._sync_textures()
        else:
            self.ui.draw_btn.config(relief="raised",
                                    bg=th["BTN_BG"], fg=th["TEXT"],
                                    activebackground=th["BTN_ACTIVE_BG"],
                                    activeforeground=th["TEXT"])
            if self.erase_mode:
                self.erase_mode = False
                self.ui.erase_btn.config(relief="raised",
                                         bg=th["BTN_BG"], fg=th["TEXT"],
                                         activebackground=th["BTN_ACTIVE_BG"],
                                         activeforeground=th["TEXT"])
        self.ui.show_hotbar(self.draw_mode)
        self.drawing.clear_sel()
        self._status()

    def _toggle_erase(self) -> None:
        self.erase_mode = not self.erase_mode
        th = self.theme
        if self.erase_mode:
            if not self.draw_mode:
                self.draw_mode = True
                self.ui.draw_btn.config(relief="sunken",
                                        bg=th["TOOL_ACTIVE_BG"],
                                        fg=th["TOOL_ACTIVE_FG"],
                                        activebackground=th["TOOL_ACTIVE_BG"],
                                        activeforeground=th["TOOL_ACTIVE_FG"])
                self.drawing.clear_sel()
            self.ui.erase_btn.config(relief="sunken",
                                     bg=th["TOOL_ACTIVE_BG"],
                                     fg=th["TOOL_ACTIVE_FG"],
                                     activebackground=th["TOOL_ACTIVE_BG"],
                                     activeforeground=th["TOOL_ACTIVE_FG"])
        else:
            self.ui.erase_btn.config(relief="raised",
                                     bg=th["BTN_BG"], fg=th["TEXT"],
                                     activebackground=th["BTN_ACTIVE_BG"],
                                     activeforeground=th["TEXT"])
        self.ui.show_hotbar(self.draw_mode)
        self._status()

    def _undo(self) -> None:
        prev = self.undo.undo_op(self.map.get_state())
        if prev is None:
            return
        self.map.set_state(prev)
        if self.current >= self.map.num_layers():
            self.current = self.map.num_layers() - 1
        self.ui.count_var.set(str(self.map.num_layers()))
        self._sync_layers()
        self.drawing.redraw()
        self._status()
        self._counts_dirty = True
        self._refresh_counts()
        self._log(lang.t("msg.undo"))

    def _redo(self) -> None:
        nxt = self.undo.redo_op(self.map.get_state())
        if nxt is None:
            return
        self.map.set_state(nxt)
        if self.current >= self.map.num_layers():
            self.current = self.map.num_layers() - 1
        self.ui.count_var.set(str(self.map.num_layers()))
        self._sync_layers()
        self.drawing.redraw()
        self._status()
        self._counts_dirty = True
        self._refresh_counts()
        self._log(lang.t("msg.redo"))

    def _sync_layers(self) -> None:
        self._syncing = True
        n = self.map.num_layers()
        self.ui.layer_combo["values"] = [
            lang.t("layers.layer_n", i + 1) for i in range(n - 1, -1, -1)]
        self.ui.layer_combo.current(n - 1 - self.current)
        self._syncing = False

    def _on_layer(self, e: Optional[tk.Event] = None) -> None:
        if self._syncing:
            return
        idx = self.ui.layer_combo.current()
        if idx < 0:
            return
        li = self.map.num_layers() - 1 - idx
        if li != self.current:
            self.current = li
            self.drawing.redraw()
            self._status()

    def _add_layer(self) -> None:
        self.undo.save(self.map.get_state())
        if self.map.add_layer():
            self.current = self.map.num_layers() - 1
            self.ui.count_var.set(str(self.map.num_layers()))
            self._sync_layers()
            self.drawing.redraw()
            self._status()
            self._refresh_counts()
        else:
            self._log(lang.t("msg.max_layers"))

    def _del_layer(self) -> None:
        if self.map.num_layers() <= 1:
            self._log(lang.t("msg.last_layer"))
            return
        self.undo.save(self.map.get_state())
        self.map.remove_layer(self.current)
        if self.current >= self.map.num_layers():
            self.current = self.map.num_layers() - 1
        self.ui.count_var.set(str(self.map.num_layers()))
        self._sync_layers()
        self.drawing.redraw()
        self._status()
        self._counts_dirty = True
        self._refresh_counts()

    def _clear_layer(self) -> None:
        self.undo.save(self.map.get_state())
        self.map.layers[self.current].clear()
        self.drawing.redraw()
        self._counts_dirty = True
        self._refresh_counts()

    def _clear_all(self) -> None:
        self.undo.save(self.map.get_state())
        for layer in self.map.layers:
            layer.clear()
        self.drawing.redraw()
        self._counts_dirty = True
        self._refresh_counts()

    def _set_count(self) -> None:
        try:
            n = int(self.ui.count_var.get())
        except ValueError:
            self._log(lang.t("msg.enter_int"))
            return
        if n < 1:
            self._log(lang.t("msg.min_layer"))
            return
        if n > MAX_LAYERS:
            n = MAX_LAYERS
            self.ui.count_var.set(str(n))
        cur = self.map.num_layers()
        if n == cur:
            return
        self.undo.save(self.map.get_state())
        if n > cur:
            for _ in range(n - cur):
                self.map.add_layer()
        else:
            while self.map.num_layers() > n:
                self.map.remove_layer(self.map.num_layers() - 1)
            if self.current >= n:
                self.current = n - 1
        self.ui.count_var.set(str(self.map.num_layers()))
        self._sync_layers()
        self.drawing.redraw()
        self._status()
        self._counts_dirty = True
        self._refresh_counts()

    def _sync_textures(self) -> None:
        self.tex.ensure_selected()
        self.ui.update_hotbar(self.tex.hotbar_photos, self.tex.selected)

    def _pick_tex(self, idx: int) -> None:
        if not (0 <= idx < HOTBAR_SLOTS):
            return
        m = self.tex.hotbar_map
        if idx >= len(m) or m[idx] < 0 or m[idx] >= len(self.tex.pil_images):
            self._log(lang.t("msg.empty_slot"))
            return
        self.tex.selected = idx
        if self.erase_mode:
            self.erase_mode = False
            th = self.theme
            self.ui.erase_btn.config(relief="raised",
                                     bg=th["BTN_BG"], fg=th["TEXT"],
                                     activebackground=th["BTN_ACTIVE_BG"],
                                     activeforeground=th["TEXT"])
        self._sync_textures()
        self._status()

    def _load_tex(self) -> None:
        remaining = MAX_TEXTURES - len(self.tex.pil_images)
        if remaining <= 0:
            self._log(lang.t("msg.tex_limit", MAX_TEXTURES))
            return
        files = filedialog.askopenfilenames(
            title=lang.t("dlg.tex_title", remaining),
            filetypes=[
                (lang.t("dlg.images"),
                 "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                (lang.t("dlg.all_files"), "*.*")])
        if not files:
            return
        loaded, failed = self.tex.load_files(
            files[:remaining], int(round(self.cam.cell_px_x)))
        self._sync_textures()
        if loaded:
            self.drawing.redraw()
            self._status()
        if failed:
            self._log(lang.t("msg.failed_files", ", ".join(failed)))
        elif loaded:
            self._log(lang.t("msg.loaded_tex", loaded))

    def _sync_bp(self) -> None:
        files = self.file.list_blueprints()
        self.ui.bp_combo["values"] = files
        if files:
            if self.ui.bp_combo.get() not in files:
                self.ui.bp_combo.current(0)
        else:
            self.ui.bp_combo.set("")

    def _sync_ss(self) -> None:
        files = self.file.list_screenshots()
        self.ui.ss_combo["values"] = files
        if files:
            if self.ui.ss_combo.get() not in files:
                self.ui.ss_combo.current(0)
        else:
            self.ui.ss_combo.set("")

    def _save_bp(self) -> None:
        name = self.ui.bp_name_entry.get().strip()
        if not name:
            self._log(lang.t("msg.enter_bp_name"))
            return
        if not name.endswith(".json"):
            name += ".json"
        try:
            self.file.save_blueprint(name, self.map, self.tex)
            self._sync_bp()
            self._log(lang.t("msg.saved", name))
        except Exception as e:
            self._log(lang.t("msg.save_failed", e))

    def _load_bp(self) -> None:
        name = self.ui.bp_combo.get()
        if not name:
            self._log(lang.t("msg.select_bp"))
            return
        try:
            data = self.file.load_blueprint(name)
        except Exception as e:
            self._log(lang.t("msg.read_failed", e))
            return
        if not isinstance(data, dict) or "layers" not in data:
            self._log(lang.t("msg.invalid_project"))
            return
        self.undo.save(self.map.get_state())
        self._reset_map()
        try:
            raw = data["layers"]
            if not isinstance(raw, list) or not raw:
                raise ValueError(lang.t("msg.no_layers"))
            validated = []
            for layer in raw:
                if not isinstance(layer, list) or len(layer) != GRID:
                    raise ValueError(lang.t("msg.layer_height"))
                new_layer = []
                for row in layer:
                    if not isinstance(row, list) or len(row) != GRID:
                        raise ValueError(lang.t("msg.layer_width"))
                    new_layer.append([
                        cell if type(cell) is int and cell >= 0 else None
                        for cell in row])
                validated.append(new_layer)
            self.tex.load_from_data(
                data.get("textures", []),
                int(round(self.cam.cell_px_x)),
                data.get("hotbar"))
            vis = data.get("visible")
            if not isinstance(vis, list) or len(vis) != len(validated):
                vis = [True] * len(validated)
            self.map.layers = []
            for layer in validated:
                l = Layer(GRID)
                l.grid = layer
                self.map.layers.append(l)
            self.map.visible = list(vis)
            self.current = 0
            self.ui.count_var.set(str(self.map.num_layers()))
            self._sync_layers()
            self._sync_textures()
            self.drawing.redraw()
            self._status()
            self._log(lang.t("msg.loaded", name))
            self._counts_dirty = True
            self._refresh_counts()
        except Exception as e:
            self._log(lang.t("msg.load_failed", e))

    def _reset_map(self) -> None:
        self.map.layers = [Layer(GRID)]
        self.map.visible = [True]
        self.tex.reset()
        self.current = 0
        self.drawing.clear_sel()
        self.ui.count_var.set("1")
        self._counts_dirty = True

    def _del_bp(self) -> None:
        name = self.ui.bp_combo.get()
        if not name:
            self._log(lang.t("msg.select_bp_del"))
            return
        if self.file.delete_blueprint(name):
            self._sync_bp()
            self._log(lang.t("msg.deleted", name))
        else:
            self._log(lang.t("msg.file_not_found"))

    def _save_ss(self) -> None:
        name = self.ui.ss_name_entry.get().strip()
        if not name:
            self._log(lang.t("msg.enter_ss_name"))
            return
        if not name.endswith(".png"):
            name += ".png"
        path = os.path.join(SCREENSHOT_DIR, name)
        try:
            if self._composite:
                img = render_composite(self.map, self.tex.pil_images, CELL,
                                       bg=self.theme["EMPTY"])
            else:
                img = render_layer(self.map.layers[self.current],
                                   self.tex.pil_images, CELL,
                                   bg=self.theme["EMPTY"])
            img.save(path)
            self._sync_ss()
            self._log(lang.t("msg.saved", name))
        except Exception as e:
            self._log(lang.t("msg.save_failed", e))

    def _del_ss(self) -> None:
        name = self.ui.ss_combo.get()
        if not name:
            self._log(lang.t("msg.select_ss_del"))
            return
        if self.file.delete_screenshot(name):
            self._sync_ss()
            self._log(lang.t("msg.deleted", name))
        else:
            self._log(lang.t("msg.file_not_found"))

    def _log(self, msg: str) -> None:
        self.ui.msg_var.set(msg)

    def _refresh_counts(self) -> None:
        if self._counts_dirty:
            self._counts = count_blocks(self.map)
            self._counts_dirty = False
        self.ui.update_block_counts(self._counts, self.tex)

    def _fill_selection(self) -> None:
        if self.sel.rect is None:
            self._log(lang.t("msg.no_selection"))
            return
        tex_idx = self.tex.current_texture_index()
        if tex_idx is None:
            self._log(lang.t("msg.no_texture"))
            return
        self.undo.save(self.map.get_state())
        layer = self.map.layers[self.current]
        touched = set()
        def collect(x, y):
            touched.add((x, y))
        fill_rect(layer, self.sel.rect, tex_idx, collect,
                  self.drawing._count_delta)
        if touched:
            self.drawing._batch_update(touched)
        self._refresh_counts()
        self._log(lang.t("msg.filled_sel"))

    def _clear_selection(self) -> None:
        if self.sel.rect is None:
            self._log(lang.t("msg.no_selection"))
            return
        self.undo.save(self.map.get_state())
        layer = self.map.layers[self.current]
        touched = set()
        def collect(x, y):
            touched.add((x, y))
        clear_rect(layer, self.sel.rect, collect,
                   self.drawing._count_delta)
        if touched:
            self.drawing._batch_update(touched)
        self._refresh_counts()
        self._log(lang.t("msg.cleared_sel"))

    def _copy_selection(self) -> None:
        if self.sel.rect is None:
            self._log(lang.t("msg.no_selection"))
            return
        layer = self.map.layers[self.current]
        self.clipboard = copy_rect(layer, self.sel.rect)
        w, h, _ = self.clipboard
        self._log(lang.t("msg.copied", w, h))

    def _cut_selection(self) -> None:
        if self.sel.rect is None:
            self._log(lang.t("msg.no_selection"))
            return
        layer = self.map.layers[self.current]
        self.clipboard = copy_rect(layer, self.sel.rect)
        self.undo.save(self.map.get_state())
        touched = set()
        def collect(x, y):
            touched.add((x, y))
        clear_rect(layer, self.sel.rect, collect,
                   self.drawing._count_delta)
        if touched:
            self.drawing._batch_update(touched)
        self._refresh_counts()
        w, h, _ = self.clipboard
        self._log(lang.t("msg.cut", w, h))

    def _paste_selection(self) -> None:
        if self.clipboard is None:
            self._log(lang.t("msg.clipboard_empty"))
            return
        if self.sel.rect is None:
            self._log(lang.t("msg.select_dest"))
            return
        self.undo.save(self.map.get_state())
        layer = self.map.layers[self.current]
        x1, y1, _, _ = self.sel.rect
        touched = set()
        def collect(x, y):
            touched.add((x, y))
        paste_data(layer, x1, y1, self.clipboard, collect,
                   self.drawing._count_delta)
        if touched:
            self.drawing._batch_update(touched)
        self._refresh_counts()
        w, h, _ = self.clipboard
        self._log(lang.t("msg.pasted", w, h))

    def _status(self) -> None:
        if not self.draw_mode:
            mode = lang.t("status.view")
        else:
            mode = lang.t("tool." + self.draw_tool)
            if self.erase_mode:
                mode += lang.t("status.erase_suffix")
        idx = self.tex.current_texture_index()
        if idx is not None and idx < len(self.tex.names):
            name = self.tex.names[idx]
            tex = lang.t("status.tex_slot", self.tex.selected + 1, name)
        else:
            tex = lang.t("status.tex_dash")
        sel = ""
        if self.sel.rect is not None:
            x1, y1, x2, y2 = self.sel.rect
            sel = lang.t("status.sel", x1, y1, x2, y2)
        self.ui.status.config(
            text=lang.t("status.format", mode, self.current + 1,
                        self.map.num_layers(), tex,
                        len(self.tex.pil_images), MAX_TEXTURES,
                        int(self.cam.scale * 100), sel))

if __name__ == "__main__":
    root = tk.Tk()
    G35(root)
    root.mainloop()