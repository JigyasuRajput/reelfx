"""Instagram Reels / TikTok / Shorts safe zones for 9:16 edits.

The apps cover parts of a vertical video with their own buttons and text. Two levels:
  red    always covered: the top bar (Reels / Following tabs), the bottom (username, caption, audio, nav bar),
         the column of buttons on the right (like, comment, share). Text must never sit there.
  amber  covered only sometimes: between ~65% and 78% of the height, under a caption the viewer expanded
         (Meta's own guidance keeps text above 65%). Fine for captions, flagged so you know.

HyperFrames' `check --safe-zone reels` measures where every piece of text really is in the page (Meta's zone);
we sort what it finds into red and amber, and draw both on preview frames."""
import json, os, subprocess

# (x0, y0, x1, y1, what covers it), fractions of the frame
RED = [(0.0, 0.0, 1.0, 0.115, 'the top bar'), (0.0, 0.79, 1.0, 1.0, 'the username, caption and audio'),
       (0.885, 0.45, 1.0, 0.79, 'the like / comment / share buttons')]
AMBER = [(0.0, 0.65, 0.885, 0.79, 'an expanded caption')]


def cap_box(W, H, top=None):
    """CSS position for a caption block: on 9:16 its bottom edge sits at 76.5% of the height (one or two lines stay
    clear of the username/caption area) with 11.5% side margins (clear of the buttons column); else top=top."""
    if applies(W, H):
        return f'left:{round(W * 0.115)}px; right:{round(W * 0.115)}px; bottom:{round(H * 0.235)}px;'
    return f'left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(top if top is not None else H * 0.82)}px;'


TOP = 0.12                                                # nothing readable above this on 9:16 (the app's top bar)


def safe_top(W, H, y):
    """y, pushed below the app's top bar on 9:16 (15% of the height: the bar is ~11.5%, the rest is room for camera
    push-ins and punch zooms that scale the picture and its words); unchanged in other formats."""
    return max(y, H * 0.15) if H > W * 1.5 else y


def applies(W, H):
    return H > W * 1.5                                    # 9:16 (and taller); 4:5 feed posts have no overlay


def zone(rect, W, H):
    """-> ('red' | 'amber' | None, what covers it) for a text box {left, top, right, bottom} in px.
    Big display words (a box taller than 12% of the frame) are judged by their letters, the middle half of the box:
    a huge font's line box has a lot of empty space above and below the capitals."""
    x0, y0, x1, y1 = rect['left'] / W, rect['top'] / H, rect['right'] / W, rect['bottom'] / H
    if y1 - y0 > 0.12:
        m, h = (y0 + y1) / 2, (y1 - y0) / 4
        y0, y1 = m - h, m + h
    hit = lambda z: x0 < z[2] - 0.004 and x1 > z[0] + 0.004 and y0 < z[3] - 0.004 and y1 > z[1] + 0.004
    for z in RED:
        if hit(z):
            return 'red', z[4]
    for z in AMBER:
        if hit(z):
            return 'amber', z[4]
    return None, ''


def sort_findings(report, W, H):
    """Check JSON -> {'red': [(text, where, time)], 'amber': [...]}, one entry per piece of text."""
    out, seen = {'red': [], 'amber': []}, set()
    for f in (report.get('layout') or {}).get('findings', []):
        if f.get('code') != 'outside_safe_zone' or not f.get('rect'):
            continue
        lvl, where = zone(f['rect'], W, H)
        text = ' '.join((f.get('text') or '').split())[:40]
        if not lvl or (text, lvl) in seen:
            continue
        seen.add((text, lvl))
        r = f['rect']
        out[lvl].append((text, where, round(f.get('time') or 0, 2), [round(r['left']), round(r['top']), round(r['right']), round(r['bottom'])]))
    return out


def summary(found):
    lines = []
    for text, where, t, *_ in found['red'][:8]:
        lines.append(f'  ✗ "{text}" at {t}s sits under {where} (Reels/TikTok/Shorts cover it): move it')
    if len(found['red']) > 8:
        lines.append(f'  ✗ … and {len(found["red"]) - 8} more under the app buttons or bars')
    if found['amber']:
        lines.append(f'  ! {len(found["amber"])} text layer(s) low in the frame: hidden only when a viewer expands the caption')
    return '\n'.join(lines)


def draw_filter(W, H):
    """ffmpeg filter that paints the zones on a frame of size W x H (red: always covered, amber: sometimes)."""
    parts = []
    for (x0, y0, x1, y1, _), col in [(z, 'red@0.30') for z in RED] + [(z, 'yellow@0.16') for z in AMBER]:
        parts.append(f'drawbox=x={int(x0 * W)}:y={int(y0 * H)}:w={int((x1 - x0) * W)}:h={int((y1 - y0) * H)}:color={col}:t=fill')
    return ','.join(parts)


def mark_dir(snap_dir, cols=6):
    """Paint the zones on every 9:16 snapshot in a folder and tile them into safe-zones.jpg. -> its path or None."""
    pngs = sorted(f for f in os.listdir(snap_dir) if f.endswith('.png') and not f.startswith('sz-'))
    if not pngs:
        return None
    wh = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0',
                         os.path.join(snap_dir, pngs[0])], capture_output=True, text=True).stdout.strip().split(',')
    p = dict(w=int(wh[0]), h=int(wh[1]))
    if not applies(p['w'], p['h']):
        return None
    for old in os.listdir(snap_dir):
        if old.startswith('sz-'):
            os.remove(os.path.join(snap_dir, old))
    for i, f in enumerate(pngs):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(snap_dir, f), '-vf', draw_filter(p['w'], p['h']),
                        os.path.join(snap_dir, f'sz-{i:03d}.png')], check=True)
    n = len(pngs); cols = min(n, cols); rows = (n + cols - 1) // cols
    out = os.path.join(snap_dir, 'safe-zones.jpg')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '1', '-i', os.path.join(snap_dir, 'sz-%03d.png'),
                    '-vf', f'scale=-2:640,tile={cols}x{rows}:padding=6:color=black', '-frames:v', '1', '-q:v', '3', out], check=True)
    return out
