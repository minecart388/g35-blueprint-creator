import os

GRID = 100
MAX_MAP_DIM = 1024
CELL = 30
MAX_LAYERS = 383
MAX_TEXTURES = 250
HOTBAR_SLOTS = 12
HOTBAR_CELL = 48
MIN_CELL_PX = 2.0
MAX_CELL_PX = 96.0
ZOOM_STEP = 1.2
UNDO_LIMIT = 30

SAVE_DIR = "saves"
ASSETS_DIR = "assets"
TEXTURES_DIR = os.path.join(ASSETS_DIR, "textures", "canvas")
BLUEPRINT_DIR = os.path.join(SAVE_DIR, "blueprints")
SCREENSHOT_DIR = os.path.join(SAVE_DIR, "screenshots")

for _d in (BLUEPRINT_DIR, SCREENSHOT_DIR, TEXTURES_DIR):
    os.makedirs(_d, exist_ok=True)

def bresenham(x0, y0, x1, y1):
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx - dy
    while True:
        yield (x0, y0)
        if x0 == x1 and y0 == y1:
            return
        e2 = err * 2
        if e2 > -dy:
            err -= dy; x0 += sx
        if e2 < dx:
            err += dx; y0 += sy