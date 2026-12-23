"""STUDIO look: premium tech-creator editing (wide geometric type, clean subtitles, words behind the head,
red-bar lower thirds, question headings, a story-sticker card, natural colour (no grade), jump-cut punch-ins).

Every hero moment becomes one designed element, chosen by what is being said:
  question sentence        -> big centred heading that blurs in letter by letter ("Is it color accurate?")
  number / spec            -> lower-third label with a red bar ("32inch Monitor") + optional small subtitle
  other hero words         -> mostly a giant word BEHIND the speaker's head (camera pushes in) with a small kicker line above;
                              long words or ones right after another go beside the head as a callout. Gaps over ~7 s get filled
                              ("used my / MAC"), or a two-line callout beside the head ("Color / Accuracy")
  --card "TEXT" (or a viewer-question hook) -> an "Ask me a question" story sticker pops in
  grid mode only (`reelfx grid`): the room swaps to a grid set (dark grid wall / perspective grid floor) behind the speaker
                              in ~4 s beats, opened and closed with a circle wipe from the face; skipped on B-roll

Plan (editable): <work>/build/plan_studio.json - "elements" (type, t0, t1, text, kicker, sub, side), "zoom" (punch-ins).
Delete it or pass --replan to regenerate."""
import html, json, os, re
from ..safezone import cap_box, safe_top
from .. import mine, project, sfx as SFX
from ..util import log
from .common import clean, groups, letters, STOP
from .. import brain

RED = '#E5262D'
PULL = 0.8          # grid: how far the camera pulls back on a set (speaker scale, anchored at the bottom)
# library sounds (your Pixabay / Freesound folders), searched by file name; the first query that matches wins
SOUNDS = {'camera': ['camera shutter', 'shutter', 'camera'], 'whoosh': ['swoosh', 'whoosh'],
          'click': ['mouse click', 'soft click', 'click'], 'pop': ['pop']}


def _title(s):
    return ' '.join(w if w.isupper() and len(w) > 1 else w[:1].upper() + w[1:] for w in s.split())


def plan(tl, dur, trk, W, words=None, card=None, grid=False):
    ws = tl['words']
    if not ws:
        return dict(elements=[], zoom=[])
    edl = brain.analyze(ws, dur)
    want = {w.upper() for w in words} if words else None
    S = brain.sentences(ws)
    els, busy = [], []

    def free(a, b):
        return all(b <= x0 or a >= x1 for x0, x1 in busy)

    def add(e):
        if free(e['t0'] - 0.2, e['t1'] + 0.2) and e['t1'] - e['t0'] > 0.6:
            els.append(e); busy.append((e['t0'], e['t1']))

    head_x = lambda t: min(trk, key=lambda r: abs(r[0] - t))[1] / W if trk else 0.5
    # questions -> headings (the sentence itself, short ones only)
    for s in S:
        if s[-1]['w'].rstrip().endswith('?') and 2 <= len(s) <= 7:
            add(dict(type='heading', t0=round(s[0]['t0'] - 0.05, 3), t1=round(min(s[-1]['t1'] + 0.9, dur), 3),
                     text=' '.join(w['w'].strip() for w in s)))
    # numbers / specs -> lower thirds, only with a real unit or name ("4 Days", "GTA 6", "PS5"), at most one per ~10 s
    junk = STOP | brain.WEAK | {'must', 'will', 'would', 'should', 'could', 'can', 'maybe', 'just', 'really', 'always', 'never', 'very',
                                 'going', 'gonna', 'want', 'know', 'think', 'thing', 'things', 'something', 'everything', 'people',
                                 'able', 'also', 'even', 'still', 'only', 'much', 'more', 'most', 'here', 'there', 'every', 'actually'}
    ok = lambda x: x and x.lower() not in junk and len(x) > 2 and x.isalpha()
    labels = []
    for k, w in enumerate(ws):
        num = clean(w['w'])
        if not re.search(r'\d', num) or len(labels) >= max(1, round(dur / 10)) or any(abs(w['t0'] - t) < 6 for t in labels):
            continue
        nxt = ws[k + 1] if k + 1 < len(ws) and ws[k + 1]['t0'] - w['t1'] < 0.6 else None
        prv = ws[k - 1] if k and w['t0'] - ws[k - 1]['t1'] < 0.6 and not ws[k - 1]['w'].rstrip()[-1:] in '.,?!' else None
        if nxt and clean(nxt['w']).lower() in ('plus', 'more') and k + 2 < len(ws):   # "15 plus years" -> "15+ Years"
            num, nxt = num + '+', ws[k + 2]
        if num.rstrip('+').isdigit():                       # a bare number needs a unit after it or a name before it
            if nxt and ok(clean(nxt['w'])) and not nxt['w'].strip()[:1].isupper() and not w['w'].rstrip()[-1:] in '.,?!':
                text = f"{num} {clean(nxt['w'])}"
            elif prv and ok(clean(prv['w'])):
                text = f"{clean(prv['w'])} {num}"
            else:
                continue
        else:
            text = num                                      # already a name: PS5, 4K, M2
        s = next(s for s in S if w in s)
        n0 = len(els)
        add(dict(type='label', t0=round(w['t0'], 3), t1=round(min(w['t0'] + 2.4, dur), 3), text=_title(text),
                 sub=' '.join(x['w'].strip() for x in s)[:46] if len(s) > 4 else ''))
        if len(els) > n0:
            labels.append(w['t0'])
    # heroes -> behind-the-head titles and side callouts, alternating
    heroes = [dict(t=round(w['t0'], 3), word=clean(w['w']).upper()) for w in ws if want and clean(w['w']).upper() in want] if want else edl['heroes']
    alt = 0  # noqa

    def behind(k):
        w = ws[k]
        prev = []
        for x in reversed(ws[max(0, k - 2):k]):          # the kicker stays inside the sentence
            if x['w'].rstrip()[-1:] in '.,?!':
                break
            prev.insert(0, x)
        kick = ' '.join(clean(x['w']).lower() for x in prev if clean(x['w']))
        add(dict(type='behind', t0=round(w['t0'] - 0.05, 3), t1=round(min(w['t0'] + 1.9, dur), 3), text=clean(w['w']).upper(), kicker=kick))
    for h in heroes:
        k = min(range(len(ws)), key=lambda i: abs(ws[i]['t0'] - h['t']))
        w = ws[k]
        word = clean(w['w'])
        if not want and (word.lower() in junk or len(word) < 3):
            continue
        t0, t1 = round(w['t0'] - 0.05, 3), round(min(w['t0'] + 1.9, dur), 3)
        last = max([e['t1'] for e in els if e['type'] == 'behind' and e['t1'] <= t0] or [-9])
        if want or (len(word) <= 9 and t0 - last > 2.5):   # behind the head by default; beside it when long or right after another
            behind(k)
        else:
            nxt = clean(ws[k + 1]['w']) if k + 1 < len(ws) and ws[k + 1]['t0'] - w['t1'] < 0.5 else ''
            if nxt.lower() in STOP | brain.WEAK:
                nxt = ''
            side = 'L' if head_x(w['t0']) > 0.5 else 'R'
            add(dict(type='callout', t0=t0, t1=t1, text=_title(clean(w['w']) + (' ' + nxt if nxt and len(nxt) > 2 else '')), side=side))
        alt += 1
    # never a long stretch without a word behind the head: fill gaps over ~7 s with the strongest word in them
    if not want:
        used = {e['text'] for e in els if e['type'] == 'behind'}
        tried = set()
        for _ in range(int(dur // 4) + 2):
            marks = sorted([0.0] + [e['t0'] for e in els if e['type'] == 'behind'] + [dur])
            gaps = [(b - a, a, b) for a, b in zip(marks, marks[1:]) if b - a > 7.5 and (a, b) not in tried]
            if not gaps:
                break
            size, a, b = max(gaps)
            tried.add((a, b))
            cand = [i for i, w in enumerate(ws) if a + 1.5 < w['t0'] < b - 1.5 and 3 < len(clean(w['w'])) <= 9 and clean(w['w']).isalpha()
                    and clean(w['w']).lower() not in junk and clean(w['w']).upper() not in used and free(w['t0'] - 0.25, w['t0'] + 2.1)]
            if not cand:
                continue
            mid = (a + b) / 2
            k = max(cand, key=lambda i: len(clean(ws[i]['w'])) - abs(ws[i]['t0'] - mid) * 0.4)
            behind(k)
            used.add(clean(ws[k]['w']).upper())
    if card is None and edl.get('hook') and S[0][-1]['w'].rstrip().endswith('?'):
        card = ' '.join(w['w'].strip() for w in S[0])
    if card:
        a = next((x for x in S[1:3] if free(x[0]['t0'], x[0]['t0'] + 2.6)), S[0])[0]['t0'] if len(S) > 1 else 0.3
        els.append(dict(type='card', t0=round(a, 3), t1=round(min(a + 2.8, dur), 3), text=card))
    els.sort(key=lambda e: e['t0'])
    # Grid template only: the room swaps to an animated grid set (Studio itself keeps the real room)
    big = sorted((e['t0'], e['t1']) for e in els if e['type'] in ('behind', 'heading', 'card'))
    marks = [(-1.0, 0.6)] + big + [(dur, dur + 1)]
    sets = []
    if grid:                                      # GRID: room and grid take turns in ~4 s beats cut at natural pauses; words land on it too
        beats, cur = [], []
        for k, w in enumerate(ws):
            cur.append(w)
            nxt = ws[k + 1] if k + 1 < len(ws) else None
            span = w['t1'] - cur[0]['t0']
            pause = nxt is None or nxt['t0'] - w['t1'] > 0.22 or w['w'].rstrip()[-1:] in '.,?!'
            if nxt is None or (span >= 3.2 and pause) or span >= 5.5:
                beats.append(cur); cur = []
        for n, bt in enumerate(beats[1:], 1):
            a, b = bt[0]['t0'] - 0.15, min(bt[-1]['t1'] + 0.2, dur - 0.1)
            if n % 2 == 1 and b - a >= 1.8:
                sets.append(dict(type='set', t0=round(max(a, 0.3), 3), t1=round(min(b, a + 6.5), 3), look=('wall', 'floor')[len(sets) % 2]))
    els = sorted(els + sets, key=lambda e: e['t0'])
    # jump-cut punch-ins: alternate framing on sentence starts (wide / close), like a two-camera shoot
    zoom, z = [], 1.0
    for s in S[1:]:
        z = 1.12 if z == 1.0 else 1.0
        zoom.append([round(s[0]['t0'] - 0.02, 3), z])
    return dict(elements=els, zoom=zoom)


def bright(cam, t, y0, y1, W, H):
    """Average luminance (0-1) of the cam frame between rows y0..y1 at time t: picks white or dark ink for text."""
    import subprocess
    import numpy as np
    w, h = 96, max(8, int(96 * H / W))
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', cam, '-frames:v', '1', '-vf', f'scale={w}:{h},format=gray',
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    if len(raw) < w * h:
        return 0.3
    a = np.frombuffer(raw, np.uint8).reshape(h, w)[max(0, int(y0 / H * h)):max(1, int(y1 / H * h))]
    return float(a.mean()) / 255 if a.size else 0.3


def person(cut, t, W, H):
    """Share of the frame the person cutout covers at time t (0 on B-roll, screen recordings, empty frames)."""
    import subprocess
    import numpy as np
    w, h = 64, max(8, int(64 * H / W))
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-ss', f'{t:.3f}', '-i', cut, '-frames:v', '1',
                          '-vf', f'scale={w}:{h},format=rgba', '-f', 'rawvideo', '-'], capture_output=True).stdout
    if len(raw) < w * h * 4:
        return 0.0
    return float((np.frombuffer(raw, np.uint8).reshape(h, w, 4)[:, :, 3] > 128).mean())


def build(r, replan=False, captions=True, words=None, card=None, grid=False):
    from .fx3d import track
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    trk_f = f'{b}/track.json'
    if not os.path.exists(trk_f) or os.path.getmtime(trk_f) < os.path.getmtime(f'{A}/cutout.webm') or len(json.load(open(trk_f))[0]) < 5:
        json.dump(track(f'{A}/cutout.webm', W, H, dur), open(trk_f, 'w'))
    trk = json.load(open(trk_f))
    pf = f'{b}/plan_{"grid" if grid else "studio"}.json'
    if replan or words or card or not os.path.exists(pf):
        json.dump(plan(tl, dur, trk, W, words, card, grid), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    k = min(W, H) / 1080
    port = H > W
    from .papercut import library_sounds, cue
    built = {k: v for k, v in SFX.write_all(A).items()}
    lib = library_sounds(A, built, SOUNDS, 'studio')
    if 'camera' not in lib:                       # no camera sound in the library yet: the push gets a soft swoosh
        lib['camera'] = lib['whoosh']
        log('studio: no camera sound in your library (add one named like "camera shutter.mp3"); using a swoosh on the camera push')
    css = f'''      @font-face {{ font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }}
      #stage {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; transform-origin:50% 38%; }}
      #push {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #vig {{ background:radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 58%, rgba(0,0,0,.42) 100%); z-index:9; }}
      .u {{ font-family:"Unbounded", sans-serif; color:#fff; }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.83)} text-align:center; z-index:20;
              font-weight:500; font-size:{round((44 if port else 40) * k)}px; letter-spacing:0.005em; text-shadow:0 2px 12px rgba(0,0,0,.55); }}
      .cap .w {{ color:rgba(255,255,255,.38); }}
      #fg {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; transform-origin:50% 100%; z-index:3; }}
      .set {{ z-index:1; }}
      .behind {{ z-index:2; }}
      .set {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; background:#0b0b0e; }}
      .set .grid {{ position:absolute; left:-{round(240 * k)}px; top:-{round(240 * k)}px; width:{W + round(480 * k)}px; height:{H + round(480 * k)}px;
                   background-image:linear-gradient(rgba(255,255,255,.17) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,.17) 2px, transparent 2px);
                   background-size:{round(80 * k)}px {round(80 * k)}px; }}
      .set .floor {{ position:absolute; left:-50%; width:200%; top:52%; height:110%; transform-origin:50% 0; transform:perspective({round(700 * k)}px) rotateX(72deg);
                    background-image:linear-gradient(rgba(229,38,45,.55) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,.22) 2px, transparent 2px);
                    background-size:{round(120 * k)}px {round(120 * k)}px; }}
      .set .sky {{ position:absolute; inset:0; background:linear-gradient(180deg, #050507 0%, #0d0d12 50%, #1a0b0d 52%, #050507 100%); }}
      .set .horizon {{ position:absolute; left:0; right:0; top:51.4%; height:{max(2, round(3 * k))}px; background:{RED}; box-shadow:0 0 {round(40 * k)}px {round(10 * k)}px rgba(229,38,45,.55); }}
      .set .glow {{ position:absolute; inset:0; }}
      .set .shade {{ position:absolute; inset:0; background:radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 45%, rgba(0,0,0,.7) 100%); }}
      .behind {{ position:absolute; left:0; width:{W}px; text-align:center; }}
      .behind .big {{ font-weight:800; line-height:0.92; letter-spacing:-0.02em; color:rgba(255,255,255,.96); white-space:nowrap; text-shadow:0 6px 40px rgba(0,0,0,.42), 0 2px 10px rgba(0,0,0,.25); }}
      .behind .in {{ display:inline-block; text-align:left; }}   /* the kicker sits on the word's left edge, clear of the head */
      .behind .kick {{ padding-left:0.2em; font-weight:500; font-size:{round(46 * k)}px; color:rgba(255,255,255,.92); margin-bottom:{round(6 * k)}px; text-shadow:0 2px 14px rgba(0,0,0,.5); }}
      .callout {{ position:absolute; z-index:18; font-weight:600; font-size:{round((64 if port else 58) * k)}px; line-height:1.05; text-shadow:0 4px 24px rgba(0,0,0,.45); }}
      .heading {{ position:absolute; left:{round(W * 0.05)}px; right:{round(W * 0.05)}px; top:{round(H * (0.40 if port else 0.40))}px; text-align:center; z-index:22;
                  font-weight:600; line-height:1.08; text-shadow:0 4px 30px rgba(0,0,0,.55); }}
      .heading .wd {{ display:inline-block; white-space:nowrap; }}
      .heading .c {{ display:inline-block; white-space:pre; }}
      .label {{ position:absolute; left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * (0.70 if port else 0.76))}px; z-index:19; padding-left:{round(22 * k)}px; }}
      .label .bar {{ position:absolute; left:0; top:4%; width:{max(4, round(8 * k))}px; height:92%; background:{RED}; transform-origin:50% 100%; }}
      .label .t {{ font-weight:600; font-size:{round((58 if port else 52) * k)}px; line-height:1.05; text-shadow:0 3px 18px rgba(0,0,0,.5); }}
      .label .s {{ font-weight:500; font-size:{round((26 if port else 24) * k)}px; opacity:.92; margin-top:{round(6 * k)}px; text-shadow:0 2px 10px rgba(0,0,0,.6); }}
      .card {{ position:absolute; z-index:24; width:{round(W * (0.62 if port else 0.30))}px; border-radius:{round(26 * k)}px; overflow:hidden; background:#fff;
               box-shadow:0 18px 50px rgba(0,0,0,.45); font-family:"Montserrat", sans-serif; text-align:center; }}
      .card .hd {{ background:#26262a; color:#fff; font-weight:700; font-size:{round(30 * k)}px; padding:{round(18 * k)}px {round(20 * k)}px; }}
      .card .bd {{ color:#111; font-weight:600; font-size:{round(34 * k)}px; line-height:1.2; padding:{round(26 * k)}px {round(28 * k)}px {round(32 * k)}px; }}'''
    body = ['      <div id="push" data-layout-allow-overflow data-layout-allow-overlap>',
            '      <div id="stage" data-layout-allow-overflow data-layout-allow-overlap>',
            f'      <video id="cam" class="clip full" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video>']
    js, sounds, late = [], [], []
    hide_caps = []
    for i, e in enumerate(P['elements']):
        a, z = e['t0'], e['t1']
        clip = f'class="clip {{}}" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{{}}"'
        if e['type'] == 'behind':
            row = min(trk, key=lambda r: abs(r[0] - a - 0.4))
            head_top, neck = row[2], row[4] if len(row) > 4 else row[2] + H * 0.15
            on_set = any(x['type'] == 'set' and x['t0'] < z and a < x['t1'] for x in P['elements'])
            if grid and on_set:                         # the camera pulls back on the grid: the head sits lower
                head_top, neck = H - (H - head_top) * PULL, H - (H - neck) * PULL
            fs = round(min(W * 0.80 / max(len(e['text']) * 0.92, 1), H * 0.24))   # Unbounded 800 is wide; leave room for the push
            top = round(safe_top(W, H, max(round(head_top + (neck - head_top) * 0.15 - fs * 0.55), round(H * 0.04) + (round(60 * k) if e.get('kicker') else 0))))   # the kicker line stays in frame
            if e.get('kicker'):                         # the kicker line sits above the word: it too stays below the app's top bar
                top = round(safe_top(W, H, top - round(52 * k) - H * 0.01) + round(52 * k) + H * 0.01)
            kick = f'<div class="kick u">{html.escape(e.get("kicker", ""))}</div>' if e.get('kicker') else ''
            ink = '' if on_set or bright(f'{A}/cam.mp4', a + 0.5, top, top + fs, W, H) < 0.62 else ';color:#141416;text-shadow:none'   # bright wall -> dark letters
            if kick and ink:
                kick = kick.replace('class="kick u"', 'class="kick u" style="color:#141416;text-shadow:none"')
            body.append(f'      <div id="e{i}" {clip.format("behind u", 3 + i % 2)} style="top:{top - (round(52 * k) if kick else 0)}px{ink}"><div class="in">{kick}<div class="big" style="font-size:{fs}px{ink}">{html.escape(e["text"])}</div></div></div>')
            ox, oy = round(W / 2 + (row[1] - W / 2) * 0.5), round((head_top + neck) / 2)   # push in toward the face, kept near the centre so the word stays in frame
            js += [f'tl.fromTo("#e{i} .big", {{opacity:0, scale:1.45, y:{round(40 * k)}, filter:"blur(16px)"}}, {{opacity:1, scale:1, y:0, filter:"blur(0px)", duration:0.7, ease:"expo.out"}}, {a:.3f});',
                   f'tl.fromTo("#e{i} .kick", {{opacity:0, y:14, filter:"blur(6px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:0.45, ease:"power3.out"}}, {a + 0.18:.3f});',
                   f'tl.set("#push", {{transformOrigin:"{ox}px {oy}px"}}, {a:.3f});',
                   f'tl.fromTo("#push", {{scale:1}}, {{scale:1.09, duration:0.8, ease:"power3.out", immediateRender:false}}, {a:.3f});',
                   f'tl.to("#push", {{scale:1, duration:0.55, ease:"power2.inOut"}}, {max(z - 0.45, a + 0.8):.3f});',
                   f'tl.fromTo("#e{i}", {{scale:1}}, {{scale:1.04, duration:{z - a:.3f}, ease:"none"}}, {a:.3f});',
                   f'tl.to("#e{i}", {{opacity:0, filter:"blur(10px)", duration:0.3, ease:"power1.in"}}, {z - 0.3:.3f});']
            sounds.append((max(a - 0.03, 0),) + cue(lib, 'camera', i, 0.9, 0.35))     # the camera push
        elif e['type'] == 'callout':
            row = min(trk, key=lambda r: abs(r[0] - a - 0.4))
            y = round(row[2] + (row[4] - row[2] if len(row) > 4 else H * 0.1) * 0.6)
            pos = f'left:{round(W * 0.06)}px;text-align:left' if e.get('side') == 'L' else f'right:{round(W * 0.06)}px;text-align:right'
            lines = '<br>'.join(html.escape(x) for x in e['text'].split(' ', 1))
            late.append(f'      <div id="e{i}" {clip.format("callout u", 30 + i % 2)} style="top:{y}px;{pos}">{lines}</div>')
            js += [f'tl.fromTo("#e{i}", {{opacity:0, y:18, filter:"blur(8px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:0.45, ease:"power3.out"}}, {a:.3f});',
                   f'tl.to("#e{i}", {{opacity:0, filter:"blur(8px)", duration:0.3}}, {z - 0.3:.3f});']
            sounds.append((a,) + cue(lib, 'click', i, 0.4, 0.3))
        elif e['type'] == 'heading':
            n = len(e['text'])
            fs = round(min((84 if port else 76) * k, W * 0.9 / max(min(n, 22) * 0.62, 1)))
            chars = ' '.join('<span class="wd">' + ''.join(f'<span class="c">{html.escape(c)}</span>' for c in letters(w)) + '</span>'
                             for w in e['text'].split())          # letters animate, but lines only break between words
            late.append(f'      <div id="e{i}" {clip.format("heading u", 32 + i % 2)} style="font-size:{fs}px">{chars}</div>')
            js += [f'tl.fromTo("#e{i} .c", {{opacity:0, filter:"blur(10px)", y:10}}, {{opacity:1, filter:"blur(0px)", y:0, duration:0.35, stagger:{min(0.035, 0.6 / max(n, 1)):.3f}, ease:"power2.out"}}, {a:.3f});',
                   f'tl.to("#e{i}", {{opacity:0, duration:0.25}}, {z - 0.25:.3f});']
            hide_caps.append((a, z))
            sounds.append((max(a - 0.05, 0),) + cue(lib, 'whoosh', i, 0.6, 0.25))
        elif e['type'] == 'label':
            sub = f'<div class="s u">{html.escape(e["sub"])}</div>' if e.get('sub') else ''
            late.append(f'      <div id="e{i}" {clip.format("label", 34 + i % 2)}><i class="bar"></i><div class="t u">{html.escape(e["text"])}</div>{sub}</div>')
            js += [f'tl.fromTo("#e{i} .bar", {{scaleY:0}}, {{scaleY:1, duration:0.3, ease:"power3.out"}}, {a:.3f});',
                   f'tl.fromTo("#e{i} .t, #e{i} .s", {{clipPath:"inset(0 100% 0 0)", x:-12}}, {{clipPath:"inset(0 0% 0 0)", x:0, duration:0.45, ease:"power3.out", stagger:0.08}}, {a + 0.1:.3f});',
                   f'tl.to("#e{i}", {{opacity:0, x:-20, duration:0.3, ease:"power2.in"}}, {z - 0.3:.3f});']
            sounds.append((a,) + cue(lib, 'click', i, 0.4, 0.3))
        elif e['type'] == 'set':                       # the room swaps to a grid set behind the speaker (cutout stays on top)
            cover = min(person(f'{A}/cutout.webm', t, W, H) for t in (a + 0.4, (a + z) / 2, z - 0.4))
            if cover < 0.06:
                log(f'studio: no person on screen at {a:.1f}s (B-roll?), skipping the background set'); continue
            row = min(trk, key=lambda r: abs(r[0] - a - 0.4))
            ox, oy = round(row[1]), round((row[2] + (row[4] if len(row) > 4 else row[2] + H * 0.15)) / 2)
            glow = f'radial-gradient(circle at {ox}px {oy}px, rgba(229,38,45,.42) 0%, rgba(229,38,45,.12) 22%, rgba(0,0,0,0) 48%)'
            if e.get('look') == 'floor':
                inner = f'<div class="sky"></div><div class="floor"></div><div class="horizon"></div><div class="glow" style="background:{glow}"></div><div class="shade"></div>'
                js.append(f'tl.fromTo("#e{i} .floor", {{backgroundPosition:"0px 0px"}}, {{backgroundPosition:"0px {round(120 * k * 6)}px", duration:{z - a:.3f}, ease:"none"}}, {a:.3f});')
            else:
                inner = f'<div class="grid"></div><div class="glow" style="background:{glow}"></div><div class="shade"></div>'
                js.append(f'tl.fromTo("#e{i} .grid", {{x:0, y:0, scale:1.08}}, {{x:{-round(80 * k * 2)}, y:{-round(80 * k)}, scale:1, duration:{z - a:.3f}, ease:"none"}}, {a:.3f});')
            body.append(f'      <div id="e{i}" {clip.format("set", 2)}>{inner}</div>')
            if grid:                                    # pull back: the speaker gets smaller on the grid, then comes back
                js += [f'tl.fromTo("#fg", {{scale:1}}, {{scale:{PULL}, duration:0.5, ease:"power3.inOut", immediateRender:false}}, {a + 0.3:.3f});',
                       f'tl.to("#fg", {{scale:1, duration:0.45, ease:"power3.inOut"}}, {max(z - 0.95, a + 0.85):.3f});']
            js += [f'tl.fromTo("#e{i}", {{clipPath:"circle(0% at {ox}px {oy}px)"}}, {{clipPath:"circle(150% at {ox}px {oy}px)", duration:0.55, ease:"power3.inOut"}}, {a:.3f});',
                   f'tl.to("#e{i}", {{clipPath:"circle(0% at {ox}px {oy}px)", duration:0.45, ease:"power3.in"}}, {z - 0.45:.3f});']
            sounds.append((max(a - 0.05, 0),) + cue(lib, 'whoosh', i, 0.6, 0.25))
        elif e['type'] == 'card':
            row = min(trk, key=lambda r: abs(r[0] - a - 0.4))
            y = round((row[4] if len(row) > 4 else H * 0.4) + H * 0.01)
            pos = (f'right:{round(W * 0.05)}px' if row[1] < W * 0.55 else f'left:{round(W * 0.05)}px') + f';top:{min(y, round(H * 0.6))}px'
            late.append(f'      <div id="e{i}" {clip.format("card", 36)} style="{pos}"><div class="hd">Ask me a question</div><div class="bd">{html.escape(e["text"])}</div></div>')
            js += [f'tl.fromTo("#e{i}", {{opacity:0, scale:0.6, y:30}}, {{opacity:1, scale:1, y:0, duration:0.45, ease:"back.out(1.8)"}}, {a:.3f});',
                   f'tl.to("#e{i}", {{opacity:0, scale:0.9, duration:0.25}}, {z - 0.25:.3f});']
            sounds.append((a,) + cue(lib, 'pop', i, 0.4, 0.3))                   # the sticker pops with a click
            sounds.append((a + 0.02,) + cue(lib, 'click', i, 0.3, 0.3))
    body.append(f'      <div id="fg"><video id="cut" class="clip full" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="10" muted data-layout-allow-occlusion></video></div>')
    body.append('      </div>')
    body.append('      </div>')
    body.append(f'      <div id="vig" class="clip full" data-start="0" data-duration="{dur:.3f}" data-track-index="15"></div>')
    body += late
    if captions:                                  # clean subtitles: words brighten as they are spoken
        gs = groups(tl['words'], max_words=4, max_chars=24)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.04) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.5, dur)
            if any(a - 0.1 < t0 < z for a, z in hide_caps):
                continue                          # a heading is saying it already
            spans = ''.join(f'<span class="w" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())} </span>' for w in g)
            body.append(f'      <div id="c{g_i}" class="clip cap u" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{max(t1 - t0, 0.1):.3f}" data-track-index="{40 + g_i % 2}">{spans}</div>')
        js.append('document.querySelectorAll(".cap .w").forEach((w) => tl.to(w, {color:"#ffffff", duration:0.12}, Math.max(+w.dataset.t - 0.02, 0)));')
    js.insert(0, 'tl.set("#stage", {scale:1}, 0); tl.set("#push", {scale:1}, 0); tl.set("#fg", {scale:1}, 0);')
    for t, z in P['zoom']:
        js.append(f'tl.set("#stage", {{scale:{z}}}, {t:.3f});')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-grid' if grid else 'reelfx-studio')
    log(f'{"grid" if grid else "studio"}: {len(P["elements"])} elements ({", ".join(sorted({e["type"] for e in P["elements"]}))}), {len(P["zoom"])} punch-ins')
    times = [0.4] + [e['t0'] + (1.2 if e['type'] == 'set' else 0.7) for e in P['elements'][:10]] + [dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
