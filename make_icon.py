#!/usr/bin/env python3
"""Generate scratchpad.ico - a notepad-with-pencil icon for the Scratchpad app.

Pure standard library (struct + zlib): draws the icon with simple vector
shapes at subpixel resolution, supersamples for antialiasing, packs the
result into a multi-size .ico (16-256 px, PNG-compressed frames).

Run:  python make_icon.py
"""

import struct
import zlib

ICON_SIZES = [16, 24, 32, 48, 64, 128, 256]

# ---- drawing helpers (normalized 0..1 coordinates) ------------------------

def in_rounded_rect(nx, ny, x0, y0, x1, y1, r):
    """True if (nx, ny) is inside the rounded rectangle."""
    if nx < x0 or nx > x1 or ny < y0 or ny > y1:
        return False
    qx = min(max(nx, x0 + r), x1 - r)
    qy = min(max(ny, y0 + r), y1 - r)
    dx, dy = nx - qx, ny - qy
    return dx * dx + dy * dy <= r * r


def seg_dist(px, py, ax, ay, bx, by):
    """Distance from (px, py) to the segment A-B."""
    dx, dy = bx - ax, by - ay
    seg2 = dx * dx + dy * dy
    if seg2 == 0:
        return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
    t = ((px - ax) * dx + (py - ay) * dy) / seg2
    t = min(max(t, 0.0), 1.0)
    return abs((px - ax) * dy - (py - ay) * dx) / (seg2 ** 0.5)


def in_tri(px, py, a, b, c):
    def cross(o, p, qx, qy):
        return (p[0] - o[0]) * (qy - o[1]) - (p[1] - o[1]) * (qx - o[0])
    d1 = cross(a, b, px, py)
    d2 = cross(b, c, px, py)
    d3 = cross(c, a, px, py)
    has_neg = d1 < 0 or d2 < 0 or d3 < 0
    has_pos = d1 > 0 or d2 > 0 or d3 > 0
    return not (has_neg and has_pos)


# ---- icon geometry ---------------------------------------------------------

PAGE = (0.20, 0.13, 0.85, 0.90, 0.05)          # x0, y0, x1, y1, corner radius
TEXT_LINES = [                                 # (y, right edge) of gray lines
    (0.26, 0.72), (0.35, 0.72), (0.44, 0.72), (0.53, 0.60), (0.62, 0.66),
]
PENCIL_A = (0.30, 0.75)                        # back end (eraser)
PENCIL_B = (0.78, 0.27)                        # front end (tip)
PENCIL_HW = 0.050

# pencil colors - the body matches the app's orange slider accent
ERASER = (240, 98, 146)
BAND = (176, 176, 176)
BODY = (255, 140, 0)
TIP = (70, 70, 70)


def pencil(nx, ny):
    ax, ay = PENCIL_A
    bx, by = PENCIL_B
    dx, dy = bx - ax, by - ay
    seg2 = dx * dx + dy * dy
    t = ((nx - ax) * dx + (ny - ay) * dy) / seg2
    t = min(max(t, 0.0), 1.0)
    px = ax + t * dx
    py = ay + t * dy
    d = abs((nx - px) * dy - (ny - py) * dx) / (seg2 ** 0.5)
    hw = PENCIL_HW
    if t > 0.80:                               # taper to a point at the tip
        hw *= max(0.10, 1.0 - (t - 0.80) / 0.20)
    if d > hw:
        return None
    if t < 0.10:
        c = ERASER
    elif t < 0.16:
        c = BAND
    elif t < 0.84:
        c = BODY
    else:
        c = TIP
    if d > hw - 0.010:                         # dark outline for a crisp edge
        c = tuple(int(v * 0.55) for v in c)
    return (c[0], c[1], c[2], 255)


def sample(nx, ny):
    """Color of one point, or None for transparent. (r, g, b, a) each 0-255."""
    c = pencil(nx, ny)                         # pencil lies on top of the page
    if c:
        return c
    if in_tri(nx, ny, (0.70, 0.13), (0.85, 0.13), (0.85, 0.28)):
        # folded corner of the sheet, with a slightly darker fold line
        if seg_dist(nx, ny, 0.70, 0.13, 0.85, 0.28) < 0.012:
            return (196, 196, 196, 255)
        return (230, 230, 230, 255)
    if in_rounded_rect(nx, ny, *PAGE):
        x0, y0, x1, y1, r = PAGE
        inside = in_rounded_rect(nx, ny, x0 + 0.008, y0 + 0.008,
                                 x1 - 0.008, y1 - 0.008, r - 0.008)
        if not inside:                         # page border
            return (140, 145, 152, 255)
        for (ly, right) in TEXT_LINES:         # gray writing lines
            if abs(ny - ly) < 0.010 and x0 + 0.10 <= nx <= right:
                return (201, 201, 201, 255)
        return (253, 253, 253, 255)            # paper white
    if in_rounded_rect(nx, ny, PAGE[0] + 0.022, PAGE[1] + 0.026,
                       PAGE[2] + 0.022, PAGE[3] + 0.026, PAGE[4]):
        return (60, 60, 70, 80)                # soft drop shadow
    return None


# ---- PNG + ICO encoding ----------------------------------------------------

def png_chunk(ctype, data):
    return (struct.pack(">I", len(data)) + ctype + data
            + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF))


def make_png(size, sub=3):
    """Render one size as a PNG (RGBA, 8-bit). Sub=3 -> 3x3 supersampling."""
    rows = bytearray()
    for py in range(size):
        rows.append(0)                         # filter: none
        for px in range(size):
            sr = sg = sb = sa = 0
            for i in range(sub):
                for j in range(sub):
                    nx = (px + (i + 0.5) / sub) / size
                    ny = (py + (j + 0.5) / sub) / size
                    col = sample(nx, ny)
                    if col is None:
                        continue
                    r, g, b, a = col
                    sr += r * a                # premultiplied accumulation
                    sg += g * a
                    sb += b * a
                    sa += a
            n = sub * sub
            a = sa / n
            if a <= 0:
                rows.extend((0, 0, 0, 0))
            else:
                rows.extend((round(sr / sa), round(sg / sa),
                             round(sb / sa), round(a)))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + png_chunk(b"IHDR", ihdr)
            + png_chunk(b"IDAT", zlib.compress(bytes(rows), 9))
            + png_chunk(b"IEND", b""))


def make_ico(sizes):
    images = [make_png(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))
    entries = b""
    offset = 6 + 16 * len(images)
    for s, img in zip(sizes, images):
        entries += struct.pack("<BBBBHHII",
                               s % 256, s % 256, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    return header + entries + b"".join(images)


if __name__ == "__main__":
    ico = make_ico(ICON_SIZES)
    with open("scratchpad.ico", "wb") as f:
        f.write(ico)
    # Also save a big PNG so the icon can be previewed in a browser/editor.
    with open("scratchpad_icon_preview.png", "wb") as f:
        f.write(make_png(256))
    print(f"wrote scratchpad.ico ({len(ico)} bytes, {len(ICON_SIZES)} sizes) "
          f"and scratchpad_icon_preview.png")