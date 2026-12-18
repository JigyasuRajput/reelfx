"""SHADERS: looks painted on the person, on the background or on the whole picture, frame by frame.

  outline   striped lines spread out from the body over the background, like a contour map
  halftone  black ink dots on paper, over a flat colour that changes as you talk
  thermal   heat-camera colours with a warm glow round the body
  silver    the person turns to polished metal, with light sliding over it
  paper     a photo cut out of paper: torn white edge, creases, a shadow on the room (or on a crumpled sheet), moving like stop motion
  galaxy    the person is made of deep space: nebula clouds and stars drift through them

Each shader on the timeline becomes one opaque clip (assets/shaders/<name>.mp4), made from cam.mp4 and the cutout with numpy
before the page is built. So the app's preview, the snapshots and the render all show exactly the same thing, and a shader that
did not change is never made twice."""
import hashlib, json, os, subprocess
import numpy as np
from .util import log

FPS = 30
NAMES = {'outline': 'Outline Echo', 'halftone': 'Pop Halftone', 'thermal': 'Thermal', 'silver': 'Silver', 'paper': 'Paper Cutout', 'galaxy': 'Galaxy'}
ON = {'outline': ['background'], 'halftone': ['person', 'background', 'all'], 'thermal': ['person', 'background', 'all'],
      'silver': ['person', 'all'], 'paper': ['person', 'background', 'all'], 'galaxy': ['person', 'background', 'all']}   # first = default
COLORS = {                                              # first = default
    'outline': {'lime': ('#c6f135', '#0c0d0a'), 'white': ('#f4f3ee', '#0b0b0d'), 'orange': ('#ff6a2b', '#120705'), 'violet': ('#a98bff', '#0b0716'), 'sky': ('#4cc9ff', '#04101a')},
    'halftone': {'mix': ('#2b2bff', '#ff5a1f', '#ffd21f', '#19c37d'), 'blue': ('#2b2bff',), 'orange': ('#ff5a1f',), 'yellow': ('#ffd21f',), 'green': ('#19c37d',), 'pink': ('#ff4f9a',)},
    'thermal': {'heat': ('#0b1ea8', '#1769ff', '#19d3ff', '#37e08a', '#f6ee3b', '#ff8a1c', '#f3321c'),
                'ice': ('#06102e', '#0f2f8f', '#1e7bff', '#62d6ff', '#c9f6ff', '#ffffff'),
                'acid': ('#12002e', '#5a12b8', '#e01fb0', '#ff6a3d', '#ffe14a', '#f7ffd6')},
    'silver': {'silver': ('#07080b', '#59616d', '#c3cad4', '#ffffff'), 'gold': ('#140800', '#8a4d08', '#f0b53a', '#fff6cf'),
               'rose': ('#16060a', '#8c4250', '#eda9a4', '#fff1ec'), 'steel': ('#02050c', '#1f3350', '#7793b8', '#eef6ff')},
    'paper': {'cream': ('#eadfc8',), 'kraft': ('#c39a6b',), 'blue': ('#3f6fd8',), 'red': ('#d9483b',), 'green': ('#4f9a6a',)},
    'galaxy': {'cosmic': ('#05031a', '#2a1590', '#b02bd6', '#ff7ac2', '#62b8ff'), 'blue': ('#020818', '#0b2f8a', '#1f7bff', '#8fe3ff', '#b79bff'),
               'ember': ('#0d0410', '#5a1240', '#e2452f', '#ffc069', '#4fb7c9'), 'aurora': ('#02100f', '#0b4a52', '#1fc98a', '#c8ff9e', '#7c6bff')},
}
PAPER, INK = np.array([247, 242, 224], np.float32), np.array([16, 14, 18], np.float32)
rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def options(kind, on=None, color=None):
    """Known values only, whatever was asked for -> (on, color)."""
    return (on if on in ON[kind] else ON[kind][0]), (color if color in COLORS[kind] else next(iter(COLORS[kind])))


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def box(x, r):
    """Box blur of a 2D array, radius r px (three of them look like a gaussian)."""
    if r < 1:
        return x
    for ax in (0, 1):
        n = x.shape[ax]
        c = np.cumsum(np.concatenate([np.zeros_like(np.take(x, [0], ax)), x], ax), ax, dtype=np.float32)
        hi, lo = np.minimum(np.arange(n) + r + 1, n), np.maximum(np.arange(n) - r, 0)
        shape = [1, 1]; shape[ax] = n
        x = (np.take(c, hi, ax) - np.take(c, lo, ax)) / (hi - lo).reshape(shape).astype(np.float32)
    return x


def blur(x, r):
    return box(box(box(x, r), r), r)


def grow(x, H, W):
    """A small 2D map, stretched smoothly to H x W."""
    h, w = x.shape
    y, z = np.linspace(0, h - 1, H, dtype=np.float32), np.linspace(0, w - 1, W, dtype=np.float32)
    y0, z0 = np.minimum(y.astype(int), h - 2), np.minimum(z.astype(int), w - 2)
    fy, fz = (y - y0)[:, None], (z - z0)[None]
    top = x[y0][:, z0] * (1 - fz) + x[y0][:, z0 + 1] * fz
    bot = x[y0 + 1][:, z0] * (1 - fz) + x[y0 + 1][:, z0 + 1] * fz
    return top * (1 - fy) + bot * fy


def distance(mask):
    """Distance of every cell to the nearest cell of the mask (exact, small maps only)."""
    h, w = mask.shape
    if not mask.any():
        return np.full((h, w), float(h + w), np.float32)
    far = np.where(mask, 0.0, 1e6).astype(np.float32)
    dx, dy = np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)
    row = (far[:, None, :] + (dx[:, None] - dx[None]) ** 2).min(2)
    return np.sqrt((row.T[:, None, :] + (dy[:, None] - dy[None]) ** 2).min(2).T)


# ---------------------------------------------------------------- the three looks: frame (float RGB), alpha 0-1 -> frame

class Outline:
    def __init__(s, W, H, color, beats):
        s.W, s.H, s.k = W, H, min(W, H) / 1080
        s.a, s.b = (rgb(c) for c in COLORS['outline'][color])
        s.field = None
        s.q = 10                                       # the distance map is made on a 1/10 grid

    def __call__(s, f, m, t, i):
        q, k = s.q, s.k
        h, w = s.H // q, s.W // q
        small = m[:h * q, :w * q].reshape(h, q, w, q).mean((1, 3))
        d = distance(small > 0.5)
        near, far = blur(d, 1), blur(d, 6)             # close to the body the lines follow it; further out the corners round off
        d = near + (far - near) * smooth(near, 4, 22)
        s.field = d if s.field is None else s.field * 0.6 + d * 0.4        # steady lines: the body moves, they follow softly
        d = grow(s.field, s.H, s.W) * q
        # rings travel outwards; they start a little away from the body and get wider with distance
        u = np.maximum(d - 26 * k, 0) ** 0.9
        per = 47 * k
        wave = np.sin((u - t * 95 * k) / per * 2 * np.pi)
        soft = 9.0 / (per * 0.9)
        line = smooth(wave, -soft, soft)[..., None]
        bg = s.a * line + s.b * (1 - line)
        bg *= (0.5 + 0.5 * smooth(d, 0, 70 * k))[..., None]                # a soft shadow round the body
        r = (t / 0.4) ** 1.6 * (s.W + s.H) * 0.75                          # they open like an iris
        opening = smooth(r - d, 0, 60 * k)[..., None] if t < 0.5 else 1.0
        bg = bg * opening + f * (1 - opening)
        a = m[..., None]
        return f * a + bg * (1 - a)


class Halftone:
    def __init__(s, W, H, color, beats, on='person'):
        s.k, s.on, s.beats = min(W, H) / 1080, on, beats
        s.cols = [rgb(c) for c in COLORS['halftone'][color]]
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        p = 9.5 * s.k * np.sqrt(2)                      # dots on a 45 degree grid, about 9.5 px apart on a 1080 frame
        s.grid = (np.cos(2 * np.pi * (x + y) / (p * np.sqrt(2))) + np.cos(2 * np.pi * (x - y) / (p * np.sqrt(2)))) / 4 + 0.5
        s.lut = None

    def __call__(s, f, m, t, i):
        g = f @ np.array([0.299, 0.587, 0.114], np.float32)
        where = m if s.on == 'person' else 1 - m if s.on == 'background' else np.ones_like(m)
        if s.lut is None:                               # stretch the tones of what is painted once, so nothing flickers
            v = g[where > 0.6] if (where > 0.6).sum() > 500 else g.ravel()
            s.lut = (np.percentile(v, 4), np.percentile(v, 50), np.percentile(v, 97))
        lo, mid, hi = s.lut
        detail = g + (g - blur(g, max(round(7 * s.k), 1))) * 1.5               # crisp features, like a screen print
        x = np.clip((detail - lo) / max(hi - lo, 1), 0, 1)
        gam = np.clip(np.log(0.43) / np.log(np.clip((mid - lo) / max(hi - lo, 1), 0.05, 0.95)), 0.45, 1.6)
        x = smooth(x ** gam, 0.03, 0.95)
        paper = smooth(x - s.grid * 0.96 - 0.02, -0.07, 0.07)[..., None]
        ink = PAPER * paper + INK * (1 - paper)
        col = s.cols[sum(b <= t for b in s.beats) % len(s.cols)]
        a = m[..., None]
        if s.on == 'person':
            return ink * a + col * (1 - a)
        if s.on == 'background':
            return f * a + (col * paper + INK * (1 - paper)) * (1 - a)
        return col * paper + INK * (1 - paper)


class Thermal:
    def __init__(s, W, H, color, beats, on='person'):
        s.k, s.on, s.cdf = min(W, H) / 1080, on, None
        stops = np.stack([rgb(c) for c in COLORS['thermal'][color]])
        at = np.linspace(0, 1, len(stops))
        s.map = np.stack([np.interp(np.linspace(0, 1, 256), at, stops[:, j]) for j in range(3)], 1).astype(np.float32)

    def __call__(s, f, m, t, i):
        g = f @ np.array([0.45, 0.45, 0.1], np.float32)
        where = m if s.on == 'person' else 1 - m if s.on == 'background' else np.ones_like(m)
        if s.cdf is None:                               # spread the colours evenly over what is painted (any skin, any clothes)
            v = g[where > 0.6] if (where > 0.6).sum() > 500 else g.ravel()
            h = np.histogram(v, 256, (0, 256))[0].astype(np.float32)
            s.cdf = np.interp(np.arange(256), np.arange(256), np.cumsum(h) / max(h.sum(), 1)) * 0.75 + np.linspace(0, 1, 256) * 0.25
        soft = g * 0.35 + blur(g, max(round(5 * s.k), 1)) * 0.65              # heat has no hard edges
        v = np.interp(np.clip(soft, 0, 255), np.arange(256), s.cdf)
        v = np.clip(v + 0.02 * np.sin(t * 5), 0, 1)                           # it breathes a little
        heat = s.map[(v * 255).astype(np.uint8)]
        line = np.clip((blur(g, 2) - g) / 40, 0, 1)[..., None]
        heat = heat * (1 - 0.55 * line)                                       # keep eyes and mouth readable
        if s.on == 'all':
            return heat
        a = m[..., None]
        if s.on == 'background':
            return f * a + heat * (1 - a)
        glow = np.clip(blur(m, max(round(17 * s.k), 2)) * 1.5, 0, 1)[..., None] * (0.85 + 0.15 * np.sin(t * 6))
        bg = f * (1 - glow * 0.8) + s.map[-1] * 0.45 * glow + np.array([255, 120, 190], np.float32) * 0.45 * glow
        return heat * a + bg * (1 - a)


def slope(h):
    """How steep a height map is, per px -> (dx, dy)."""
    gx, gy = np.zeros_like(h), np.zeros_like(h)
    gx[:, 1:-1] = (h[:, 2:] - h[:, :-2]) / 2
    gy[1:-1] = (h[2:] - h[:-2]) / 2
    return gx, gy


def cells(m, q):
    """The mask on a 1/q grid."""
    h, w = m.shape[0] // q, m.shape[1] // q
    return m[:h * q, :w * q].reshape(h, q, w, q).mean((1, 3))


class Silver:
    def __init__(s, W, H, color, beats, on='person'):
        s.W, s.H, s.k, s.on, s.lut = W, H, min(W, H) / 1080, on, None
        stops = np.stack([rgb(c) for c in COLORS['silver'][color]])
        s.map = np.stack([np.interp(np.linspace(0, 1, 256), [0, 0.36, 0.72, 1], stops[:, j]) for j in range(3)], 1).astype(np.float32)
        # the room a polished thing would mirror: dark floor, a bright horizon, a dark band, soft boxes above
        s.env = np.interp(np.linspace(0, 1, 512), [0, .12, .24, .34, .42, .50, .56, .66, .76, .84, .92, 1],
                          [.10, .42, .18, .55, .98, .80, .16, .40, .95, .62, .28, .85]).astype(np.float32)

    def __call__(s, f, m, t, i):
        k = s.k
        g = f @ np.array([0.35, 0.5, 0.15], np.float32)
        where = m if s.on == 'person' else np.ones_like(m)
        if s.lut is None:
            v = g[where > 0.6] if (where > 0.6).sum() > 500 else g.ravel()
            s.lut = (np.percentile(v, 2), np.percentile(v, 50), np.percentile(v, 98))
        lo, mid, hi = s.lut
        x = np.clip((g - lo) / max(hi - lo, 1), 0, 1)
        x = x ** np.clip(np.log(0.45) / np.log(np.clip((mid - lo) / max(hi - lo, 1), 0.05, 0.95)), 0.4, 1.5)      # dark clothes and dark skin too
        if s.on == 'person':                            # pale skin and dark clothes are the same metal: even out the big differences
            around = blur(x * m, max(round(38 * k), 2)) / np.maximum(blur(m, max(round(38 * k), 2)), 0.05)
        else:
            around = blur(x, max(round(38 * k), 2))
        x = np.clip(0.47 + (x - around) * 1.25 + (around - 0.47) * 0.30, 0, 1)
        # its shape: light and dark of the picture as bumps, and the body swelling up from its outline
        big, fine = blur(x, max(round(9 * k), 1)), blur(x, max(round(2.5 * k), 1))
        bx, by = slope(big)
        dx, dy = slope(fine)
        nx, ny = bx * 34 * k + dx * 5 * k, by * 34 * k + dy * 5 * k
        if s.on == 'person':
            rx, ry = slope(blur(m, max(round(16 * k), 2)))
            nx, ny = nx + rx * 34 * k, ny + ry * 34 * k
        u = 0.50 + 0.30 * np.tanh(ny * 1.5) + 0.20 * np.tanh(nx * 1.5) + 0.40 * (big - 0.5) + 0.05 * np.sin(t * 2.2)
        mirror = s.env[(np.clip(u, 0, 1) * 511).astype(np.int16)]
        crisp = np.clip((x - blur(x, max(round(6 * k), 1))) * 2.2, -0.5, 0.5)            # eyes, mouth, folds stay readable
        v = 0.62 * mirror + 0.46 * smooth(fine, 0.02, 0.98) + crisp * 0.75 + 0.03
        v = v + 0.32 * smooth(v, 0.66, 1.0) * mirror - 0.10 * smooth(-v, -0.35, 0)           # hot highlights, deep darks
        # a bar of light slides over it every 1.6 s
        yy, xx = np.ogrid[0:s.H, 0:s.W]
        d = (xx + yy * 0.45) / (s.W + s.H * 0.45) - ((t / 1.6) % 1 * 1.5 - 0.25)
        v = v + 0.30 * np.exp(-(d / 0.035) ** 2).astype(np.float32) * (0.35 + 0.65 * mirror)
        metal = s.map[(np.clip(v, 0, 1) * 255).astype(np.uint8)]
        if s.on == 'all':
            return metal
        a = smooth(m, 0.08, 0.55)[..., None]            # blurred hands are see-through in the cutout: metal is not
        return metal * a + f * 0.82 * (1 - a)


class Paper:
    def __init__(s, W, H, color, beats, on='person'):
        s.W, s.H, s.k, s.on, s.held = W, H, min(W, H) / 1080, on, None
        s.col = rgb(COLORS['paper'][color][0])
        rnd = np.random.default_rng(7)
        s.grain = blur(rnd.standard_normal((H, W), np.float32), 1) * 4
        s.sheet, s.skin = s.crumple(rnd, 70, 0.42), s.crumple(rnd, 34, 0.40)
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        p = 7 * s.k                                     # the fine dots of a magazine print
        s.dots = np.sin(2 * np.pi * (x + y * 0.5) / p) * np.sin(2 * np.pi * (y - x * 0.5) / p)
        rough = lambda n: grow(rnd.standard_normal((max(round(H / (n * s.k)), 3), max(round(W / (n * s.k)), 3))).astype(np.float32), H, W)
        s.tear = [rough(46) * 5 + rough(15) * 2.4 + rough(5) * 1.2 for _ in range(3)]      # three torn edges, taking turns

    def crumple(s, rnd, n, size):
        """Light on a sheet that was crumpled and opened again: long creases, bright on one side and dark on the other (1 = flat)."""
        h, w = s.H // 2, s.W // 2
        y, x = np.mgrid[0:h, 0:w].astype(np.float32) / h
        wob = lambda a: grow(rnd.standard_normal((6, 10)).astype(np.float32), h, w) * a
        x, y = x + wob(0.012), y + wob(0.012)
        out = wob(0.5)                                  # the sheet is not quite flat either
        for _ in range(n):
            px, py, c = rnd.uniform(0, w / h), rnd.uniform(0, 1), rnd.uniform(0, np.pi)
            long, force = size * rnd.uniform(0.35, 1.0), rnd.choice([-1, 1]) * rnd.uniform(0.35, 1.0)
            d = ((y - py) * np.cos(c) - (x - px) * np.sin(c)) * h
            along = ((x - px) * np.cos(c) + (y - py) * np.sin(c)) / long
            fade = np.exp(-along ** 4)
            out += force * fade * np.sign(d) * (0.9 * np.exp(-np.abs(d) / 26) + 1.5 * np.exp(-np.abs(d) / 3.5))
        return 1 + grow(blur(out, 1), s.H, s.W) * 0.055

    def __call__(s, f, m, t, i):
        if i % 3 and s.held is not None:                # ten pictures a second, like stop motion
            return s.held
        k, step = s.k, i // 3
        sheet = (s.col * s.sheet[..., None] + s.grain[..., None])
        if s.on == 'background':
            near = np.clip(blur(m, max(round(16 * k), 2)) * 1.1, 0, 1)[..., None]
            a = m[..., None]
            s.held = f * a + sheet * (1 - 0.45 * near) * (1 - a)
            return s.held
        # the photo, printed: fewer tones, more contrast, the ink a little uneven
        g = (f @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
        x = np.clip((g[..., 0] + (g[..., 0] - blur(g[..., 0], max(round(5 * k), 1))) * 1.1) / 255, 0, 1) ** 0.8
        x, n = x + s.dots * 0.05, 6                     # fewer tones, made of fine print dots
        x = x * 0.5 + (np.floor(x * n) + smooth(x * n - np.floor(x * n), 0.2, 0.8)) / n * 0.5
        tint = np.clip(f / np.maximum(g, 12), 0.55, 1.6) * 0.8 + 0.2          # the colours stay, a little faded
        photo = np.array([40, 35, 38], np.float32) + x[..., None] * tint * np.array([212, 208, 196], np.float32)
        photo = photo * s.skin[..., None] + (s.skin[..., None] - 1) * 90 + s.grain[..., None] * 2.2
        # a white torn edge round the body
        q = max(round(6 * k), 2)
        d = grow(blur(distance(cells(m, q) > 0.35), 1), s.H, s.W) * q
        e = d + s.tear[step % 3] * k
        edge = (1 - smooth(e, 21 * k, 23.5 * k))[..., None]
        fibre = smooth(e, 12 * k, 21 * k)[..., None]
        white = np.array([250, 247, 239], np.float32) * (1 - 0.10 * fibre) * s.skin[..., None] + s.grain[..., None] * 1.5
        base = sheet if s.on == 'all' else f
        off = max(round(15 * k), 1)                     # its shadow falls down and to the right
        sh = blur(np.pad(edge[..., 0], ((off, 0), (off, 0)), mode='edge')[:s.H, :s.W], max(round(8 * k), 1))[..., None]
        out = base * (1 - 0.5 * sh)
        out = out * (1 - edge) + white * edge
        a = smooth(m, 0.15, 0.55)[..., None]
        s.held = out * (1 - a) + photo * a
        return s.held


class Galaxy:
    def __init__(s, W, H, color, beats, on='person'):
        s.W, s.H, s.k, s.on, s.lut = W, H, min(W, H) / 1080, on, None
        rnd, k = np.random.default_rng(11), s.k
        s.h, s.w = H + round(160 * k), W + round(640 * k)         # a sky larger than the picture, so it can drift for 20 s
        z, full = (1.0, 0.0) if on == 'background' else (0.62, 1.0)      # inside a body: smaller clouds and more of them
        dark, deep, mid, light, other = (rgb(c) for c in COLORS['galaxy'][color])

        def cloud(size, octaves, ridge=False):
            """Cloud noise, 0-1. Made at half size: clouds are soft."""
            h, w, out, total = s.h // 2, s.w // 2, 0, 0
            for o in range(octaves):
                n = size * z * k / 2 / 2 ** o
                g = grow(blur(rnd.standard_normal((int(h / n) + 4, int(w / n) + 4)).astype(np.float32), 1) * 2.6, h, w)
                out, total = out + (1 - np.abs(g) * 1.3 if ridge else g) * 0.55 ** o, total + 0.55 ** o
            return out / total

        h, w = s.h // 2, s.w // 2
        y, x = np.mgrid[0:h, 0:w]
        bend = [(cloud(420, 3) * 120 * k).astype(int) for _ in range(2)]                      # everything swirls the same way
        mirror = lambda q, n: (n - 1) - np.abs((n - 1) - np.abs(q) % (2 * n - 2))
        swirl = lambda a: a[mirror(y + bend[0], h), mirror(x + bend[1], w)]
        gas, veil, tint, dust = swirl(cloud(300, 6)), swirl(cloud(240, 5, True)), cloud(360, 3), swirl(cloud(200, 6, True))
        a = smooth(gas, -0.55 - 0.45 * full, 0.75 - 0.30 * full)[..., None]
        b = smooth(veil + gas * 0.35, 0.40 - 0.16 * full, 1.05 - 0.05 * full)[..., None]
        c = smooth(tint, 0.0 - 0.25 * full, 0.9 - 0.45 * full)[..., None]
        sky = dark * (1 - a) + (deep * (1 - c) + other * 0.55 * c) * a
        sky = sky + mid * (b * (1 - 0.6 * c)) * 0.95 + other * (b * c) * 0.75 + light * b ** 3 * (0.75 - 0.4 * full)
        sky = sky * (1 - (0.62 - 0.2 * full) * smooth(dust - gas * 0.3, 0.62, 1.05)[..., None])              # dark lanes of dust
        s.sky = np.stack([grow(sky[..., j], s.h, s.w) for j in range(3)], 2)
        # stars: fine ones that stay, two sets that twinkle, and a few big ones with rays
        def stars(n, r, lo):
            m = np.zeros((s.h, s.w), np.float32)
            for _ in range(int(n * s.w * s.h / (1920 * 1080 * k * k))):
                cy, cx, q = rnd.integers(0, s.h), rnd.integers(0, s.w), rnd.uniform(lo, 1) ** 2
                e = max(int(r * 5), 2)
                y0, y1, x0, x1 = max(cy - e, 0), min(cy + e + 1, s.h), max(cx - e, 0), min(cx + e + 1, s.w)
                d = (np.arange(y0, y1)[:, None] - cy) ** 2 + (np.arange(x0, x1)[None] - cx) ** 2
                m[y0:y1, x0:x1] = np.maximum(m[y0:y1, x0:x1], q * np.exp(-d / (2 * r * r)))
            return m
        s.fine = stars(2600, 0.95 * k, 0.4)
        s.tw = [stars(420, 1.7 * k, 0.6) for _ in range(2)]
        s.big = np.zeros((s.h, s.w), np.float32)
        e = round(34 * k)
        v = np.abs(np.arange(-e, e + 1, dtype=np.float32)) / k
        ray = np.exp(-v[:, None] / 9 - v[None] ** 2 / 2.2) + np.exp(-v[None] / 9 - v[:, None] ** 2 / 2.2) + np.exp(-(v[:, None] ** 2 + v[None] ** 2) / 12) + 0.25 * np.exp(-(v[:, None] ** 2 + v[None] ** 2) / 160)
        for _ in range(58):
            cy, cx = rnd.integers(e, s.h - e - 1), rnd.integers(e, s.w - e - 1)
            at = (slice(cy - e, cy + e + 1), slice(cx - e, cx + e + 1))
            s.big[at] = np.maximum(s.big[at], ray * rnd.uniform(0.45, 1))
        s.glow = mid * 0.65 + light * 0.35

    def __call__(s, f, m, t, i):
        k = s.k
        cut = lambda a, dx, dy: a[dy:dy + s.H, dx:dx + s.W]
        far = (min(round(0.6 * k * i), s.w - s.W), min(round(0.15 * k * i), s.h - s.H))        # clouds far away are slow,
        near = (min(round(1.0 * k * i), s.w - s.W), min(round(0.25 * k * i), s.h - s.H))       # stars in front are faster
        sky = cut(s.sky, *far)
        twinkle = [0.55 + 0.45 * np.sin(t * 5 + p) for p in (0, 2.4)]
        star = (cut(s.fine, *far) * 0.8 + cut(s.tw[0], *near) * twinkle[0] + cut(s.tw[1], *near) * twinkle[1]
                + cut(s.big, *near) * (0.8 + 0.2 * np.sin(t * 7)))[..., None]
        space = lambda dim: sky * dim + np.array([255, 250, 255], np.float32) * star
        a = smooth(m, 0.10, 0.60)[..., None]
        if s.on == 'background':
            halo = blur(m, max(round(20 * k), 2))[..., None]
            a = m[..., None]
            return f * a + (space(0.95) + s.glow * halo * 0.5) * (1 - a)
        # the person: their light and shade, drawn with the light of the nebula
        g = f @ np.array([0.35, 0.5, 0.15], np.float32)
        if s.lut is None:
            v = g[m > 0.6] if s.on == 'person' and (m > 0.6).sum() > 500 else g.ravel()
            s.lut = (np.percentile(v, 2), np.percentile(v, 98))
        x = np.clip((g - s.lut[0]) / max(s.lut[1] - s.lut[0], 1), 0, 1) ** 0.75
        r = max(round(38 * k), 2)
        around = blur(x * m, r) / np.maximum(blur(m, r), 0.05) if s.on == 'person' else blur(x, r)
        x = np.clip(0.45 + (x - around) * 1.35 + (around - 0.45) * 0.30, 0, 1)                 # any skin, any clothes
        crisp = np.clip((x - blur(x, max(round(5 * k), 1))) * 1.8, -0.4, 0.5)
        x = np.clip(x + crisp, 0, 1)
        lit = smooth(x, 0.08, 0.95)[..., None]
        body = sky * (0.26 + 0.74 * lit) + s.glow * smooth(x, 0.60, 1.0)[..., None] * 0.12
        body = body + np.array([255, 250, 255], np.float32) * star * (0.75 + 0.45 * (1 - lit))      # stars shine in the shadows, the face stays clear
        if s.on == 'all':
            return body
        rim = np.clip(m - blur(m, max(round(7 * k), 1)), 0, 1)[..., None] * 1.5               # light along the edge
        halo = np.clip(blur(m, max(round(22 * k), 2)) * 1.2, 0, 1)[..., None] * (0.85 + 0.15 * np.sin(t * 4))
        room = f * (0.80 - 0.25 * halo) + s.glow * halo * 0.50
        return (body + s.glow * rim) * a + room * (1 - a)


LOOKS = {'outline': Outline, 'halftone': Halftone, 'thermal': Thermal, 'silver': Silver, 'paper': Paper, 'galaxy': Galaxy}


def needs_cutout(kind, on=None):
    return kind == 'paper' or options(kind, on)[0] != 'all'


def bake(A, kind, a, z, W, H, on=None, color=None, beats=()):
    """Paint cam.mp4 between a and z (s) -> 'assets/shaders/<name>.mp4', made once."""
    on, color = options(kind, on, color)
    cam, cut = f'{A}/cam.mp4', f'{A}/cutout.webm'
    person = needs_cutout(kind, on)
    beats = [round(b - a, 3) for b in beats if a < b < z]
    src = [os.path.getmtime(x) for x in ([cam, cut] if person else [cam])] + [os.path.getmtime(__file__)]
    key = hashlib.sha1(json.dumps([kind, on, color, round(a, 3), round(z, 3), W, H, beats, src]).encode()).hexdigest()[:12]
    rel = f'assets/shaders/{kind}_{key}.mp4'
    out = f'{A}/shaders/{kind}_{key}.mp4'
    if os.path.exists(out):
        return rel
    os.makedirs(f'{A}/shaders', exist_ok=True)
    log(f'shader {NAMES[kind]}: painting {z - a:.1f} s ({on}, {color})')
    n = max(round((z - a) * FPS), 1)
    read = lambda pre, f, fmt: subprocess.Popen(['ffmpeg', '-v', 'error', *pre, '-ss', f'{a:.3f}', '-i', f, '-frames:v', str(n), '-vf',
                                                 ('format=yuva420p,alphaextract,' if fmt == 'gray' else '') + f'scale={W}:{H},fps={FPS}', '-f', 'rawvideo', '-pix_fmt', fmt, '-'], stdout=subprocess.PIPE)
    rc = read([], cam, 'rgb24')
    rm = read(['-c:v', 'libvpx-vp9'], cut, 'gray') if person else None
    part = out + '.part.mp4'
    w = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-crf', '14', '-preset', 'fast', '-g', '15', '-pix_fmt', 'yuv420p', part], stdin=subprocess.PIPE)
    cls = LOOKS[kind]
    look = cls(W, H, color, beats) if kind == 'outline' else cls(W, H, color, beats, on)
    frame, m = None, np.zeros((H, W), np.float32)
    try:
        for i in range(n):
            buf = rc.stdout.read(W * H * 3)
            if len(buf) == W * H * 3:
                frame = np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.float32)
            if person:
                buf = rm.stdout.read(W * H)
                if len(buf) < W * H and not i:
                    raise SystemExit('reelfx: the cutout has no picture here, so the shader cannot find the person')
                if len(buf) == W * H:
                    m = np.frombuffer(buf, np.uint8).reshape(H, W).astype(np.float32) / 255
            if frame is None:
                break
            w.stdin.write(np.clip(look(frame, m, i / FPS, i), 0, 255).astype(np.uint8).tobytes())
    finally:
        w.stdin.close(); w.wait()
        for p in (rc, rm):
            if p:
                p.stdout.close(); p.terminate(); p.wait()
    if w.returncode != 0 or frame is None:
        raise SystemExit(f'reelfx: could not paint the {NAMES[kind]} shader')
    os.replace(part, out)
    return rel
