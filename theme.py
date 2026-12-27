import os, json
import tkinter as tk
from tkinter import ttk

DEFAULT_THEME = {
    "BG": "#c0c0c0", "BTN_BG": "#c0c0c0", "EMPTY": "#ffffff",
    "GRID_LINE": "#c8c8c8", "TEXT": "#000000", "TEXT_MUTED": "#808080",
    "TEXT_FAINT": "#a0a0a0", "TEXT_COUNT": "#303030",
    "BTN_ACTIVE_BG": "#d0d0d0", "ENTRY_BG": "#f0f0f0",
    "BORDER": "#808080", "ACCENT": "#000080",
    "TOOL_ACTIVE_BG": "#000080", "TOOL_ACTIVE_FG": "#ffffff",
    "SELECT_BG": "#c8d8f0",
    "FONT": ["Tahoma", 9], "FONTB": ["Tahoma", 9, "bold"],
}
TUPLE_KEYS = {"FONT", "FONTB"}

PRESETS_DIR = os.path.join("assets", "presets")
os.makedirs(PRESETS_DIR, exist_ok=True)


def list_presets():
    result = []
    if not os.path.isdir(PRESETS_DIR):
        return result
    for fn in sorted(os.listdir(PRESETS_DIR)):
        if not fn.lower().endswith(".json"):
            continue
        try:
            with open(os.path.join(PRESETS_DIR, fn), "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                result.append((data.get("name") or os.path.splitext(fn)[0], data, fn))
        except Exception:
            continue
    return result


def load_preset_dict(data):
    merged = dict(DEFAULT_THEME)
    for k, v in data.items():
        if k in DEFAULT_THEME and k != "name":
            merged[k] = tuple(v) if k in TUPLE_KEYS and isinstance(v, list) else v
    return merged


def apply_style(root, td):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    bg, btn_bg, btn_active = td["BG"], td["BTN_BG"], td["BTN_ACTIVE_BG"]
    entry_bg, empty, sel_bg = td["ENTRY_BG"], td["EMPTY"], td["SELECT_BG"]
    text, border, font = td["TEXT"], td["BORDER"], td["FONT"]

    style.configure("TCombobox",
                    fieldbackground=entry_bg, background=btn_bg,
                    foreground=text, arrowcolor=text,
                    selectbackground=sel_bg, selectforeground=text,
                    bordercolor=border, lightcolor=btn_bg, darkcolor=btn_bg,
                    font=font)
    style.map("TCombobox",
              fieldbackground=[("readonly", entry_bg), ("disabled", bg)],
              foreground=[("readonly", text), ("disabled", td["TEXT_MUTED"])],
              selectbackground=[("readonly", sel_bg)],
              selectforeground=[("readonly", text)],
              background=[("active", btn_active)])

    style.configure("Vertical.TScrollbar",
                    background=btn_bg, troughcolor=bg, bordercolor=border,
                    arrowcolor=text, darkcolor=btn_bg, lightcolor=btn_bg)
    style.map("Vertical.TScrollbar", background=[("active", btn_active)])

    base = {"background": bg, "foreground": text}
    opts = {
        "*": {"Background": bg, "Foreground": text, "Font": font},
        "*Toplevel": {"background": bg},
        "*Frame": {**base, "highlightBackground": bg},
        "*Labelframe": {**base, "highlightBackground": bg},
        "*Label": base,
        "*Canvas": {"background": empty, "highlightBackground": bg},
        "*Button": {**base, "activeBackground": btn_active,
                    "activeForeground": text, "highlightBackground": btn_bg},
        "*Checkbutton": {**base, "activeBackground": bg,
                         "activeForeground": text, "selectColor": entry_bg,
                         "highlightBackground": bg},
        "*Entry": {**base, "insertBackground": text,
                   "readonlyBackground": entry_bg, "highlightBackground": border},
        "*TCombobox*Listbox": {"background": entry_bg, "foreground": text,
                               "selectBackground": sel_bg,
                               "selectForeground": text, "font": font},
    }
    for prefix, attrs in opts.items():
        for attr, val in attrs.items():
            if prefix == "*":
                root.option_add(f"*{attr}", val)
            else:
                root.option_add(f"*{prefix[1:]}.{attr}", val)