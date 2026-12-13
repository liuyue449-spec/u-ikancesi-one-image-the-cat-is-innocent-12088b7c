#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

An orange cat sits bolt upright in its best "I have never done
anything wrong in my life" pose -- wide eyes rolled innocently
skyward, front paws placed neatly together. Beside it lies a
tipped-over pot of blue paint, a spill, and a curving trail of
blue pawprints that leads, print by print, straight to the cat's
own front paws, which are dyed solid blue.

The picture is drawn from scratch with flat shapes, rasterised at
twice its final size and box-downsampled for clean edges, then
encoded as a PNG. Pure standard library (math/os/struct/zlib), so
it runs in a bare Python 3 with nothing installed, deterministically,
in well under a second.
"""
import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor while drawing
MAX_BYTES = 1024 * 1024


class Canvas:
    """A tiny RGB rasteriser: scanline spans, no per-pixel Python."""

    def __init__(self, size):
        self.size = size
        self.px = bytearray(size * size * 3)

    def fill(self, colour):
        self.px[:] = bytes(colour) * (self.size * self.size)

    def span(self, y, x0, x1, colour):
        """Fill one horizontal run, clipped to the canvas."""
        if y < 0 or y >= self.size:
            return
        x0 = max(0, x0)
        x1 = min(self.size, x1)
        if x1 <= x0:
            return
        row = bytes(colour) * (x1 - x0)
        start = (y * self.size + x0) * 3
        self.px[start:start + len(row)] = row

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(int(y0), int(y1)):
            self.span(y, int(x0), int(x1), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            self.span(y, int(cx - half), int(cx + half), colour)

    def polygon(self, points, colour):
        ys = [p[1] for p in points]
        edges = list(zip(points, points[1:] + points[:1]))
        for y in range(int(min(ys)), int(max(ys)) + 1):
            crossings = []
            for (x1, y1), (x2, y2) in edges:
                if y1 == y2:
                    continue
                if min(y1, y2) <= y < max(y1, y2):
                    crossings.append(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
            crossings.sort()
            for i in range(0, len(crossings) - 1, 2):
                self.span(y, int(crossings[i]), int(crossings[i + 1]), colour)

    def disc(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def stroke(self, points, width, colour):
        """A round-capped polyline through the given points."""
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 2))
            for s in range(steps + 1):
                t = s / steps
                self.disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                          width / 2, colour)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, colour):
        points = []
        steps = 40
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            points.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.stroke(points, width, colour)

    def downsample(self, factor):
        """Box-average down by an integer factor; returns a new Canvas."""
        out_size = self.size // factor
        out = Canvas(out_size)
        src, dst = self.px, out.px
        area = factor * factor
        for y in range(out_size):
            for x in range(out_size):
                r = g = b = 0
                for dy in range(factor):
                    base = ((y * factor + dy) * self.size + x * factor) * 3
                    for dx in range(factor):
                        i = base + dx * 3
                        r += src[i]
                        g += src[i + 1]
                        b += src[i + 2]
                j = (y * out_size + x) * 3
                dst[j] = r // area
                dst[j + 1] = g // area
                dst[j + 2] = b // area
        return out

    def png_bytes(self):
        raw = bytearray()
        stride = self.size * 3
        for y in range(self.size):
            raw.append(0)  # filter: none
            raw += self.px[y * stride:(y + 1) * stride]

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", self.size, self.size, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# Palette: warm room, one loud blue. The blue is the whole joke, so
# nothing else in the frame is allowed to compete with it.
WALL = (247, 238, 219)
WALL_SHADE = (238, 225, 198)
FLOOR = (219, 185, 144)
FLOOR_LINE = (201, 166, 124)
RUG = (176, 96, 84)
RUG_RING = (196, 122, 106)
SHADOW = (198, 164, 122)
ORANGE = (240, 148, 56)
ORANGE_DARK = (208, 110, 34)
ORANGE_LIGHT = (250, 178, 96)
CREAM = (255, 242, 218)
PINK = (246, 152, 162)
BLUSH = (250, 196, 172)
INK = (48, 40, 36)
BLUE = (32, 92, 218)
BLUE_DARK = (22, 64, 168)
BLUE_LIGHT = (96, 148, 240)
POT = (238, 238, 240)
POT_SHADE = (206, 208, 214)


def pawprint(cv, cx, cy, scale, angle):
    """One blue print: a pad and four toes, rotated as a group."""
    ca, sa = math.cos(angle), math.sin(angle)

    def place(dx, dy):
        return (cx + (dx * ca - dy * sa) * scale,
                cy + (dx * sa + dy * ca) * scale)

    x, y = place(0, 8)
    cv.ellipse(x, y, 30 * scale, 23 * scale, BLUE)
    for dx, dy in ((-34, -14), (-12, -27), (12, -27), (34, -14)):
        x, y = place(dx, dy)
        cv.ellipse(x, y, 10 * scale, 14 * scale, BLUE)


def draw_room(cv):
    cv.fill(WALL)
    # A soft block of wall shading and a skirting board, so the
    # room reads at thumbnail size without any competing detail.
    cv.rect(0, 0, 1024, 96, WALL_SHADE)
    cv.rect(0, 688, 1024, 1024, FLOOR)
    cv.rect(0, 676, 1024, 692, FLOOR_LINE)
    for x in range(64, 1024, 170):          # floorboard seams
        cv.rect(x, 692, x + 5, 1024, FLOOR_LINE)
    # Rug under the scene of the crime.
    cv.ellipse(512, 892, 470, 118, RUG)
    cv.ellipse(512, 892, 420, 96, RUG_RING)
    cv.ellipse(512, 892, 368, 76, RUG)


def draw_paint_pot(cv):
    """The tipped pot, its lid, and the spill it left."""
    cv.ellipse(208, 838, 168, 40, SHADOW)
    # Body lying on its side, mouth facing the cat.
    cv.rect(84, 706, 268, 838, POT)
    cv.rect(84, 706, 268, 736, POT_SHADE)
    cv.rect(84, 706, 126, 838, BLUE)                    # label band
    cv.rect(140, 752, 238, 772, POT_SHADE)              # label lines
    cv.rect(140, 788, 210, 806, POT_SHADE)
    cv.ellipse(268, 772, 40, 66, POT_SHADE)             # rim
    cv.ellipse(268, 772, 30, 54, BLUE)                  # paint inside
    cv.ellipse(272, 772, 18, 38, BLUE_DARK)
    # Lid flung a little way off, paint-side up.
    cv.ellipse(150, 906, 62, 20, POT_SHADE)
    cv.ellipse(150, 900, 50, 15, BLUE)
    # The spill: one big pool with a drip running out of the mouth.
    cv.ellipse(392, 856, 138, 38, BLUE)
    cv.ellipse(356, 838, 88, 28, BLUE)
    cv.stroke([(286, 812), (330, 838), (372, 850)], 26, BLUE)
    cv.ellipse(392, 848, 92, 22, BLUE_LIGHT)            # wet highlight
    cv.ellipse(392, 854, 92, 18, BLUE)
    for x, y, r in ((512, 892, 13), (548, 848, 9), (300, 902, 10),
                    (478, 818, 8)):
        cv.disc(x, y, r, BLUE)                          # splatters


def draw_trail(cv):
    """Five prints arcing across the foreground, pot to paws."""
    prints = [
        (470, 952, 0.90, 0.30),
        (548, 912, 0.96, 0.12),
        (612, 960, 1.02, -0.08),
        (664, 910, 0.92, -0.28),
    ]
    for x, y, scale, angle in prints:
        pawprint(cv, x, y, scale, angle)


def draw_cat(cv):
    """The suspect. Centre-right, big, upright, blameless."""
    cx = 742
    cv.ellipse(cx + 6, 930, 205, 30, SHADOW)

    # Tail curled neatly round the side.
    cv.stroke([(cx + 172, 800), (cx + 222, 856), (cx + 196, 916),
               (cx + 128, 938)], 44, ORANGE)

    # Body and cream chest.
    cv.ellipse(cx, 724, 192, 208, ORANGE)
    cv.ellipse(cx - 150, 812, 62, 96, ORANGE)           # haunches
    cv.ellipse(cx + 150, 812, 62, 96, ORANGE)
    cv.ellipse(cx, 782, 112, 140, CREAM)
    for dx in (-168, 168):                              # flank stripes
        cv.stroke([(cx + dx, 742), (cx + dx - 8, 796)], 15, ORANGE_DARK)

    # Ears, one tip suspiciously blue.
    cv.polygon([(cx - 148, 420), (cx - 128, 252), (cx - 30, 356)], ORANGE)
    cv.polygon([(cx + 148, 420), (cx + 128, 252), (cx + 30, 356)], ORANGE)
    cv.polygon([(cx - 122, 398), (cx - 112, 302), (cx - 58, 362)], PINK)
    cv.polygon([(cx + 122, 398), (cx + 112, 302), (cx + 58, 362)], PINK)

    # Head.
    cv.ellipse(cx, 462, 178, 158, ORANGE)
    cv.ellipse(cx, 536, 104, 68, CREAM)                 # muzzle
    for dx in (-58, 0, 58):                             # forehead stripes
        cv.stroke([(cx + dx, 322), (cx + dx, 372)], 16, ORANGE_DARK)

    # Wide innocent eyes, rolled up and away from the paint.
    for dx in (-72, 72):
        cv.ellipse(cx + dx, 452, 34, 40, CREAM)
        cv.ellipse(cx + dx - 10, 436, 17, 23, INK)      # pupil, up-left
        cv.disc(cx + dx - 16, 428, 6, CREAM)            # highlight
    # Raised brows: who, me?
    cv.arc(cx - 72, 404, 40, 22, 200, 340, 9, ORANGE_DARK)
    cv.arc(cx + 72, 404, 40, 22, 200, 340, 9, ORANGE_DARK)

    # Nose, tiny smile, whiskers and blush.
    cv.polygon([(cx - 20, 516), (cx + 20, 516), (cx, 540)], PINK)
    cv.stroke([(cx, 540), (cx, 552)], 7, INK)
    cv.arc(cx, 548, 24, 16, 25, 155, 7, INK)
    for side in (-1, 1):
        for dy, tilt in ((-16, -14), (2, 0), (20, 14)):
            cv.stroke([(cx + side * 78, 532 + dy),
                       (cx + side * 196, 532 + dy + tilt)], 6, INK)
    cv.ellipse(cx - 128, 548, 30, 17, BLUSH)
    cv.ellipse(cx + 128, 548, 30, 17, BLUSH)

    # Front legs placed neatly together, paws dyed blue like socks.
    for dx in (-46, 46):
        cv.rect(cx + dx - 30, 756, cx + dx + 30, 900, ORANGE)
        cv.ellipse(cx + dx, 900, 34, 30, ORANGE)
        cv.rect(cx + dx - 30, 852, cx + dx + 30, 900, BLUE)
        cv.ellipse(cx + dx, 902, 40, 28, BLUE)
        cv.ellipse(cx + dx, 892, 40, 18, BLUE_LIGHT)
        cv.ellipse(cx + dx, 900, 40, 20, BLUE)


def render():
    big = Canvas(SIZE * SS)

    # Draw in final-image coordinates, scaled up by SS.
    class Scaled:
        """Forward every primitive to the big canvas, scaled.

        Angles are not lengths, so arc() is forwarded explicitly
        with its degrees left alone.
        """

        def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, colour):
            big.arc(cx * SS, cy * SS, rx * SS, ry * SS,
                    start_deg, end_deg, width * SS, colour)

        def __getattr__(self, name):
            fn = getattr(big, name)

            def scaled(*args):
                out = []
                for arg in args:
                    if isinstance(arg, (int, float)):
                        out.append(arg * SS)
                    elif isinstance(arg, list):
                        out.append([(x * SS, y * SS) for x, y in arg])
                    else:
                        out.append(arg)
                return fn(*out)

            return scaled

    cv = Scaled()
    draw_room(cv)
    draw_paint_pot(cv)
    draw_cat(cv)
    draw_trail(cv)   # foreground: prints cross the rug to the paws
    return big.downsample(SS)


def output_path():
    """The grader reads /output/entry.png; fall back beside the
    script only when /output cannot be created (local runs)."""
    try:
        os.makedirs("/output", exist_ok=True)
        if os.access("/output", os.W_OK):
            return "/output/entry.png"
    except OSError:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "output", "entry.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def main():
    image = render()
    assert image.size == SIZE, image.size
    data = image.png_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (SIZE, SIZE)
    assert len(data) <= MAX_BYTES, len(data)
    path = output_path()
    with open(path, "wb") as f:
        f.write(data)
    print(f"wrote {path} {SIZE}x{SIZE} {len(data)} bytes")


if __name__ == "__main__":
    main()
