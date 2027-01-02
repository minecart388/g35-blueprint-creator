import tkinter as tk
from tkinter import ttk
import lang, theme
from config import GRID, MAX_TEXTURES, HOTBAR_SLOTS, HOTBAR_CELL


class EditorUI:
    def __init__(self, root, theme_dict=None):
        self.root = root
        self.theme = theme_dict if theme_dict is not None else theme.DEFAULT_THEME
        self.msg_var = tk.StringVar(value=lang.t("msg.ready"))
        self.grid_var = tk.BooleanVar(value=True)
        self.composite_var = tk.BooleanVar(value=True)
        self.count_var = tk.StringVar(value="1")
        self.theme_var = tk.StringVar(value="Default")
        self.lang_var = tk.StringVar(value=lang.current())
        self.map_w_var = tk.StringVar(value=str(GRID))
        self.map_h_var = tk.StringVar(value=str(GRID))
        self._count_photos = []
        self._count_rows = None
        self._count_order = []
        self._build()

    def _font(self, bold=False):
        return self.theme["FONTB" if bold else "FONT"]

    def _btn(self, parent, text, cmd=None, **kw):
        th = self.theme
        d = dict(text=text, bg=th["BTN_BG"], fg=th["TEXT"],
                 activebackground=th["BTN_ACTIVE_BG"],
                 activeforeground=th["TEXT"], relief="raised", bd=2,
                 font=self._font())
        d.update(kw)
        b = tk.Button(parent, **d)
        if cmd is not None: b.config(command=cmd)
        return b

    def _lbl(self, parent, text="", **kw):
        th = self.theme
        d = dict(text=text, bg=th["BG"], fg=th["TEXT"], font=self._font())
        d.update(kw)
        return tk.Label(parent, **d)

    def _entry(self, parent, **kw):
        th = self.theme
        d = dict(relief="sunken", bd=2, font=self._font(),
                 bg=th["ENTRY_BG"], fg=th["TEXT"], insertbackground=th["TEXT"])
        d.update(kw)
        return tk.Entry(parent, **d)

    def _check(self, parent, text, var, **kw):
        th = self.theme
        d = dict(text=text, variable=var, bg=th["BG"], fg=th["TEXT"],
                 selectcolor=th["ENTRY_BG"], activebackground=th["BG"],
                 activeforeground=th["TEXT"], font=self._font())
        d.update(kw)
        return tk.Checkbutton(parent, **d)

    def _frame(self, parent, **kw):
        d = dict(bg=self.theme["BG"]); d.update(kw)
        return tk.Frame(parent, **d)

    def _lf(self, parent, text, **kw):
        d = dict(text=text, bg=self.theme["BG"], fg=self.theme["TEXT"],
                 font=self._font(True), bd=2, relief="groove")
        d.update(kw)
        return tk.LabelFrame(parent, **d)

    def _build(self):
        root = self.root
        th = self.theme

        self._build_theme_bar()

        self.status = tk.Label(root, text="", bg=th["BG"], fg=th["TEXT"],
                               bd=1, relief="sunken", anchor="w", font=self._font())
        self.status.pack(side="bottom", fill="x", padx=4, pady=(0, 4))

        outer = tk.Frame(root, bg=th["BG"], bd=3, relief="raised")
        outer.pack(side="top", fill="both", expand=True, padx=4, pady=4)

        self.left = self._frame(outer, width=300); self.left.pack_propagate(False)
        self.left.pack(side="left", fill="y", padx=(8, 4), pady=8)
        self.right = self._frame(outer, width=300); self.right.pack_propagate(False)
        self.right.pack(side="right", fill="y", padx=(4, 8), pady=8)
        mid = tk.Frame(outer, bg=th["BG"], bd=2, relief="sunken")
        mid.pack(side="left", fill="both", expand=True, padx=(4, 4), pady=8)

        self._build_left()

        self.canvas = tk.Canvas(mid, bg=th["EMPTY"], highlightthickness=0,
                                bd=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)

        self.hotbar = tk.Frame(self.canvas, bg=th["BG"], bd=3, relief="ridge",
                               highlightthickness=1, highlightbackground=th["BORDER"])
        self.hotbar_slots = []
        for _ in range(HOTBAR_SLOTS):
            slot = tk.Canvas(self.hotbar, width=HOTBAR_CELL, height=HOTBAR_CELL,
                             highlightthickness=0, bd=0, bg=th["BTN_BG"],
                             cursor="hand2")
            slot.pack(side="left")
            self.hotbar_slots.append(slot)

        self._build_right()

    def _build_theme_bar(self):
        th = self.theme
        bar = tk.Frame(self.root, bg=th["BG"], bd=2, relief="raised")
        bar.pack(side="top", fill="x", padx=4, pady=(4, 0))
        self.theme_bar = bar

        self._lbl(bar, lang.t("theme.label")).pack(side="left", padx=(6, 4), pady=2)
        self.theme_combo = ttk.Combobox(bar, textvariable=self.theme_var,
                                        state="readonly", width=32, font=self._font())
        self.theme_combo.pack(side="left", padx=4, pady=2)
        self.theme_refresh_btn = self._btn(bar, lang.t("theme.refresh"))
        self.theme_refresh_btn.pack(side="left", padx=4, pady=2)

        self._lbl(bar, lang.t("lang.label")).pack(side="left", padx=(12, 4), pady=2)
        self.lang_combo = ttk.Combobox(bar, textvariable=self.lang_var,
                                       state="readonly", width=6,
                                       values=lang.available(), font=self._font())
        self.lang_combo.pack(side="left", padx=4, pady=2)

    def _build_left(self):
        th = self.theme

        tools = self._lf(self.left, lang.t("tools.frame"))
        tools.pack(side="top", fill="x", pady=(0, 8))
        self.tool_btns = {}
        for key in ('brush', 'line', 'rect', 'circle', 'fill', 'eyedrop', 'stamp'):
            b = self._btn(tools, lang.t("tools." + key))
            b.pack(fill="x", padx=6, pady=(0, 4))
            self.tool_btns[key] = b
        self.fill_var = tk.BooleanVar(value=False)
        self.fill_check = self._check(tools, lang.t("tools.filled"),
                                      self.fill_var, anchor="w")
        self.fill_check.pack(anchor="w", padx=6, pady=(4, 6))

        resize = self._lf(self.left, lang.t("resize.frame"))
        resize.pack(side="top", fill="x", pady=(0, 6))
        r = self._frame(resize); r.pack(fill="x", padx=4, pady=4)
        self._lbl(r, lang.t("resize.x")).pack(side="left")
        self.map_w_entry = self._entry(r, textvariable=self.map_w_var, width=4,
                                    justify="center")
        self.map_w_entry.pack(side="left", padx=(2, 6))
        self._lbl(r, lang.t("resize.y")).pack(side="left")
        self.map_h_entry = self._entry(r, textvariable=self.map_h_var, width=4,
                                    justify="center")
        self.map_h_entry.pack(side="left", padx=(2, 6))
        self.map_resize_btn = self._btn(r, lang.t("resize.apply"))
        self.map_resize_btn.pack(side="left", fill="x", expand=True)

        sel = self._lf(self.left, lang.t("sel.frame"))
        sel.pack(side="top", fill="x", pady=(0, 8))
        row = self._frame(sel); row.pack(fill="x", padx=6, pady=(6, 4))
        self.sel_fill_btn = self._btn(row, lang.t("sel.fill"))
        self.sel_fill_btn.pack(side="left", expand=True, fill="x", padx=(0, 2))
        self.sel_clear_btn = self._btn(row, lang.t("sel.clear"))
        self.sel_clear_btn.pack(side="left", expand=True, fill="x", padx=(2, 0))
        row = self._frame(sel); row.pack(fill="x", padx=6, pady=(0, 4))
        self.sel_copy_btn = self._btn(row, lang.t("sel.copy"))
        self.sel_copy_btn.pack(side="left", expand=True, fill="x", padx=(0, 2))
        self.sel_cut_btn = self._btn(row, lang.t("sel.cut"))
        self.sel_cut_btn.pack(side="left", expand=True, fill="x", padx=(2, 0))
        self.sel_paste_btn = self._btn(sel, lang.t("sel.paste"))
        self.sel_paste_btn.pack(fill="x", padx=6, pady=(0, 6))

        counts = self._lf(self.left, lang.t("counts.frame"))
        counts.pack(side="top", fill="both", expand=True)
        frame = tk.Frame(counts, bg=th["BG"], bd=2, relief="sunken")
        frame.pack(fill="both", expand=True, padx=6, pady=6)
        self.counts_canvas = tk.Canvas(frame, bg=th["EMPTY"],
                                    highlightthickness=0, bd=0)
        self.counts_canvas.pack(side="left", fill="both", expand=True)
        self.counts_sb = ttk.Scrollbar(frame, orient="vertical",
                                    command=self.counts_canvas.yview)
        self.counts_canvas.configure(yscrollcommand=self._on_counts_scroll)
        self.counts_inner = tk.Frame(self.counts_canvas, bg=th["EMPTY"])
        self.counts_inner_id = self.counts_canvas.create_window(
            (0, 0), window=self.counts_inner, anchor="nw")
        self.counts_inner.bind("<Configure>",
                            lambda e: self._update_counts_scroll())
        self.counts_canvas.bind("<Configure>", self._on_counts_resize)
        self._bind_counts_wheel(self.counts_canvas)

    def _build_right(self):
        th = self.theme
        right = self.right

        msg_wrap = self._frame(right); msg_wrap.pack(side="bottom", fill="x", pady=(6, 0))
        self._lbl(msg_wrap, lang.t("log.label"), anchor="w").pack(side="left", padx=(0, 2))
        self.msg_entry = self._entry(msg_wrap, textvariable=self.msg_var,
                                     state="readonly", readonlybackground=th["ENTRY_BG"],
                                     width=24)
        self.msg_entry.pack(side="left", fill="x", expand=True)

        self.draw_btn = self._btn(right, lang.t("mode.edit"), width=30, height=2,
                                  font=self._font(True), bd=3)
        self.draw_btn.pack(side="top", pady=(0, 4), fill="x")
        self.erase_btn = self._btn(right, lang.t("mode.eraser"), width=30, height=1,
                                   font=self._font(True), bd=3)
        self.erase_btn.pack(side="top", pady=(0, 4), fill="x")

        ur = self._frame(right); ur.pack(side="top", fill="x", pady=(0, 8))
        self.undo_btn = self._btn(ur, lang.t("mode.undo"))
        self.undo_btn.pack(side="left", expand=True, fill="x", padx=(0, 2))
        self.redo_btn = self._btn(ur, lang.t("mode.redo"))
        self.redo_btn.pack(side="left", expand=True, fill="x", padx=(2, 0))

        vo = self._lf(right, lang.t("view_opts.frame"))
        vo.pack(side="top", fill="x", pady=(0, 8))
        self.grid_check = self._check(vo, lang.t("view_opts.grid"), self.grid_var)
        self.grid_check.pack(anchor="w", padx=6, pady=(4, 0))
        self.composite_check = self._check(vo, lang.t("view_opts.composite"),
                                           self.composite_var)
        self.composite_check.pack(anchor="w", padx=6, pady=(0, 4))

        proj = self._lf(right, lang.t("project.frame"))
        proj.pack(side="top", fill="x", pady=(0, 8))
        r = self._frame(proj); r.pack(fill="x", padx=6, pady=(6, 2))
        self._lbl(r, lang.t("project.json"), width=5, anchor="w").pack(side="left")
        self.bp_name_entry = self._entry(r, width=10)
        self.bp_name_entry.pack(side="left", padx=2, fill="x", expand=True)
        self.bp_save_btn = self._btn(r, lang.t("project.save"), width=9)
        self.bp_save_btn.pack(side="left")
        r = self._frame(proj); r.pack(fill="x", padx=6, pady=(0, 4))
        self._lbl(r, "", width=5).pack(side="left")
        self.bp_combo = ttk.Combobox(r, state="readonly", width=8, font=self._font())
        self.bp_combo.pack(side="left", padx=2, fill="x", expand=True)
        self.bp_load_btn = self._btn(r, lang.t("project.load"), width=9)
        self.bp_load_btn.pack(side="left", padx=(0, 2))
        self.bp_del_btn = self._btn(r, lang.t("project.delete"), width=9)
        self.bp_del_btn.pack(side="left")
        r = self._frame(proj); r.pack(fill="x", padx=6, pady=(4, 2))
        self._lbl(r, lang.t("project.png"), width=5, anchor="w").pack(side="left")
        self.ss_name_entry = self._entry(r, width=10)
        self.ss_name_entry.pack(side="left", padx=2, fill="x", expand=True)
        self.ss_save_btn = self._btn(r, lang.t("project.save"), width=9)
        self.ss_save_btn.pack(side="left")
        r = self._frame(proj); r.pack(fill="x", padx=6, pady=(0, 6))
        self._lbl(r, "", width=5).pack(side="left")
        self.ss_combo = ttk.Combobox(r, state="readonly", width=10, font=self._font())
        self.ss_combo.pack(side="left", padx=2, fill="x", expand=True)
        self.ss_del_btn = self._btn(r, lang.t("project.delete"), width=9)
        self.ss_del_btn.pack(side="left")

        layers = self._lf(right, lang.t("layers.frame"))
        layers.pack(side="top", fill="x", pady=(0, 8))
        row = self._frame(layers); row.pack(fill="x", padx=6, pady=(6, 4))
        self._lbl(row, lang.t("layers.count")).pack(side="left")
        self.count_entry = self._entry(row, textvariable=self.count_var,
                                       width=4, justify="center")
        self.count_entry.pack(side="left", padx=4)
        self.count_ok_btn = self._btn(row, lang.t("layers.ok"), width=4)
        self.count_ok_btn.pack(side="left")
        row2 = self._frame(layers); row2.pack(fill="x", padx=6, pady=(0, 4))
        self._lbl(row2, lang.t("layers.current")).pack(side="left")
        self.layer_combo = ttk.Combobox(row2, state="readonly", width=18,
                                        font=self._font())
        self.layer_combo.pack(side="left", padx=4, fill="x", expand=True)
        row3 = self._frame(layers); row3.pack(fill="x", padx=6, pady=(0, 4))
        self.add_layer_btn = self._btn(row3, lang.t("layers.add"))
        self.add_layer_btn.pack(side="left", expand=True, fill="x", padx=(0, 2))
        self.rem_layer_btn = self._btn(row3, lang.t("layers.remove"))
        self.rem_layer_btn.pack(side="left", expand=True, fill="x", padx=(2, 0))
        row4 = self._frame(layers); row4.pack(fill="x", padx=6, pady=(0, 6))
        self.clear_layer_btn = self._btn(row4, lang.t("layers.clear_layer"))
        self.clear_layer_btn.pack(side="left", expand=True, fill="x", padx=(0, 2))
        self.clear_all_btn = self._btn(row4, lang.t("layers.clear_all"))
        self.clear_all_btn.pack(side="left", expand=True, fill="x", padx=(2, 0))

        tex = self._lf(right, lang.t("textures.frame"))
        tex.pack(side="top", fill="x", pady=(0, 8))
        self.load_tex_btn = self._btn(tex, lang.t("textures.load_max", MAX_TEXTURES))
        self.load_tex_btn.pack(padx=6, pady=6, fill="x")
        self.replace_hotbar_btn = self._btn(tex, lang.t("textures.replace_hotbar"))
        self.replace_hotbar_btn.pack(padx=6, pady=(0, 6), fill="x")

        view = self._lf(right, lang.t("view.frame"))
        view.pack(side="top", fill="x")
        self.reset_btn = self._btn(view, lang.t("view.reset"))
        self.reset_btn.pack(padx=6, pady=6, fill="x")

    def update_block_counts(self, counts, tex_mgr):
        th = self.theme
        new_items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        new_keys = [k for k, _ in new_items]

        if (self._count_rows is not None
                and set(new_keys) == set(self._count_rows.keys())):
            for tex_idx, cnt in new_items:
                self._count_rows[tex_idx]['count_label'].config(text=str(cnt))
            if new_keys != self._count_order:
                for tex_idx in new_keys:
                    row = self._count_rows[tex_idx]['row']
                    row.pack_forget()
                    row.pack(fill="x", padx=2, pady=1)
                self._count_order = new_keys
            self._update_counts_scroll()
            return

        for w in self.counts_inner.winfo_children():
            w.destroy()
        self._count_rows, self._count_order, self._count_photos = {}, [], []

        if not counts:
            self._lbl(self.counts_inner, lang.t("counts.empty"), bg=th["EMPTY"],
                      fg=th["TEXT_FAINT"], anchor="w").pack(fill="x", padx=10, pady=10)
            self._update_counts_scroll()
            self.counts_canvas.yview_moveto(0)
            return

        for tex_idx, cnt in new_items:
            photo = tex_mgr.get_count_icon(tex_idx, 24)
            if photo is None: continue
            self._count_photos.append(photo)
            row = tk.Frame(self.counts_inner, bg=th["EMPTY"])
            row.pack(fill="x", padx=2, pady=1)
            tk.Label(row, image=photo, bg=th["EMPTY"]).pack(side="left", padx=(2, 4))
            count_label = tk.Label(row, text=str(cnt), bg=th["EMPTY"],
                                   fg=th["TEXT_COUNT"], font=self._font(True),
                                   width=18, anchor="e")
            count_label.pack(side="right", padx=(2, 4))
            name = tex_mgr.names[tex_idx] if tex_idx < len(tex_mgr.names) else "?"
            short = name if len(name) <= 14 else name[:12] + ".."
            tk.Label(row, text=short, bg=th["EMPTY"], fg=th["TEXT"],
                     font=self._font(), anchor="w").pack(side="left",
                                                         fill="x", expand=True)
            self._count_rows[tex_idx] = {'row': row, 'count_label': count_label}

        self._count_order = new_keys
        self._bind_counts_wheel_recursive(self.counts_inner)
        self._update_counts_scroll()
        self.counts_canvas.yview_moveto(0)

    def _on_counts_scroll(self, first, last):
        self.counts_sb.set(first, last)
        need = not (float(first) <= 0.0 and float(last) >= 1.0)
        if need and not self.counts_sb.winfo_ismapped():
            self.counts_sb.pack(side="right", fill="y")
        elif not need and self.counts_sb.winfo_ismapped():
            self.counts_sb.pack_forget()

    def _update_counts_scroll(self):
        cw, ch = self.counts_canvas.winfo_width(), self.counts_canvas.winfo_height()
        if cw <= 1 or ch <= 1: return
        h = self.counts_inner.winfo_reqheight()
        self.counts_canvas.configure(scrollregion=(0, 0, cw, max(h, ch)))

    def _on_counts_resize(self, e):
        self.counts_canvas.itemconfig(self.counts_inner_id, width=e.width)
        self._update_counts_scroll()

    def _counts_wheel(self, e):
        first, last = self.counts_canvas.yview()
        if first <= 0.0 and last >= 1.0: return
        d, n = getattr(e, "delta", 0), getattr(e, "num", 0)
        if d > 0 or n == 4:
            self.counts_canvas.yview_scroll(-1, "units")
        elif d < 0 or n == 5:
            self.counts_canvas.yview_scroll(1, "units")

    def _bind_counts_wheel(self, widget):
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(ev, self._counts_wheel, add=True)

    def _bind_counts_wheel_recursive(self, widget):
        self._bind_counts_wheel(widget)
        for child in widget.winfo_children():
            self._bind_counts_wheel_recursive(child)

    def show_hotbar(self, show):
        if show:
            self.hotbar.place(relx=0.5, rely=1.0, anchor="s", y=-5)
            self.hotbar.lift()
        else:
            self.hotbar.place_forget()

    def update_hotbar(self, photos, selected):
        th = self.theme
        n = len(photos) if photos else 0
        for i, c in enumerate(self.hotbar_slots):
            c.delete("all")
            c.create_rectangle(0, 0, HOTBAR_CELL, HOTBAR_CELL,
                               fill=th["BTN_BG"], outline="")
            if i < n and photos[i] is not None:
                c.create_image(0, 0, anchor="nw", image=photos[i])
            if i == selected:
                c.create_rectangle(1, 1, HOTBAR_CELL - 2, HOTBAR_CELL - 2,
                                   outline=th["ACCENT"], width=3)
            else:
                for (x0, y0, x1, y1, col) in (
                        (0, 1, HOTBAR_CELL - 1, 1, th["BORDER"]),
                        (1, 0, 1, HOTBAR_CELL - 1, th["BORDER"]),
                        (0, HOTBAR_CELL - 2, HOTBAR_CELL - 1, HOTBAR_CELL - 2, th["EMPTY"]),
                        (HOTBAR_CELL - 2, 0, HOTBAR_CELL - 2, HOTBAR_CELL - 1, th["EMPTY"])):
                    c.create_line(x0, y0, x1, y1, fill=col, width=2)