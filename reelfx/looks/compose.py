"""CUSTOM look: the full video, plus effects placed on the whole video or on dragged time ranges.

edits.json:
  {"captions": "creator" | "none",                       # base caption style for every word not covered by a text segment
   "segments": [ {"type": "text",    "style": "neon", "t0": 3.2, "t1": 7.9},      # a caption style on just this range
                 {"type": "overlay", "query": "confetti", "t0": 5, "t1": 6.5},     # a VFX overlay from the asset library
                 {"type": "zoom",    "t0": 2, "t1": 4},                            # punch-in
                 {"type": "shake",   "t0": 9, "t1": 9.5},
                 {"type": "bw",      "t0": 12, "t1": 15},                          # black and white
                 {"type": "outline"},                                              # shaders (reelfx/shaders.py): outline | halftone | thermal | silver | paper | galaxy,
                 {"type": "halftone", "on": "person", "color": "blue"},            #   on person | background | all, in a colour of theirs
                 {"type": "glitch",  "t0": 0, "t1": 1.5},                          # the whole picture tears and splits in red and blue ("style": "soft" for less)
                 {"type": "flash",   "t0": 4, "t1": 4.5},                          # one white flash
                 {"type": "confetti", "t0": 5, "t1": 8},                           # confetti shot from both corners
                 {"type": "title",   "text": "DAY 1", "t0": 0, "t1": 2} ] }        # your own big text ("style": "glitch" tears the letters)
Times are in seconds of the video as you see it in the app (source time, minus --start). With silence cutting
on, they are mapped through the cut so the effects stay on the same words."""
import json, os
from .. import project, sfx as SFX, brain, over, shaders
from ..util import log
from .common import groups, clean
from . import textfx

BODY = {'neon', 'aura', 'echo', 'focus', 'bgcolor', 'xray'}     # need the person cutout
THREED = {'helix', 'coil'}                                     # 3D modules switched on only inside their ranges
BGCOLORS = ['linear-gradient(160deg,#ff5f6d,#ffc371)', 'linear-gradient(160deg,#4776e6,#8e54e9)', 'linear-gradient(160deg,#11998e,#38ef7d)', 'linear-gradient(160deg,#141e30,#243b55)']


def needs_cutout(edits):
    return any(s.get('type') in BODY | THREED or s.get('type') in shaders.NAMES and shaders.needs_cutout(s['type'], s.get('on'))
               for s in edits.get('segments', []))


def build(r, edits, captions=True):
    from ..prep import to_cut
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    ws = tl['words']
    segs_map = r.get('segs')
    mp = (lambda t: to_cut(t, segs_map, dur)) if segs_map and len(segs_map) > 1 else (lambda t: min(max(t, 0), dur))
    drawn = [s for s in edits.get('segments', []) if over.by_code(s)['type'] in over.DRAWN]     # glitch, flash, confetti: over.apply draws them on
    over.save(work, drawn)                                                                    # the finished page, captions and all
    segs = []
    for s in edits.get('segments', []):
        if s in drawn:
            continue
        a, z = mp(float(s.get('t0', 0))), mp(float(s.get('t1', dur)))
        if z - a > 0.05:
            segs.append(dict(s, t0=round(a, 3), t1=round(z, 3)))
    keys = [h['t'] for h in brain.analyze(ws, dur)['heroes']] if ws else []
    snd = SFX.write_all(A)
    css = [textfx.FONTS, f'''      #stage {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; transform-origin:50% 40%; }}
''' + over.css(W, H)]
    body = ['      <div id="stage">',
            f'      <video id="cam" class="clip full" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video>',
            '      </div>']
    behind, front, painted, tr = [], [], [], [100]                    # layers under / over the person cutout, inside the zoomable stage
    def T():
        tr[0] += 1; return tr[0]
    cut = lambda a, z, style, ms=None, cls='': (f'<video class="clip full {cls}" src="assets/cutout.webm" data-start="{a:.3f}" data-media-start="{a if ms is None else ms:.3f}" '
                                                f'data-duration="{z - a:.3f}" data-track-index="{T()}" muted data-layout-allow-occlusion style="{style}"></video>')
    three = None
    js, sounds = ['tl.set("#stage", {scale:1, x:0, y:0}, 0);'], []
    # captions: text segments own their words; the base style takes the rest
    text_segs = [s for s in segs if s['type'] == 'text']
    owned = lambda w: next((s for s in text_segs if s['t0'] <= w['t0'] < s['t1']), None)
    if captions:
        buckets = {}
        for w in ws:
            s = owned(w)
            style = s['style'] if s else edits.get('captions', 'none')
            if style and style != 'none':
                buckets.setdefault((style, text_segs.index(s) if s else -1), []).append(w)
        plan = []
        for n, ((style, si), words) in enumerate(sorted(buckets.items(), key=lambda kv: kv[1][0]['t0'])):
            mw, mc = textfx.GROUP.get(style, (4, 24))
            plan.append((n, style, groups(words, max_words=mw, max_chars=mc)))
        stops = sorted(g[0]['t0'] for _, _, gs in plan for g in gs)
        for n, style, gs in plan:
            c, h, j = textfx.render(style, gs, W, H, keys, prefix=f'tx{n}', dur_end=dur, track=60 + n * 2, stops=stops)
            css.append(c); body += ['      ' + x for x in h]; js += j
    # other segments
    for i, s in enumerate(segs):
        a, z = s['t0'], s['t1']
        top = over.layer(s, i, a, z, W, H, snd)            # zoom, shake, bw, title: the same as on top of any template
        if top:
            body += top[0]; js += top[1]; sounds += top[2]
        elif s['type'] == 'neon':
            col = s.get('color', '#ff2bd6')
            behind.append(cut(a, z, f'filter:brightness(0) drop-shadow(0 0 {max(3, W // 250)}px #fff) drop-shadow(0 0 {W // 60}px {col}) drop-shadow(0 0 {W // 25}px {col}) drop-shadow(0 0 {W // 14}px {col})'))
            sounds.append((a, snd['shimmer'], 0.8, 0.25))
        elif s['type'] == 'aura':
            behind.append(cut(a, z, 'filter:brightness(0) drop-shadow(0 0 ' + str(W // 22) + 'px #8a3cff) drop-shadow(0 0 ' + str(W // 10) + 'px #ff3cc8) blur(' + str(W // 60) + 'px);transform:scale(1.08);transform-origin:50% 60%', cls=f'au{i}'))
            js.append(f'tl.fromTo(".au{i}", {{opacity:0.45}}, {{opacity:1, duration:0.6, repeat:{max(1, int((z - a) / 0.6))}, yoyo:true, ease:"sine.inOut"}}, {a:.3f});')
            sounds.append((a, snd['shimmer'], 0.8, 0.25))
        elif s['type'] == 'echo':
            for e, (lag, op, hue) in enumerate([(0.12, 0.6, 150), (0.24, 0.42, 270), (0.36, 0.25, 150)]):
                behind.append(cut(a, z, f'opacity:{op + 0.15};filter:sepia(1) saturate(6) hue-rotate({hue}deg) brightness(1.05)', ms=max(a - lag, 0)))
        elif s['type'] == 'focus':
            behind.append(f'<video class="clip full" src="assets/cam.mp4" data-start="{a:.3f}" data-media-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{T()}" muted '
                          f'style="filter:blur({W // 70}px) brightness(0.55) saturate(0.8);transform:scale(1.05)"></video>')
        elif s['type'] == 'bgcolor':
            behind.append(f'<div class="clip full" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{T()}" style="background:{BGCOLORS[i % len(BGCOLORS)]}"></div>')
            sounds.append((a, snd['whoosh'], 0.5, 0.3))
        elif s['type'] == 'xray':
            front.append(f'<div class="clip full" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{T()}" style="background:radial-gradient(ellipse at 50% 40%, rgba(6,26,44,.86), rgba(1,6,14,.95))"></div>')
            front.append(cut(a, z, 'filter:grayscale(1) invert(1) brightness(0.55) contrast(1.6) sepia(1) hue-rotate(160deg) saturate(2.2);mix-blend-mode:screen;opacity:.9'))
            sounds.append((a, snd['shimmer'], 0.8, 0.3))
        elif s['type'] in shaders.NAMES:                  # painted beforehand: one opaque clip over the stage, under the captions
            z = min(z, a + 20)                           # a shader is a moment; 20 s is plenty (and keeps the painting quick)
            beats = [a + 0.9 * q for q in range(1, 23)]  # the flat colours change about once a second, on the nearest word
            beats = sorted({min((w['t0'] for w in ws), key=lambda t: abs(t - q), default=q) for q in beats if q < z - 0.4})
            f = shaders.bake(A, s['type'], a, z, W, H, s.get('on'), s.get('color'), beats)
            painted.append(f'      <video id="sh{i}" class="clip full" src="{f}" data-start="{a:.3f}" data-media-start="0" data-duration="{z - a:.3f}" data-track-index="{T()}" muted data-layout-allow-occlusion></video>')
            js += [f'tl.fromTo("#stage", {{scale:1.09}}, {{scale:1, duration:0.32, ease:"power3.out", immediateRender:false}}, {a:.3f});']
            sounds.append((a, snd[{'outline': 'whoosh', 'halftone': 'click', 'thermal': 'shimmer', 'silver': 'shimmer', 'paper': 'click', 'galaxy': 'shimmer'}[s['type']]], 0.6, 0.35))
        elif s['type'] in THREED:
            if three and three != s['type']:
                log(f'custom: one 3D effect per video; skipping {s["type"]} (already using {three})'); continue
            three = s['type']
    loud = [(x['t0'], x['t1']) for x in segs if x['type'] in ('halftone', 'thermal', 'silver', 'paper', 'galaxy')]
    if loud:                                             # captions over ink dots, heat colours, metal, pale paper or stars get a black outline, or they drown
        import re
        css.append('      .onshade, .onshade * { -webkit-text-stroke:0.5em #0b0b0d; paint-order:stroke fill; stroke-linejoin:round; text-shadow:none; }')
        def outlined(x):
            m = re.match(r'(\s*<div id="tx[^>]*?class=")([^"]*"[^>]*data-start="([\d.]+)" data-duration="([\d.]+)")', x)
            on = m and any(float(m[3]) < z - 0.1 and float(m[3]) + float(m[4]) > a + 0.1 for a, z in loud)
            return x.replace(m[1], m[1] + 'onshade ', 1) if on else x
        body = [outlined(x) for x in body]
    if behind or front or three:                         # rebuild the stage: cam, behind layers, (3D back), person, (3D front), front layers
        stage = [body[1]] + ['      ' + x for x in behind]
        if three:
            stage.append(f'      <canvas id="back" class="fx" width="{W}" height="{H}"></canvas>')
        stage.append(f'      <video id="cut" class="clip full" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="99" muted data-layout-allow-occlusion></video>')
        if three:
            stage.append(f'      <canvas id="front" class="fx" width="{W}" height="{H}"></canvas>')
        stage += ['      ' + x for x in front]
        body[1:2] = stage
    if painted:                                          # shaders go on top of the stage's own layers, so they move with its zooms
        j = body.index('      </div>')
        body[j:j] = painted
    if three:
        from .fx3d import track, EFFECTS
        from ..util import PKG
        import shutil
        trk_f = f'{b}/track.json'
        if not os.path.exists(trk_f) or os.path.getmtime(trk_f) < os.path.getmtime(f'{A}/cutout.webm'):
            json.dump(track(f'{A}/cutout.webm', W, H, dur), open(trk_f, 'w'))
        os.makedirs(f'{A}/fx', exist_ok=True)
        for f in ('core.js', f'{three}.js'):
            shutil.copy(f'{PKG}/fx/{f}', f'{A}/fx/{f}')
        rng = [(x['t0'], x['t1']) for x in segs if x['type'] == three]
        heroes = [dict(t=t, word=clean(w['w']).upper()) for t in keys for w in ws if abs(w['t0'] - t) < 0.02]
        cfg = dict(effect=three, W=W, H=H, dur=dur, blend='screen', colors=EFFECTS[three]['colors'], bloom=0, intro=rng[0][0],
                   track=json.load(open(trk_f)), beats=[h['t'] for h in heroes], heroes=heroes, words=heroes, turns=2.3,
                   stream=[dict(t=round(w['t0'], 3), w=clean(w['w']).strip('-').upper()) for w in ws if clean(w['w']).strip('-')])
        css.append(f'      canvas.fx {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; mix-blend-mode:screen; pointer-events:none; opacity:0; }}')
        js.insert(1, 'tl.set("canvas.fx", {opacity:0}, 0);')
        for a, z in rng:
            js += [f'tl.to("canvas.fx", {{opacity:1, duration:0.3}}, {a:.3f});', f'tl.to("canvas.fx", {{opacity:0, duration:0.3}}, {max(z - 0.3, a):.3f});']
            sounds.append((a, snd['shimmer'], 0.8, 0.3))
        body.append(f'      <script>window.FX = {json.dumps(cfg)};</script>\n      <script type="module" src="assets/fx/{three}.js"></script>')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, '\n'.join(css), '\n'.join(body), js), 'reelfx-custom')
    edl = over.from_library(segs)                       # overlays (and their matching sounds) and library sounds through the cue layer
    if edl['vfx'] or edl['sfx']:
        from .. import cues
        cues.inject(work, W, H, dur, edl)
    log(f'custom: captions {edits.get("captions", "none")}, {len(segs) + len(drawn)} effects ({", ".join(sorted({s["type"] for s in segs + drawn})) or "-"})')
    times = [0.5] + [s['t0'] + min(0.4, (s['t1'] - s['t0']) / 2) for s in segs[:6]] + [dur * 0.5, dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
