#!/usr/bin/env python3
"""Sunday Ledger with photos: sums up 29 November 2026 world news in one image.

Fresh build for make.fun bounty news-image-20261129 (r3). Python 3.13
standard library only. Reads the photos and font atlases shipped in this
repository (photos/, fonts/), draws a dense broadsheet at 1024x1024 and
writes it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
No network, no randomness, no clock: two runs write identical bytes.

Theme: "Sunday Ledger" newsprint - cream paper, ink navy, vermilion,
gold. Every main panel carries TWO photos: the event itself on top and
the origin country's flag as a small chip in the header corner.
"""

import json
import os
import struct
import sys
import zlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT_DIR = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))

W = H = 1024

# --- palette: Sunday Ledger newsprint -------------------------------------
CREAM = (244, 237, 220)
PAPER = (255, 253, 247)
INK = (20, 33, 61)
DEEP = (29, 53, 87)
VERMILION = (192, 57, 43)
GOLD = (233, 163, 25)
MUTED = (96, 92, 82)
LINE = (20, 33, 61)
FAINT = (203, 192, 172)
MAPLAND = (178, 194, 206)
WHITE = (255, 255, 255)


# --- PNG decode (8-bit, non-interlaced, grey/RGB/RGBA) --------------------
def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def load_png(path):
    """Return (width, height, RGBA bytearray)."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    pos = 8
    idat = bytearray()
    width = height = None
    bit_depth = color_type = interlace = None
    palette = None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = chunk
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
        pos += 12 + length
    if bit_depth != 8 or interlace != 0:
        raise ValueError(f"unsupported PNG (depth {bit_depth}, interlace {interlace}): {path}")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    px = bytearray(width * height * 4)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 0xFF
        elif f != 0:
            raise ValueError(f"bad PNG filter {f}: {path}")
        prev = line
        for x in range(width):
            o = (y * width + x) * 4
            s = x * channels
            if color_type == 6:
                px[o:o + 4] = line[s:s + 4]
            elif color_type == 2:
                px[o:o + 3] = line[s:s + 3]
                px[o + 3] = 255
            elif color_type == 0:
                px[o] = px[o + 1] = px[o + 2] = line[s]
                px[o + 3] = 255
            elif color_type == 3:
                pr = palette[s * 3:(s + 1) * 3]
                px[o:o + 3] = pr
                px[o + 3] = 255
            else:
                raise ValueError(f"unsupported color type {color_type}: {path}")
    return width, height, px


# --- PNG encode (RGB, per-row filter 0/2, zlib level 9) --------------------
def save_png(path, width, height, rgb):
    def crc(chunk_type, payload):
        return struct.pack(">I", zlib.crc32(chunk_type + payload) & 0xFFFFFFFF)

    def chunk(ctype, payload):
        return struct.pack(">I", len(payload)) + ctype + payload + crc(ctype, payload)

    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    raw = bytearray()
    prev = bytes(width * 3)
    for y in range(height):
        row = bytes(rgb[y * width * 3:(y + 1) * width * 3])
        f0 = bytes([0]) + row
        up = bytes([2]) + bytes((row[i] - prev[i]) & 0xFF for i in range(len(row)))
        score = lambda b: sum(v if v < 128 else 256 - v for v in b)
        raw += f0 if score(f0) <= score(up) else up
        prev = row
    out += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    out += chunk(b"IEND", b"")
    Path(path).write_bytes(bytes(out))


# --- canvas -----------------------------------------------------------------
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        self.rect(0, 0, w, h, bg)

    def _off(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = self._off(x, y)
            self.px[o:o + 3] = bytes(color)

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            o = self._off(x0, yy)
            self.px[o:o + len(row)] = row

    def hline(self, x, y, w, color, t=1):
        self.rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.rect(x, y, t, h, color)

    def border(self, x, y, w, h, color, t=1):
        self.hline(x, y, w, color, t)
        self.hline(x, y + h - t, w, color, t)
        self.vline(x, y, h, color, t)
        self.vline(x + w - t, y, h, color, t)

    def blit_rgba(self, img_w, img_h, img, dx, dy):
        """Blit an RGBA image onto the canvas with alpha blending."""
        for sy in range(img_h):
            cy = dy + sy
            if cy < 0 or cy >= self.h:
                continue
            for sx in range(img_w):
                cx = dx + sx
                if cx < 0 or cx >= self.w:
                    continue
                io = (sy * img_w + sx) * 4
                a = img[io + 3]
                if a == 0:
                    continue
                o = self._off(cx, cy)
                if a == 255:
                    self.px[o:o + 3] = img[io:io + 3]
                else:
                    for c in range(3):
                        self.px[o + c] = (img[io + c] * a + self.px[o + c] * (255 - a)) // 255

    def blit_photo(self, img_w, img_h, img, dx, dy, dw, dh, focus=0.5):
        """Cover-fit blit of an RGBA photo into (dx, dy, dw, dh), bilinear.
        focus: vertical centre of the cropped window, 0.0 top .. 1.0 bottom."""
        step = min(img_w / dw, img_h / dh)
        sw, sh = dw * step, dh * step
        ox = (img_w - sw) / 2.0
        oy = (img_h - sh) * focus
        for yy in range(dh):
            cy = dy + yy
            if cy < 0 or cy >= self.h:
                continue
            fy = oy + (yy + 0.5) * step - 0.5
            y0 = int(fy)
            y0 = min(max(y0, 0), img_h - 2)
            wy = min(max(fy - y0, 0.0), 1.0)
            for xx in range(dw):
                cx = dx + xx
                if cx < 0 or cx >= self.w:
                    continue
                fx = ox + (xx + 0.5) * step - 0.5
                x0 = int(fx)
                x0 = min(max(x0, 0), img_w - 2)
                wx = min(max(fx - x0, 0.0), 1.0)
                o = self._off(cx, cy)
                for c in range(3):
                    p00 = img[((y0 * img_w + x0) * 4) + c]
                    p10 = img[((y0 * img_w + x0 + 1) * 4) + c]
                    p01 = img[(((y0 + 1) * img_w + x0) * 4) + c]
                    p11 = img[(((y0 + 1) * img_w + x0 + 1) * 4) + c]
                    top = p00 + (p10 - p00) * wx
                    bot = p01 + (p11 - p01) * wx
                    self.px[o + c] = int(top + (bot - top) * wy + 0.5)

    def fill_poly(self, pts, color):
        """Scanline fill of a polygon (list of (x, y))."""
        if not pts:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(int(xs[i]), y, max(1, int(xs[i + 1]) - int(xs[i])), 1, color)

    def circle(self, cx, cy, r, color):
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.set(x, y, color)


# --- fonts (atlases rendered at build time from DejaVu) ----------------------
class Font:
    def __init__(self, name):
        meta = json.loads((BASE / "fonts" / f"{name}.json").read_text())
        self.w, self.h, self.img = load_png(BASE / "fonts" / f"{name}.png")
        self.glyphs = meta["glyphs"]

    def width(self, text):
        return sum(self.glyphs[ch]["adv"] for ch in text if ch in self.glyphs)

    def draw(self, cv, x, baseline_y, text, color):
        """Draw text with its baseline at baseline_y."""
        cx = x
        for ch in text:
            g = self.glyphs.get(ch)
            if g is None:
                continue
            if g["w"] > 0 and g["h"] > 0:
                sub = bytearray(g["w"] * g["h"] * 4)
                for row in range(g["h"]):
                    so = ((g["y"] + row) * self.w + g["x"]) * 4
                    do = row * g["w"] * 4
                    sub[do:do + g["w"] * 4] = self.img[so:so + g["w"] * 4]
                # Tint the white atlas glyphs with the requested color.
                tinted = bytearray(len(sub))
                for i in range(0, len(sub), 4):
                    tinted[i:i + 3] = bytes(color)
                    tinted[i + 3] = sub[i + 3]
                cv.blit_rgba(g["w"], g["h"], tinted, int(round(cx)), int(round(baseline_y - g["base"])))
            cx += g["adv"]
        return cx

    def wrap(self, text, max_w, max_lines=None):
        words = text.split(" ")
        lines, cur = [], ""
        for word in words:
            trial = (cur + " " + word).strip()
            if self.width(trial) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        if max_lines and len(lines) > max_lines:
            lines = lines[:max_lines]
            while self.width(lines[-1] + "...") > max_w and len(lines[-1]) > 1:
                lines[-1] = lines[-1][:-1]
            lines[-1] += "..."
        return lines


FONTS = {}


def font(name):
    if name not in FONTS:
        FONTS[name] = Font(name)
    return FONTS[name]

# --- content: 35 verified stories of Sunday 29 November 2026 -------------
# 13 main panels: (number, region, headline, body, event photo, flag)
PANELS = [
    (1, "SPAIN", "Spain votes in snap election",
     "38.7m voters choose all 350 Congress seats; 176 for a majority. PP-Vox tipped to win.",
     "ev01", "fl01"),
    (2, "TAIWAN", "KMT holds Taipei; nuclear wins",
     "KMT takes 11 of 22 mayor posts, DPP 10. Nuclear referendum passes: 7.43m yes, 62%.",
     "ev02", "fl02"),
    (3, "HORMUZ", "Two more tankers hit mines",
     "IRGC: two tankers exploded and burned near Khasab, Oman; route 'strewn with mines'.",
     "ev03", "fl03"),
    (4, "SAUDI ARABIA", "Riyadh missile intercepted",
     "Saudi defences stop a Houthi cruise missile aimed at Riyadh; Houthis claim airport strikes.",
     "ev04", "fl04"),
    (5, "AFGHANISTAN", "School blast kills 10 in Kunar",
     "Depot blast beside a school in Asadabad: 10 dead, 110 hurt, mostly children.",
     "ev05", "fl05"),
    (6, "MYANMAR", "Junta jet bombs a wedding",
     "Strike on a wedding in Moe Bye kills about 21, five of them children; 40+ wounded.",
     "ev06", "fl06"),
    (7, "GAZA", "Funerals for two MSF staff",
     "Gaza City buries two MSF watchmen killed at a clinic; MSF dead in Gaza now number 17.",
     "ev07", "fl07"),
    (8, "KUWAIT", "Drone debris kills two Italians",
     "Two Italian technicians die as debris from intercepted drones hits a military site.",
     "ev08", "fl08"),
    (9, "UKRAINE", "Zelensky: sea-drone was ours",
     "Kyiv confirms the Benghazi strike that sank corvette Merkury on 22 Nov had no allied help.",
     "ev09", "fl09"),
    (10, "CALIFORNIA", "5.0 quake rattles Los Angeles",
     "Magnitude 5.0 off the California coast; shaking felt across LA. A 4.7 aftershock follows.",
     "ev10", "fl10"),
    (11, "DAVIS CUP", "Spain into the Davis Cup final",
     "Spain beat Britain 2-0 in Bologna: Alcaraz 6-2, 6-1; Jodar 6-2, 7-5. Final next.",
     "ev11", "fl11"),
    (12, "FORMULA 1", "Russell takes Qatar pole",
     "Russell 1:21.695 edges Antonelli by 0.128s; Mercedes lock out the front row at Lusail.",
     "ev12", "fl12"),
    (13, "CYBER", "US Air Force cloud breached",
     "Hackers breach Cloud One, the USAF flagship cloud run with Microsoft, Amazon, Oracle, Alphabet.",
     "ev13", "fl13"),
]

ALSO_ON = [
    "Karachi collapse toll rises to 11",
    "NZ election deadlocked",
    "Netanyahu-Eisenkot rotation offer",
    "Gukesh-Sindarov draw 4; 2-2",
    "Pant breaks WTC sixes record",
    "Macy's 100th parade in NYC",
    "Peru helicopter crash kills 8",
    "8 migrants die off Canary Isles",
    "AI 'bombshell' may break encryption",
    "Durov: old iPhones hacked by visit",
    "Brazilians duped into Russia war",
    "Vigilantes inflame France unrest",
    "Ukraine deep strikes grow in scale",
    "Iran claims N. Indian Ocean",
    "Australia: grads pay $1,500 more",
    "India: delimitation shifts 97 seats",
    "'Noah's Ark' wood dated 4,300 yrs",
    "Hera sees DART's giant crater",
    "Sarajevo probes Zupanic for hate",
    "Ukraine torture scandal probed",
    "Freed from Syrian prison, trapped",
    "Venezuela 'capitulation' to US",
]

NUMBERS = [
    ("38.7M", "voters in Spain"),
    ("62%", "Taiwan nuclear yes"),
    ("10 - 110", "dead - hurt in Kunar"),
    ("21", "dead at Myanmar wedding"),
    ("17", "MSF staff dead in Gaza"),
    ("5.0", "LA quake magnitude"),
]

# Stylised world map (480 x 92 box) + story dots (panel number -> x, y).
CONTINENTS = [
    [(20, 16), (70, 8), (108, 14), (114, 30), (98, 44), (80, 52), (62, 44), (46, 50), (28, 36)],
    [(84, 56), (110, 54), (118, 68), (106, 88), (92, 86), (82, 68)],
    [(218, 14), (248, 10), (262, 18), (254, 30), (230, 30), (216, 22)],
    [(220, 36), (254, 34), (264, 48), (254, 70), (234, 72), (222, 52)],
    [(266, 12), (334, 8), (384, 14), (404, 26), (384, 42), (344, 48), (304, 44), (270, 30)],
    [(396, 62), (424, 60), (432, 70), (408, 74)],
]
# Story dots: (x, y, label_dx, label_baseline_dy) in the 480x92 map box.
MAP_DOTS = {
    1: (218, 26, 6, 3), 2: (372, 38, 6, 3), 3: (316, 38, 6, 10),
    4: (292, 32, -16, 3), 5: (326, 28, 6, 3), 6: (352, 40, 6, 3),
    7: (274, 28, -16, 3), 8: (300, 30, 6, -8), 9: (252, 14, 6, 3),
    10: (50, 36, 6, 3), 11: (232, 20, 6, -8), 12: (308, 34, 6, 3),
    13: (72, 28, 6, 3),
}

PHOTOS = {}
FLAGS = {}


def photo(name):
    if name not in PHOTOS:
        PHOTOS[name] = load_png(BASE / "photos" / f"{name}.png")
    return PHOTOS[name]


# Vertical focus of the cropped photo window (fraction of slack), per event.
PHOTO_FOCUS = {"ev09": 0.30}  # Zelenskyy portrait: the face sits high in frame.


def draw_panel(cv, x, y, w, h, panel, photo_h, body_lines):
    num, region, headline, body, ev, fl = panel
    cv.rect(x, y, w, h, PAPER)
    cv.border(x, y, w, h, INK)
    # Event photo on top (cover-fit).
    pw, ph, px = photo(ev)
    cv.blit_photo(pw, ph, px, x + 1, y + 1, w - 2, photo_h,
                  focus=PHOTO_FOCUS.get(ev, 0.5))
    cv.hline(x, y + photo_h + 1, w, INK)
    # Header row: number badge, region tag, country flag chip.
    hy = y + photo_h + 3
    badge = 18 if h <= 120 else 20
    cv.rect(x + 6, hy, badge, badge, VERMILION)
    f_small = font("small")
    num_s = str(num)
    nx = x + 6 + (badge - f_small.width(num_s)) // 2
    base = hy + badge - 5
    f_small.draw(cv, nx, base, num_s, WHITE)
    f_small.draw(cv, x + 6 + badge + 6, base, region, INK)
    fw, fh, fx = photo(fl)
    chip_w = 27 if h <= 120 else 30
    chip_h = max(1, int(round(chip_w * fh / fw)))
    cv.blit_photo(fw, fh, fx, x + w - 6 - chip_w, hy + (badge - chip_h) // 2, chip_w, chip_h)
    cv.border(x + w - 6 - chip_w, hy + (badge - chip_h) // 2, chip_w, chip_h, INK)
    # Headline + body (baselines).
    f_head, f_body = font("head"), font("body")
    hb = hy + badge + 15
    f_head.draw(cv, x + 6, hb, headline, INK)
    lines = f_body.wrap(body, w - 12, body_lines)
    for i, line in enumerate(lines):
        f_body.draw(cv, x + 6, hb + 15 + i * 13, line, MUTED)
    return lines


def draw_masthead(cv):
    f_disp, f_head, f_small, f_tiny = font("display"), font("head"), font("small"), font("tiny")
    f_disp.draw(cv, 14, 44, "THE SUNDAY LEDGER", INK)
    date = "SUNDAY 29 NOVEMBER 2026"
    f_head.draw(cv, 1010 - f_head.width(date), 30, date, VERMILION)
    sub = "THE WORLD IN ONE DAY"
    f_small.draw(cv, 1010 - f_small.width(sub), 49, sub, INK)
    cv.hline(14, 62, 996, INK, 2)
    cv.hline(14, 66, 996, INK, 1)
    f_small.draw(cv, 14, 81, "35 STORIES FROM EVERY CONTINENT", INK)
    right = "COMPILED FROM REUTERS, THE HINDU, NYT, AFP, FIA"
    f_tiny.draw(cv, 1010 - f_tiny.width(right), 81, right, MUTED)


def draw_also_on(cv, x, y, w, h):
    cv.rect(x, y, w, h, PAPER)
    cv.border(x, y, w, h, INK)
    f_small, f_body, f_tiny = font("small"), font("body"), font("tiny")
    f_small.draw(cv, x + 8, y + 16, "ALSO ON", VERMILION)
    f_small.draw(cv, x + 8 + f_small.width("ALSO ON") + 8, y + 16, "- 22 MORE FROM THE DAY", INK)
    cv.hline(x + 8, y + 24, w - 16, FAINT)
    col_w = (w - 16) // 4
    for i, item in enumerate(ALSO_ON):
        col, row = i % 4, i // 4
        ix = x + 8 + col * col_w
        iy = y + 38 + row * 14
        f_body.draw(cv, ix, iy, "\u2022 " + item, INK)
    foot = "Compiled Sunday 29 November 2026 from Reuters, The Hindu, NYT, AFP, Formula 1 and FIA."
    f_tiny.draw(cv, x + 8, y + h - 5, foot, MUTED)


def draw_numbers(cv, x, y, w, h):
    cv.rect(x, y, w, h, PAPER)
    cv.border(x, y, w, h, INK)
    f_small, f_head, f_body = font("small"), font("head"), font("body")
    f_small.draw(cv, x + 8, y + 16, "THE DAY IN NUMBERS", VERMILION)
    cv.hline(x + 8, y + 24, w - 16, FAINT)
    col_w = (w - 16) // 2
    for i, (num, label) in enumerate(NUMBERS):
        col, row = i % 2, i // 2
        ix = x + 8 + col * col_w
        iy = y + 30 + row * 32
        f_head.draw(cv, ix, iy + 13, num, VERMILION)
        f_body.draw(cv, ix, iy + 26, label, INK)


def draw_map(cv, x, y, w, h):
    cv.rect(x, y, w, h, PAPER)
    cv.border(x, y, w, h, INK)
    f_small, f_tiny = font("small"), font("tiny")
    f_small.draw(cv, x + 8, y + 16, "WHERE IT HAPPENED", VERMILION)
    cv.hline(x + 8, y + 24, w - 16, FAINT)
    mx, my = x + 8, y + 28
    for poly in CONTINENTS:
        cv.fill_poly([(mx + px, my + py) for px, py in poly], MAPLAND)
    for num, (dx, dy, lx, ly) in sorted(MAP_DOTS.items()):
        cv.circle(mx + dx, my + dy, 4, VERMILION)
        lx_, ly_ = mx + dx + lx, my + dy + ly
        for ox_, oy_ in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            f_tiny.draw(cv, lx_ + ox_, ly_ + oy_, str(num), PAPER)
        f_tiny.draw(cv, lx_, ly_, str(num), INK)


def render():
    cv = Canvas(W, H, CREAM)
    draw_masthead(cv)
    # Lead row: Spain (wide) + Taiwan.
    draw_panel(cv, 14, 92, 658, 150, PANELS[0], 78, 2)
    draw_panel(cv, 680, 92, 330, 150, PANELS[1], 78, 2)
    # Rows of three.
    rows = [(248, PANELS[2:5]), (372, PANELS[5:8]), (496, PANELS[8:11])]
    xs = [14, 348, 682]
    for ry, trio in rows:
        for px_, panel in zip(xs, trio):
            draw_panel(cv, px_, ry, 326, 118, panel, 48, 2)
    # Bottom row: two wide panels.
    draw_panel(cv, 14, 620, 493, 118, PANELS[11], 52, 2)
    draw_panel(cv, 517, 620, 493, 118, PANELS[12], 52, 2)
    # Also on + bottom strip.
    draw_also_on(cv, 14, 744, 996, 140)
    draw_numbers(cv, 14, 890, 486, 126)
    draw_map(cv, 514, 890, 496, 126)
    return cv


def main():
    cv = render()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    save_png(OUT_DIR / "entry.png", W, H, cv.px)
    print(f"wrote {OUT_DIR / 'entry.png'} ({W}x{H})")


if __name__ == "__main__":
    main()
