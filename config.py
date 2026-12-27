import os

GRID = 100
CELL = 30
MAX_LAYERS = 383
MAX_TEXTURES = 250
HOTBAR_SLOTS = 9
HOTBAR_CELL = 48
MIN_SCALE = 0.4
MAX_SCALE = 4.0
ZOOM_STEP = 1.2
UNDO_LIMIT = 30

SAVE_DIR = "saves"
ASSETS_DIR = "assets"
TEXTURES_DIR = os.path.join(ASSETS_DIR, "textures", "canvas")
BLUEPRINT_DIR = os.path.join(SAVE_DIR, "blueprints")
SCREENSHOT_DIR = os.path.join(SAVE_DIR, "screenshots")

os.makedirs(BLUEPRINT_DIR, exist_ok=True)
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
os.makedirs(TEXTURES_DIR, exist_ok=True)


def bresenham(x0, y0, x1, y1):
    pts = []
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy
    return pts