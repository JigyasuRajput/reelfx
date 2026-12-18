"""Colour grading: auto-correct the footage, then apply a look, the way a colourist works.

1. measure  - ffmpeg signalstats on sampled frames: brightness, highlight level, colour cast, saturation
2. correct  - exposure towards the look's target, tame blown highlights, remove most of the colour cast
3. look     - the creative grade (wheels: teal shadows / warm highlights, contrast curve, vibrance, rolloff)
4. separate - when there is a person cutout, the room is graded a touch darker than the subject (a "power
              window"): the subject pops the way it does under a key light in a dark, warmly lit room
5. finish   - vignette + a little grain

Rendered by HyperFrames' realtime grading shader (data-color-grading on the <video>), so it is deterministic.
Sources for the cinematic recipe: split-tone teal shadows / warm highlights with skin midtones protected,
gentle highlight roll-off, don't overcook it (common colourist practice)."""
import json, math, os, re, statistics, subprocess
from .util import log, npx_hf

LOOKS = {
    # name: (description, target luma 0-255, look payload, subject lift in stops when a cutout exists)
    'cinematic': ('warm low-key teal-orange, subject pops off a darker room (premium creator look)', 92, dict(
        adjust=dict(contrast=0.12, highlights=-0.38, whites=-0.12, shadows=0.06, blacks=-0.06, temperature=0.24, tint=0.03, vibrance=0.24, saturation=0.04),
        wheels=dict(shadows=dict(hue=200, amount=0.07, level=0), midtones=dict(hue=30, amount=0.02, level=0), highlights=dict(hue=34, amount=0.12, level=0)),
        curves=dict(master=[[0, 0.02], [0.25, 0.22], [0.72, 0.78], [1, 0.96]]),
        details=dict(vignette=0.3, vignetteFeather=0.7, grain=0.05, grainSize=0.25)), 0.32),
    'clean': ('bright, neutral and crisp: true skin, clean whites (tutorials, explainers)', 122, dict(
        adjust=dict(contrast=0.08, highlights=-0.22, shadows=0.08, blacks=-0.04, vibrance=0.16),
        curves=dict(master=[[0, 0], [0.25, 0.235], [0.75, 0.775], [1, 1]]),
        details=dict(vignette=0.1)), 0.12),
    'warm': ('golden, cosy daylight with soft contrast', 112, dict(
        adjust=dict(contrast=0.05, highlights=-0.25, shadows=0.1, temperature=0.24, tint=0.02, vibrance=0.18),
        wheels=dict(highlights=dict(hue=40, amount=0.07, level=0)),
        details=dict(vignette=0.16, grain=0.03)), 0.18),
    'moody': ('deep contrast, cool shadows, muted colour (drama, storytelling)', 80, dict(
        adjust=dict(contrast=0.2, highlights=-0.3, blacks=-0.1, temperature=-0.06, vibrance=-0.05, saturation=-0.18),
        wheels=dict(shadows=dict(hue=210, amount=0.1, level=-0.02), highlights=dict(hue=40, amount=0.04, level=0)),
        details=dict(vignette=0.38, vignetteFeather=0.6, grain=0.06)), 0.35),
    'film': ('muted film print: lifted blacks, warm highlights, grain', 104, dict(
        adjust=dict(contrast=-0.04, highlights=-0.3, saturation=-0.12, temperature=0.08),
        wheels=dict(shadows=dict(hue=190, amount=0.06, level=0.03), highlights=dict(hue=42, amount=0.07, level=0)),
        curves=dict(master=[[0, 0.07], [0.5, 0.5], [1, 0.93]]),
        details=dict(vignette=0.22, grain=0.12, grainSize=0.35)), 0.2),
}


def measure(video, n=8):
    """Median signalstats over n sampled frames -> dict(YAVG, YHIGH, YLOW, UAVG, VAVG, SATAVG) on a 0-255 scale."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video], capture_output=True, text=True)
    dur = float(r.stdout.strip() or 1)
    out = subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-vf', f'fps={n / max(dur, 0.1):.4f},scale=320:-2,signalstats,metadata=print:file=-',
                          '-an', '-f', 'null', '-'], capture_output=True, text=True).stdout
    d = {}
    for k, v in re.findall(r'lavfi\.signalstats\.(YAVG|YHIGH|YLOW|UAVG|VAVG|SATAVG)=([0-9.]+)', out):
        d.setdefault(k, []).append(float(v))
    return {k: statistics.median(v) for k, v in d.items()} if d else dict(YAVG=118, YHIGH=190, YLOW=40, UAVG=128, VAVG=128, SATAVG=10)


def payload(look, stats, subject=False):
    """-> (room grade, subject grade or None). Correction is folded into the look's adjust block."""
    if look in LOOKS:
        desc, target, base, lift = LOOKS[look]
        p = json.loads(json.dumps(base))
    else:                                               # a HyperFrames preset name, used as-is on top of the correction
        target, lift, p = 110, 0.15, dict(preset=look)
    a = p.setdefault('adjust', {})
    ev = max(-0.7, min(0.6, math.log2(target / max(stats['YAVG'], 8)) * 0.8))
    a['exposure'] = round(a.get('exposure', 0) + ev, 3)
    if stats.get('YHIGH', 190) > 200:                   # blown whites (white walls, windows): pull highlights harder
        a['highlights'] = round(max(-1, a.get('highlights', 0) - (stats['YHIGH'] - 200) / 160), 3)
    cast = (stats.get('VAVG', 128) - 128) - (stats.get('UAVG', 128) - 128)   # >0 warm / magenta, <0 cool
    a['temperature'] = round(max(-1, min(1, a.get('temperature', 0) - cast / 70)), 3)
    if stats.get('SATAVG', 10) < 9:                     # flat phone footage: a little extra life
        a['vibrance'] = round(min(1, a.get('vibrance', 0) + 0.1), 3)
    p['intensity'] = 1
    if not subject:
        return p, None
    room = json.loads(json.dumps(p)); room['adjust']['exposure'] = round(a['exposure'] - lift * 0.6, 3)
    subj = json.loads(json.dumps(p)); subj['adjust']['exposure'] = round(a['exposure'] + lift * 0.4, 3)
    subj.pop('details', None)                           # the vignette/grain live on the room layer only (no double vignette)
    return room, subj


def apply(work, look, cam=None):
    """Grade the built composition in <work>/index.html: #cam (+ #cut when a cutout exists, + other views of the shot: data-shot="cam")."""
    if not look or look == 'none':
        return None
    page_f = f'{work}/index.html'
    page = open(page_f).read()
    cam = cam or f'{work}/assets/cam.mp4'
    stats = measure(cam)
    has_cut = 'id="cut"' in page
    room, subj = payload(look, stats, subject=has_cut)
    attr = lambda p: " data-color-grading='" + json.dumps(p, separators=(',', ':')) + "'"
    page = re.sub(r"(<video id=\"cam\"[^>]*?)(?: data-color-grading='[^']*')?(\s*></video>|>)", lambda m: m.group(1) + attr(room) + m.group(2), page, count=1)
    if has_cut:
        page = re.sub(r"(<video id=\"cut\"[^>]*?)(?: data-color-grading='[^']*')?(\s*></video>|>)", lambda m: m.group(1) + attr(subj) + m.group(2), page, count=1)
    # other views of the same shot (Gallery's pulled-back camera) get the same grade, or the colours would jump between them
    page = re.sub(r"(<(?:video|img) id=\"[^\"]+\" data-shot=\"cam\")(?: data-color-grading='[^']*')?", lambda m: m.group(1) + attr(room), page)
    if '/* reelfx-grade */' not in page:                # hand-made CSS grades on #cam give way to the real grade
        page = page.replace('</style>', '      /* reelfx-grade */ #cam.graded { filter:none !important; }\n    </style>', 1)
    page = page.replace('<video id="cam" class="clip', '<video id="cam" class="graded clip', 1)
    open(page_f, 'w').write(page)
    log(f'grade {look}: luma {stats["YAVG"]:.0f} -> target, exposure {room["adjust"]["exposure"]:+.2f}, '
        f'highlights {room["adjust"].get("highlights", 0):+.2f}, temperature {room["adjust"].get("temperature", 0):+.2f}'
        + (', subject separated from the room' if has_cut else ''))
    return room


def compare(video, out, t=None, looks=None):
    """One PNG with the original frame next to every look (HyperFrames grade-compare)."""
    frame = os.path.splitext(out)[0] + '_frame.png'
    if t is None:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video], capture_output=True, text=True)
        t = float(r.stdout.strip() or 2) * 0.4
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', video, '-frames:v', '1', '-vf', 'scale=-2:720', frame], check=True)
    stats = measure(video)
    grades = [dict(label=k, grading=payload(k, stats)[0]) for k in (looks or LOOKS)]
    gf = os.path.splitext(out)[0] + '_grades.json'
    json.dump(grades, open(gf, 'w'))
    npx_hf('grade-compare', '--for', frame, '--grades', gf, '--out', out, '--project', os.path.dirname(os.path.abspath(out)) or '.')
    return out
