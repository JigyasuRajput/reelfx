"""ROOM look: on the key lines the camera pulls out of your video into a soft, dark 3D room. Your clip hangs there as a
card, the line types itself in glowing letters above it, and 3D tiles light up under it as you say them; then the camera
swings down to the tiles, tilts across them and dives back into you.

- one continuous space: your video never cuts, the camera moves
- the room is your own footage, far out of focus
- tiles: an icon for what you say (people, money, time, video, travel, ideas...), a number ("15+"), or your own pictures
- the rest of the time your video is full screen with clean captions
- no cutout, so it renders fast

Plan (editable): <work>/build/plan_room.json - "palette", "scenes" (t0, t1, side = -1/1 the way the camera leans, tiles =
[{t, icon or text, label}]). Delete it or pass --replan to regenerate."""
import html, json, os, re, shutil, subprocess
from .. import project, sfx as SFX, brain
from ..util import log
from .common import clean, groups, letters, STOP
from ..safezone import cap_box

PALETTES = {'white': ('#ffffff', '255,255,255'), 'ice': ('#9fe6ff', '120,215,255'), 'lime': ('#c8ff7a', '170,255,90'), 'amber': ('#ffcf7a', '255,185,80')}
SOUNDS = {'whoosh': ['swoosh', 'whoosh'], 'type': ['keyboard typing', 'typewriter', 'mouse click'], 'pop': ['pop', 'bubble']}

_s = lambda d: f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{d}</svg>'
ICONS = {
    'people': _s('<circle cx="9" cy="8" r="3.4"/><path d="M2.8 20c.4-3.8 2.8-6 6.2-6s5.800 2.200 6.200 6"/><path d="M15.500 4.900a3.400 3.400 0 0 1 0 6.200M18 14.600c1.900.8 3 2.700 3.200 5.400"/>'),
    'person': _s('<circle cx="12" cy="8" r="4"/><path d="M4.500 21c.5-4.500 3.300-7 7.500-7s7 2.500 7.500 7"/>'),
    'money': _s('<circle cx="12" cy="12" r="9"/><path d="M15 8.800c-.6-1-1.700-1.500-3-1.500-1.700 0-3 .9-3 2.300 0 3.200 6.200 1.500 6.200 4.700 0 1.500-1.400 2.400-3.200 2.400-1.500 0-2.700-.6-3.300-1.700M12 5.500v13"/>'),
    'chart': _s('<path d="M4 4v16h16"/><path d="M7.500 15.500l4-5 3.200 2.800L20 7"/><path d="M16 7h4v4"/>'),
    'clock': _s('<circle cx="12" cy="12" r="9"/><path d="M12 7v5.300l3.500 2"/>'),
    'video': _s('<rect x="3" y="5" width="18" height="14" rx="3.500"/><path d="M10.300 9.200l4.800 2.800-4.800 2.800z" fill="currentColor"/>'),
    'camera': _s('<path d="M4 8h3l1.600-2.500h6.800L17 8h3a1.500 1.500 0 0 1 1.500 1.500v8A1.500 1.500 0 0 1 20 19H4a1.500 1.500 0 0 1-1.500-1.500v-8A1.500 1.500 0 0 1 4 8z"/><circle cx="12" cy="13" r="3.500"/>'),
    'plane': _s('<path d="M21 3L3 10.500l6.500 3L12.500 20z"/><path d="M21 3L9.500 13.500"/>'),
    'phone': _s('<rect x="7" y="2.500" width="10" height="19" rx="2.500"/><path d="M11 18.500h2"/>'),
    'laptop': _s('<rect x="4.500" y="5" width="15" height="10.500" rx="1.800"/><path d="M2.500 19h19"/>'),
    'code': _s('<path d="M8.500 7L3.500 12l5 5M15.500 7l5 5-5 5M13.500 5l-3 14"/>'),
    'spark': _s('<path d="M12 3c.7 5 3.500 8 9 9-5.500 1-8.300 4-9 9-.7-5-3.500-8-9-9 5.500-1 8.300-4 9-9z"/>'),
    'bulb': _s('<path d="M9 18h6M10 21h4M12 3a6.300 6.300 0 0 0-3.800 11.300c.6.5.8 1.100.8 1.700h6c0-.6.2-1.200.8-1.700A6.300 6.300 0 0 0 12 3z"/>'),
    'heart': _s('<path d="M12 20.500S3.500 15.500 3.500 9.300A4.600 4.600 0 0 1 12 6.800a4.600 4.600 0 0 1 8.500 2.500c0 6.200-8.500 11.200-8.500 11.200z"/>'),
    'star': _s('<path d="M12 3l2.700 5.700 6.200.8-4.600 4.300 1.200 6.200L12 17l-5.500 3 1.200-6.200-4.600-4.300 6.200-.8z"/>'),
    'fire': _s('<path d="M12 21c4 0 6.500-2.600 6.500-6.300 0-4.700-4.300-6-4.500-11.200-3 1.500-4.500 4.200-4.300 7-1-.4-1.600-1.300-1.800-2.500C6.300 9.700 5.500 11.900 5.500 14.400 5.500 18.300 8 21 12 21z"/>'),
    'globe': _s('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.600 2.600 3.800 5.600 3.800 9s-1.200 6.400-3.800 9c-2.600-2.600-3.800-5.600-3.800-9S9.400 5.600 12 3z"/>'),
    'calendar': _s('<rect x="3.500" y="5" width="17" height="15.500" rx="2.500"/><path d="M3.500 10h17M8 3v4M16 3v4"/>'),
    'check': _s('<circle cx="12" cy="12" r="9"/><path d="M8 12.300l2.800 2.700L16 9.500"/>'),
    'lock': _s('<rect x="5" y="11" width="14" height="9.500" rx="2.500"/><path d="M8.300 11V7.700a3.700 3.700 0 0 1 7.400 0V11"/>'),
    'chat': _s('<path d="M4 5h16a1.500 1.500 0 0 1 1.500 1.500v9A1.500 1.500 0 0 1 20 17h-8l-5 4v-4H4a1.500 1.500 0 0 1-1.500-1.500v-9A1.500 1.500 0 0 1 4 5z"/>'),
    'book': _s('<path d="M12 6.500C10 5 7 4.500 3.500 4.700v13.600c3.500-.2 6.500.3 8.500 1.800 2-1.500 5-2 8.500-1.800V4.700C17 4.500 14 5 12 6.500zM12 6.500v13.600"/>'),
    'music': _s('<path d="M9 18V6l11-2v12"/><circle cx="6.300" cy="18" r="2.700"/><circle cx="17.300" cy="16" r="2.700"/>'),
    'tool': _s('<path d="M14.500 6.500a4.500 4.500 0 0 1 6-1.200l-3 3 .5 2 2 .5 1-3a4.500 4.500 0 0 1-6 5.200L8 20a2.300 2.300 0 0 1-3.500-3.300l7-6.700a4.500 4.500 0 0 1 3-3.500z"/>'),
}
WORDS = {   # stems of what people say (English and Hinglish) -> icon
    'people': 'people everyone everybody friend audience team follower fan community viewer customer user guys log dost sab',
    'person': 'person creator founder boss influencer expert student teacher myself',
    'money': 'money paisa paise rupee dollar price cost pay paid free cash salary rich earn income revenue sell budget profit',
    'chart': 'econom market grow growth business company startup sales number increase scale success invest stock data result',
    'clock': 'year years time hour minute second month week past long fast quick samay waqt saal',
    'video': 'video videos reel reels youtube movie film clip clips shorts stream podcast channel show edit editing content',
    'camera': 'camera photo picture shoot image lens',
    'plane': 'flown fly flight travel trip',
    'phone': 'phone iphone android mobile app apps instagram tiktok',
    'laptop': 'laptop computer software tech technology website online screen mac windows',
    'code': 'code coding program developer engineer api github',
    'spark': 'ai claude gpt chatgpt model magic robot automation agent prompt',
    'bulb': 'idea ideas think creative creativity smart solution learn secret trick tip brain mind reason',
    'heart': 'love like health life family pyaar dil',
    'star': 'best favorite famous star quality top great amazing special big',
    'fire': 'hot viral fire crazy insane energy power hard',
    'globe': 'world internet country global earth web india america duniya',
    'calendar': 'today tomorrow day days event events date schedule launch',
    'check': 'done works correct true simple easy finally',
    'lock': 'private security safe password locked secret',
    'chat': 'comment message talk question ask answer dm email',
    'book': 'book story read school study history lesson course',
    'music': 'music song sound audio voice beat',
    'tool': 'tool tools build building fix setup',
}
LOOKUP = {w: i for i, ws in WORDS.items() for w in ws.split()}


def icon_for(word):
    w = re.sub(r"'s$|[^a-z0-9]", '', word.lower())
    for x in (w, w.rstrip('s'), w[:-3] if w.endswith('ing') else w, w[:-2] if w.endswith(('ed', 'ly')) else w):
        if x in LOOKUP:
            return LOOKUP[x]
    return next((i for stem, i in LOOKUP.items() if len(stem) >= 5 and w.startswith(stem)), None)


def number(ws, j):
    """'15' 'plus' -> '15+'; '20' '%' ..."""
    w = clean(ws[j]['w'])
    if not re.fullmatch(r'[$₹€]?\d[\d,.]*[kKmM%+]?', w):
        return None
    nxt = clean(ws[j + 1]['w']).lower() if j + 1 < len(ws) else ''
    return (w + ('+' if nxt == 'plus' else '%' if nxt == 'percent' else ''))[:6]


def tiles_in(ws, a, z, want=()):
    """Up to 3 things said between a and z that can be shown: your words first, then numbers, then things with an icon."""
    got, seen = [], set()
    for j, w in enumerate(ws):
        if not a <= w['t0'] < z:
            continue
        c = clean(w['w']); lc = c.lower()
        num, ic = number(ws, j), icon_for(c)
        mine = c.upper() in want
        if not (num or ic or mine) or (lc in STOP and not mine) or (ic and ic in seen and not mine):
            continue
        rank = 3 if mine else 2 if num else 1.2 if len(c) > 5 else 1
        nxt = clean(ws[j + 1]['w']).lower() if j + 1 < len(ws) else ''
        after = next((clean(x['w']) for x in ws[j + 1:j + 4] if clean(x['w']).lower() not in STOP | {'plus', 'percent'}), '') if num else ''
        got.append((rank, dict(t=round(w['t0'], 3), **(dict(text=num) if num else dict(icon=ic or 'star')), label=(after if num else c)[:12].lower())))
        if ic:
            seen.add(ic)
        if num and after:
            seen.add(icon_for(after))
    said = {icon_for(g[1]['label']) for g in got if g[1].get('text')}       # '15+ years' already says 'past'
    got = [g for g in got if g[1].get('text') or g[1].get('icon') not in said or g[0] == 3]
    got = sorted(sorted(got, key=lambda g: -g[0])[:3], key=lambda g: g[1]['t'])
    return [g[1] for g in got], sum(g[0] for g in got)


def plan(tl, dur, words=None, cards=None):
    ws = tl['words']
    want = {clean(w).upper() for w in words or []}
    cands = []
    for j, w in enumerate(ws):                          # every stretch of 3.8-5.6 s that starts on a word
        a = w['t0'] - 0.25
        if a < 1.6 or (j and ws[j]['t0'] - ws[j - 1]['t1'] < 0.05 and clean(ws[j - 1]['w']).lower() in STOP):
            continue
        for L in (4.2, 4.8, 5.4):
            if a + L > dur - 0.5:
                continue
            ts, sc = tiles_in(ws, a + 0.5, a + L - 1.0, want)
            if len(ts) < 2:
                continue
            gap = w['t0'] - ws[j - 1]['t1'] if j else 0
            cands.append((sc + min(gap, 0.5) - abs(L - 4.8) * 0.2, round(a, 3), round(a + L, 3), ts))
    scenes = []
    for sc, a, z, ts in sorted(cands, key=lambda c: -c[0]):
        if all(z + 2.0 < s['t0'] or a > s['t1'] + 2.0 for s in scenes) and len(scenes) < max(1, round(dur / 8.5)):
            scenes.append(dict(t0=a, t1=z, tiles=ts))
    scenes.sort(key=lambda s: s['t0'])
    if cards:                                           # the AI's (or your) own cards decide the scenes: cards said close together share one
        own, scenes = [], []
        for c in sorted(cards, key=lambda c: c['t']):
            if own and len(own[-1]) < 3 and c['t'] - own[-1][0]['t'] < 4.5:
                own[-1].append(c)
            else:
                own.append([c])
        for g in own:
            a = round(max(g[0]['t'] - 1.0, 0.6, scenes[-1]['t1'] + 1.2 if scenes else 0), 3)
            z = round(min(max(g[-1]['t'] + 1.7, a + 4.0), dur - 0.3), 3)
            if z - a >= 3.2 and g[0]['t'] < z - 1.0:
                scenes.append(dict(t0=a, t1=z, tiles=[c for c in g if c['t'] < z - 0.6]))
    for i, s in enumerate(scenes):
        s['side'] = 1 if i % 2 else -1
    return dict(palette='white', scenes=scenes)


def read_cards(text, ws):
    """--cards JSON: [{"word": "friends", "icon": "people", "label": "friends"}], matched to where the word is said."""
    out, after = [], 0.0
    for c in json.loads(text) if text else []:
        key = clean(str(c.get('word') or '')).lower()
        hit = next((w for w in ws if clean(w['w']).lower() == key and w['t0'] >= after), None)
        if not hit:
            continue
        after = hit['t0']
        d = dict(t=round(hit['t0'], 3), label=str(c.get('label') or key)[:12])
        if c.get('icon') in ICONS:
            d['icon'] = c['icon']
        else:
            d['text'] = str(c.get('text') or c.get('label') or key)[:6]
        out.append(d)
    return out


def build(r, replan=False, captions=True, words=None, palette=None, images=None, cards=None):
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json')); ws = tl['words']
    pf = f'{b}/plan_room.json'
    if replan or words or cards or not os.path.exists(pf):
        json.dump(plan(tl, dur, words, read_cards(cards, ws)), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = json.load(open(pf))
    if palette:
        P['palette'] = palette
    acc, rgb = PALETTES.get(P.get('palette'), PALETTES['white'])
    k = min(W, H) / 1080
    port = H >= W
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'room')
    pics = []
    if images:
        from .gallery import collect
        pics = collect(images, r)
    # the room: your own footage, far out of focus
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{dur * 0.4:.2f}', '-i', f'{A}/cam.mp4', '-frames:v', '1',
                    '-vf', 'scale=96:-2,gblur=7,scale=720:-2:flags=bicubic,gblur=14,eq=brightness=-0.16:saturation=1.5:contrast=0.9', '-q:v', '3', f'{A}/room.jpg'], check=True)

    # ---- the space, in world px with your video at 0,0. Out there: the line above it, the tiles below it
    S = 0.49 if port else 0.5                          # the wide shot
    crop = 0.31 if port else 0.12                      # how much of the bottom of your video the card hides
    cardh = H * (1 - crop)
    ctop = -H / 2
    fs = round((158 if port else 128) * k)
    ty = ctop - 110 * k - 2 * fs * 1.14                 # two lines of type, above the card
    tile = round((430 if port else 300) * k)
    tgap = round(tile * 0.26)
    by = ctop + cardh + 130 * k + tile / 2              # the middle of the tiles
    midy = (ty + by + tile * 0.72) / 2                  # what the wide shot is centred on

    css = [f'''      #bd {{ position:absolute; left:{-W * 0.2:.0f}px; top:{-H * 0.2:.0f}px; width:{W * 1.4:.0f}px; height:{H * 1.4:.0f}px; background:url(assets/room.jpg) center/cover; filter:brightness(.8); }}
      #bv {{ position:absolute; inset:0; background:radial-gradient(ellipse at 50% 45%, rgba(0,0,0,.12) 20%, rgba(0,0,0,.55) 100%); }}
      #lens {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; perspective:{round(1700 * k)}px; }}
      #rig {{ position:absolute; left:50%; top:50%; width:0; height:0; transform-style:preserve-3d; }}
      #stage {{ position:absolute; left:0; top:0; width:0; height:0; transform-style:preserve-3d; }}
      #face {{ position:absolute; left:{-W // 2}px; top:{-H // 2}px; width:{W}px; height:{H}px; overflow:hidden; filter:drop-shadow(0 {round(60 * k)}px {round(90 * k)}px rgba(0,0,0,.6)); }}
      #clipr {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; clip-path:inset(0px 0px 0px 0px round 0px); }}
      #cam {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; object-fit:cover; }}
      .rm {{ position:absolute; left:0; top:0; width:0; height:0; transform-style:preserve-3d; opacity:0; }}
      .line {{ position:absolute; left:{round(-W * 1.0)}px; width:{round(W * 2.0)}px; top:{ty:.0f}px; height:{round(fs * 2.28)}px; display:flex; align-items:flex-end; justify-content:center; opacity:0; }}
      .line p {{ font-family:"Montserrat", sans-serif; font-weight:800; font-size:{fs}px; line-height:1.14; letter-spacing:-.01em; text-align:center; color:#fff;
                 text-shadow:0 0 {round(16 * k)}px rgba({rgb},.75), 0 0 {round(60 * k)}px rgba({rgb},.5); }}
      .line .c {{ opacity:0; }}
      .line .hi {{ color:{acc}; }}
      .tile {{ position:absolute; top:{by - tile / 2:.0f}px; width:{tile}px; height:{tile}px; transform-style:preserve-3d; }}
      .tile .d {{ position:absolute; inset:0; border-radius:{round(tile * 0.2)}px; background:#0b0a0a; }}
      .tile .f {{ position:absolute; inset:0; border-radius:{round(tile * 0.2)}px; overflow:hidden; color:#fff; display:flex; align-items:center; justify-content:center;
                  background:linear-gradient(155deg, rgba(120,116,112,.95), rgba(52,49,47,.97) 46%, rgba(26,24,23,.98)); box-shadow:inset 0 {round(4 * k)}px 0 rgba(255,255,255,.34), inset 0 0 0 {max(2, round(3 * k))}px rgba(255,255,255,.14); }}
      .tile svg {{ width:52%; height:52%; opacity:.4; }}
      .tile b {{ font-family:"Unbounded", sans-serif; font-weight:800; font-size:{round(tile * 0.33)}px; letter-spacing:-.04em; opacity:.4; }}
      .tile img, .tile video {{ position:absolute; left:0; top:0; width:100%; height:100%; object-fit:cover; opacity:.45; }}
      .tile .g {{ position:absolute; inset:0; border-radius:inherit; border-radius:{round(tile * 0.2)}px; opacity:0; box-shadow:0 0 {round(70 * k)}px {round(8 * k)}px rgba({rgb},.6), inset 0 0 {round(60 * k)}px rgba({rgb},.3), inset 0 0 0 {max(2, round(5 * k))}px {acc}; }}
      .tile span {{ position:absolute; left:-30%; width:160%; top:{round(tile * 1.1)}px; text-align:center; font-family:"Montserrat", sans-serif; font-weight:700; font-size:{round(tile * 0.17)}px; color:#fff; opacity:0;
                    text-shadow:0 0 {round(24 * k)}px rgba({rgb},.7); white-space:nowrap; }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.82)} text-align:center; z-index:50; font-family:"Montserrat", sans-serif; font-weight:800;
              font-size:{round((62 if port else 52) * k)}px; line-height:1.12; color:rgba(255,255,255,.5); text-shadow:0 {round(3 * k)}px {round(18 * k)}px rgba(0,0,0,.7); }}
      .cap .w {{ display:inline-block; margin:0 0.12em; }}
      @font-face {{ font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }}''']
    body, js, sounds = [], [], []
    scene, np = '', 0
    js.append('tl.set("#rig", {scale:1, rotation:0, rotationX:0, rotationY:0}, 0); tl.set("#stage", {x:0, y:0}, 0);')
    for i, s in enumerate(P['scenes']):
        a, z, side, ts = s['t0'], s['t1'], s.get('side', 1), s['tiles'][:3]
        n = len(ts)
        out, back = 0.7, 0.55
        close = round(min(max((ts[-1]['t'] if ts else z) - 0.25, a + out + 1.0), z - back - 1.0), 3)     # down to the tiles
        s['close'] = close
        xs = [(j - (n - 1) / 2) * (tile + tgap) for j in range(n)]
        inner = ''
        for j, tl_ in enumerate(ts):
            if pics:
                f, clip, ln = pics[np % len(pics)]; np += 1
                face = (f'<video id="rv{i}_{j}" class="clip" src="{f}" muted playsinline data-start="{a:.3f}" data-media-start="0" data-duration="{min(z - a, ln - 0.05):.3f}" data-track-index="{20 + j}"></video>' if clip else f'<img src="{f}">')
            else:
                face = f'<b>{html.escape(tl_["text"])}</b>' if tl_.get('text') else ICONS.get(tl_.get('icon'), ICONS['star'])
            depth = ''.join(f'<div class="d" style="transform:translateZ({-round((q + 1) * 9 * k)}px)"></div>' for q in range(5, -1, -1))
            inner += f'<div class="tile" id="t{i}_{j}" style="left:{xs[j] - tile / 2:.0f}px">{depth}<div class="f">{face}</div><div class="g"></div><span>{html.escape(tl_.get("label") or "")}</span></div>'
            # the tiles rise into place in the dark, then each lights up on its word
            t = a + 0.35 + j * 0.09
            js.append(f'tl.fromTo("#t{i}_{j}", {{opacity:0}}, {{opacity:1, duration:0.25, ease:"power1.in"}}, {t + 0.08:.3f});')
            js.append(f'tl.fromTo("#t{i}_{j}", {{z:{-round(900 * k)}, y:{round(500 * k)}, rotationX:-70, rotationY:{side * 40}}}, {{z:0, y:0, rotationX:0, rotationY:0, duration:0.75, ease:"back.out(1.3)"}}, {t:.3f});')
            on = max(tl_['t'], a + 0.95 + j * 0.12)
            q = f'#t{i}_{j}'
            js.append(f'tl.to("{q} .f>*", {{opacity:1, duration:0.12}}, {on:.3f}); tl.to("{q} .g, {q} span", {{opacity:1, duration:0.14}}, {on:.3f}); tl.to("{q} .g", {{opacity:.55, duration:0.5}}, {on + 0.2:.3f});')
            js.append(f'tl.to("{q}", {{z:{round(150 * k)}, rotationY:{-side * 14}, duration:0.2, ease:"power3.out"}}, {on:.3f}); tl.to("{q}", {{z:{round(40 * k)}, rotationY:0, duration:0.5, ease:"power2.inOut"}}, {on + 0.2:.3f});')
            sounds.append((on,) + cue(lib, 'pop', j, 0.4, 0.32))
        # the line, typed letter by letter at the speed you say it, a few words at a time
        gs = groups([w for w in ws if a + 0.1 <= w['t0'] < close - 0.1], max_words=5, max_chars=30)
        lit = {t['t'] for t in ts}
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']; t1 = gs[g_i + 1][0]['t0'] - 0.05 if g_i + 1 < len(gs) else close + 0.25
            typed = a + 0.5                              # nothing is typed before the camera can see it
            txt = ''
            for j, w in enumerate(g):
                raw = letters(w['w'].strip()); hi = ' hi' if round(w['t0'], 3) in lit else ''
                txt += f'<span class="{hi.strip()}" style="white-space:nowrap">' + ''.join(f'<i class="c" id="l{i}_{g_i}_{j}_{m}" style="font-style:normal">{html.escape(ch)}</i>' for m, ch in enumerate(raw)) + '</span> '
                stp = min(max((w['t1'] - w['t0']) * 0.8, 0.05) / max(len(raw), 1), 0.05)
                js.append(f'tl.to("[id^=l{i}_{g_i}_{j}_]", {{opacity:1, duration:0.01, stagger:{stp:.4f}}}, {max(w["t0"], typed):.3f});')
                typed = max(w['t0'], typed) + stp * len(raw)
            inner += f'<div class="line" id="ln{i}_{g_i}"><p>{txt}</p></div>'
            js.append(f'tl.set("#ln{i}_{g_i}", {{opacity:1}}, {max(t0 - 0.02, a + 0.45):.3f}); tl.to("#ln{i}_{g_i}", {{opacity:0, duration:0.1}}, {max(t1 - 0.1, t0 + 0.1):.3f});')
            if g_i % 2 == 0:
                sounds.append((t0,) + cue(lib, 'type', g_i, 0.5, 0.2))
        scene += f'<div class="rm" id="rm{i}">{inner}</div>'
        js.append(f'tl.set("#rm{i}", {{opacity:1}}, {a:.3f}); tl.to("#rm{i}", {{opacity:0, duration:0.22, ease:"power1.in"}}, {z - back + 0.16:.3f});')
        # ---- the camera: out of your video, a slow lean round it, down across the tiles, and back in
        S2 = min(0.9, W * 0.94 / (n * tile + (n - 1) * tgap + tile * 0.3))
        js += [f'tl.to("#rig", {{scale:{S}, rotationY:{side * 16}, rotationX:5, duration:{out}, ease:"power3.inOut"}}, {a:.3f});',
               f'tl.to("#stage", {{y:{-midy:.0f}, duration:{out}, ease:"power3.inOut"}}, {a:.3f});',
               f'tl.fromTo("#clipr", {{clipPath:"inset(0px 0px 0px 0px round 0px)"}}, {{clipPath:"inset(0px 0px {round(H * crop)}px 0px round {round(90 * k)}px)", duration:{out * 0.8:.2f}, ease:"power3.inOut", immediateRender:false}}, {a:.3f});',
               f'tl.to("#rig", {{rotationY:{-side * 9}, rotationX:-2, duration:{max(close - a - out, 0.2):.3f}, ease:"sine.inOut"}}, {a + out:.3f});',
               f'tl.to("#rig", {{scale:{S2:.3f}, rotation:{side * 9}, rotationY:{-side * 20}, rotationX:16, duration:0.6, ease:"power3.inOut"}}, {close:.3f});',
               f'tl.to("#stage", {{y:{-(by + tile * 0.02):.0f}, duration:0.6, ease:"power3.inOut"}}, {close:.3f});',
               f'tl.to("#rig", {{rotation:{side * 6}, rotationY:{-side * 8}, duration:{max(z - back - close - 0.6, 0.1):.3f}, ease:"none"}}, {close + 0.6:.3f});',
               f'tl.to("#rig", {{scale:1, rotation:0, rotationY:0, rotationX:0, duration:{back}, ease:"power3.inOut"}}, {z - back:.3f});',
               f'tl.to("#stage", {{y:0, duration:{back}, ease:"power3.inOut"}}, {z - back:.3f});',
               f'tl.to("#clipr", {{clipPath:"inset(0px 0px 0px 0px round 0px)", duration:{back}, ease:"power3.in"}}, {z - back:.3f});',
               f'tl.fromTo("#bd", {{x:0, y:0, scale:1}}, {{x:{side * 90 * k:.0f}, y:{60 * k:.0f}, scale:1.1, duration:{close - a:.3f}, ease:"sine.inOut", immediateRender:false}}, {a:.3f});',
               f'tl.to("#bd", {{x:{-side * 60 * k:.0f}, y:{-150 * k:.0f}, rotation:{side * 5}, scale:1.3, duration:0.7, ease:"power3.inOut"}}, {close:.3f}); tl.set("#bd", {{rotation:0}}, {z:.3f});']
        sounds.append((max(a - 0.02, 0),) + cue(lib, 'whoosh', i, 0.9, 0.34))
        sounds.append((close,) + cue(lib, 'whoosh', i + 1, 0.8, 0.28))
        sounds.append((z - back,) + cue(lib, 'whoosh', i + 2, 0.8, 0.3))
    body.append(f'      <div id="bd"></div><div id="bv"></div>')
    body.append(f'      <div id="lens"><div id="rig"><div id="stage"><div id="face"><div id="clipr"><video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video></div></div>{scene}</div></div></div>')
    # full screen in between: a slow push-in
    edges = [0.0] + [s['t1'] for s in P['scenes']]
    for i, e in enumerate(edges):
        nxt = P['scenes'][i]['t0'] if i < len(P['scenes']) else dur
        if nxt - e > 0.6:
            js.append(f'tl.fromTo("#cam", {{scale:1}}, {{scale:1.05, duration:{nxt - e:.3f}, ease:"none", immediateRender:false}}, {e:.3f});')
            js.append(f'tl.to("#cam", {{scale:1, duration:0.4, ease:"power2.out"}}, {nxt:.3f});')
    if captions:                                        # while the line types above the card it is the caption; these are for the rest
        inside = lambda t: any(s['t0'] + 0.1 <= t < s['close'] - 0.1 for s in P['scenes'])
        gs = groups([w for w in ws if not inside(w['t0'])], max_words=4, max_chars=22)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            stop = min([s['t0'] + 0.1 for s in P['scenes'] if s['t0'] + 0.1 > t0] + [dur])
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.04 if g_i + 1 < len(gs) else dur, stop)
            if t1 - t0 < 0.15:
                continue
            spans = ''.join(f'<span class="w" id="c{g_i}w{j}">{html.escape(w["w"].strip())}</span>' for j, w in enumerate(g))
            body.append(f'      <div id="c{g_i}" class="clip cap" data-start="{max(t0 - 0.05, 0):.3f}" data-duration="{t1 - max(t0 - 0.05, 0):.3f}" data-track-index="{50 + g_i % 2}">{spans}</div>')
            js.append(f'tl.fromTo("#c{g_i}", {{y:{round(16 * k)}, opacity:0}}, {{y:0, opacity:1, duration:0.16, ease:"power2.out"}}, {max(t0 - 0.05, 0):.3f});')
            for j, w in enumerate(g):
                js.append(f'tl.to("#c{g_i}w{j}", {{color:"#ffffff", duration:0.08}}, {w["t0"]:.3f});')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, '\n'.join(css), '\n'.join(body), js), 'reelfx-room')
    log(f'room: {len(P["scenes"])} scenes (' + '; '.join(f'{s["t0"]}-{s["t1"]}: ' + ', '.join(t.get('label') or t.get('text', '') for t in s['tiles']) for s in P['scenes']) + ')')
    times = [t for s in P['scenes'][:4] for t in (s['t0'] + 0.35, s['t0'] + 1.0, (s['t0'] + s['t1']) / 2, s['t1'] - 0.8, s['t1'] - 0.25)] + [0.5]
    return sorted({round(min(max(t, 0.05), dur - 0.1), 2) for t in times})
