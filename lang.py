import os
import json
import config

LANG_DIR = os.path.join(config.ASSETS_DIR, "lang")
os.makedirs(LANG_DIR, exist_ok=True)

_current = "en"
_strings = {}


def available():
    names = []
    if os.path.isdir(LANG_DIR):
        for fn in sorted(os.listdir(LANG_DIR)):
            if fn.lower().endswith(".json"):
                names.append(os.path.splitext(fn)[0])
    if "en" not in names:
        names.insert(0, "en")
    return names


def load(code):
    global _current, _strings
    path = os.path.join(LANG_DIR, code + ".json")
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                _strings = json.load(f)
            _current = code
            return True
        except Exception:
            pass
    _strings = {}
    _current = "en"
    return False


def current():
    return _current


def t(key, *args):
    s = _strings.get(key, key)
    if args:
        try:
            return s % args
        except Exception:
            return s
    return s