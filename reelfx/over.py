"""Your own effects on top of a finished template: the template stays as it is, they go over it.

<work>/over.json: {"effects": [{"type": "zoom", "t0": 2, "t1": 4}, ...]} in seconds of the source video (from where the edit's part
starts), the same effects as the Captions & Effects template (looks/compose.py). Only the ones in TOP work over any picture; the others
repaint the person or the captions, so they need that template.

glitch, flash, confetti, light leak and speed lines are drawn here, by code, so everybody has them without downloading anything."""
import html, json, os, random, re, unicodedata
from . import project, sfx as SFX, library
from .util import log

TOP = ('zoom', 'shake', 'bw', 'title', 'sfx', 'overlay', 'glitch', 'flash', 'confetti')
DRAWN = ('glitch', 'flash', 'confetti', 'leak', 'lines')          # drawn by code, over the finished page
CONFETTI = ['#ff3b5c', '#ffc531', '#2ec4ff', '#3ddc84', '#a56bff', '#ffffff']
ROOT = re.compile(r'(<div id="root"[^>]*>\n)')
OVERLAY_SFX = {'confetti': 'pop', 'explosion': 'boom', 'fire': 'whoosh', 'glitch': 'glitch', 'light': 'shimmer', 'speed': 'swoosh'}


def css(W, H, z=(20, 45)):
    return f'''      .bw {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:#808080; mix-blend-mode:saturation; z-index:{z[0]}; pointer-events:none; }}
      .ttl {{ position:absolute; left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * 0.12)}px; z-index:{z[1]}; text-align:center; color:#fff;
              font-family:"Anton"; text-transform:uppercase; line-height:0.95; white-space:nowrap; text-shadow:0 8px 30px rgba(0,0,0,.55); }}
      .ttl .gx {{ position:absolute; left:0; right:0; top:0; mix-blend-mode:screen; text-shadow:none; }}
      .drawn {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; pointer-events:none; z-index:{z[1] + 2}; }}'''


def _wide(text):
    """How wide a line is in Anton, in letters' own size: capitals are narrow, emoji and Hindi or Chinese letters are not."""
    return sum(0 if unicodedata.combining(c) or c in '\ufe0f\u200d' else 0.24 if c == ' ' else 0.48 if ord(c) < 0x250 else 1.05 if ord(c) > 0x2000 else 0.7 for c in text.upper())


def title_lines(text, W, H):
    """A title on 1, 2 or 3 lines, whichever makes the letters biggest without covering the face -> (lines, font size)."""
    words, best = text.split(), None
    for n in (1, 2, 3):
        if n > len(words):
            break
        # the most even split of the words over n lines
        cuts = [()] if n == 1 else [(i,) for i in range(1, len(words))] if n == 2 else [(i, j) for i in range(1, len(words)) for j in range(i + 1, len(words))]
        lines = min(([' '.join(words[a:b]) for a, b in zip((0, *c), (*c, len(words)))] for c in cuts), key=lambda ls: max(map(_wide, ls)))
        fs = min(200 * min(W, H) / 1080, W * 0.88 / max(max(map(_wide, lines)), 0.4), H * 0.2 / (0.95 * n))
        if not best or fs > best[1] * 1.08:              # one more line has to be worth it
            best = (lines, fs)
    return best[0], round(best[1])


def _steps(a, z, seed, crazy=True):
    """When a glitch jumps and how hard (0-1): hard at the start, then short bursts with calm between them. The same every time."""
    rnd, out, t = random.Random(seed), [], a
    while t < z - 0.04 and len(out) < 260:
        u = t - a
        hot = u < (0.55 if crazy else 0.3) or (u % 0.62) < (0.3 if crazy else 0.14)
        out.append((round(t, 3), (rnd.uniform(0.55, 1) if hot else 0) * (1 if crazy else 0.55)))
        t += rnd.choice((0.05, 0.07, 0.07, 0.1))
    return out


def glitch_filter(W, H):
    """The picture's red pulled one way and its blue the other, and three bands of it torn sideways. The timeline moves the numbers."""
    one = lambda r, g, b: f'{r} 0 0 0 0  0 {g} 0 0 0  0 0 {b} 0 0  0 0 0 1 0'
    bands = ''.join(f'<feFlood id="gb{k}" x="0" y="0" width="{W}" height="1" flood-color="#fff" result="m{k}"/><feComposite in="split" in2="m{k}" operator="in" result="c{k}"/>'
                    f'<feOffset id="gs{k}" in="c{k}" dx="0" dy="0" result="s{k}"/>' for k in range(3))
    return (f'      <svg width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="gfilter" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" color-interpolation-filters="sRGB">'
            f'<feColorMatrix in="SourceGraphic" values="{one(1, 0, 0)}" result="r"/><feOffset id="gr" in="r" dx="0" dy="0" result="ro"/>'
            f'<feColorMatrix in="SourceGraphic" values="{one(0, 1, 0)}" result="g"/>'
            f'<feColorMatrix in="SourceGraphic" values="{one(0, 0, 1)}" result="b"/><feOffset id="gu" in="b" dx="0" dy="0" result="bo"/>'
            f'<feBlend in="ro" in2="g" mode="screen" result="rg"/><feBlend in="rg" in2="bo" mode="screen" result="split"/>{bands}'
            f'<feMerge><feMergeNode in="split"/><feMergeNode in="s0"/><feMergeNode in="s1"/><feMergeNode in="s2"/></feMerge></filter></svg>')


def drawn(s, i, a, z, W, H, snd, track=84):
    """One of DRAWN from a to z -> (html, timeline lines, sounds). A glitch moves #glitch, which apply() puts round the whole edit."""
    rnd, d, id = random.Random(i * 97 + 11), z - a, f'dr{i}'
    clip = lambda inside, style='', tr=6: f'      <div class="clip drawn" data-start="{a:.3f}" data-duration="{d:.3f}" data-track-index="{track + tr + i % 2}" data-layout-allow-overlap style="{style}">{inside}</div>'
    if s['type'] == 'glitch':
        keys = []
        for t, p in _steps(a, z, i * 31 + 7, s.get('style') != 'soft'):
            row = [t, round(p, 2), round(W * 0.026 * p * rnd.choice((-1, 1))), round(W * 0.014 * p * rnd.uniform(-1, 1))]
            for _ in range(3):
                h = rnd.uniform(0.02, 0.13) * H
                row += [round(rnd.uniform(0.02, 0.96) * H), round(h), round(W * rnd.uniform(0.05, 0.2) * p * rnd.choice((-1, 1)))]
            keys.append(row)
        js = [f'{json.dumps(keys)}.forEach(k => {{ tl.set("#glitch", {{filter: k[1] ? "url(#gfilter)" : "none", x:k[3]}}, k[0]);',
              '  if (!k[1]) return; tl.set("#gr", {attr:{dx:k[2]}}, k[0]); tl.set("#gu", {attr:{dx:-k[2]}}, k[0]);',
              '  [0, 1, 2].forEach(n => { tl.set("#gb" + n, {attr:{y:k[4 + n * 3], height:k[5 + n * 3]}}, k[0]); tl.set("#gs" + n, {attr:{dx:k[6 + n * 3]}}, k[0]); }); });',
              f'tl.set("#glitch", {{filter:"none", x:0}}, {z:.3f});',
              f'{json.dumps([[k[0], round(k[1] * 0.5, 2), k[4]] for k in keys])}.forEach(k => {{ tl.set("#{id}", {{opacity:k[1], y:k[2] % 9}}, k[0]); }});']
        lines = f'<div id="{id}" style="position:absolute;inset:-12px 0;opacity:0;background:repeating-linear-gradient(0deg, rgba(0,0,0,.42) 0 3px, transparent 3px 9px)"></div>'
        return [clip(lines)], js, [(a, snd['glitch'], min(d, 1.6), 0.6)]
    if s['type'] == 'flash':
        return ([clip(f'<div id="{id}" style="position:absolute;inset:0;background:#fff;opacity:0"></div>')],
                [f'tl.fromTo("#{id}", {{opacity:0.92}}, {{opacity:0, duration:{min(d - 0.02, 0.45):.2f}, ease:"power2.out", immediateRender:false}}, {a:.3f});'], [(a, snd['punch'], 0.5, 0.4)])
    if s['type'] == 'confetti':                              # two cannons in the bottom corners: up fast, then falling and turning
        bits, rows, u = [], [], min(W, H) / 1080
        for k in range(110):
            left, w = k % 2 == 0, rnd.uniform(20, 42) * u
            shape = 'border-radius:50%;' if k % 5 == 0 else ''
            bits.append(f'<i id="{id}_{k}" style="position:absolute;left:0;top:0;opacity:0;width:{w:.0f}px;height:{w * (1 if shape else rnd.uniform(0.45, 1.5)):.0f}px;{shape}background:{CONFETTI[k % 6]}"></i>')
            x0, up = (-0.03 if left else 1.03) * W, rnd.uniform(0.05, 0.62) * H
            x1 = W * (rnd.uniform(0.02, 0.75) if left else rnd.uniform(0.25, 0.98))
            rows.append([round(a + rnd.uniform(0, min(0.3, d * 0.2)), 3), round(x0), round(H * 0.86), round(x1), round(up), round(x1 + W * rnd.uniform(-0.12, 0.12)),
                         round(rnd.uniform(0.45, 0.75), 2), round(rnd.uniform(1.5, 2.6), 2), round(rnd.uniform(300, 1100)) * rnd.choice((-1, 1)), round(rnd.uniform(360, 1400))])
        js = [f'{json.dumps(rows)}.forEach((k, n) => {{ const e = "#{id}_" + n; tl.set(e, {{x:k[1], y:k[2], opacity:1}}, k[0]);',
              '  tl.to(e, {x:k[3], y:k[4], duration:k[6], ease:"power3.out"}, k[0]); tl.to(e, {x:k[5], duration:k[7], ease:"sine.inOut"}, k[0] + k[6]);',
              f'  tl.to(e, {{y:{round(H * 1.06)}, duration:k[7], ease:"power1.in"}}, k[0] + k[6]); tl.to(e, {{rotation:k[8], rotationX:k[9], duration:k[6] + k[7], ease:"none"}}, k[0]); }});',
              f'tl.to("#{id}", {{opacity:0, duration:0.3}}, {max(z - 0.3, a):.3f});']
        return [clip(f'<div id="{id}" style="position:absolute;inset:0">{"".join(bits)}</div>')], js, [(a, snd['pop'], 0.6, 0.6)]
    if s['type'] == 'leak':
        blobs = ''.join(f'<div style="position:absolute;left:{x}%;top:{y}%;width:{w}%;height:{h}%;background:radial-gradient(closest-side,{c},transparent)"></div>' for x, y, w, h, c in
                        [(-45, -15, 100, 80, 'rgba(255,120,30,.95)'), (-30, 35, 80, 75, 'rgba(255,60,80,.7)'), (55, -25, 75, 60, 'rgba(255,200,90,.65)')])
        return ([clip(f'<div id="{id}" style="position:absolute;inset:0;opacity:0">{blobs}</div>', 'mix-blend-mode:screen')],
                [f'tl.fromTo("#{id}", {{x:{-W * 0.35:.0f}}}, {{x:{W * 0.45:.0f}, duration:{d:.3f}, ease:"sine.inOut"}}, {a:.3f});',
                 f'tl.to("#{id}", {{opacity:0.9, duration:{d * 0.35:.3f}}}, {a:.3f});', f'tl.to("#{id}", {{opacity:0, duration:{d * 0.4:.3f}}}, {a + d * 0.6:.3f});'], [(a, snd['shimmer'], 1.0, 0.25)])
    if s['type'] == 'lines':
        deg, at = [], 0.0
        while at < 356:
            w = rnd.uniform(0.35, 1.5); deg.append(f'#fff {at:.1f}deg {at + w:.1f}deg, transparent {at + w:.1f}deg'); at += w + rnd.uniform(2, 7); deg[-1] += f' {min(at, 360):.1f}deg'
        turns = [[round(a + n * 0.08, 3), rnd.randrange(360)] for n in range(min(int(d / 0.08), 200))]
        size, off = round((W * W + H * H) ** 0.5), lambda v, sz: round((v - sz) / 2)
        return ([clip(f'<div style="position:absolute;inset:0;-webkit-mask-image:radial-gradient(ellipse 72% 62% at 50% 45%,transparent 55%,#000 100%)"><div id="{id}" style="position:absolute;left:{off(W, size)}px;top:{off(H, size)}px;'
                      f'width:{size}px;height:{size}px;opacity:.85;background:conic-gradient({",".join(deg)})"></div></div>')],
                [f'{json.dumps(turns)}.forEach(k => {{ tl.set("#{id}", {{rotation:k[1]}}, k[0]); }});'], [(a, snd['whoosh'], 0.5, 0.35)])
    return None


def by_code(s):
    """An overlay asked for by name that reelfx draws itself: confetti and glitch always, a light leak or speed lines when your library has no clip."""
    if s['type'] != 'overlay' or s.get('lib'):
        return s
    q = (s.get('query') or 'light leak').lower()
    kind = 'confetti' if 'confetti' in q else 'glitch' if q in ('glitch', 'glitch hud', 'glitch bars') else None
    if not kind and any(x in q for x in ('light leak', 'speed line')) and not any(x.get('blend') in ('screen', 'alpha') for x in library.search(q, 'vfx', n=6)):
        kind = 'leak' if 'leak' in q else 'lines'
    return dict(s, type=kind) if kind else s


def layer(s, i, a, z, W, H, snd, stage='#stage', punch=1.16, pre='tt', track=20):
    """One zoom, shake, bw or title from a to z -> (html, timeline lines, sounds), or None for another type."""
    if s['type'] == 'zoom':
        return [], [f'tl.to("{stage}", {{scale:{punch}, duration:0.22, ease:"power3.out"}}, {a:.3f});', f'tl.to("{stage}", {{scale:1, duration:0.3, ease:"power2.inOut"}}, {z:.3f});'], [(a, snd['whoosh'], 0.4, 0.25)]
    if s['type'] == 'shake':
        amp = W * 0.012
        kf = ','.join(f'{{x:{amp * p:.1f}, y:{amp * q:.1f}, duration:0.04}}' for p, q in [(1, -1), (-1, 0.8), (0.7, 0.6), (-0.5, -0.5), (0.3, 0.3), (0, 0)])
        return [], [f'tl.to("{stage}", {{keyframes:[{kf}], repeat:{max(0, int((z - a) / 0.24) - 1)}}}, {a:.3f});'], [(a, snd['punch'], 0.4, 0.35)]
    if s['type'] == 'bw':
        return [f'      <div class="clip bw" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{track + i % 2}"></div>'], [], []
    if s['type'] == 'title' and s.get('text'):
        lines, fs = title_lines(s['text'], W, H)
        text, glitch = '<br>'.join(html.escape(x) for x in lines), s.get('style') == 'glitch'
        ghosts = ''.join(f'<span class="gx" id="{pre}{i}{n}" aria-hidden="true" data-layout-ignore style="color:{c};opacity:0">{text}</span>' for n, c in (('r', '#ff1f4b'), ('b', '#13e6ff'))) if glitch else ''
        node = [f'      <div id="{pre}{i}" class="clip ttl" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{track + 4 + i % 2}" style="font-size:{fs}px">{text}{ghosts}</div>']
        out = f'tl.to("#{pre}{i}", {{opacity:0, duration:0.2}}, {max(z - 0.2, a):.3f});'
        if not glitch:
            return node, [f'tl.fromTo("#{pre}{i}", {{opacity:0, scale:1.4, filter:"blur(10px)"}}, {{opacity:1, scale:1, filter:"blur(0px)", duration:0.3, ease:"power3.out"}}, {a:.3f});', out], [(a, snd['click'], 0.3, 0.4)]
        rnd, keys = random.Random(i * 53 + 5), []            # the letters tear into red and cyan, jump, and settle between bursts
        for t, p in _steps(a, max(z - 0.2, a + 0.1), i * 53 + 5):
            top = rnd.uniform(0, 70)
            keys.append([t, round(p, 2), round(fs * 0.13 * p * rnd.choice((-1, 1)), 1), round(fs * 0.05 * p * rnd.uniform(-1, 1), 1), round(top), round(max(70 - top, 0) * rnd.uniform(0.2, 1)), round(9 * p * rnd.uniform(-1, 1), 1)])
        return node, [f'tl.fromTo("#{pre}{i}", {{opacity:0, scale:1.25}}, {{opacity:1, scale:1, duration:0.12, ease:"power4.out"}}, {a:.3f});',
                      f'{json.dumps(keys)}.forEach(k => {{ tl.set("#{pre}{i}", {{x:k[2] * 0.4, skewX:k[6]}}, k[0]);',
                      f'  tl.set("#{pre}{i}r", {{opacity:k[1] ? 1 : 0, x:k[2], y:k[3], clipPath:"inset(" + k[4] + "% -20% " + k[5] + "% -20%)"}}, k[0]);',
                      f'  tl.set("#{pre}{i}b", {{opacity:k[1] ? 1 : 0, x:-k[2], y:-k[3], clipPath:"inset(" + k[5] + "% -20% " + k[4] + "% -20%)"}}, k[0]); }});', out], [(a, snd['glitch'], 0.9, 0.5)]
    return None


def from_library(segs):
    """The sounds and overlay clips among `segs` -> a cue list for cues.inject."""
    vfx, sounds, used = [], [], {}
    lib = library.by_key() if any(s.get('lib') for s in segs) else {}
    for s in segs:
        a, z = s['t0'], s['t1']
        if s['type'] == 'sfx':                            # a sound picked from your library in the app
            it = lib.get(s.get('lib'))
            if it and it['kind'] == 'sfx':
                sounds.append(dict(t=a, path=it['path'], len=min(z - a, 6), vol=float(s.get('vol', 1.0))))   # you picked it: full effect level (REELFX_SFX)
        elif s['type'] == 'overlay' and s.get('lib'):     # a VFX clip picked from your library in the app
            it = lib.get(s['lib'])
            if it and it['kind'] == 'vfx':
                vfx.append(dict(t=a, dur=z - a, path=it['path'], blend=it.get('blend') or 'screen', query=it['id']))
        elif s['type'] == 'overlay':
            q = s.get('query', 'light leak')
            res = [x for x in library.search(q, 'vfx', n=6) if x.get('blend') in ('screen', 'alpha')]
            if not res:
                log(f'effects: no overlay for {q!r} in the library (reelfx assets fetch "{q}" --kind vfx)'); continue
            pick = next((x for x in res if x['id'] != used.get(q)), res[0]); used[q] = pick['id']
            vfx.append(dict(t=a, dur=z - a, path=pick['path'], blend=pick['blend'], query=q))
            sq = next((v for kk, v in OVERLAY_SFX.items() if kk in q), None)
            hit = library.search(sq, 'sfx', n=1) if sq else None
            if hit:
                vfx[-1]['sfx'] = hit[0]
    return dict(vfx=vfx, sfx=[dict(t=v['t'], path=v['sfx']['path'], builtin=v['sfx'].get('builtin')) for v in vfx if v.get('sfx')] + sounds)


def save(work, effects):
    """Write the effects for the next build of `work` (none: takes the file away)."""
    f = os.path.join(work, 'over.json')
    if effects:
        os.makedirs(work, exist_ok=True)
        with open(f, 'w', encoding='utf-8') as fh:
            json.dump({'effects': effects}, fh, indent=1, ensure_ascii=False)
    elif os.path.exists(f):
        os.remove(f)


def apply(work):
    """Put over.json's effects on the page the template just built. Called for every template, right after its build."""
    f, page_f = f'{work}/over.json', f'{work}/index.html'
    if not os.path.exists(f):
        return 0
    with open(f, encoding='utf-8') as fh:
        effects = [e for e in json.load(fh).get('effects', []) if e.get('type') in TOP]
    with open(page_f, encoding='utf-8') as fh:
        page = fh.read()
    from . import cues
    from .prep import to_cut
    if not effects or 'data-reelfx-over' in page:
        return 0
    if cues.MARK not in page or cues.TL_MARK not in page or not ROOT.search(page):
        log('effects: this template cannot take effects on top'); return 0
    with open(f'{work}/build/timeline.json', encoding='utf-8') as fh:
        tl = json.load(fh)
    W, H, dur, m = tl['W'], tl['H'], tl['duration'], tl.get('segments') or []
    W, H = project._size(work) if project._size(work)[0] else (W, H)          # (some templates frame the clip in another shape)
    segs = []
    for e in effects:
        a, z = to_cut(float(e.get('t0', 0)), m, dur), to_cut(float(e.get('t1', 1e9)), m, dur)
        if z - a > 0.05:
            segs.append(by_code(dict(e, t0=a, t1=z)))
    snd, body, js, sounds = SFX.write_all(f'{work}/assets'), [], [], []
    for i, s in enumerate(segs):
        got = drawn(s, i, s['t0'], s['t1'], W, H, snd) if s['type'] in DRAWN else \
            layer(s, i, s['t0'], s['t1'], W, H, snd, stage='#over', punch=1.1, pre='ov', track=84)      # 1.1: captions stay inside the frame
        if got:
            body += got[0]; js += got[1]; sounds += got[2]
    if any(s['type'] in ('zoom', 'shake') for s in segs):                     # the whole template moves as one
        page = ROOT.sub(lambda x: x[1] + f'    <div id="over" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;transform-origin:50% 40%">\n', page, count=1)
        body.insert(0, '      </div>')
        js.insert(0, 'tl.set("#over", {scale:1, x:0, y:0}, 0);')
    if any(s['type'] == 'glitch' for s in segs):                              # outermost: the template, your titles and the rest all tear together
        page = ROOT.sub(lambda x: x[1] + glitch_filter(W, H) + f'\n    <div id="glitch" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;isolation:isolate">\n', page, count=1)
        body.append('      </div>')
        js.insert(0, 'tl.set("#glitch", {filter:"none", x:0}, 0);')
    block = '\n      <!-- data-reelfx-over: your effects, from over.json -->\n' + '\n'.join(body) + '\n      ' + project.audio_tags(sounds, dur, track0=90, prefix='over')
    page = page.replace(cues.MARK, block + cues.MARK, 1).replace('    </style>', css(W, H, (80, 90)) + '\n    </style>', 1)
    page = page.replace(cues.TL_MARK, ''.join('      ' + j + '\n' for j in js) + cues.TL_MARK, 1)
    with open(page_f, 'w', encoding='utf-8') as fh:
        fh.write(page)
    edl = from_library(segs)
    if edl['vfx'] or edl['sfx']:
        cues.inject(work, W, H, dur, edl, own=True)
    log(f'effects: {len(segs)} of yours on top ({", ".join(sorted({s["type"] for s in segs}))})')
    return len(segs)
