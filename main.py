#!/usr/bin/env python3
"""Build the 4 December 2026 world-news image.

Reads stories.py from this directory and renders a 1024x1024 PNG with
36 verified news stories from 4 December 2026 (UTC): masthead, headline
numbers, 3 headliners, 10 briefs, a world map with 36 numbered pins,
a UTC timeline, the remaining 23 stories as a list, a DATE CHECK box
and a footer statement.

Output: $MAKEFUN_OUTPUT_DIR/entry.png (default /output).
Optional positional argument overrides the output directory (for tests).

The grading sandbox is bare Python 3.13 with no Pillow and no system
fonts, so Pillow and fonts are vendored in this repo: vendor/pillow.whl
and fonts/. The loader below prefers the vendored wheel and falls back
to a system Pillow only if the wheel cannot be imported. Rendering is
deterministic: no clock, no randomness, fixed layout, fixed fonts.
"""

import hashlib
import importlib.util
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = 1024
H = 1024
MARGIN = 18

# --------------------------------------------------------------------------
# Pillow bootstrap: vendored wheel first, system Pillow as fallback.
# --------------------------------------------------------------------------


def _ensure_pil():
    """Return (Image, ImageDraw, ImageFont), preferring the vendored wheel."""
    wheel = HERE / "vendor" / "pillow.whl"
    if wheel.is_file():
        tmp = None
        try:
            tmp = tempfile.mkdtemp(prefix="pillow-wheel-")
            with zipfile.ZipFile(wheel) as zf:
                zf.extractall(tmp)
            sys.path.insert(0, tmp)
            import PIL  # noqa: F401  (must succeed before we trust the wheel)
            from PIL import Image, ImageDraw, ImageFont

            _ensure_pil.wheel_tmp = tmp
            return Image, ImageDraw, ImageFont
        except Exception:
            # The wheel failed (e.g. cp313 wheel on a cp312 interpreter):
            # drop it and fall back to a system Pillow.
            for mod in [m for m in list(sys.modules) if m == "PIL" or m.startswith("PIL.")]:
                sys.modules.pop(mod, None)
            if tmp is not None:
                if tmp in sys.path:
                    sys.path.remove(tmp)
                shutil.rmtree(tmp, ignore_errors=True)
    from PIL import Image, ImageDraw, ImageFont

    return Image, ImageDraw, ImageFont


Image, ImageDraw, ImageFont = _ensure_pil()

# --------------------------------------------------------------------------
# Fonts: vendored first, system DejaVu second, Pillow default last.
# --------------------------------------------------------------------------

_FONT_PATHS = {
    "serif_bold": [
        HERE / "fonts" / "dejavu" / "DejaVuSerif-Bold.ttf",
        HERE / "fonts" / "liberation" / "LiberationSerif-Bold.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"),
    ],
    "serif": [
        HERE / "fonts" / "dejavu" / "DejaVuSerif.ttf",
        HERE / "fonts" / "liberation" / "LiberationSerif-Regular.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
    ],
    "sans_bold": [
        HERE / "fonts" / "liberation" / "LiberationSans-Bold.ttf",
        HERE / "fonts" / "dejavu" / "DejaVuSerif-Bold.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ],
    "sans": [
        HERE / "fonts" / "liberation" / "LiberationSans-Regular.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ],
    "sans_italic": [
        HERE / "fonts" / "liberation" / "LiberationSans-Italic.ttf",
        HERE / "fonts" / "liberation" / "LiberationSans-Regular.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
    ],
}


def _font(kind, size):
    for path in _FONT_PATHS[kind]:
        try:
            if path.is_file():
                return ImageFont.truetype(str(path), size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def F(kind, size):
    return _font(kind, size)


# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------

PAPER = (247, 243, 234)
INK = (26, 26, 26)
MUTED = (110, 105, 95)
CARD = (255, 255, 255)
BORDER = (220, 214, 200)
RULE = (176, 58, 46)
OCEAN = (233, 238, 240)
LAND = (206, 199, 181)
GRAT = (214, 222, 224)
WHITE = (255, 255, 255)
CREAM = (247, 243, 234)

# Headliner band colours (dark, one per headliner).
BANDS = [(140, 40, 35), (30, 60, 110), (90, 50, 110)]

# --------------------------------------------------------------------------
# Text measurement: three Pillow/FreeType measures, take the widest.
# Every string drawn goes through Texter.text, which enforces at least
# 5% slack against its allotted width.
# --------------------------------------------------------------------------


class Texter:
    def __init__(self, draw):
        self.draw = draw

    def width(self, text, font):
        if not text:
            return 0
        bb = font.getbbox(text)
        w1 = bb[2] - bb[0]
        tb = self.draw.textbbox((0, 0), text, font=font)
        w2 = tb[2] - tb[0]
        w3 = font.getlength(text)
        return max(w1, w2, w3)

    def wrap(self, text, font, max_w):
        """Greedy word wrap; every returned line fits max_w with slack."""
        words = text.split()
        lines = []
        cur = ""
        for word in words:
            trial = (cur + " " + word).strip()
            if self.width(trial, font) <= 0.95 * max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    def text(self, xy, s, font, fill, max_w=None, where=""):
        if max_w is not None:
            w = self.width(s, font)
            if w > 0.95 * max_w:
                raise AssertionError(
                    "text overflow in %s: %r is %.1fpx, allotted %.1fpx"
                    % (where, s, w, max_w)
                )
        self.draw.text(xy, s, font=font, fill=fill)

    def block(self, xy, lines, font, fill, leading, max_w, where=""):
        x, y = xy
        for line in lines:
            self.text((x, y), line, font, fill, max_w=max_w, where=where)
            y += leading
        return y


# --------------------------------------------------------------------------
# World map outlines (rough lon/lat polygons, equirectangular).
# --------------------------------------------------------------------------

NORTH_AMERICA = [
    (-168, 66), (-158, 58), (-148, 60), (-138, 59), (-130, 54), (-125, 48),
    (-124, 40), (-120, 34), (-112, 29), (-108, 24), (-104, 20), (-98, 17),
    (-94, 17), (-90, 14), (-86, 12), (-83, 9), (-80, 8), (-78, 9),
    (-81, 13), (-84, 16), (-86, 20), (-90, 21), (-91, 19), (-95, 19),
    (-97, 24), (-96, 28), (-92, 30), (-88, 30), (-84, 30), (-81, 26),
    (-80, 32), (-76, 35), (-74, 39), (-70, 42), (-67, 44), (-61, 46),
    (-55, 51), (-60, 55), (-64, 58), (-68, 58), (-72, 61), (-78, 62),
    (-84, 66), (-90, 66), (-94, 68), (-100, 68), (-110, 68), (-120, 69),
    (-130, 70), (-140, 70), (-150, 71), (-158, 71), (-165, 68),
]

GREENLAND = [
    (-56, 64), (-50, 61), (-43, 60), (-40, 63), (-32, 68), (-24, 70),
    (-20, 73), (-23, 76), (-30, 77), (-40, 77), (-52, 76), (-58, 74),
    (-58, 68),
]

SOUTH_AMERICA = [
    (-79, 9), (-77, 5), (-80, -2), (-81, -6), (-77, -12), (-72, -18),
    (-70, -22), (-70, -30), (-72, -37), (-73, -44), (-74, -50), (-70, -54),
    (-66, -55), (-65, -49), (-62, -43), (-58, -38), (-57, -34), (-52, -32),
    (-48, -27), (-42, -23), (-39, -18), (-36, -9), (-35, -6), (-39, -3),
    (-43, -2), (-48, 0), (-52, 4), (-56, 6), (-60, 8), (-64, 10),
    (-68, 11), (-72, 12), (-76, 10),
]

AFRICA = [
    (-6, 35), (-10, 31), (-15, 27), (-17, 21), (-17, 15), (-15, 11),
    (-12, 8), (-8, 5), (-4, 5), (0, 6), (6, 4), (9, 4), (12, 0),
    (12, -5), (13, -10), (12, -16), (13, -21), (15, -27), (17, -31),
    (20, -35), (26, -34), (31, -29), (34, -26), (35, -22), (38, -18),
    (40, -14), (40, -10), (42, -5), (46, -1), (51, 2), (51, 9), (48, 11),
    (44, 11), (41, 13), (39, 17), (37, 21), (35, 25), (33, 29), (31, 31),
    (27, 31), (22, 32), (17, 32), (12, 33), (10, 36), (5, 37), (0, 36),
]

EURASIA = [
    (-10, 36), (-9, 43), (-2, 44), (-1, 46), (-4, 48), (-2, 49), (0, 51),
    (3, 53), (7, 54), (8, 57), (10, 59), (6, 60), (6, 62), (11, 64),
    (15, 67), (20, 69), (25, 71), (30, 70), (35, 68), (42, 68), (48, 68),
    (55, 68), (62, 69), (68, 70), (74, 72), (80, 73), (86, 74), (92, 75),
    (98, 76), (104, 77), (110, 74), (116, 73), (122, 72), (128, 71),
    (134, 71), (140, 72), (146, 72), (152, 70), (158, 69), (162, 66),
    (160, 62), (156, 56), (152, 59), (146, 59), (142, 54), (140, 48),
    (138, 44), (134, 43), (131, 42), (128, 38), (126, 36), (122, 32),
    (120, 28), (117, 24), (113, 22), (109, 20), (106, 17), (104, 10),
    (103, 7), (101, 5), (100, 8), (98, 11), (96, 15), (93, 17), (91, 21),
    (89, 22), (86, 20), (83, 17), (80, 13), (78, 8), (76, 10), (74, 14),
    (72, 18), (70, 20), (68, 22), (66, 25), (62, 25), (58, 25), (56, 26),
    (54, 26), (52, 27), (50, 29), (48, 30), (44, 30), (40, 31), (36, 36),
    (32, 36), (27, 37), (23, 36), (19, 40), (15, 40), (12, 42), (8, 39),
    (3, 38), (-1, 36), (-6, 36),
]

ARABIA = [
    (36, 29), (38, 27), (40, 24), (42, 20), (43, 16), (44, 13), (45, 12),
    (48, 13), (51, 14), (54, 16), (57, 18), (59, 21), (59, 23), (57, 25),
    (55, 26), (52, 27), (50, 29), (48, 29), (46, 28), (44, 28), (42, 28),
    (40, 28), (38, 28),
]

AUSTRALIA = [
    (113, -22), (114, -30), (115, -33), (118, -35), (124, -33), (129, -32),
    (132, -32), (135, -35), (138, -35), (140, -38), (145, -38), (150, -37),
    (153, -32), (153, -27), (151, -24), (148, -20), (146, -19), (143, -15),
    (142, -11), (140, -17), (138, -17), (136, -15), (135, -12), (132, -11),
    (130, -13), (127, -14), (124, -15), (121, -17), (118, -20), (115, -21),
]

SUMATRA = [
    (95, 5), (97, 3), (100, 0), (102, -2), (104, -4), (106, -6),
    (104, -5), (102, -3), (100, 0), (98, 3),
]

BORNEO = [
    (109, 1), (111, 2), (113, 4), (116, 6), (118, 2), (117, -2),
    (114, -3), (111, -3), (109, -1),
]

JAVA = [
    (105, -6), (108, -7), (111, -7), (114, -8), (114, -9), (110, -8),
    (106, -7),
]

NEW_GUINEA = [
    (131, -1), (135, -2), (138, -3), (141, -3), (143, -5), (146, -6),
    (148, -8), (146, -8), (143, -7), (140, -6), (137, -4), (134, -3),
]

JAPAN = [
    (130, 31), (132, 33), (134, 34), (136, 35), (138, 35), (140, 36),
    (141, 39), (141, 42), (142, 44), (140, 43), (139, 40), (137, 37),
    (135, 35), (133, 34), (131, 32),
]

UK = [
    (-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51),
    (-3, 50),
]

MADAGASCAR = [
    (44, -16), (47, -15), (50, -16), (49, -20), (46, -24), (44, -25),
    (43, -21),
]

NEW_ZEALAND = [
    (167, -45), (169, -43), (171, -41), (173, -39), (175, -38), (177, -38),
    (175, -40), (173, -41), (171, -43), (169, -45), (167, -46),
]

LAND_POLYS = [
    NORTH_AMERICA, GREENLAND, SOUTH_AMERICA, AFRICA, EURASIA, ARABIA,
    AUSTRALIA, SUMATRA, BORNEO, JAVA, NEW_GUINEA, JAPAN, UK, MADAGASCAR,
    NEW_ZEALAND,
]


def load_stories():
    spec = importlib.util.spec_from_file_location("stories_1204", HERE / "stories.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------
# Drawing helpers
# --------------------------------------------------------------------------


def _chip(draw, tx, x, y, w, h, text, font, fill, fg):
    """Small rounded tag; text must fit with slack."""
    draw.rounded_rectangle([x, y, x + w, y + h], radius=3, fill=fill)
    tw = tx.width(text, font)
    tx.text((x + (w - tw) / 2, y + (h - font.size) / 2 - 1), text, font,
            fg, max_w=w - 4, where="chip")


def draw_masthead(draw, tx):
    tx.text((MARGIN, 12), "THE WORLD IN ONE IMAGE", F("serif_bold", 40),
            INK, max_w=760, where="masthead title")
    tx.text((MARGIN, 60), "FRIDAY \u00b7 4 DECEMBER 2026 \u00b7 ALL TIMES UTC",
            F("sans_bold", 12), RULE, max_w=600, where="masthead dateline")
    count = "36 STORIES"
    cw = tx.width(count, F("sans_bold", 15))
    tx.text((W - MARGIN - cw, 16), count, F("sans_bold", 15), INK,
            max_w=200, where="masthead count")
    # right-aligned second line under the count
    label = "ONE DAY \u00b7 ONE IMAGE"
    w = tx.width(label, F("sans", 11))
    tx.text((W - MARGIN - w, 38), label, F("sans", 11), MUTED,
            max_w=200, where="masthead tagline")
    draw.line([(MARGIN, 88), (W - MARGIN, 88)], fill=INK, width=2)
    draw.line([(MARGIN, 92), (W - MARGIN, 92)], fill=RULE, width=1)


def draw_numbers(draw, tx, numbers):
    y0, y1 = 100, 138
    x = MARGIN
    for big, small in numbers:
        draw.rectangle([x, y0, x + 159, y1], outline=BORDER, fill=CARD)
        tx.text((x + 8, y0 + 4), big, F("sans_bold", 19), INK,
                max_w=143, where="number big")
        tx.text((x + 8, y0 + 25), small, F("sans", 9), MUTED,
                max_w=143, where="number small")
        x += 165


def _arrow_up(draw, x, y, s, color):
    # A rising polyline arrow inside a sxs box at (x, y).
    pts = [(x, y + s * 0.75), (x + s * 0.35, y + s * 0.55),
           (x + s * 0.55, y + s * 0.65), (x + s * 0.95, y + s * 0.15)]
    draw.line(pts, fill=color, width=3, joint="curve")
    hx, hy = pts[-1]
    draw.line([(hx, hy), (hx - 8, hy + 1)], fill=color, width=3)
    draw.line([(hx, hy), (hx - 1, hy + 8)], fill=color, width=3)


def _arrow_down(draw, x, y, s, color):
    pts = [(x, y + s * 0.2), (x + s * 0.35, y + s * 0.4),
           (x + s * 0.55, y + s * 0.3), (x + s * 0.95, y + s * 0.8)]
    draw.line(pts, fill=color, width=3, joint="curve")
    hx, hy = pts[-1]
    draw.line([(hx, hy), (hx - 8, hy - 1)], fill=color, width=3)
    draw.line([(hx, hy), (hx - 1, hy - 8)], fill=color, width=3)


def _scales(draw, cx, cy, s, color):
    # Simple scales of justice centred at (cx, cy), size s.
    draw.line([(cx, cy - s * 0.45), (cx, cy + s * 0.45)], fill=color, width=3)
    draw.line([(cx - s * 0.45, cy - s * 0.3), (cx + s * 0.45, cy - s * 0.3)],
              fill=color, width=3)
    draw.line([(cx, cy - s * 0.45), (cx, cy - s * 0.58)], fill=color, width=3)
    draw.ellipse([cx - 4, cy - s * 0.62, cx + 4, cy - s * 0.54], fill=color)
    for sx in (cx - s * 0.45, cx + s * 0.45):
        draw.line([(sx, cy - s * 0.3), (sx, cy - s * 0.08)], fill=color, width=2)
        draw.polygon([(sx - s * 0.2, cy - s * 0.08), (sx + s * 0.2, cy - s * 0.08),
                      (sx, cy + s * 0.18)], fill=color)
    draw.line([(cx - s * 0.35, cy + s * 0.45), (cx + s * 0.35, cy + s * 0.45)],
              fill=color, width=3)


def draw_headliner_band(draw, tx, x, y, w, h, story, idx):
    band = BANDS[idx % len(BANDS)]
    draw.rectangle([x, y, x + w, y + h], fill=band)
    if story["n"] == 1:
        # Big "50" with a rising arrow: the surprise hike.
        tx.text((x + 14, y + 6), "50", F("serif_bold", 44), CREAM,
                max_w=120, where="band 50")
        tx.text((x + 96, y + 38), "bp HIKE", F("sans_bold", 13), CREAM,
                max_w=80, where="band bp")
        _arrow_up(draw, x + w - 130, y + 8, 46, CREAM)
        tx.text((x + w - 128, y + 40), "6.00%", F("sans_bold", 12), CREAM,
                max_w=110, where="band rate")
    elif story["n"] == 5:
        # A coin with a falling arrow: bitcoin's slide.
        cx, cy, r = x + 46, y + h // 2, 24
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(212, 175, 55),
                     outline=CREAM, width=2)
        tx.text((cx - 8, cy - 13), "B", F("serif_bold", 24), (60, 40, 10),
                max_w=24, where="band coin")
        _arrow_down(draw, x + 92, y + 10, 42, (255, 120, 110))
        tx.text((x + 150, y + 18), "$52,358", F("sans_bold", 20), CREAM,
                max_w=160, where="band btc")
        tx.text((x + 150, y + 42), "2-YEAR LOW", F("sans_bold", 10), CREAM,
                max_w=160, where="band low")
    else:
        # Scales of justice: the impeachment trial.
        _scales(draw, x + 52, y + h // 2 + 2, 40, CREAM)
        tx.text((x + 100, y + 14), "ON THE", F("sans_bold", 13), CREAM,
                max_w=200, where="band on")
        tx.text((x + 100, y + 32), "STAND", F("serif_bold", 24), CREAM,
                max_w=200, where="band stand")


def draw_headliners(draw, tx, stories):
    heads = [s for s in stories if s["kind"] == "headline"]
    y0, y1 = 146, 320
    xs = [MARGIN, 350, 682]
    for idx, st in enumerate(heads):
        x = xs[idx]
        w = 324
        draw.rectangle([x, y0, x + w, y1], outline=BORDER, fill=CARD)
        draw_headliner_band(draw, tx, x, y0, w, 62, st, idx)
        region = st["region"]
        color = stories_region_color(st)
        _chip(draw, tx, x + 10, y0 + 70, 78, 16, region.upper(),
              F("sans_bold", 8), color, WHITE)
        src = st["source"]
        sw = tx.width(src, F("sans_italic", 9))
        tx.text((x + w - 10 - sw, y0 + 72), src, F("sans_italic", 9), MUTED,
                max_w=120, where="headliner source")
        title_lines = tx.wrap(st["title"], F("serif_bold", 16), w - 20)
        ty = y0 + 94
        for line in title_lines[:2]:
            tx.text((x + 10, ty), line, F("serif_bold", 16), INK,
                    max_w=w - 20, where="headliner title")
            ty += 19
        sum_lines = tx.wrap(st["summary"], F("sans", 10), w - 20)
        sy = ty + 4
        for line in sum_lines[:3]:
            tx.text((x + 10, sy), line, F("sans", 10), INK,
                    max_w=w - 20, where="headliner summary")
            sy += 13


def stories_region_color(story):
    # REGION_COLORS is set in main() from the loaded stories module.
    return REGION_COLORS[story["region"]]


def draw_briefs(draw, tx, stories):
    briefs = [s for s in stories if s["kind"] == "brief"]
    xs = [MARGIN, 217, 416, 615, 814]
    ys = [326, 416]
    for i, st in enumerate(briefs):
        x = xs[i % 5]
        y = ys[i // 5]
        w, h = 192, 86
        color = stories_region_color(st)
        draw.rectangle([x, y, x + w, y + h], outline=BORDER, fill=CARD)
        draw.rectangle([x, y, x + 4, y + h], fill=color)
        # Number chip.
        draw.rounded_rectangle([x + 10, y + 8, x + 32, y + 30], radius=3,
                               fill=color)
        num = str(st["n"])
        nw = tx.width(num, F("sans_bold", 11))
        tx.text((x + 21 - nw / 2, y + 11), num, F("sans_bold", 11), WHITE,
                max_w=20, where="brief number")
        title_lines = tx.wrap(st["title"], F("sans_bold", 10), w - 48)
        ty = y + 8
        for line in title_lines[:2]:
            tx.text((x + 38, ty), line, F("sans_bold", 10), INK,
                    max_w=w - 48, where="brief title")
            ty += 12
        sum_lines = tx.wrap(st["summary"], F("sans", 9), w - 20)
        sy = y + 34
        for line in sum_lines[:3]:
            tx.text((x + 10, sy), line, F("sans", 9), INK,
                    max_w=w - 20, where="brief summary")
            sy += 11
        sw = tx.width(st["source"], F("sans_italic", 8))
        tx.text((x + w - 8 - sw, y + h - 12), st["source"],
                F("sans_italic", 8), MUTED, max_w=100, where="brief source")


# --------------------------------------------------------------------------
# Map
# --------------------------------------------------------------------------

MAP_X0, MAP_X1 = MARGIN, W - MARGIN
MAP_Y0, MAP_Y1 = 522, 698
LAT_TOP, LAT_BOT = 78.0, -58.0


def project(lon, lat):
    x = MAP_X0 + (lon + 180.0) / 360.0 * (MAP_X1 - MAP_X0)
    y = MAP_Y0 + (LAT_TOP - lat) / (LAT_TOP - LAT_BOT) * (MAP_Y1 - MAP_Y0)
    return x, y


def draw_map(draw, tx, stories, region_counts):
    tx.text((MARGIN, 506), "WHERE IT HAPPENED", F("sans_bold", 11), INK,
            max_w=200, where="map label")
    # Region legend on the same row, right side.
    lx = W - MARGIN
    for region in reversed(REGION_ORDER):
        label = "%s %d" % (region, region_counts[region])
        font = F("sans", 8)
        w = tx.width(label, font)
        lx -= w
        tx.text((lx, 508), label, font, MUTED, max_w=120, where="legend")
        lx -= 12
        draw.rectangle([lx, 508, lx + 8, 516], fill=REGION_COLORS[region])
        lx -= 10
    draw.rectangle([MAP_X0, MAP_Y0, MAP_X1, MAP_Y1], fill=OCEAN,
                   outline=BORDER)
    # Graticule every 30 degrees.
    for lon in range(-180, 181, 30):
        x, _ = project(lon, 0)
        draw.line([(x, MAP_Y0), (x, MAP_Y1)], fill=GRAT, width=1)
    for lat in range(-60, 79, 30):
        _, y = project(0, lat)
        draw.line([(MAP_X0, y), (MAP_X1, y)], fill=GRAT, width=1)
    for poly in LAND_POLYS:
        pts = [project(lon, lat) for lon, lat in poly]
        draw.polygon(pts, fill=LAND)
    # Numbered pins, with deterministic de-collision: pins whose true
    # positions land within 16px share a ring around their centroid,
    # with a leader line back to the true spot.
    pts = [(s["n"], s["region"], project(s["lon"], s["lat"])) for s in stories]
    clusters = []
    for n, region, (x, y) in pts:
        placed = False
        for c in clusters:
            if (x - c["cx"]) ** 2 + (y - c["cy"]) ** 2 < 16.0 ** 2:
                c["members"].append((n, region, x, y))
                c["cx"] = sum(m[2] for m in c["members"]) / len(c["members"])
                c["cy"] = sum(m[3] for m in c["members"]) / len(c["members"])
                placed = True
                break
        if not placed:
            clusters.append({"cx": x, "cy": y,
                             "members": [(n, region, x, y)]})
    for c in clusters:
        members = c["members"]
        if len(members) == 1:
            n, region, x, y = members[0]
            _pin(draw, tx, n, region, x, y)
        else:
            import math

            k = len(members)
            for i, (n, region, x, y) in enumerate(members):
                ang = -math.pi / 2 + 2 * math.pi * i / k
                px = c["cx"] + 13 * math.cos(ang)
                py = c["cy"] + 13 * math.sin(ang)
                draw.line([(px, py), (x, y)], fill=MUTED, width=1)
                _pin(draw, tx, n, region, px, py)


def _pin(draw, tx, n, region, x, y):
    r = 7
    draw.ellipse([x - r, y - r, x + r, y + r],
                 fill=REGION_COLORS[region], outline=WHITE, width=1)
    num = str(n)
    font = F("sans_bold", 8)
    nw = tx.width(num, font)
    tx.text((x - nw / 2, y - 5), num, font, WHITE, max_w=13, where="pin")


# --------------------------------------------------------------------------
# Timeline
# --------------------------------------------------------------------------


def _minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def draw_timeline(draw, tx, timeline):
    tx.text((MARGIN, 702), "THE DAY IN UTC", F("sans_bold", 11), INK,
            max_w=200, where="timeline label")
    span = "00:00 \u2014 16:00 UTC"
    sw = tx.width(span, F("sans", 9))
    tx.text((W - MARGIN - sw, 704), span, F("sans", 9), MUTED,
            max_w=150, where="timeline span")
    axis_y = 740
    draw.line([(MAP_X0, axis_y), (MAP_X1, axis_y)], fill=INK, width=2)
    for hour in range(0, 17, 4):
        x = MAP_X0 + hour / 16.0 * (MAP_X1 - MAP_X0)
        draw.line([(x, axis_y - 3), (x, axis_y + 3)], fill=INK, width=1)
    # Four stagger levels so clustered early-morning points do not collide.
    levels = [716, 727, 759, 748]  # above-far, above-near, below-far, below-near
    for i, (hhmm, label, n) in enumerate(timeline):
        mins = _minutes(hhmm)
        x = MAP_X0 + mins / 960.0 * (MAP_X1 - MAP_X0)
        draw.ellipse([x - 3, axis_y - 3, x + 3, axis_y + 3],
                     fill=RULE, outline=WHITE, width=1)
        text = "%s  %s" % (hhmm, label)
        font = F("sans_bold", 8)
        w = tx.width(text, font)
        cx = min(max(x, MAP_X0 + w / 2 + 2), MAP_X1 - w / 2 - 2)
        ly = levels[i % 4]
        tx.text((cx - w / 2, ly), text, font, INK, max_w=170,
                where="timeline point")
        # Leader line from label to the tick.
        ly_edge = ly + 9 if ly < axis_y else ly - 1
        draw.line([(cx, ly_edge), (x, axis_y - 4 if ly < axis_y else axis_y + 4)],
                  fill=MUTED, width=1)


# --------------------------------------------------------------------------
# The 23-story list
# --------------------------------------------------------------------------


def draw_list(draw, tx, stories):
    items = [s for s in stories if s["kind"] == "list"]
    tx.text((MARGIN, 775), "THE REST OF THE DAY \u2014 23 MORE STORIES",
            F("sans_bold", 11), INK, max_w=400, where="list label")
    cols = [(MARGIN, 478), (516, 490)]
    lh = 12.2
    y0 = 793
    for col, (cx, cw) in enumerate(cols):
        col_items = items[col * 12:(col + 1) * 12]
        for row, st in enumerate(col_items):
            y = y0 + row * lh
            num = "%d." % st["n"]
            tx.text((cx, y), num, F("sans_bold", 10),
                    REGION_COLORS[st["region"]], max_w=26, where="list num")
            tx.text((cx + 26, y), st["title"], F("sans", 10), INK,
                    max_w=cw - 26, where="list item")


# --------------------------------------------------------------------------
# DATE CHECK box and footer
# --------------------------------------------------------------------------


def draw_datecheck_footer(draw, tx, date_check):
    y0, y1 = 944, 998
    draw.rectangle([MARGIN, y0, W - MARGIN, y1], outline=BORDER, fill=CARD)
    tx.text((MARGIN + 10, y0 + 6), "DATE CHECK \u2014 LEFT OUT:",
            F("sans_bold", 9), RULE, max_w=200, where="datecheck title")
    joined = "  \u00b7  ".join(date_check)
    lines = tx.wrap(joined, F("sans", 8), W - 2 * MARGIN - 20)
    y = y0 + 20
    for line in lines[:3]:
        tx.text((MARGIN + 10, y), line, F("sans", 8), MUTED,
                max_w=W - 2 * MARGIN - 20, where="datecheck line")
        y += 11
    footer = ("Every story above happened or was first reported on "
              "4 December 2026 (UTC). Sources: Reuters, AP, BBC and others "
              "\u2014 see stories.py. make.fun \u00b7 news-image-20261204")
    fw = tx.width(footer, F("sans", 9))
    tx.text(((W - fw) / 2, 1006), footer, F("sans", 9), MUTED,
            max_w=990, where="footer")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

REGION_COLORS = {}
REGION_ORDER = []


def main():
    mod = load_stories()
    global REGION_COLORS, REGION_ORDER
    REGION_COLORS = mod.REGION_COLORS
    REGION_ORDER = mod.REGION_ORDER
    stories = mod.STORIES
    assert len(stories) == 36, "expected 36 stories"
    assert [s["n"] for s in stories] == list(range(1, 37)), "numbers 1..36"
    kinds = [s["kind"] for s in stories]
    assert kinds.count("headline") == 3, "3 headliners"
    assert kinds.count("brief") == 10, "10 briefs"
    assert kinds.count("list") == 23, "23 list items"

    region_counts = {r: 0 for r in mod.REGION_ORDER}
    for s in stories:
        region_counts[s["region"]] += 1

    img = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(img)
    tx = Texter(draw)

    draw_masthead(draw, tx)
    draw_numbers(draw, tx, mod.TOP_NUMBERS)
    draw_headliners(draw, tx, stories)
    draw_briefs(draw, tx, stories)
    draw_map(draw, tx, stories, region_counts)
    draw_timeline(draw, tx, mod.TIMELINE)
    draw_list(draw, tx, stories)
    draw_datecheck_footer(draw, tx, mod.DATE_CHECK)

    outdir = Path(sys.argv[1] if len(sys.argv) > 1 else
                  os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    outdir.mkdir(parents=True, exist_ok=True)
    path = outdir / "entry.png"
    img.save(path, format="PNG")
    data = path.read_bytes()
    assert len(data) <= 1048576, "entry.png over 1 MiB: %d bytes" % len(data)
    print("wrote %s" % path)
    print("size: %d bytes" % len(data))
    print("sha256: %s" % hashlib.sha256(data).hexdigest())
    if getattr(_ensure_pil, "wheel_tmp", None):
        shutil.rmtree(_ensure_pil.wheel_tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
