#!/usr/bin/env python3
"""The World in One Page — Sunday 6 December 2026.

A self-contained program that renders one newspaper-style PNG front page
summing up the world news of Sunday 6 December 2026.

It uses ONLY the Python standard library. The sandbox it runs in (bare
python:3.13-slim, no network, no imaging library, no system fonts) is why:
the program ships its own PNG encoder, its own TrueType parser and glyph
rasterizer, and draws every letter, line and shape itself. The Liberation
fonts in fonts/ (SIL Open Font License 1.1) are read from the repository.
All news is embedded below; nothing is fetched at run time.

Output: /output/entry.png when /output exists, otherwise ./output/entry.png
(1024x1024, at most 1 MiB).
"""

import math
import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 243, 234)
CARD = (255, 253, 247)
INK = (26, 26, 26)
MUTED = (105, 100, 90)
RULE = (70, 64, 54)
CARD_LINE = (210, 203, 188)
RED = (163, 22, 33)
BLUE = (31, 78, 121)
GREEN = (45, 106, 79)
OCHRE = (150, 105, 30)
SLATE = (90, 90, 96)
CHART_LINE = (31, 78, 121)
CHART_GRID = (200, 194, 180)
GOLD = (255, 200, 60)

MARGIN = 28


# ------------------------------------------------------------------- PNG
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_png(path, rgb, width, height):
    """Encode an RGB bytearray as a PNG (colour type 2, 8 bit, filter 0)."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, width, height, bg):
        self.w = width
        self.h = height
        self.px = bytearray(bytes(bg) * (width * height))

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, int(x0))
        y0 = max(0, int(y0))
        x1 = min(self.w, int(x1))
        y1 = min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        stride = self.w * 3
        for y in range(y0, y1):
            i = y * stride + x0 * 3
            self.px[i:i + len(row)] = row

    def hline(self, x0, x1, y, color, width=1):
        self.fill_rect(x0, y, x1, y + width, color)

    def vline(self, x, y0, y1, color, width=1):
        self.fill_rect(x, y0, x + width, y1, color)

    def fill_polygon(self, points, color):
        """Even-odd scanline fill of a polygon (points: list of (x, y))."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h, int(math.ceil(max(ys))))
        edges = []
        n = len(points)
        for i in range(n):
            x0, yy0 = points[i]
            x1, yy1 = points[(i + 1) % n]
            if yy0 == yy1:
                continue
            edges.append((x0, yy0, x1, yy1))
        stride = self.w * 3
        for y in range(y0, y1):
            yc = y + 0.5
            xs = []
            for x0, yy0, x1, yy1 in edges:
                if (yy0 <= yc < yy1) or (yy1 <= yc < yy0):
                    xs.append(x0 + (yc - yy0) * (x1 - x0) / (yy1 - yy0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                xa = max(0, int(math.ceil(xs[i])))
                xb = min(self.w, int(math.floor(xs[i + 1])))
                if xb > xa:
                    row = bytes(color) * (xb - xa)
                    off = y * stride + xa * 3
                    self.px[off:off + len(row)] = row

    def fill_circle(self, cx, cy, r, color):
        r = int(r)
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            self.fill_rect(cx - dx, cy + dy, cx + dx + 1, cy + dy + 1, color)

    def thick_line(self, x0, y0, x1, y1, width, color):
        """A line segment drawn as a filled quad with round joints."""
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length == 0:
            self.fill_circle(x0, y0, width / 2, color)
            return
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.fill_polygon(
            [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
             (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.fill_circle(x0, y0, width / 2, color)
        self.fill_circle(x1, y1, width / 2, color)

    def polyline(self, points, width, color):
        for i in range(len(points) - 1):
            self.thick_line(points[i][0], points[i][1],
                            points[i + 1][0], points[i + 1][1], width, color)

    def blit(self, bitmap, bw, bh, x0, y0, color):
        """Alpha-blend a greyscale coverage bitmap onto the canvas."""
        r, g, b = color
        stride = self.w * 3
        for row in range(bh):
            y = y0 + row
            if y < 0 or y >= self.h:
                continue
            line = bitmap[row]
            base = y * stride
            for col in range(bw):
                a = line[col]
                if a == 0:
                    continue
                x = x0 + col
                if x < 0 or x >= self.w:
                    continue
                i = base + x * 3
                if a == 255:
                    self.px[i] = r
                    self.px[i + 1] = g
                    self.px[i + 2] = b
                else:
                    inv = 255 - a
                    self.px[i] = (r * a + self.px[i] * inv) // 255
                    self.px[i + 1] = (g * a + self.px[i + 1] * inv) // 255
                    self.px[i + 2] = (b * a + self.px[i + 2] * inv) // 255


# ------------------------------------------------------------- TrueType
def _u16(data, off):
    return struct.unpack_from(">H", data, off)[0]


def _i16(data, off):
    return struct.unpack_from(">h", data, off)[0]


def _u32(data, off):
    return struct.unpack_from(">I", data, off)[0]


def _i32(data, off):
    return struct.unpack_from(">i", data, off)[0]


class Font:
    """A minimal TrueType reader: cmap, glyph outlines, advances, rasterizer.

    Only what this page needs: BMP characters, simple + composite glyphs,
    quadratic outlines. No hinting, no kerning; outlines are flattened and
    filled with 4x supersampling for antialiasing.
    """

    SS = 4  # supersampling factor for glyph rasterization

    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = f.read()
        tables = {}
        n = _u16(self.data, 4)
        for i in range(n):
            off = 12 + i * 16
            tag = self.data[off:off + 4].decode("latin-1")
            tables[tag] = (_u32(self.data, off + 8), _u32(self.data, off + 12))
        self.tables = tables
        head = self._table("head")
        self.upm = _u16(head, 18)
        self.index_to_loc = _i16(head, 50)
        maxp = self._table("maxp")
        self.num_glyphs = _u16(maxp, 4)
        hhea = self._table("hhea")
        self.num_hmetrics = _u16(hhea, 34)
        self._cmap = self._parse_cmap()
        self._glyph_cache = {}
        self._outline_cache = {}

    def _table(self, tag):
        off, length = self.tables[tag]
        return self.data[off:off + length]

    # ---------------------------------------------------------------- cmap
    def _parse_cmap(self):
        cmap = self._table("cmap")
        n = _u16(cmap, 2)
        best4 = best12 = None
        for i in range(n):
            platform = _u16(cmap, 4 + i * 8)
            encoding = _u16(cmap, 6 + i * 8)
            sub_off = _u32(cmap, 8 + i * 8)
            fmt = _u16(cmap, sub_off)
            if fmt == 12:
                best12 = sub_off
            elif fmt == 4 and best4 is None:
                best4 = sub_off
        if best12 is not None:
            groups = []
            count = _u32(cmap, best12 + 12)
            for i in range(count):
                o = best12 + 16 + i * 12
                groups.append((_u32(cmap, o), _u32(cmap, o + 4),
                               _u32(cmap, o + 8)))
            return ("12", groups)
        seg_count = _u16(cmap, best4 + 6) // 2
        end_off = best4 + 14
        start_off = end_off + seg_count * 2 + 2
        delta_off = start_off + seg_count * 2
        range_off = delta_off + seg_count * 2
        ends = [_u16(cmap, end_off + 2 * i) for i in range(seg_count)]
        starts = [_u16(cmap, start_off + 2 * i) for i in range(seg_count)]
        deltas = [_i16(cmap, delta_off + 2 * i) for i in range(seg_count)]
        ranges = [_u16(cmap, range_off + 2 * i) for i in range(seg_count)]
        glyphs = []
        g_off = range_off + seg_count * 2
        sub_len = _u16(cmap, best4 + 2)
        while g_off + 1 < best4 + sub_len:
            glyphs.append(_u16(cmap, g_off))
            g_off += 2
        return ("4", (ends, starts, deltas, ranges, glyphs))

    def glyph_id(self, char):
        code = ord(char)
        kind, table = self._cmap
        if kind == "12":
            for start, end, gid in table:
                if start <= code <= end:
                    return gid + (code - start)
            return 0
        ends, starts, deltas, ranges, glyphs = table
        for i in range(len(ends)):
            if starts[i] <= code <= ends[i]:
                if ranges[i] == 0:
                    return (code + deltas[i]) % 65536
                idx = ranges[i] // 2 + (code - starts[i]) - (len(ends) - i)
                if 0 <= idx < len(glyphs):
                    g = glyphs[idx]
                    if g:
                        return (g + deltas[i]) % 65536
                return 0
        return 0

    # ------------------------------------------------------------ outlines
    def _glyph_bytes(self, gid):
        loca = self._table("loca")
        if self.index_to_loc == 0:
            o0 = _u16(loca, gid * 2) * 2
            o1 = _u16(loca, gid * 2 + 2) * 2
        else:
            o0 = _u32(loca, gid * 4)
            o1 = _u32(loca, gid * 4 + 4)
        if o1 <= o0:
            return b""
        glyf = self._table("glyf")
        return glyf[o0:o1]

    def _simple_segments(self, data):
        """Parse a simple glyph; return a list of contours, each a list of
        (x, y, on_curve) points."""
        n_contours = _i16(data, 0)
        if n_contours < 0:
            return None
        end_pts = [_u16(data, 10 + 2 * i) for i in range(n_contours)]
        n_points = (end_pts[-1] + 1) if end_pts else 0
        ins_len = _u16(data, 10 + 2 * n_contours)
        off = 12 + 2 * n_contours + ins_len
        flags = []
        while len(flags) < n_points:
            flag = data[off]
            off += 1
            flags.append(flag)
            if flag & 0x08:
                repeat = data[off]
                off += 1
                flags.extend([flag] * repeat)
        xs = []
        x = 0
        for flag in flags:
            if flag & 0x02:
                dx = data[off]
                off += 1
                x += dx if (flag & 0x10) else -dx
            elif not (flag & 0x10):
                x += _i16(data, off)
                off += 2
            xs.append(x)
        ys = []
        y = 0
        for flag in flags:
            if flag & 0x04:
                dy = data[off]
                off += 1
                y += dy if (flag & 0x20) else -dy
            elif not (flag & 0x20):
                y += _i16(data, off)
                off += 2
            ys.append(y)
        contours = []
        start = 0
        for end in end_pts:
            pts = [(xs[i], ys[i], bool(flags[i] & 0x01))
                   for i in range(start, end + 1)]
            contours.append(pts)
            start = end + 1
        return contours

    def _composite_segments(self, data):
        """Parse a composite glyph; return flattened contours of points."""
        contours = []
        off = 10
        while True:
            flags = _u16(data, off)
            comp_gid = _u16(data, off + 2)
            off += 4
            if flags & 0x0001:  # args are words
                arg1 = _i16(data, off)
                arg2 = _i16(data, off + 2)
                off += 4
            else:
                arg1 = data[off] if data[off] < 128 else data[off] - 256
                arg2 = data[off + 1] if data[off + 1] < 128 else data[off + 1] - 256
                off += 2
            if not (flags & 0x0002):
                raise ValueError("composite glyph uses point matching")
            dx, dy = arg1, arg2
            if flags & 0x0008:  # uniform scale
                s = _i16(data, off) / 16384.0
                off += 2
                mat = (s, 0.0, 0.0, s)
            elif flags & 0x0040:  # x and y scale
                sx = _i16(data, off) / 16384.0
                sy = _i16(data, off + 2) / 16384.0
                off += 4
                mat = (sx, 0.0, 0.0, sy)
            elif flags & 0x0080:  # 2x2 matrix
                a = _i16(data, off) / 16384.0
                b = _i16(data, off + 2) / 16384.0
                c = _i16(data, off + 4) / 16384.0
                d = _i16(data, off + 6) / 16384.0
                off += 8
                mat = (a, b, c, d)
            else:
                mat = (1.0, 0.0, 0.0, 1.0)
            sub = self.outline(comp_gid)
            for contour in sub:
                moved = []
                for (x, y, on) in contour:
                    nx = x * mat[0] + y * mat[2] + dx
                    ny = x * mat[1] + y * mat[3] + dy
                    moved.append((nx, ny, on))
                contours.append(moved)
            if not (flags & 0x0020):
                break
        return contours

    def outline(self, gid):
        """Return a glyph's contours as lists of (x, y, on_curve) points."""
        if gid in self._outline_cache:
            return self._outline_cache[gid]
        data = self._glyph_bytes(gid)
        if not data:
            result = []
        elif _i16(data, 0) >= 0:
            result = self._simple_segments(data)
        else:
            result = self._composite_segments(data)
        self._outline_cache[gid] = result
        return result

    def advance(self, gid):
        hmtx = self._table("hmtx")
        if gid < self.num_hmetrics:
            return _u16(hmtx, gid * 4)
        return _u16(hmtx, (self.num_hmetrics - 1) * 4)

    # ---------------------------------------------------------- rasterize
    @staticmethod
    def _flatten(contour):
        """Turn one contour into straight segments (x0, y0, x1, y1)."""
        pts = list(contour)
        if not pts:
            return []
        # Rotate so the contour starts on an on-curve point (or the implied
        # midpoint between the last and first points when both are off-curve).
        if not pts[0][2]:
            if pts[-1][2]:
                pts = pts[-1:] + pts[:-1]
            else:
                mx = (pts[0][0] + pts[-1][0]) / 2
                my = (pts[0][1] + pts[-1][1]) / 2
                pts = [(mx, my, True)] + pts
        segs = []
        cur = pts[0]
        i = 1
        n = len(pts)
        while i <= n:
            nxt = pts[i % n]
            if nxt[2]:
                segs.append((cur[0], cur[1], nxt[0], nxt[1]))
                cur = nxt
                i += 1
            else:
                after = pts[(i + 1) % n]
                if after[2]:
                    end = after
                    i += 2
                else:
                    end = ((nxt[0] + after[0]) / 2, (nxt[1] + after[1]) / 2, True)
                    i += 1
                # quadratic from cur via nxt to end, subdivided
                steps = 10
                px, py = cur[0], cur[1]
                for s in range(1, steps + 1):
                    t = s / steps
                    mt = 1 - t
                    qx = mt * mt * cur[0] + 2 * mt * t * nxt[0] + t * t * end[0]
                    qy = mt * mt * cur[1] + 2 * mt * t * nxt[1] + t * t * end[1]
                    segs.append((px, py, qx, qy))
                    px, py = qx, qy
                cur = end
        return segs

    def glyph(self, char, size):
        """Render one character at size px; return (bitmap, w, h, ox, oy, adv).

        bitmap is a list of rows of coverage bytes (0-255); the bitmap's top
        left sits at (pen_x + ox, baseline_y + oy); adv is the advance in px.
        """
        key = (char, size)
        if key in self._glyph_cache:
            return self._glyph_cache[key]
        gid = self.glyph_id(char)
        adv = self.advance(gid) * size / self.upm
        if gid == 0 or char == " ":
            result = (None, 0, 0, 0, 0, adv)
            self._glyph_cache[key] = result
            return result
        scale = size / self.upm
        segs = []
        for contour in self.outline(gid):
            segs.extend(self._flatten(contour))
        if not segs:
            result = (None, 0, 0, 0, 0, adv)
            self._glyph_cache[key] = result
            return result
        xs = [p for s in segs for p in (s[0], s[2])]
        ys = [p for s in segs for p in (s[1], s[3])]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        ss = self.SS
        bw = max(1, int(math.ceil((max_x - min_x) * scale * ss)))
        bh = max(1, int(math.ceil((max_y - min_y) * scale * ss)))
        # scale segments into supersampled pixel space, y down
        ssegs = []
        for x0, y0, x1, y1 in segs:
            ssegs.append(((x0 - min_x) * scale * ss,
                          (max_y - y0) * scale * ss,
                          (x1 - min_x) * scale * ss,
                          (max_y - y1) * scale * ss))
        # even-odd scanline fill at supersampled resolution
        cov = bytearray(bw * bh)
        for row in range(bh):
            yc = row + 0.5
            xs_row = []
            for x0, y0, x1, y1 in ssegs:
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    xs_row.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            xs_row.sort()
            for i in range(0, len(xs_row) - 1, 2):
                xa = max(0, int(math.ceil(xs_row[i])))
                xb = min(bw, int(math.floor(xs_row[i + 1])))
                for x in range(xa, xb):
                    cov[row * bw + x] = 1
        # box-downsample to 1x: 17 grey levels -> scale to 0-255
        w = (bw + ss - 1) // ss
        h = (bh + ss - 1) // ss
        bitmap = []
        for row in range(h):
            line = bytearray(w)
            for col in range(w):
                total = 0
                for dy in range(ss):
                    sy = row * ss + dy
                    if sy >= bh:
                        break
                    base = sy * bw + col * ss
                    for dx in range(ss):
                        if col * ss + dx < bw:
                            total += cov[base + dx]
                line[col] = total * 255 // (ss * ss)
            bitmap.append(bytes(line))
        ox = int(math.floor(min_x * scale))
        oy = -int(math.ceil(max_y * scale))
        result = (bitmap, w, h, ox, oy, adv)
        self._glyph_cache[key] = result
        return result

    # -------------------------------------------------------------- text
    def text_width(self, text, size):
        total = 0.0
        for ch in text:
            total += self.glyph(ch, size)[5]
        return total

    def draw_text(self, canvas, x, baseline_y, text, size, color):
        pen = float(x)
        for ch in text:
            bitmap, w, h, ox, oy, adv = self.glyph(ch, size)
            if bitmap is not None:
                canvas.blit(bitmap, w, h, int(round(pen)) + ox,
                            int(round(baseline_y)) + oy, color)
            pen += adv
        return pen


# ------------------------------------------------------------------ fonts
_FONTS = {}


def font(name):
    if name not in _FONTS:
        _FONTS[name] = Font(os.path.join(HERE, "fonts", name))
    return _FONTS[name]


SERIF_B = "LiberationSerif-Bold.ttf"
SERIF = "LiberationSerif-Regular.ttf"
SERIF_I = "LiberationSerif-Italic.ttf"
SANS_B = "LiberationSans-Bold.ttf"
SANS = "LiberationSans-Regular.ttf"
SANS_I = "LiberationSans-Italic.ttf"


def wrap(canvas, face, text, size, max_width, max_lines=None):
    """Greedy word wrap by measured width; truncates with an ellipsis."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if face.text_width(trial, size) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        while lines and face.text_width(lines[-1] + " …", size) > max_width:
            lines[-1] = lines[-1].rsplit(" ", 1)[0] if " " in lines[-1] else ""
        if lines:
            lines[-1] = (lines[-1] + " …").strip()
    return lines


def draw_lines(canvas, face, lines, x, y, size, color, leading):
    """Draw lines with y as the TOP of the first line; return the next y."""
    for line in lines:
        face.draw_text(canvas, x, y + size, line, size, color)
        y += leading
    return y


# ------------------------------------------------------------------ data
LEAD = {
    "tag": "MARKETS  ·  LEAD STORY",
    "headline": "Bitcoin still below $50,000 after its worst week since 2022",
    "body": (
        "Bitcoin traded near $45,868 on Sunday, still far below the $50,000 line "
        "it broke on Friday — its first time under that mark since August 2024. "
        "The coin fell about 13.5% on the week, its worst since the FTX collapse, "
        "and is down more than 60% from its October 2025 record above $126,000. "
        "The slide followed a US warning to speed the move to quantum-proof "
        "encryption. Standard Chartered cut its year-end target to $60,000."
    ),
    "source": "Sources: Finnhub (Binance BTC/USDT) · Wall Street Journal · 6 December 2026",
    # Finnhub daily closes (USDT): 2 Dec 58,935; 3 Dec 52,853; 4 Dec 45,500;
    # 5 Dec 43,224 (as of 20:58 UTC). 4 Dec intraday low ~42,000.
    "chart": [("2 Dec", 58935), ("3 Dec", 52853), ("4 Dec", 45500), ("5 Dec", 43224)],
    "chart_note": "Fri 4 Dec: broke $50,000; low ≈ $42,000",
    "chart_src": "Price as of 5 Dec 20:58 UTC · Finnhub",
}

CARDS = [
    {
        "tag": "PAKISTAN  ·  SECURITY",
        "accent": RED,
        "glyph": "mountain",
        "headline": "Eight killed as gunmen storm Reko Diq mine",
        "body": (
            "Gunmen stormed the Reko Diq copper-gold mine in Balochistan on Friday "
            "night and seized about 30 hostages. Eight were killed — an Australian, "
            "two South Africans and five Pakistanis — before troops killed all seven "
            "attackers."
        ),
        "source": "CNN · Reuters · 6 December 2026",
    },
    {
        "tag": "CHINA  ·  DISASTER",
        "accent": OCHRE,
        "glyph": "flame",
        "headline": "26 killed in Fujian tunnel fire",
        "body": (
            "A truck's tyres caught fire late on Friday in the Jikeng Tunnel in "
            "Fuding, filling the 2.4 km passage with smoke. Most of the 26 dead "
            "were on a bus trapped behind the truck; 10 were hurt and five people "
            "were detained."
        ),
        "source": "CCTV via Reuters · Xinhua · 6 December 2026",
    },
    {
        "tag": "MIDDLE EAST  ·  DEFENCE",
        "accent": BLUE,
        "glyph": "jet",
        "headline": "US F-16 down near Hormuz; pilot rescued",
        "body": (
            "A US F-16 went down near the Strait of Hormuz on Friday. The pilot "
            "ejected off Oman and was picked up by an uncrewed drone boat. The cause "
            "is under investigation; a US official blames a missile, Iran claims "
            "friendly fire."
        ),
        "source": "CNN · US Central Command · 6 December 2026",
    },
    {
        "tag": "INDIA  ·  POLITICS",
        "accent": GREEN,
        "glyph": "temple",
        "headline": "Modi closes police chiefs' meet in Tirupati",
        "body": (
            "The 61st conference of India's police chiefs ends today at IISER "
            "Tirupati, focused on terrorism, narcotics and cyber threats. PM Modi "
            "travels to Madurai this afternoon to visit the Subramaniya Swami Temple."
        ),
        "source": "Press Information Bureau · 6 December 2026",
    },
    {
        "tag": "UNITED STATES  ·  ECONOMY",
        "accent": SLATE,
        "glyph": "bars",
        "headline": "US jobs stall: 6,000 lost in November",
        "body": (
            "US employers shed 6,000 jobs in November, far below the 86,000 expected, "
            "the Bureau of Labor Statistics said on Friday. Unemployment still fell "
            "to 4.0%. The Federal Reserve decides on interest rates on 9 December."
        ),
        "source": "Bureau of Labor Statistics via WSJ · 6 December 2026",
    },
    {
        "tag": "SPORT  ·  CHESS",
        "accent": BLUE,
        "glyph": "chess",
        "headline": "Game 10 today as Sindarov holds the lead",
        "body": (
            "Game 9 of the World Chess Championship ended in a 41-move draw on Friday "
            "in Geneva. Challenger Javokhir Sindarov leads champion Gukesh Dommaraju "
            "5.5–3.5 with five games left; Game 10 is played today."
        ),
        "source": "Chess.com · FIDE · 6 December 2026",
    },
    {
        "tag": "UNITED STATES  ·  POLITICS",
        "accent": RED,
        "glyph": "star",
        "headline": "Trump names Waltz as press secretary",
        "body": (
            "President Trump announced on Friday that Mike Waltz, the US ambassador "
            "to the United Nations, will become White House press secretary from "
            "1 January 2027."
        ),
        "source": "Truth Social via AP · 6 December 2026",
    },
    {
        "tag": "INDONESIA  ·  BUSINESS",
        "accent": GREEN,
        "glyph": "sun",
        "headline": "Bali forum showcases a $194bn pipeline",
        "body": (
            "The first New Asia Forum closed in Nusa Dua, Bali, with investor interest "
            "in a $194bn project pipeline — $124bn of it energy — and more than 30 "
            "deals signed by 2,500 delegates from 80 countries."
        ),
        "source": "Caixin · Media OutReach · 6 December 2026",
    },
]

FOOTER = (
    "All stories as reported by Sunday 6 December 2026  ·  Each story names its source  ·  "
    "Bitcoin prices: Finnhub"
)


# -------------------------------------------------------------- primitives
def text_top(canvas, face, x, y, text, size, color):
    """Draw text with y as the TOP of the line (baseline = y + size)."""
    face.draw_text(canvas, x, y + size, text, size, color)


def fill_ellipse(canvas, cx, cy, rx, ry, color):
    for dy in range(-int(ry), int(ry) + 1):
        t = 1 - (dy * dy) / (ry * ry) if ry else 0
        dx = int(rx * math.sqrt(max(0.0, t)))
        canvas.fill_rect(cx - dx, cy + dy, cx + dx + 1, cy + dy + 1, color)


def arc_polyline(canvas, cx, cy, rx, ry, a0, a1, width, color, steps=24):
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    canvas.polyline(pts, width, color)


def glyph(canvas, kind, x, y, s, color):
    """Small abstract motif, drawn with canvas primitives."""
    if kind == "mountain":
        canvas.fill_polygon([(x, y + s), (x + s * 0.5, y), (x + s, y + s)], color)
        canvas.fill_polygon([(x + s * 0.28, y + s * 0.55), (x + s * 0.5, y + s * 0.12),
                             (x + s * 0.62, y + s * 0.42)], PAPER)
    elif kind == "flame":
        canvas.fill_polygon([(x + s * 0.5, y), (x + s * 0.95, y + s * 0.55),
                             (x + s * 0.75, y + s), (x + s * 0.25, y + s),
                             (x + s * 0.05, y + s * 0.55)], color)
        fill_ellipse(canvas, x + s * 0.5, y + s * 0.68, s * 0.18, s * 0.18, GOLD)
    elif kind == "jet":
        canvas.fill_polygon([(x + s, y + s * 0.5), (x, y), (x + s * 0.35, y + s * 0.5),
                             (x, y + s)], color)
    elif kind == "temple":
        canvas.fill_rect(x, y + s * 0.72, x + s, y + s, color)
        canvas.fill_polygon([(x + s * 0.08, y + s * 0.72), (x + s * 0.5, y + s * 0.2),
                             (x + s * 0.92, y + s * 0.72)], color)
        canvas.vline(int(x + s * 0.5), int(y), int(y + s * 0.22), color, 2)
    elif kind == "bars":
        w = s / 4.0
        for i, h in enumerate((0.45, 0.7, 1.0)):
            canvas.fill_rect(x + i * (w + 2), y + s * (1 - h),
                             x + i * (w + 2) + w, y + s, color)
    elif kind == "chess":
        c = s / 3.0
        for r in range(3):
            for col in range(3):
                if (r + col) % 2 == 0:
                    canvas.fill_rect(x + col * c, y + r * c,
                                     x + (col + 1) * c, y + (r + 1) * c, color)
        canvas.hline(int(x), int(x + s), int(y), color, 1)
        canvas.hline(int(x), int(x + s), int(y + s - 1), color, 1)
        canvas.vline(int(x), int(y), int(y + s), color, 1)
        canvas.vline(int(x + s - 1), int(y), int(y + s), color, 1)
    elif kind == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = s * 0.5 if i % 2 == 0 else s * 0.21
            pts.append((x + s * 0.5 + r * math.cos(ang),
                        y + s * 0.5 + r * math.sin(ang)))
        canvas.fill_polygon(pts, color)
    elif kind == "sun":
        fill_ellipse(canvas, x + s * 0.5, y + s * 0.25, s * 0.25, s * 0.25, color)
        arc_polyline(canvas, x + s * 0.5, y + s * 0.62, s * 0.5, s * 0.18,
                     math.pi, 2 * math.pi, 2, color)
        arc_polyline(canvas, x + s * 0.5, y + s * 0.82, s * 0.5, s * 0.18,
                     math.pi, 2 * math.pi, 2, color)


# ------------------------------------------------------------------ chart
def draw_chart(canvas, box, data, note, src):
    x0, y0, x1, y1 = box
    canvas.fill_rect(x0, y0, x1, y1, CARD)
    canvas.hline(x0, x1, y0, CARD_LINE, 1)
    canvas.hline(x0, x1, y1 - 1, CARD_LINE, 1)
    canvas.vline(x0, y0, y1, CARD_LINE, 1)
    canvas.vline(x1 - 1, y0, y1, CARD_LINE, 1)
    title_f = font(SANS_B)
    text_top(canvas, title_f, x0 + 10, y0 + 8, "BITCOIN, US$ — DAILY CLOSE", 11, INK)
    px0, py0 = x0 + 44, y0 + 30
    px1, py1 = x1 - 12, y1 - 60
    lo, hi = 40000, 60000
    grid_f = font(SANS)
    for v in (40000, 50000, 60000):
        gy = py1 - (v - lo) / (hi - lo) * (py1 - py0)
        canvas.hline(px0, px1, int(gy), CHART_GRID, 1)
        text_top(canvas, grid_f, x0 + 6, int(gy) - 5, f"{v // 1000}k", 10, MUTED)
    gy50 = py1 - (50000 - lo) / (hi - lo) * (py1 - py0)
    xx = px0
    while xx < px1:
        canvas.hline(xx, min(xx + 4, px1), int(gy50), RED, 1)
        xx += 8
    text_top(canvas, grid_f, px1 - 44, int(gy50) - 13, "$50,000", 10, RED)
    n = len(data)
    pts = []
    for i, (_, v) in enumerate(data):
        px = px0 + i * (px1 - px0) / (n - 1)
        py = py1 - (v - lo) / (hi - lo) * (py1 - py0)
        pts.append((px, py))
    canvas.polyline(pts, 3, CHART_LINE)
    lab_f = font(SANS_B)
    date_f = font(SANS)
    for (label, v), (px, py) in zip(data, pts):
        canvas.fill_circle(int(px), int(py), 4, CHART_LINE)
        text = f"${v:,}"
        tw = lab_f.text_width(text, 10)
        tx = min(max(px - tw / 2, px0), px1 - tw)
        canvas.fill_rect(tx - 2, py - 17, tx + tw + 2, py - 5, CARD)
        text_top(canvas, lab_f, tx, py - 16, text, 10, INK)
        dw = date_f.text_width(label, 10)
        dx = min(max(px - dw / 2, px0), px1 - dw)
        text_top(canvas, date_f, dx, py1 + 5, label, 10, MUTED)
    note_f = font(SANS_I)
    text_top(canvas, note_f, x0 + 10, y1 - 30, note, 11, INK)
    text_top(canvas, grid_f, x0 + 10, y1 - 15, src, 10, MUTED)


# ------------------------------------------------------------------ render
def render():
    c = Canvas(W, H, PAPER)

    # --- masthead
    y = 20
    title_f = font(SERIF_B)
    title = "THE WORLD IN ONE PAGE"
    tw = title_f.text_width(title, 50)
    text_top(c, title_f, (W - tw) / 2, y, title, 50, INK)
    y += 62
    c.hline(MARGIN, W - MARGIN, y, RED, 3)
    y += 8
    date_f = font(SANS_B)
    left = "SUNDAY, 6 DECEMBER 2026"
    right = "NINE STORIES  ·  FIVE CONTINENTS"
    text_top(c, date_f, MARGIN, y, left, 13, INK)
    rw = date_f.text_width(right, 13)
    text_top(c, date_f, W - MARGIN - rw, y, right, 13, INK)
    y += 22
    c.hline(MARGIN, W - MARGIN, y, RULE, 2)
    y += 12

    # --- lead story
    lead_top = y
    lead_h = 228
    chart_x0 = 676
    text_w = chart_x0 - MARGIN - 16
    kicker_f = font(SANS_B)
    text_top(c, kicker_f, MARGIN, y, LEAD["tag"], 13, RED)
    y += 20
    head_f = font(SERIF_B)
    lines = wrap(c, head_f, LEAD["headline"], 30, text_w, max_lines=2)
    y = draw_lines(c, head_f, lines, MARGIN, y, 30, INK, 36)
    y += 6
    body_f = font(SANS)
    lines = wrap(c, body_f, LEAD["body"], 15, text_w, max_lines=6)
    y = draw_lines(c, body_f, lines, MARGIN, y, 15, INK, 20)
    y += 8
    src_f = font(SANS_I)
    text_top(c, src_f, MARGIN, y, LEAD["source"], 12, MUTED)
    draw_chart(c, (chart_x0, lead_top, W - MARGIN, lead_top + lead_h),
               LEAD["chart"], LEAD["chart_note"], LEAD["chart_src"])
    y = lead_top + lead_h + 10
    c.hline(MARGIN, W - MARGIN, y, RULE, 2)
    y += 12

    # --- grid of 8 cards: 2 columns x 4 rows
    gap = 12
    card_w = (W - 2 * MARGIN - gap) // 2
    grid_top = y
    grid_bottom = H - 34
    card_h = (grid_bottom - grid_top - 3 * gap) // 4
    for i, card in enumerate(CARDS):
        row, col = divmod(i, 2)
        cx = MARGIN + col * (card_w + gap)
        cy = grid_top + row * (card_h + gap)
        c.fill_rect(cx, cy, cx + card_w, cy + card_h, CARD)
        c.hline(cx, cx + card_w, cy, CARD_LINE, 1)
        c.hline(cx, cx + card_w, cy + card_h - 1, CARD_LINE, 1)
        c.vline(cx, cy, cy + card_h, CARD_LINE, 1)
        c.vline(cx + card_w - 1, cy, cy + card_h, CARD_LINE, 1)
        c.hline(cx, cx + card_w, cy, card["accent"], 3)
        pad = 10
        ix = cx + pad
        iy = cy + pad
        tag_f = font(SANS_B)
        text_top(c, tag_f, ix, iy, card["tag"], 12, card["accent"])
        glyph(c, card["glyph"], cx + card_w - pad - 26, iy - 2, 26, card["accent"])
        iy += 19
        head_f = font(SERIF_B)
        lines = wrap(c, head_f, card["headline"], 18, card_w - 2 * pad, max_lines=2)
        iy = draw_lines(c, head_f, lines, ix, iy, 18, INK, 22)
        iy += 3
        body_f = font(SANS)
        lines = wrap(c, body_f, card["body"], 13, card_w - 2 * pad, max_lines=3)
        iy = draw_lines(c, body_f, lines, ix, iy, 13, INK, 17)
        src_f = font(SANS_I)
        text_top(c, src_f, ix, cy + card_h - pad - 12, card["source"], 11, MUTED)

    # --- footer
    foot_f = font(SANS)
    fw = foot_f.text_width(FOOTER, 11)
    text_top(c, foot_f, (W - fw) / 2, H - 24, FOOTER, 11, MUTED)
    return c


def check_coverage():
    """Fail loudly if any character in the page has no glyph in its font."""
    needed = {
        SERIF_B: set(), SERIF: set(), SANS_B: set(), SANS: set(), SANS_I: set(),
    }
    texts = [
        (SERIF_B, "THE WORLD IN ONE PAGE"),
        (SANS_B, "SUNDAY, 6 DECEMBER 2026"),
        (SANS_B, "NINE STORIES  ·  FIVE CONTINENTS"),
        (SANS_B, LEAD["tag"]),
        (SERIF_B, LEAD["headline"]),
        (SANS, LEAD["body"]),
        (SANS_I, LEAD["source"]),
        (SANS_B, "BITCOIN, US$ — DAILY CLOSE"),
        (SANS, "60k"),
        (SANS, "50k"),
        (SANS, "40k"),
        (SANS, "$50,000"),
        (SANS_B, "$58,935"),
        (SANS, "2 Dec"),
        (SANS_I, LEAD["chart_note"]),
        (SANS, LEAD["chart_src"]),
        (SANS, FOOTER),
    ]
    for card in CARDS:
        texts += [(SANS_B, card["tag"]), (SERIF_B, card["headline"]),
                  (SANS, card["body"]), (SANS_I, card["source"])]
    for name, text in texts:
        needed[name].update(text)
    missing = []
    for name, chars in needed.items():
        face = font(name)
        for ch in sorted(chars):
            if ch != " " and face.glyph_id(ch) == 0:
                missing.append((name, ch, hex(ord(ch))))
    if missing:
        raise SystemExit(f"missing glyphs: {missing}")


def main():
    check_coverage()
    out_dir = "/output" if os.path.isdir("/output") else os.path.join(HERE, "output")
    os.makedirs(out_dir, exist_ok=True)
    import hashlib
    import time
    t0 = time.time()
    img = render()
    path = os.path.join(out_dir, "entry.png")
    write_png(path, img.px, W, H)
    size = os.path.getsize(path)
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print(f"wrote {path} {W}x{H} {size} bytes sha256={digest} "
          f"in {time.time() - t0:.1f}s")
    assert size <= 1048576, size


if __name__ == "__main__":
    main()
