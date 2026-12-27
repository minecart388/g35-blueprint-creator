import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import lang
import theme
from config import HOTBAR_SLOTS, TEXTURES_DIR


class HotbarConfigWindow:

    def __init__(self, parent, tex_mgr, on_change=None,
                 on_textures_changed=None, theme_dict=None):
        self.parent = parent
        self.tex = tex_mgr
        self.on_change = on_change
        self.on_textures_changed = on_textures_changed
        self.theme = (theme_dict if theme_dict is not None
                      else theme.DEFAULT_THEME)

        self.window = tk.Toplevel(parent)
        self.window.title(lang.t("hotbar.title"))
        self.window.iconbitmap("icon.ico")
        self.window.configure(bg=self.theme["BG"])
        self.window.minsize(1000, 520)
        self.window.resizable(False, False)
        self.window.transient(parent)
        self.window.grab_set()
        self.window.focus_set()

        self.slot_labels = []
        self.slot_photos = [None] * HOTBAR_SLOTS
        self.tex_frames = []
        self.thumb_photos = []
        self.selected_indices = set()
        self.search_var = tk.StringVar()

        theme.apply_style(self.window, self.theme)
        self._build()
        self._refresh_slots()
        self._refresh_textures()
        self.search_var.trace("w", lambda *_: self._filter_textures())
        self.window.after(50, self._sync_scroll)

    def _font(self, bold=False):
        return self.theme["FONTB" if bold else "FONT"]

    def _build(self):
        th = self.theme
        f = self._font()
        root = self.window

        slots_frame = tk.Frame(root, bg=th["BG"])
        slots_frame.pack(pady=4)

        for i in range(HOTBAR_SLOTS):
            col = tk.Frame(slots_frame, bg=th["BG"], bd=2, relief="groove")
            col.pack(side="left", padx=4, pady=2)

            cell = tk.Frame(col, width=90, height=90, bg=th["EMPTY"])
            cell.pack(padx=4, pady=(4, 2))
            cell.pack_propagate(False)

            lbl_img = tk.Label(cell, bg=th["EMPTY"], relief="sunken", bd=2,
                               font=f)
            lbl_img.pack(fill="both", expand=True)
            self.slot_labels.append(lbl_img)

            tk.Button(col, text=lang.t("hotbar.clear"), bg=th["BTN_BG"],
                      fg=th["TEXT"], activebackground=th["BTN_ACTIVE_BG"],
                      activeforeground=th["TEXT"], relief="raised", bd=2,
                      font=f, command=lambda idx=i: self._clear_slot(idx)
                      ).pack(padx=4, pady=4, fill="x")

        search_frame = tk.Frame(root, bg=th["BG"])
        search_frame.pack(fill="x", padx=10, pady=2)
        tk.Label(search_frame, text=lang.t("hotbar.search"), bg=th["BG"],
                 fg=th["TEXT"], font=f).pack(side="left")
        self.search_entry = tk.Entry(search_frame,
                                     textvariable=self.search_var,
                                     relief="sunken", bd=2, font=f,
                                     bg=th["ENTRY_BG"], fg=th["TEXT"],
                                     insertbackground=th["TEXT"], width=30)
        self.search_entry.pack(side="left", padx=4)
        tk.Button(search_frame, text=lang.t("hotbar.reset"), bg=th["BTN_BG"],
                  fg=th["TEXT"], activebackground=th["BTN_ACTIVE_BG"],
                  activeforeground=th["TEXT"], relief="raised", bd=2,
                  font=f, command=lambda: self.search_var.set("")
                  ).pack(side="left", padx=4)

        self.open_folder_btn = tk.Button(
            search_frame, text=lang.t("hotbar.open_folder"),
            bg=th["BTN_BG"], fg=th["TEXT"],
            activebackground=th["BTN_ACTIVE_BG"],
            activeforeground=th["TEXT"], relief="raised", bd=2, font=f,
            command=self._open_folder)
        self.open_folder_btn.pack(side="right", padx=4)

        self.del_sel_btn = tk.Button(
            search_frame, text=lang.t("hotbar.del_selected"),
            bg=th["BTN_BG"], fg=th["TEXT"],
            activebackground=th["BTN_ACTIVE_BG"],
            activeforeground=th["TEXT"], relief="raised", bd=2, font=f,
            command=self._delete_selected)
        self.del_sel_btn.pack(side="right", padx=4)

        self.del_all_btn = tk.Button(
            search_frame, text=lang.t("hotbar.del_all"), bg=th["BTN_BG"],
            fg=th["TEXT"], activebackground=th["BTN_ACTIVE_BG"],
            activeforeground=th["TEXT"], relief="raised", bd=2, font=f,
            command=self._delete_all)
        self.del_all_btn.pack(side="right", padx=4)

        canvas_frame = tk.Frame(root, bg=th["BG"], bd=2, relief="sunken")
        canvas_frame.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        self.canvas = tk.Canvas(canvas_frame, bg=th["EMPTY"],
                                highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(canvas_frame, orient="vertical",
                           command=self.canvas.yview)
        sb.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=sb.set)

        self.inner = tk.Frame(self.canvas, bg=th["EMPTY"])
        self.inner_id = self.canvas.create_window((0, 0), window=self.inner,
                                                  anchor="nw")
        self.inner.bind("<Configure>", lambda e: self._update_scrollregion())
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self._bind_wheel(self.canvas)

    def _sync_scroll(self):
        self.canvas.update_idletasks()
        self._update_scrollregion()
        self.canvas.yview_moveto(0)

    def _update_scrollregion(self):
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw <= 1 or ch <= 1:
            return
        h = self.inner.winfo_reqheight()
        self.canvas.configure(scrollregion=(0, 0, cw, max(h, ch)))

    def _on_canvas_resize(self, e):
        self.canvas.itemconfig(self.inner_id, width=e.width)
        self._update_scrollregion()

    def _bind_wheel(self, widget):
        def on_wheel(e):
            d = getattr(e, "delta", 0)
            n = getattr(e, "num", 0)
            first, last = self.canvas.yview()
            if first <= 0.0 and last >= 1.0:
                return
            if d > 0 or n == 4:
                self.canvas.yview_scroll(-1, "units")
            elif d < 0 or n == 5:
                self.canvas.yview_scroll(1, "units")
        widget.bind("<MouseWheel>", on_wheel, add=True)
        widget.bind("<Button-4>", on_wheel, add=True)
        widget.bind("<Button-5>", on_wheel, add=True)

    def _bind_wheel_recursive(self, widget):
        self._bind_wheel(widget)
        for child in widget.winfo_children():
            self._bind_wheel_recursive(child)

    def _refresh_slots(self):
        th = self.theme
        for i in range(HOTBAR_SLOTS):
            idx = self.tex.hotbar_map[i] if i < len(self.tex.hotbar_map) else -1
            lbl = self.slot_labels[i]
            if 0 <= idx < len(self.tex.pil_images):
                photo = (self.tex.hotbar_photos[i]
                         if i < len(self.tex.hotbar_photos) else None)
                self.slot_photos[i] = photo
                lbl.config(image=photo, text="")
                lbl.image = photo
            else:
                self.slot_photos[i] = None
                lbl.config(image="", text="", fg=th["TEXT_MUTED"])
                lbl.image = None

    def _refresh_textures(self):
        th = self.theme
        for w in self.inner.winfo_children():
            w.destroy()
        self.tex_frames = []
        self.thumb_photos = []
        valid = set(range(len(self.tex.pil_images)))
        self.selected_indices = {i for i in self.selected_indices if i in valid}

        if not self.tex.pil_images:
            for c in range(16):
                self.inner.grid_columnconfigure(c, weight=0, uniform="")
            tk.Label(self.inner, bg=th["EMPTY"], fg=th["TEXT_MUTED"],
                     font=self._font(),
                     text=lang.t("hotbar.no_textures")
                     ).grid(row=0, column=0, padx=10, pady=10, sticky="w")
            self._update_delete_buttons()
            self._update_scrollregion()
            return

        cols = 16
        cell_size = 56
        icon_size = 32

        for idx, img in enumerate(self.tex.pil_images):
            try:
                thumb = ImageTk.PhotoImage(
                    img.resize((icon_size, icon_size), Image.NEAREST))
            except Exception:
                continue
            self.thumb_photos.append(thumb)

            cell = tk.Canvas(self.inner, width=cell_size, height=cell_size,
                             bg=th["EMPTY"], highlightthickness=0, bd=0,
                             cursor="hand2")
            row = idx // cols
            col = idx % cols
            cell.grid(row=row, column=col, padx=2, pady=2)

            cx = cell_size // 2
            cell.create_image(cx, 4 + icon_size // 2, image=thumb,
                              anchor="center")

            name = (self.tex.names[idx]
                    if idx < len(self.tex.names)
                    else "texture_%d" % (idx + 1))
            short = name if len(name) <= 8 else name[:6] + ".."
            cell.create_text(cx, icon_size + 6, text=short,
                             font=self._font(), fill=th["TEXT"], anchor="n")

            cell.texture_name = name.lower()
            cell.texture_index = idx
            cell.bind("<Button-1>", lambda e, i=idx: self._assign_texture(i))
            cell.bind("<Control-Button-1>",
                      lambda e, i=idx: self._toggle_select(i))
            self.tex_frames.append(cell)
            self._bind_wheel_recursive(cell)

        for c in range(cols):
            self.inner.grid_columnconfigure(c, weight=1, uniform="cell")

        self._update_selection_visual()
        self._update_delete_buttons()
        self._filter_textures()
        self._update_scrollregion()
        self.canvas.yview_moveto(0)

    def _update_selection_visual(self):
        th = self.theme
        for cell in self.tex_frames:
            sel = cell.texture_index in self.selected_indices
            cell.config(bg=th["SELECT_BG"] if sel else th["EMPTY"])

    def _update_delete_buttons(self):
        self.del_all_btn.config(
            state="normal" if self.tex.pil_images else "disabled")
        self.del_sel_btn.config(
            state="normal" if self.selected_indices else "disabled")

    def _toggle_select(self, idx):
        if idx in self.selected_indices:
            self.selected_indices.discard(idx)
        else:
            self.selected_indices.add(idx)
        self._update_selection_visual()
        self._update_delete_buttons()
        return "break"

    def _filter_textures(self):
        q = self.search_var.get().lower()
        for f in self.tex_frames:
            if not q or q in f.texture_name:
                f.grid()
            else:
                f.grid_remove()
        self._update_scrollregion()

    def _assign_texture(self, tex_idx):
        slot = self.tex.first_empty_slot()
        if slot is None:
            return
        self.tex.assign_hotbar(slot, tex_idx)
        self._refresh_slots()
        self._notify()

    def _clear_slot(self, slot):
        self.tex.clear_hotbar_slot(slot)
        self._refresh_slots()
        self._notify()

    def _delete_all(self):
        if not self.tex.pil_images:
            return
        n, old_to_new, deleted = self.tex.delete_all_from_folder()
        self.selected_indices.clear()
        self._refresh_textures()
        self._refresh_slots()
        self._notify_textures(old_to_new, deleted)

    def _delete_selected(self):
        if not self.selected_indices:
            return
        n, old_to_new, deleted = self.tex.delete_textures(
            list(self.selected_indices))
        self.selected_indices.clear()
        self._refresh_textures()
        self._refresh_slots()
        self._notify_textures(old_to_new, deleted)

    def _open_folder(self):
        path = os.path.abspath(TEXTURES_DIR)
        try:
            os.makedirs(path, exist_ok=True)
            if os.name == "nt":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:
            pass

    def _notify(self):
        if self.on_change:
            self.on_change()

    def _notify_textures(self, old_to_new, deleted):
        if self.on_textures_changed:
            self.on_textures_changed(old_to_new, deleted)
        elif self.on_change:
            self.on_change()