import tkinter as tk
from tkinter import ttk
import lang
import theme
from config import MAX_TEXTURES, HOTBAR_SLOTS, HOTBAR_CELL


class EditorUI:
    def __init__(self, root, theme_dict=None):
        self.root = root
        self.theme = (theme_dict if theme_dict is not None
                      else theme.DEFAULT_THEME)
        self.msg_var = tk.StringVar(value=lang.t("msg.ready"))
        self.grid_var = tk.BooleanVar(value=True)
        self.composite_var = tk.BooleanVar(value=True)
        self.count_var = tk.StringVar(value="1")
        self.theme_var = tk.StringVar(value="Default")
        self.lang_var = tk.StringVar(value=lang.current())
        self._count_photos = []
        self._count_rows = None
        self._count_order = []
        self._build()

    def _font(self, bold=False):
        return self.theme["FONTB" if bold else "FONT"]

    def _build(self):
        root = self.root

        self._build_theme_bar()

        self.status = tk.Label(root, text="", bg=self.theme["BG"],
                               fg=self.theme["TEXT"],
                               bd=1, relief="sunken", anchor="w",
                               font=self._font())
        self.status.pack(side="bottom", fill="x", padx=4, pady=(0, 4))

        outer = tk.Frame(root, bg=self.theme["BG"], bd=3, relief="raised")
        outer.pack(side="top", fill="both", expand=True, padx=4, pady=4)

        self.left = tk.Frame(outer, bg=self.theme["BG"], width=300)
        self.left.pack_propagate(False)
        self.left.pack(side="left", fill="y", padx=(8, 4), pady=8)

        self.right = tk.Frame(outer, bg=self.theme["BG"], width=300)
        self.right.pack_propagate(False)
        self.right.pack(side="right", fill="y", padx=(4, 8), pady=8)

        mid = tk.Frame(outer, bg=self.theme["BG"], bd=2, relief="sunken")
        mid.pack(side="left", fill="both", expand=True, padx=(4, 4), pady=8)

        self._build_left()

        self.canvas = tk.Canvas(mid, bg=self.theme["EMPTY"],
                                highlightthickness=0, bd=0,
                                cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)

        self.hotbar = tk.Frame(self.canvas, bg=self.theme["BG"], bd=3,
                               relief="ridge", highlightthickness=1,
                               highlightbackground=self.theme["BORDER"])
        self.hotbar_slots = []
        for _ in range(HOTBAR_SLOTS):
            slot = tk.Canvas(self.hotbar, width=HOTBAR_CELL,
                             height=HOTBAR_CELL, highlightthickness=0,
                             bd=0, bg=self.theme["BTN_BG"], cursor="hand2")
            slot.pack(side="left")
            self.hotbar_slots.append(slot)

        self._build_right()

    def _build_theme_bar(self):
        th = self.theme
        f = self._font()
        bar = tk.Frame(self.root, bg=th["BG"], bd=2, relief="raised")
        bar.pack(side="top", fill="x", padx=4, pady=(4, 0))
        self.theme_bar = bar

        tk.Label(bar, text=lang.t("theme.label"), bg=th["BG"],
                 fg=th["TEXT"], font=f).pack(side="left", padx=(6, 4), pady=2)
        self.theme_combo = ttk.Combobox(bar, textvariable=self.theme_var,
                                        state="readonly", width=32, font=f)
        self.theme_combo.pack(side="left", padx=4, pady=2)
        self.theme_refresh_btn = tk.Button(
            bar, text=lang.t("theme.refresh"), bg=th["BTN_BG"],
            fg=th["TEXT"], activebackground=th["BTN_ACTIVE_BG"],
            activeforeground=th["TEXT"], relief="raised", bd=2, font=f)
        self.theme_refresh_btn.pack(side="left", padx=4, pady=2)

        tk.Label(bar, text=lang.t("lang.label"), bg=th["BG"],
                 fg=th["TEXT"], font=f).pack(side="left", padx=(12, 4), pady=2)
        self.lang_combo = ttk.Combobox(bar, textvariable=self.lang_var,
                                       state="readonly", width=6,
                                       values=lang.available(), font=f)
        self.lang_combo.pack(side="left", padx=4, pady=2)

    def _build_left(self):
        th = self.theme
        f = self._font()
        fb = self._font(True)

        tools_frame = tk.LabelFrame(self.left, text=lang.t("tools.frame"),
                                    bg=th["BG"], fg=th["TEXT"], font=fb,
                                    bd=2, relief="groove")
        tools_frame.pack(side="top", fill="x", pady=(0, 8))

        self.tool_btns = {}
        for key in ('brush', 'line', 'rect', 'circle', 'fill',
                    'eyedrop', 'stamp'):
            btn = tk.Button(tools_frame, text=lang.t("tools." + key),
                            bg=th["BTN_BG"], fg=th["TEXT"],
                            activebackground=th["BTN_ACTIVE_BG"],
                            activeforeground=th["TEXT"],
                            font=f, relief="raised", bd=2)
            btn.pack(fill="x", padx=6, pady=(0, 4))
            self.tool_btns[key] = btn

        self.fill_var = tk.BooleanVar(value=False)
        self.fill_check = tk.Checkbutton(
            tools_frame, text=lang.t("tools.filled"), variable=self.fill_var,
            bg=th["BG"], fg=th["TEXT"], selectcolor=th["ENTRY_BG"],
            activebackground=th["BG"], activeforeground=th["TEXT"],
            font=f, anchor="w")
        self.fill_check.pack(anchor="w", padx=6, pady=(4, 6))

        sel_frame = tk.LabelFrame(self.left, text=lang.t("sel.frame"),
                                  bg=th["BG"], fg=th["TEXT"], font=fb,
                                  bd=2, relief="groove")
        sel_frame.pack(side="top", fill="x", pady=(0, 8))

        row = tk.Frame(sel_frame, bg=th["BG"])
        row.pack(fill="x", padx=6, pady=(6, 4))
        self.sel_fill_btn = tk.Button(row, text=lang.t("sel.fill"),
                                      bg=th["BTN_BG"], fg=th["TEXT"],
                                      activebackground=th["BTN_ACTIVE_BG"],
                                      activeforeground=th["TEXT"],
                                      font=f, relief="raised", bd=2)
        self.sel_fill_btn.pack(side="left", expand=True, fill="x",
                               padx=(0, 2))
        self.sel_clear_btn = tk.Button(row, text=lang.t("sel.clear"),
                                       bg=th["BTN_BG"], fg=th["TEXT"],
                                       activebackground=th["BTN_ACTIVE_BG"],
                                       activeforeground=th["TEXT"],
                                       font=f, relief="raised", bd=2)
        self.sel_clear_btn.pack(side="left", expand=True, fill="x",
                                padx=(2, 0))

        row = tk.Frame(sel_frame, bg=th["BG"])
        row.pack(fill="x", padx=6, pady=(0, 4))
        self.sel_copy_btn = tk.Button(row, text=lang.t("sel.copy"),
                                      bg=th["BTN_BG"], fg=th["TEXT"],
                                      activebackground=th["BTN_ACTIVE_BG"],
                                      activeforeground=th["TEXT"],
                                      font=f, relief="raised", bd=2)
        self.sel_copy_btn.pack(side="left", expand=True, fill="x",
                               padx=(0, 2))
        self.sel_cut_btn = tk.Button(row, text=lang.t("sel.cut"),
                                     bg=th["BTN_BG"], fg=th["TEXT"],
                                     activebackground=th["BTN_ACTIVE_BG"],
                                     activeforeground=th["TEXT"],
                                     font=f, relief="raised", bd=2)
        self.sel_cut_btn.pack(side="left", expand=True, fill="x", padx=(2, 0))

        self.sel_paste_btn = tk.Button(sel_frame, text=lang.t("sel.paste"),
                                       bg=th["BTN_BG"], fg=th["TEXT"],
                                       activebackground=th["BTN_ACTIVE_BG"],
                                       activeforeground=th["TEXT"],
                                       font=f, relief="raised", bd=2)
        self.sel_paste_btn.pack(fill="x", padx=6, pady=(0, 6))

        counts_frame = tk.LabelFrame(self.left, text=lang.t("counts.frame"),
                                     bg=th["BG"], fg=th["TEXT"], font=fb,
                                     bd=2, relief="groove")
        counts_frame.pack(side="top", fill="both", expand=True)

        frame = tk.Frame(counts_frame, bg=th["BG"], bd=2, relief="sunken")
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
        f = self._font()
        fb = self._font(True)
        right = self.right

        msg_wrap = tk.Frame(right, bg=th["BG"])
        msg_wrap.pack(side="bottom", fill="x", pady=(6, 0))
        tk.Label(msg_wrap, text=lang.t("log.label"), bg=th["BG"],
                 fg=th["TEXT"], font=f, anchor="w"
                 ).pack(side="left", padx=(0, 2))
        self.msg_entry = tk.Entry(msg_wrap, textvariable=self.msg_var,
                                  state="readonly", relief="sunken", bd=2,
                                  font=f, bg=th["ENTRY_BG"], fg=th["TEXT"],
                                  readonlybackground=th["ENTRY_BG"], width=24)
        self.msg_entry.pack(side="left", fill="x", expand=True)

        self.draw_btn = tk.Button(right, text=lang.t("mode.edit"), width=30,
                                  height=2, bg=th["BTN_BG"], fg=th["TEXT"],
                                  activebackground=th["BTN_ACTIVE_BG"],
                                  activeforeground=th["TEXT"],
                                  relief="raised", bd=3, font=fb)
        self.draw_btn.pack(side="top", pady=(0, 4), fill="x")

        self.erase_btn = tk.Button(right, text=lang.t("mode.eraser"), width=30,
                                   height=1, bg=th["BTN_BG"], fg=th["TEXT"],
                                   activebackground=th["BTN_ACTIVE_BG"],
                                   activeforeground=th["TEXT"],
                                   relief="raised", bd=3, font=fb)
        self.erase_btn.pack(side="top", pady=(0, 4), fill="x")

        ur = tk.Frame(right, bg=th["BG"])
        ur.pack(side="top", fill="x", pady=(0, 8))
        self.undo_btn = tk.Button(ur, text=lang.t("mode.undo"),
                                  bg=th["BTN_BG"], fg=th["TEXT"],
                                  activebackground=th["BTN_ACTIVE_BG"],
                                  activeforeground=th["TEXT"],
                                  relief="raised", bd=2, font=f)
        self.undo_btn.pack(side="left", expand=True, fill="x", padx=(0, 2))
        self.redo_btn = tk.Button(ur, text=lang.t("mode.redo"),
                                  bg=th["BTN_BG"], fg=th["TEXT"],
                                  activebackground=th["BTN_ACTIVE_BG"],
                                  activeforeground=th["TEXT"],
                                  relief="raised", bd=2, font=f)
        self.redo_btn.pack(side="left", expand=True, fill="x", padx=(2, 0))

        view_opts = tk.LabelFrame(right, text=lang.t("view_opts.frame"),
                                  bg=th["BG"], fg=th["TEXT"], font=fb,
                                  bd=2, relief="groove")
        view_opts.pack(side="top", fill="x", pady=(0, 8))

        self.grid_check = tk.Checkbutton(view_opts,
                                         text=lang.t("view_opts.grid"),
                                         variable=self.grid_var, bg=th["BG"],
                                         fg=th["TEXT"],
                                         selectcolor=th["ENTRY_BG"],
                                         activebackground=th["BG"],
                                         activeforeground=th["TEXT"],
                                         font=f)
        self.grid_check.pack(anchor="w", padx=6, pady=(4, 0))

        self.composite_check = tk.Checkbutton(
            view_opts, text=lang.t("view_opts.composite"),
            variable=self.composite_var, bg=th["BG"], fg=th["TEXT"],
            selectcolor=th["ENTRY_BG"], activebackground=th["BG"],
            activeforeground=th["TEXT"], font=f)
        self.composite_check.pack(anchor="w", padx=6, pady=(0, 4))

        project = tk.LabelFrame(right, text=lang.t("project.frame"),
                                bg=th["BG"], fg=th["TEXT"], font=fb,
                                bd=2, relief="groove")
        project.pack(side="top", fill="x", pady=(0, 8))

        r = tk.Frame(project, bg=th["BG"])
        r.pack(fill="x", padx=6, pady=(6, 2))
        tk.Label(r, text=lang.t("project.json"), bg=th["BG"], fg=th["TEXT"],
                 font=f, width=5, anchor="w").pack(side="left")
        self.bp_name_entry = tk.Entry(r, width=10, relief="sunken", bd=2,
                                      font=f, bg=th["ENTRY_BG"], fg=th["TEXT"],
                                      insertbackground=th["TEXT"])
        self.bp_name_entry.pack(side="left", padx=2, fill="x", expand=True)
        self.bp_save_btn = tk.Button(r, text=lang.t("project.save"),
                                     bg=th["BTN_BG"], fg=th["TEXT"],
                                     activebackground=th["BTN_ACTIVE_BG"],
                                     activeforeground=th["TEXT"],
                                     relief="raised", bd=2, font=f, width=9)
        self.bp_save_btn.pack(side="left")

        r = tk.Frame(project, bg=th["BG"])
        r.pack(fill="x", padx=6, pady=(0, 4))
        tk.Label(r, text="", bg=th["BG"], font=f, width=5).pack(side="left")
        self.bp_combo = ttk.Combobox(r, state="readonly", width=8, font=f)
        self.bp_combo.pack(side="left", padx=2, fill="x", expand=True)
        self.bp_load_btn = tk.Button(r, text=lang.t("project.load"),
                                     bg=th["BTN_BG"], fg=th["TEXT"],
                                     activebackground=th["BTN_ACTIVE_BG"],
                                     activeforeground=th["TEXT"],
                                     relief="raised", bd=2, font=f, width=9)
        self.bp_load_btn.pack(side="left", padx=(0, 2))
        self.bp_del_btn = tk.Button(r, text=lang.t("project.delete"),
                                    bg=th["BTN_BG"], fg=th["TEXT"],
                                    activebackground=th["BTN_ACTIVE_BG"],
                                    activeforeground=th["TEXT"],
                                    relief="raised", bd=2, font=f, width=9)
        self.bp_del_btn.pack(side="left")

        r = tk.Frame(project, bg=th["BG"])
        r.pack(fill="x", padx=6, pady=(4, 2))
        tk.Label(r, text=lang.t("project.png"), bg=th["BG"], fg=th["TEXT"],
                 font=f, width=5, anchor="w").pack(side="left")
        self.ss_name_entry = tk.Entry(r, width=10, relief="sunken", bd=2,
                                      font=f, bg=th["ENTRY_BG"], fg=th["TEXT"],
                                      insertbackground=th["TEXT"])
        self.ss_name_entry.pack(side="left", padx=2, fill="x", expand=True)
        self.ss_save_btn = tk.Button(r, text=lang.t("project.save"),
                                     bg=th["BTN_BG"], fg=th["TEXT"],
                                     activebackground=th["BTN_ACTIVE_BG"],
                                     activeforeground=th["TEXT"],
                                     relief="raised", bd=2, font=f, width=9)
        self.ss_save_btn.pack(side="left")

        r = tk.Frame(project, bg=th["BG"])
        r.pack(fill="x", padx=6, pady=(0, 6))
        tk.Label(r, text="", bg=th["BG"], font=f, width=5).pack(side="left")
        self.ss_combo = ttk.Combobox(r, state="readonly", width=10, font=f)
        self.ss_combo.pack(side="left", padx=2, fill="x", expand=True)
        self.ss_del_btn = tk.Button(r, text=lang.t("project.delete"),
                                    bg=th["BTN_BG"], fg=th["TEXT"],
                                    activebackground=th["BTN_ACTIVE_BG"],
                                    activeforeground=th["TEXT"],
                                    relief="raised", bd=2, font=f, width=9)
        self.ss_del_btn.pack(side="left")

        layers = tk.LabelFrame(right, text=lang.t("layers.frame"),
                               bg=th["BG"], fg=th["TEXT"], font=fb,
                               bd=2, relief="groove")
        layers.pack(side="top", fill="x", pady=(0, 8))

        row = tk.Frame(layers, bg=th["BG"])
        row.pack(fill="x", padx=6, pady=(6, 4))
        tk.Label(row, text=lang.t("layers.count"), bg=th["BG"], fg=th["TEXT"],
                 font=f).pack(side="left")
        self.count_entry = tk.Entry(row, textvariable=self.count_var, width=4,
                                    justify="center", relief="sunken", bd=2,
                                    font=f, bg=th["ENTRY_BG"], fg=th["TEXT"],
                                    insertbackground=th["TEXT"])
        self.count_entry.pack(side="left", padx=4)
        self.count_ok_btn = tk.Button(row, text=lang.t("layers.ok"), width=4,
                                      bg=th["BTN_BG"], fg=th["TEXT"],
                                      activebackground=th["BTN_ACTIVE_BG"],
                                      activeforeground=th["TEXT"],
                                      relief="raised", bd=2, font=f)
        self.count_ok_btn.pack(side="left")

        row2 = tk.Frame(layers, bg=th["BG"])
        row2.pack(fill="x", padx=6, pady=(0, 4))
        tk.Label(row2, text=lang.t("layers.current"), bg=th["BG"],
                 fg=th["TEXT"], font=f).pack(side="left")
        self.layer_combo = ttk.Combobox(row2, state="readonly", width=18,
                                        font=f)
        self.layer_combo.pack(side="left", padx=4, fill="x", expand=True)

        row3 = tk.Frame(layers, bg=th["BG"])
        row3.pack(fill="x", padx=6, pady=(0, 4))
        self.add_layer_btn = tk.Button(row3, text=lang.t("layers.add"),
                                       bg=th["BTN_BG"], fg=th["TEXT"],
                                       activebackground=th["BTN_ACTIVE_BG"],
                                       activeforeground=th["TEXT"],
                                       relief="raised", bd=2, font=f)
        self.add_layer_btn.pack(side="left", expand=True, fill="x",
                                padx=(0, 2))
        self.rem_layer_btn = tk.Button(row3, text=lang.t("layers.remove"),
                                       bg=th["BTN_BG"], fg=th["TEXT"],
                                       activebackground=th["BTN_ACTIVE_BG"],
                                       activeforeground=th["TEXT"],
                                       relief="raised", bd=2, font=f)
        self.rem_layer_btn.pack(side="left", expand=True, fill="x",
                                padx=(2, 0))

        row4 = tk.Frame(layers, bg=th["BG"])
        row4.pack(fill="x", padx=6, pady=(0, 6))
        self.clear_layer_btn = tk.Button(row4,
                                         text=lang.t("layers.clear_layer"),
                                         bg=th["BTN_BG"], fg=th["TEXT"],
                                         activebackground=th["BTN_ACTIVE_BG"],
                                         activeforeground=th["TEXT"],
                                         relief="raised", bd=2, font=f)
        self.clear_layer_btn.pack(side="left", expand=True, fill="x",
                                  padx=(0, 2))
        self.clear_all_btn = tk.Button(row4, text=lang.t("layers.clear_all"),
                                       bg=th["BTN_BG"], fg=th["TEXT"],
                                       activebackground=th["BTN_ACTIVE_BG"],
                                       activeforeground=th["TEXT"],
                                       relief="raised", bd=2, font=f)
        self.clear_all_btn.pack(side="left", expand=True, fill="x",
                                padx=(2, 0))

        tex = tk.LabelFrame(right, text=lang.t("textures.frame"), bg=th["BG"],
                            fg=th["TEXT"], font=fb, bd=2, relief="groove")
        tex.pack(side="top", fill="x", pady=(0, 8))

        self.load_tex_btn = tk.Button(
            tex, text=lang.t("textures.load_max", MAX_TEXTURES),
            bg=th["BTN_BG"], fg=th["TEXT"],
            activebackground=th["BTN_ACTIVE_BG"],
            activeforeground=th["TEXT"],
            relief="raised", bd=2, font=f)
        self.load_tex_btn.pack(padx=6, pady=6, fill="x")

        self.replace_hotbar_btn = tk.Button(
            tex, text=lang.t("textures.replace_hotbar"),
            bg=th["BTN_BG"], fg=th["TEXT"],
            activebackground=th["BTN_ACTIVE_BG"],
            activeforeground=th["TEXT"],
            relief="raised", bd=2, font=f)
        self.replace_hotbar_btn.pack(padx=6, pady=(0, 6), fill="x")

        view = tk.LabelFrame(right, text=lang.t("view.frame"), bg=th["BG"],
                             fg=th["TEXT"], font=fb, bd=2, relief="groove")
        view.pack(side="top", fill="x")

        self.reset_btn = tk.Button(view, text=lang.t("view.reset"),
                                   bg=th["BTN_BG"], fg=th["TEXT"],
                                   activebackground=th["BTN_ACTIVE_BG"],
                                   activeforeground=th["TEXT"],
                                   relief="raised", bd=2, font=f)
        self.reset_btn.pack(padx=6, pady=6, fill="x")

    def update_block_counts(self, counts, tex_mgr):
        th = self.theme
        f = self._font()
        fb = self._font(True)
        new_items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        new_keys = [k for k, _ in new_items]
        new_key_set = set(new_keys)

        if (self._count_rows is not None
                and new_key_set == set(self._count_rows.keys())):
            for tex_idx, cnt in new_items:
                self._count_rows[tex_idx]['count_label'].config(
                    text=str(cnt))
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
        self._count_rows = {}
        self._count_order = []
        self._count_photos = []

        if not counts:
            tk.Label(self.counts_inner, text=lang.t("counts.empty"),
                     bg=th["EMPTY"], fg=th["TEXT_FAINT"], font=f, anchor="w"
                     ).pack(fill="x", padx=10, pady=10)
            self._update_counts_scroll()
            self.counts_canvas.yview_moveto(0)
            return

        for tex_idx, cnt in new_items:
            photo = tex_mgr.get_count_icon(tex_idx, 24)
            if photo is None:
                continue
            self._count_photos.append(photo)
            row = tk.Frame(self.counts_inner, bg=th["EMPTY"])
            row.pack(fill="x", padx=2, pady=1)
            tk.Label(row, image=photo, bg=th["EMPTY"]).pack(side="left",
                                                             padx=(2, 4))
            count_label = tk.Label(row, text=str(cnt), bg=th["EMPTY"],
                                   fg=th["TEXT_COUNT"], font=fb, width=18,
                                   anchor="e")
            count_label.pack(side="right", padx=(2, 4))
            name = (tex_mgr.names[tex_idx]
                    if tex_idx < len(tex_mgr.names) else "?")
            short = name if len(name) <= 14 else name[:12] + ".."
            tk.Label(row, text=short, bg=th["EMPTY"], fg=th["TEXT"],
                     font=f, anchor="w"
                     ).pack(side="left", fill="x", expand=True)
            self._count_rows[tex_idx] = {'row': row,
                                         'count_label': count_label}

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
        cw = self.counts_canvas.winfo_width()
        ch = self.counts_canvas.winfo_height()
        if cw <= 1 or ch <= 1:
            return
        h = self.counts_inner.winfo_reqheight()
        self.counts_canvas.configure(scrollregion=(0, 0, cw, max(h, ch)))

    def _on_counts_resize(self, e):
        self.counts_canvas.itemconfig(self.counts_inner_id, width=e.width)
        self._update_counts_scroll()

    def _counts_wheel(self, e):
        first, last = self.counts_canvas.yview()
        if first <= 0.0 and last >= 1.0:
            return
        d = getattr(e, "delta", 0)
        n = getattr(e, "num", 0)
        if d > 0 or n == 4:
            self.counts_canvas.yview_scroll(-1, "units")
        elif d < 0 or n == 5:
            self.counts_canvas.yview_scroll(1, "units")

    def _bind_counts_wheel(self, widget):
        widget.bind("<MouseWheel>", self._counts_wheel, add=True)
        widget.bind("<Button-4>", self._counts_wheel, add=True)
        widget.bind("<Button-5>", self._counts_wheel, add=True)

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
                c.create_line(0, 1, HOTBAR_CELL - 1, 1,
                              fill=th["BORDER"], width=2)
                c.create_line(1, 0, 1, HOTBAR_CELL - 1,
                              fill=th["BORDER"], width=2)
                c.create_line(0, HOTBAR_CELL - 2, HOTBAR_CELL - 1,
                              HOTBAR_CELL - 2, fill=th["EMPTY"], width=2)
                c.create_line(HOTBAR_CELL - 2, 0, HOTBAR_CELL - 2,
                              HOTBAR_CELL - 1, fill=th["EMPTY"], width=2)