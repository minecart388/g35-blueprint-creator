import os, json
import tkinter as tk
from tkinter import filedialog
from config import (GRID, MAX_MAP_DIM, CELL, MAX_LAYERS, MAX_TEXTURES, ZOOM_STEP,
                    UNDO_LIMIT, BLUEPRINT_DIR, SCREENSHOT_DIR, SAVE_DIR,
                    HOTBAR_SLOTS)
import theme, lang
from core import Layer, Map, UndoMgr, TexMgr, FileMgr
from editor_ui import EditorUI
from hotbar import HotbarConfigWindow
from processor_core import (
    DrawingEngine, Camera, Selection, fill_rect, clear_rect, copy_rect,
    paste_data, remap_map_textures, count_blocks, render_composite,
    render_layer,
)

_IMG_EXTS = "*.png *.jpg *.jpeg *.bmp *.gif *.webp"


class ToolManager:
    def __init__(self, editor):
        self.editor = editor
        self.tool = "brush"

    def set_tool(self, tool):
        self.tool = tool
        self.editor.draw_tool = tool
        for t, btn in self.editor.ui.tool_btns.items():
            self.editor._set_active(btn, t == tool)
        self.editor._status()

    def get_tool_name(self):
        return self.tool


class G35:
    def __init__(self, root):
        self.root = root
        try:
            root.iconbitmap("icon.ico")
        except tk.TclError:
            pass
        root.resizable(True, True)
        root.minsize(1024, 800)
        root.geometry("1900x1000")
        self._maximize()

        self._current_theme_name = "Default"
        self._theme_map = {}
        self.theme = theme.DEFAULT_THEME
        self._load_settings()
        root.title(lang.t("window.title"))

        self.map = Map(GRID, GRID)
        self.cam = Camera(GRID, GRID, CELL)
        self.tex = TexMgr()
        self.tex.empty_color = self.theme["EMPTY"]
        self.tex.load_from_folder(int(round(self.cam.cell_px_x)))
        self.undo = UndoMgr(UNDO_LIMIT)
        self.file = FileMgr(BLUEPRINT_DIR, SCREENSHOT_DIR)
        self.sel = Selection()

        self.current = 0
        self.draw_mode = False
        self.erase_mode = False
        self._syncing = False
        self._composite = True
        self.draw_tool = "brush"
        self.clipboard = None
        self._counts = {}
        self._counts_dirty = True

        self.tool_manager = ToolManager(self)
        self._build_all(preserve=False)
        root.after(10, self._fit)

    def _maximize(self):
        try:
            self.root.state("zoomed")   
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                self.root.attributes("-fullscreen", True)

    def _set_active(self, btn, active):
        th = self.theme
        if active:
            btn.config(relief="sunken", bg=th["TOOL_ACTIVE_BG"],
                       fg=th["TOOL_ACTIVE_FG"],
                       activebackground=th["TOOL_ACTIVE_BG"],
                       activeforeground=th["TOOL_ACTIVE_FG"])
        else:
            btn.config(relief="raised", bg=th["BTN_BG"], fg=th["TEXT"],
                       activebackground=th["BTN_ACTIVE_BG"],
                       activeforeground=th["TEXT"])

    def _edit_done(self, refresh_counts=True):
        self.ui.count_var.set(str(self.map.num_layers()))
        self._sync_layers()
        self.drawing.redraw()
        self._status()
        if refresh_counts:
            self._counts_dirty = True
            self._refresh_counts()

    def _finish_sel_edit(self, touched, msg):
        if touched:
            self.drawing._batch_update(touched)
        self._refresh_counts()
        self._log(msg)

    def _sync_combo(self, combo, files):
        combo["values"] = files
        if files:
            if combo.get() not in files:
                combo.current(0)
        else:
            combo.set("")

    def _dedup_name(self, name, existing):
        if name not in existing:
            return name
        i = 2
        while f"{name} ({i})" in existing:
            i += 1
        return f"{name} ({i})"

    def _apply_theme_name(self, name):
        td = (theme.DEFAULT_THEME if name == "Default"
              else self._theme_map.get(name))
        if td is None:
            return
        self._current_theme_name = name
        self.theme = td
        self.tex.empty_color = td["EMPTY"]
        self.tex._tile_cache.clear()
        self._save_settings()
        self._build_all(preserve=True)

    def _apply_history_state(self, state, log_key):
        old_w, old_h = self.map.width, self.map.height
        self.map.set_state(state)
        dims_changed = (self.map.width, self.map.height) != (old_w, old_h)
        self.cam.grid_w, self.cam.grid_h = self.map.width, self.map.height
        if self.current >= self.map.num_layers():
            self.current = self.map.num_layers() - 1
        if dims_changed:
            self._fit()
            self._sync_map_size()
        self._edit_done()
        self._log(lang.t(log_key))

    def _validate_layers(self, raw, width, height):
        if not isinstance(raw, list) or not raw:
            raise ValueError(lang.t("msg.no_layers"))
        out = []
        for layer in raw:
            if not isinstance(layer, list) or len(layer) != height:
                raise ValueError(lang.t("msg.layer_height"))
            rows = []
            for row in layer:
                if not isinstance(row, list) or len(row) != width:
                    raise ValueError(lang.t("msg.layer_width"))
                rows.append([cell if type(cell) is int and cell >= 0 else None
                             for cell in row])
            out.append(rows)
        return out

    def _load_settings(self):
        path = os.path.join(SAVE_DIR, "settings.json")
        lang_code, theme_name = "en", "Default"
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
            for name, data, _ in theme.list_presets():
                base = self._dedup_name(name, names)
                if base == theme_name:
                    self._current_theme_name = base
                    self.theme = theme.load_preset_dict(data)
                    return
                names.append(base)

    def _save_settings(self):
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(os.path.join(SAVE_DIR, "settings.json"), "w",
                      encoding="utf-8") as f:
                json.dump({"theme": self._current_theme_name,
                           "lang": lang.current()}, f, ensure_ascii=False)
        except Exception:
            pass

    def _refresh_presets(self):
        self._theme_map = {}
        names = ["Default"]
        for name, data, _ in theme.list_presets():
            base = self._dedup_name(name, names)
            self._theme_map[base] = theme.load_preset_dict(data)
            names.append(base)
        self.ui.theme_combo["values"] = names

    def _on_theme_select(self, e=None):
        if self.ui.theme_var.get() != self._current_theme_name:
            self._apply_theme_name(self.ui.theme_var.get())

    def _on_refresh_click(self):
        self._refresh_presets()
        self._apply_theme_name(self.ui.theme_var.get())

    def _on_lang_select(self, e=None):
        code = self.ui.lang_var.get()
        if code == lang.current() or not lang.load(code):
            return
        self._save_settings()
        self._build_all(preserve=True)

    def _build_all(self, preserve):
        saved = None
        if preserve:
            saved = (self.ui.grid_var.get(), self.ui.fill_var.get(),
                     self.ui.msg_var.get(), self.ui.count_var.get())
            for w in self.root.winfo_children():
                w.destroy()

        theme.apply_style(self.root, self.theme)
        self.root.configure(bg=self.theme["BG"])
        self.ui = EditorUI(self.root, self.theme)
        self.drawing = DrawingEngine(self)
        self._bind()

        if saved is not None:
            for var, val in zip((self.ui.grid_var, self.ui.fill_var,
                                 self.ui.msg_var, self.ui.count_var), saved):
                var.set(val)
        self.ui.composite_var.set(self._composite)
        self._refresh_presets()
        self.ui.theme_var.set(self._current_theme_name)
        self.ui.lang_var.set(lang.current())

        self.tool_manager.set_tool(self.draw_tool)
        self._set_active(self.ui.draw_btn, self.draw_mode)
        self._set_active(self.ui.erase_btn, self.erase_mode)
        self.ui.show_hotbar(self.draw_mode)
        self.drawing.build_canvas()
        self._sync_layers()
        self._sync_map_size()
        self._sync_textures()
        self._sync_bp()
        self._sync_ss()
        self._status()
        self._refresh_counts()

    def _bind(self):
        u = self.ui
        u.theme_combo.bind("<<ComboboxSelected>>", self._on_theme_select)
        u.theme_refresh_btn.config(command=self._on_refresh_click)
        u.lang_combo.bind("<<ComboboxSelected>>", self._on_lang_select)
        for btn, cmd in (
                (u.draw_btn, self._toggle_draw),
                (u.erase_btn, self._toggle_erase),
                (u.undo_btn, self._undo), (u.redo_btn, self._redo),
                (u.grid_check, self.drawing.toggle_grid),
                (u.composite_check, self.drawing.toggle_comp),
                (u.bp_save_btn, self._save_bp),
                (u.bp_load_btn, self._load_bp),
                (u.bp_del_btn, self._del_bp),
                (u.ss_save_btn, self._save_ss),
                (u.ss_del_btn, self._del_ss),
                (u.count_ok_btn, self._set_count),
                (u.add_layer_btn, self._add_layer),
                (u.rem_layer_btn, self._del_layer),
                (u.clear_layer_btn, self._clear_layer),
                (u.clear_all_btn, self._clear_all),
                (u.load_tex_btn, self._load_tex),
                (u.replace_hotbar_btn, self._open_hotbar),
                (u.map_resize_btn, self._resize_map),
                (u.reset_btn, self._fit)):
            btn.config(command=cmd)
        u.count_entry.bind("<Return>", lambda e: self._set_count())
        u.map_w_entry.bind("<Return>", lambda e: self._resize_map())
        u.map_h_entry.bind("<Return>", lambda e: self._resize_map())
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
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            c.bind(ev, self._wheel)

        for tool_key, btn in u.tool_btns.items():
            btn.config(command=lambda k=tool_key: self.tool_manager.set_tool(k))
        for btn, cmd in (
                (u.sel_fill_btn, self._fill_selection),
                (u.sel_clear_btn, self._clear_selection),
                (u.sel_copy_btn, self._copy_selection),
                (u.sel_cut_btn, self._cut_selection),
                (u.sel_paste_btn, self._paste_selection)):
            btn.config(command=cmd)

        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._exit_fullscreen)

    def _toggle_fullscreen(self, e=None):
        cur = bool(self.root.attributes("-fullscreen"))
        self.root.attributes("-fullscreen", not cur)
        self.root.after(50, self._fit)

    def _exit_fullscreen(self, e=None):
        if self.root.attributes("-fullscreen"):
            self.root.attributes("-fullscreen", False)
            self.root.after(50, self._fit)

    def _sync_map_size(self):
        self.ui.map_w_var.set(str(self.map.width))
        self.ui.map_h_var.set(str(self.map.height))

    def _resize_map(self):
        try:
            new_w = int(self.ui.map_w_var.get())
            new_h = int(self.ui.map_h_var.get())
        except ValueError:
            return self._log(lang.t("msg.enter_int"))
        if new_w < 1 or new_h < 1:
            return self._log(lang.t("msg.invalid_size", MAX_MAP_DIM))
        if new_w > MAX_MAP_DIM:
            new_w = MAX_MAP_DIM
        if new_h > MAX_MAP_DIM:
            new_h = MAX_MAP_DIM
        self.ui.map_w_var.set(str(new_w))
        self.ui.map_h_var.set(str(new_h))
        if new_w == self.map.width and new_h == self.map.height:
            return
        self.undo.save(self.map.get_state())
        self.map.resize(new_w, new_h)
        self.cam.grid_w, self.cam.grid_h = new_w, new_h
        self.drawing.clear_sel()
        self._fit()
        self._sync_map_size()
        self._edit_done()
        self._log(lang.t("msg.resized", new_w, new_h))

    def _open_hotbar(self):
        HotbarConfigWindow(self.root, self.tex, self._on_hotbar_changed,
                           self._on_textures_changed, self.theme)

    def _on_hotbar_changed(self):
        self._sync_textures()
        self._status()

    def _on_textures_changed(self, old_to_new=None, deleted=None):
        if old_to_new or deleted:
            remap_map_textures(self.map, old_to_new or {}, deleted or set())
            self.undo.undo.clear(); self.undo.redo.clear()
            self._counts_dirty = True
        self._sync_textures()
        self.drawing.redraw()
        self._refresh_counts()
        self._status()

    def _sync_textures(self):
        self.tex.ensure_selected()
        self.ui.update_hotbar(self.tex.hotbar_photos, self.tex.selected)

    def _pick_tex(self, idx):
        if not (0 <= idx < HOTBAR_SLOTS):
            return
        m = self.tex.hotbar_map
        if idx >= len(m) or not (0 <= m[idx] < len(self.tex.pil_images)):
            return self._log(lang.t("msg.empty_slot"))
        self.tex.selected = idx
        if self.erase_mode:
            self.erase_mode = False
            self._set_active(self.ui.erase_btn, False)
        self._sync_textures()
        self._status()

    def _load_tex(self):
        remaining = MAX_TEXTURES - len(self.tex.pil_images)
        if remaining <= 0:
            return self._log(lang.t("msg.tex_limit", MAX_TEXTURES))
        files = filedialog.askopenfilenames(
            title=lang.t("dlg.tex_title", remaining),
            filetypes=[(lang.t("dlg.images"), _IMG_EXTS),
                       (lang.t("dlg.all_files"), "*.*")])
        if not files:
            return
        loaded, failed = self.tex.load_files(
            files[:remaining], int(round(self.cam.cell_px_x)))
        self._sync_textures()
        if loaded:
            self.drawing.redraw(); self._status()
        if failed:
            self._log(lang.t("msg.failed_files", ", ".join(failed)))
        elif loaded:
            self._log(lang.t("msg.loaded_tex", loaded))

    def _wheel(self, e):
        if self.drawing.pan_start is not None:
            return
        d, n = getattr(e, "delta", 0), getattr(e, "num", 0)
        if d > 0 or n == 4:
            factor = ZOOM_STEP
        elif d < 0 or n == 5:
            factor = 1 / ZOOM_STEP
        else:
            return
        if self.cam.zoom_at(factor, e.x, e.y):
            self.drawing.on_zoom()
            self._status()

    def _fit(self):
        self.root.update_idletasks()
        c = self.ui.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w <= 1 or h <= 1:
            return
        cell = min(w / self.map.width, h / self.map.height)
        self.cam.base_cell_x = self.cam.base_cell_y = cell
        self.cam.cell_px_x = self.cam.cell_px_y = cell
        self.cam.offset_x = (w - self.map.width * cell) / 2
        self.cam.offset_y = (h - self.map.height * cell) / 2
        self.cam.scale = 1.0
        self.drawing.build_canvas()
        self._status()

    def _toggle_draw(self):
        self.draw_mode = not self.draw_mode
        self._set_active(self.ui.draw_btn, self.draw_mode)
        if self.draw_mode:
            self._sync_textures()
        elif self.erase_mode:
            self.erase_mode = False
            self._set_active(self.ui.erase_btn, False)
        self.ui.show_hotbar(self.draw_mode)
        self.drawing.clear_sel()
        self._status()

    def _toggle_erase(self):
        self.erase_mode = not self.erase_mode
        if self.erase_mode:
            if not self.draw_mode:
                self.draw_mode = True
                self._set_active(self.ui.draw_btn, True)
                self.drawing.clear_sel()
        self._set_active(self.ui.erase_btn, self.erase_mode)
        self.ui.show_hotbar(self.draw_mode)
        self._status()

    def _undo(self):
        prev = self.undo.undo_op(self.map.get_state())
        if prev is not None:
            self._apply_history_state(prev, "msg.undo")

    def _redo(self):
        nxt = self.undo.redo_op(self.map.get_state())
        if nxt is not None:
            self._apply_history_state(nxt, "msg.redo")

    def _sync_layers(self):
        self._syncing = True
        n = self.map.num_layers()
        self.ui.layer_combo["values"] = [
            lang.t("layers.layer_n", i + 1) for i in range(n - 1, -1, -1)]
        self.ui.layer_combo.current(n - 1 - self.current)
        self._syncing = False

    def _on_layer(self, e=None):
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

    def _add_layer(self):
        if self.map.num_layers() >= MAX_LAYERS:
            return self._log(lang.t("msg.max_layers"))
        self.undo.save(self.map.get_state())
        self.map.add_layer()
        self.current = self.map.num_layers() - 1
        self._edit_done()

    def _del_layer(self):
        if self.map.num_layers() <= 1:
            return self._log(lang.t("msg.last_layer"))
        self.undo.save(self.map.get_state())
        self.map.remove_layer(self.current)
        if self.current >= self.map.num_layers():
            self.current = self.map.num_layers() - 1
        self._edit_done()

    def _clear_layer(self):
        self.undo.save(self.map.get_state())
        self.map.layers[self.current].clear()
        self._edit_done()

    def _clear_all(self):
        self.undo.save(self.map.get_state())
        for layer in self.map.layers:
            layer.clear()
        self._edit_done()

    def _set_count(self):
        try:
            n = int(self.ui.count_var.get())
        except ValueError:
            return self._log(lang.t("msg.enter_int"))
        if n < 1:
            return self._log(lang.t("msg.min_layer"))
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
        self._edit_done()

    def _sync_bp(self):
        self._sync_combo(self.ui.bp_combo, self.file.list_blueprints())

    def _sync_ss(self):
        self._sync_combo(self.ui.ss_combo, self.file.list_screenshots())

    def _save_bp(self):
        name = self.ui.bp_name_entry.get().strip()
        if not name:
            return self._log(lang.t("msg.enter_bp_name"))
        if not name.endswith(".json"):
            name += ".json"
        try:
            self.file.save_blueprint(name, self.map, self.tex)
            self._sync_bp()
            self._log(lang.t("msg.saved", name))
        except Exception as e:
            self._log(lang.t("msg.save_failed", e))

    def _load_bp(self):
        name = self.ui.bp_combo.get()
        if not name:
            return self._log(lang.t("msg.select_bp"))
        try:
            data = self.file.load_blueprint(name)
        except Exception as e:
            return self._log(lang.t("msg.read_failed", e))
        if not isinstance(data, dict) or "layers" not in data:
            return self._log(lang.t("msg.invalid_project"))
        self.undo.save(self.map.get_state())
        self._reset_map()
        try:
            width = int(data.get("width", data.get("grid", GRID)))
            height = int(data.get("height", data.get("grid", GRID)))
            if width < 1 or height < 1:
                raise ValueError(lang.t("msg.invalid_size", MAX_MAP_DIM))
            validated = self._validate_layers(data["layers"], width, height)
            self.tex.load_from_data(data.get("textures", []),
                                    int(round(self.cam.cell_px_x)),
                                    data.get("hotbar"))
            vis = data.get("visible")
            if not isinstance(vis, list) or len(vis) != len(validated):
                vis = [True] * len(validated)
            self.map.width, self.map.height = width, height
            self.cam.grid_w, self.cam.grid_h = width, height
            self.map.layers = []
            for layer in validated:
                l = Layer(width, height)
                l.grid = layer
                l.empty = not any(c is not None for row in layer for c in row)
                self.map.layers.append(l)
            self.map.visible = list(vis)
            self.current = 0
            self._sync_textures()
            self._fit()
            self._sync_map_size()
            self._edit_done()
            self._log(lang.t("msg.loaded", name))
        except Exception as e:
            self._log(lang.t("msg.load_failed", e))

    def _reset_map(self):
        self.map.width, self.map.height = GRID, GRID
        self.map.layers = [Layer(GRID, GRID)]
        self.map.visible = [True]
        self.tex.reset()
        self.current = 0
        self.drawing.clear_sel()
        self.ui.count_var.set("1")
        self._counts_dirty = True

    def _del_bp(self):
        name = self.ui.bp_combo.get()
        if not name:
            return self._log(lang.t("msg.select_bp_del"))
        if self.file.delete_blueprint(name):
            self._sync_bp()
            self._log(lang.t("msg.deleted", name))
        else:
            self._log(lang.t("msg.file_not_found"))

    def _save_ss(self):
        name = self.ui.ss_name_entry.get().strip()
        if not name:
            return self._log(lang.t("msg.enter_ss_name"))
        if not name.endswith(".png"):
            name += ".png"
        bg = self.theme["EMPTY"]
        grid_color = self.theme["GRID_LINE"] if self.ui.grid_var.get() else None
        max_dim = max(self.map.width, self.map.height)
        cell = max(1, min(CELL, int(4096 / max_dim))) if max_dim > 0 else CELL
        try:
            if self._composite:
                img = render_composite(self.map, self.tex.pil_images, cell,
                                       bg=bg, grid_color=grid_color)
            else:
                img = render_layer(self.map.layers[self.current],
                                   self.tex.pil_images, cell,
                                   bg=bg, grid_color=grid_color)
            img.save(os.path.join(SCREENSHOT_DIR, name))
            self._sync_ss()
            self._log(lang.t("msg.saved", name))
        except Exception as e:
            self._log(lang.t("msg.save_failed", e))

    def _del_ss(self):
        name = self.ui.ss_combo.get()
        if not name:
            return self._log(lang.t("msg.select_ss_del"))
        if self.file.delete_screenshot(name):
            self._sync_ss()
            self._log(lang.t("msg.deleted", name))
        else:
            self._log(lang.t("msg.file_not_found"))

    def _fill_selection(self):
        if self.sel.rect is None:
            return self._log(lang.t("msg.no_selection"))
        tex_idx = self.tex.current_texture_index()
        if tex_idx is None:
            return self._log(lang.t("msg.no_texture"))
        self.undo.save(self.map.get_state())
        touched = set()
        fill_rect(self.map.layers[self.current], self.sel.rect, tex_idx,
                  lambda x, y: touched.add((x, y)), self.drawing._count_delta)
        self._finish_sel_edit(touched, lang.t("msg.filled_sel"))

    def _clear_selection(self):
        if self.sel.rect is None:
            return self._log(lang.t("msg.no_selection"))
        self.undo.save(self.map.get_state())
        touched = set()
        clear_rect(self.map.layers[self.current], self.sel.rect,
                   lambda x, y: touched.add((x, y)),
                   self.drawing._count_delta)
        self._finish_sel_edit(touched, lang.t("msg.cleared_sel"))

    def _copy_selection(self):
        if self.sel.rect is None:
            return self._log(lang.t("msg.no_selection"))
        self.clipboard = copy_rect(self.map.layers[self.current], self.sel.rect)
        w, h, _ = self.clipboard
        self._log(lang.t("msg.copied", w, h))

    def _cut_selection(self):
        if self.sel.rect is None:
            return self._log(lang.t("msg.no_selection"))
        self.clipboard = copy_rect(self.map.layers[self.current], self.sel.rect)
        self.undo.save(self.map.get_state())
        touched = set()
        clear_rect(self.map.layers[self.current], self.sel.rect,
                   lambda x, y: touched.add((x, y)),
                   self.drawing._count_delta)
        w, h, _ = self.clipboard
        self._finish_sel_edit(touched, lang.t("msg.cut", w, h))

    def _paste_selection(self):
        if self.clipboard is None:
            return self._log(lang.t("msg.clipboard_empty"))
        if self.sel.rect is None:
            return self._log(lang.t("msg.select_dest"))
        self.undo.save(self.map.get_state())
        x1, y1, _, _ = self.sel.rect
        touched = set()
        paste_data(self.map.layers[self.current], x1, y1, self.clipboard,
                   lambda x, y: touched.add((x, y)),
                   self.drawing._count_delta)
        w, h, _ = self.clipboard
        self._finish_sel_edit(touched, lang.t("msg.pasted", w, h))

    def _log(self, msg):
        self.ui.msg_var.set(msg)

    def _refresh_counts(self):
        if self._counts_dirty:
            self._counts = count_blocks(self.map)
            self._counts_dirty = False
        self.ui.update_block_counts(self._counts, self.tex)

    def _status(self):
        if not self.draw_mode:
            mode = lang.t("status.view")
        else:
            mode = lang.t("tool." + self.draw_tool)
            if self.erase_mode:
                mode += lang.t("status.erase_suffix")
        idx = self.tex.current_texture_index()
        tex = (lang.t("status.tex_slot", self.tex.selected + 1,
                    self.tex.names[idx])
            if idx is not None and idx < len(self.tex.names)
            else lang.t("status.tex_dash"))
        sel = ""
        if self.sel.rect is not None:
            sel = lang.t("status.sel", *self.sel.rect)
        zoom_pct = int(round(self.cam.cell_px_x / CELL * 100))
        self.ui.status.config(text=lang.t(
            "status.format", mode, self.current + 1, self.map.num_layers(),
            tex, len(self.tex.pil_images), MAX_TEXTURES,
            zoom_pct, sel))

if __name__ == "__main__":
    root = tk.Tk()
    G35(root)
    root.mainloop()