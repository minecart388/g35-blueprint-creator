import os
import json
import tkinter as tk
from tkinter import ttk

DEFAULT_THEME = {
    "BG": "#c0c0c0",
    "BTN_BG": "#c0c0c0",
    "EMPTY": "#ffffff",
    "GRID_LINE": "#c8c8c8",
    "TEXT": "#000000",
    "TEXT_MUTED": "#808080",
    "TEXT_FAINT": "#a0a0a0",
    "TEXT_COUNT": "#303030",
    "BTN_ACTIVE_BG": "#d0d0d0",
    "ENTRY_BG": "#f0f0f0",
    "BORDER": "#808080",
    "ACCENT": "#000080",
    "TOOL_ACTIVE_BG": "#000080",
    "TOOL_ACTIVE_FG": "#ffffff",
    "SELECT_BG": "#c8d8f0",
    "FONT": ["Tahoma", 9],
    "FONTB": ["Tahoma", 9, "bold"]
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
            with open(os.path.join(PRESETS_DIR, fn), "r",
                      encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                continue
            name = data.get("name") or os.path.splitext(fn)[0]
            result.append((name, data, fn))
        except Exception:
            continue
    return result


def load_preset_dict(data):
    merged = dict(DEFAULT_THEME)
    for k, v in data.items():
        if k == "name":
            continue
        if k not in DEFAULT_THEME:
            continue
        if k in TUPLE_KEYS and isinstance(v, list):
            v = tuple(v)
        merged[k] = v
    return merged


def apply_style(root, td):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    bg = td["BG"]
    btn_bg = td["BTN_BG"]
    btn_active = td["BTN_ACTIVE_BG"]
    entry_bg = td["ENTRY_BG"]
    text = td["TEXT"]
    text_muted = td["TEXT_MUTED"]
    text_faint = td["TEXT_FAINT"]
    text_count = td["TEXT_COUNT"]
    border = td["BORDER"]
    sel_bg = td["SELECT_BG"]
    empty = td["EMPTY"]
    font = td["FONT"]

    style.configure("TCombobox",
                    fieldbackground=entry_bg,
                    background=btn_bg,
                    foreground=text,
                    arrowcolor=text,
                    selectbackground=sel_bg,
                    selectforeground=text,
                    bordercolor=border,
                    lightcolor=btn_bg,
                    darkcolor=btn_bg,
                    font=font)
    style.map("TCombobox",
              fieldbackground=[("readonly", entry_bg), ("disabled", bg)],
              foreground=[("readonly", text), ("disabled", text_muted)],
              selectbackground=[("readonly", sel_bg)],
              selectforeground=[("readonly", text)],
              background=[("active", btn_active)])

    style.configure("Vertical.TScrollbar",
                    background=btn_bg,
                    troughcolor=bg,
                    bordercolor=border,
                    arrowcolor=text,
                    darkcolor=btn_bg,
                    lightcolor=btn_bg)
    style.map("Vertical.TScrollbar",
              background=[("active", btn_active)])

    root.option_add("*Background", bg)
    root.option_add("*Foreground", text)
    root.option_add("*Font", font)

    root.option_add("*Frame.background", bg)
    root.option_add("*Frame.highlightBackground", bg)
    root.option_add("*Labelframe.background", bg)
    root.option_add("*Labelframe.foreground", text)
    root.option_add("*Labelframe.highlightBackground", bg)

    root.option_add("*Label.background", bg)
    root.option_add("*Label.foreground", text)

    root.option_add("*Button.background", btn_bg)
    root.option_add("*Button.foreground", text)
    root.option_add("*Button.activeBackground", btn_active)
    root.option_add("*Button.activeForeground", text)
    root.option_add("*Button.highlightBackground", btn_bg)

    root.option_add("*Checkbutton.background", bg)
    root.option_add("*Checkbutton.foreground", text)
    root.option_add("*Checkbutton.activeBackground", bg)
    root.option_add("*Checkbutton.activeForeground", text)
    root.option_add("*Checkbutton.selectColor", entry_bg)
    root.option_add("*Checkbutton.highlightBackground", bg)

    root.option_add("*Entry.background", entry_bg)
    root.option_add("*Entry.foreground", text)
    root.option_add("*Entry.insertBackground", text)
    root.option_add("*Entry.readonlyBackground", entry_bg)
    root.option_add("*Entry.highlightBackground", border)

    root.option_add("*Canvas.background", empty)
    root.option_add("*Canvas.highlightBackground", bg)
    root.option_add("*Toplevel.background", bg)

    root.option_add("*TCombobox*Listbox.background", entry_bg)
    root.option_add("*TCombobox*Listbox.foreground", text)
    root.option_add("*TCombobox*Listbox.selectBackground", sel_bg)
    root.option_add("*TCombobox*Listbox.selectForeground", text)
    root.option_add("*TCombobox*Listbox.font", font)