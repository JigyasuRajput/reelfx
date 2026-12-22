"""Your own effects on top of a finished template: the template stays as it is, they go over it.

<work>/over.json: {"effects": [{"type": "zoom", "t0": 2, "t1": 4}, ...]} in seconds of the source video (from where the edit's part
starts), the same effects as the Captions & Effects template (looks/compose.py). Only the ones in TOP work over any picture; the others
repaint the person or the captions, so they need that template."""
import html, json, os, re
from . import project, sfx as SFX, library
from .util import log

TOP = ('zoom', 'shake', 'bw', 'title', 'sfx', 'overlay')
ROOT = re.compile(r'(<div id="root"[^>]*>\n)')
OVERLAY_SFX = {'confetti': 'pop', 'explosion': 'boom', 'fire': 'whoosh', 'glitch': 'glitch', 'light': 'shimmer', 'speed': 'swoosh'}


def css(W, H, z=(20, 45)):
    return f'''      .bw {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:#808080; mix-blend-mode:saturation; z-index:{z[0]}; pointer-events:none; }}
      .ttl {{ position:absolute; left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * 0.12)}px; z-index:{z[1]}; text-align:center; color:#fff;
              font-family:"Anton"; text-transform:uppercase; line-height:0.95; text-shadow:0 8px 30px rgba(0,0,0,.55); }}'''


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
        fs = round(min(200 * min(W, H) / 1080, W * 0.88 / max(len(s['text']) * 0.48, 1)))
        return ([f'      <div id="{pre}{i}" class="clip ttl" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{track + 4 + i % 2}" style="font-size:{fs}px">{html.escape(s["text"])}</div>'],
                [f'tl.fromTo("#{pre}{i}", {{opacity:0, scale:1.4, filter:"blur(10px)"}}, {{opacity:1, scale:1, filter:"blur(0px)", duration:0.3, ease:"power3.out"}}, {a:.3f});',
                 f'tl.to("#{pre}{i}", {{opacity:0, duration:0.2}}, {max(z - 0.2, a):.3f});'], [(a, snd['click'], 0.3, 0.4)])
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
            segs.append(dict(e, t0=a, t1=z))
    snd, body, js, sounds = SFX.write_all(f'{work}/assets'), [], [], []
    for i, s in enumerate(segs):
        got = layer(s, i, s['t0'], s['t1'], W, H, snd, stage='#over', punch=1.1, pre='ov', track=84)      # 1.1: captions stay inside the frame
        if got:
            body += got[0]; js += got[1]; sounds += got[2]
    if any(s['type'] in ('zoom', 'shake') for s in segs):                     # the whole template moves as one
        page = ROOT.sub(lambda x: x[1] + f'    <div id="over" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;transform-origin:50% 40%">\n', page, count=1)
        body.insert(0, '      </div>')
        js.insert(0, 'tl.set("#over", {scale:1, x:0, y:0}, 0);')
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
