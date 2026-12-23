"""SIGNATURE look: the author's own talking-head style (from the "one step closer" reel).

- the widescreen picture is kept whole in a band across a black vertical frame, between two hairline rules
- tall condensed uppercase captions (Anton) under the band, each word rising in out of a blur
- emphasis words in red that pop in
- full-screen red title cards wipe in on the hero words and slam the phrase in giant type;
  the last card ends white-then-black ("YOUR / GOAL.")
- slow camera pushes, a punch-in after every card, a light warm grade, film grain, a soft whoosh per card

Plan (editable): <work>/build/plan_signature.json - change "cards" (t0, t1, lines), "red" (times of red words),
"push" (camera keyframes), then re-run. Delete it or pass --replan to regenerate."""
import html, json, os
from .. import mine, project, sfx as SFX
from ..util import log
from .common import clean, groups, score, STOP
from .clean import plan as clean_plan

TAIL = 0.9                                            # seconds the closing card holds after the voice ends
RED, RED_TXT, WHITE, INK = '#c90020', '#ff2a44', '#f7f4ef', '#060607'


def layout(W, H, src_wide):
    """-> band (x, y, w, h) for the picture and the caption top, in px."""
    if not src_wide or W >= H * 1.2:                     # vertical source, or a 16:9 page: the picture fills the frame
        return (0, 0, W, H), round(H * (0.78 if W > H else 0.70))
    bh = round(W * 9 / 16)
    top = round(H * 0.333) if H / W > 1.5 else round(H * 0.19)
    return (0, top, W, bh), top + bh + round(W * 0.04)


def plan(tl, dur, words=None):
    ws = tl['words']
    cp = clean_plan(tl, 1080, 1920, dur)
    want = [w.upper() for w in words] if words else None
    heroes = []
    for k, w in enumerate(ws):
        c = clean(w['w']).upper()
        if (want and c in want) or (not want and any(b['word'] == c and abs(b['t0'] - w['t0']) < 1.5 for b in cp['beats'][1:])):
            if not heroes or w['t0'] - heroes[-1][1]['t1'] > 0.5:
                heroes.append((k, w))
    if want and heroes:                                  # each word gets a card the first time it's said; the last hero closes
        seen, keep = set(), []
        for h in heroes:
            c = clean(h[1]['w']).upper()
            if c not in seen or h is heroes[-1]:
                keep.append(h); seen.add(c)
        cap = max(2, round(dur / 3.5))                   # about one card every 3.5 s at most
        heroes = keep if len(keep) <= cap else keep[:cap - 1] + [keep[-1]]
    if not want:                                         # auto: the two strongest beats
        med = sorted(x.get('db', -30) for x in ws)[len(ws) // 2] if ws else -30
        heroes = sorted(sorted(heroes, key=lambda h: -score(h[1], med))[:2], key=lambda h: h[1]['t0'])
    cards = []
    for n, (k, w) in enumerate(heroes):
        lines, t0, j = [clean(w['w']).upper()], w['t0'], k - 1
        prev_card_end = cards[-1]['t1'] if cards else -1
        while j >= 0 and len(lines) < 3:                 # pull in the words before it that belong to the phrase ("ONE STEP / CLOSER")
            p, q = ws[j], ws[j + 1]
            c = clean(p['w']).upper()
            if not c or p['w'].rstrip()[-1:] in '.,?!;:' or q['t0'] - p['t1'] > 0.5 or p['t0'] < prev_card_end + 0.3 \
               or sum(map(len, lines)) + len(c) > 15:
                break
            lines.insert(0, c); t0 = p['t0']; j -= 1
        t0 = max(t0 - 0.04, 0.0)
        t1 = min(max(t0 + 0.8, w['t1'] + 0.35), t0 + 1.4, dur - 0.05)
        last = n == len(heroes) - 1 and len(heroes) > 1
        if last:                                         # the closing card holds past the last word (a short tail)
            t1 = round(max(t1, dur) + TAIL, 3)
        if last and w['w'].rstrip().endswith('.'):
            lines[-1] += '.'                             # "YOUR / GOAL." keeps its full stop
        cards.append(dict(t0=round(t0, 3), t1=round(t1, 3), lines=lines, last=last))
    red = [round(w['t0'], 3) for w in ws if (want and clean(w['w']).upper() in want)
           or any(clean(w['w']).upper() == b['word'] and -0.2 < w['t0'] - b['t0'] < 2.5 for b in cp['beats'])]
    red = sorted({t for t in red})
    # camera: slow push, tighter after every card
    push, s = [[0.0, 1.0]], 1.0
    for c in cards:
        push.append([round(c['t0'], 3), round(s + 0.04, 3)])
        s = round(s + 0.08, 3); push.append([round(c['t1'], 3), s])
    push.append([round(dur, 3), round(s + 0.05, 3)])
    return dict(cards=cards, red=red, push=push)


def build(r, replan=False, captions=True, words=None, src_wide=True):
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    pf = f'{b}/plan_signature.json'
    if replan or words or not os.path.exists(pf):
        json.dump(plan(tl, dur, words), open(pf, 'w'), indent=1)
    P = mine.words(json.load(open(pf)), work)
    (bx, by, bw, bh), cap_top = layout(W, H, src_wide)
    total = max([dur] + [c['t1'] for c in P['cards']])   # the closing card may run past the clip
    k = W / 1080
    snd = SFX.write_all(A)

    css = f'''      #band {{ position:absolute; left:{bx}px; top:{by}px; width:{bw}px; height:{bh}px; overflow:hidden; background:#000; }}
      #cam-move {{ position:absolute; left:0; top:0; width:{bw}px; height:{bh}px; transform-origin:50% 42%; }}
      #cam {{ position:absolute; left:0; top:0; width:{bw}px; height:{bh}px; object-fit:cover;
              filter:contrast(1.06) saturate(0.96) sepia(0.06) brightness(1.03); }}
      #bandvig {{ position:absolute; inset:0; background:radial-gradient(75% 85% at 55% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,.45) 100%); }}
      .rule {{ position:absolute; left:0; width:{W}px; height:1px; background:rgba(247,244,239,.08); }}
      .red {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; z-index:30; }}
      .red .in {{ position:absolute; inset:0; background:radial-gradient(90% 70% at 50% 40%, #d80526 0%, {RED} 45%, #8e0016 100%);
                  clip-path:inset(100% 0 0 0); display:flex; flex-direction:column; align-items:center; justify-content:center; }}
      .red .ln {{ font-family:"Anton", sans-serif; text-transform:uppercase; line-height:0.9; color:{WHITE}; text-shadow:0 10px 40px rgba(60,0,8,.45); white-space:nowrap; }}
      .red .ln.ink {{ color:#0b0b0c; text-shadow:none; }}
      .cap {{ position:absolute; left:0; width:{W}px; top:{cap_top}px; z-index:20; text-align:center; padding:0 {round(70 * k)}px; }}
      .cap .w {{ display:inline-block; white-space:pre; font-family:"Anton", sans-serif; font-size:{round(78 * k)}px; line-height:1.08;
                 text-transform:uppercase; letter-spacing:0.01em; color:{WHITE}; text-shadow:0 4px 0 rgba(0,0,0,.5), 0 0 28px rgba(0,0,0,.75); opacity:0; }}
      .cap .w.hi {{ color:{RED_TXT}; }}
      #grain {{ position:absolute; inset:-50%; z-index:90; pointer-events:none; opacity:0.06; mix-blend-mode:overlay;
        background:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.8' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); }}'''

    body = [f'''      <div id="band"><div id="cam-move"><video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video></div><div id="bandvig"></div></div>''']
    if bh < H:
        body.append(f'      <div class="rule" style="top:{by - 1}px"></div><div class="rule" style="top:{by + bh}px"></div>')
    js = []
    # captions: one clip per group; every word rises out of a blur, red words pop
    red = P['red']
    if captions:
        gs = groups(tl['words'], max_words=3, max_chars=20)
        for g_i, g in enumerate(gs):                     # each group holds until the next one starts (never two on screen)
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.25, gs[g_i + 1][0]['t0'] - 0.06) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.6, dur)
            nxt = None
            spans = []
            for w in g:
                hi = any(abs(w['t0'] - t) < 0.02 for t in red)
                spans.append(f'<span class="w{" hi" if hi else ""}" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())} </span>')
            body.append(f'      <div id="cg{g_i}" class="cap clip" data-start="{max(t0 - 0.05, 0):.3f}" data-duration="{max(t1 - t0 + 0.05, 0.1):.3f}" data-track-index="{5 + g_i % 2}">{"".join(spans)}</div>')
        js += ['document.querySelectorAll(".cap .w").forEach((w) => { const at = Math.max(0, +w.dataset.t - 0.04);',
               '  if (w.classList.contains("hi")) tl.fromTo(w, {opacity:0, scale:1.35, scaleX:1.5}, {opacity:1, scale:1, scaleX:1, duration:0.26, ease:"power4.out"}, at);',
               '  else tl.fromTo(w, {opacity:0, y:20, filter:"blur(6px)"}, {opacity:1, y:0, filter:"blur(0px)", duration:0.24, ease:"power2.out"}, at); });']
    # red title cards
    sounds = []
    for c_i, c in enumerate(P['cards']):
        n = max(len(x) for x in c['lines'])
        fs = round(min(250 * k, W * 0.86 / (n * 0.5), H * 0.6 / (len(c['lines']) * 0.92)))
        lines = ''.join(f'<div class="ln{" ink" if c.get("last") and j == len(c["lines"]) - 1 else ""}" style="font-size:{fs}px">{html.escape(x)}</div>' for j, x in enumerate(c['lines']))
        body.append(f'      <div id="red{c_i}" class="red clip" data-start="{c["t0"]:.3f}" data-duration="{c["t1"] - c["t0"]:.3f}" data-track-index="{10 + c_i % 2}"><div class="in">{lines}</div></div>')
        a, e = c['t0'], c['t1']
        js.append(f'tl.fromTo("#red{c_i} .in", {{clipPath:"inset(100% 0 0 0)"}}, {{clipPath:"inset(0% 0 0% 0)", duration:0.13, ease:"power3.out"}}, {a:.3f});')
        if not c.get('last'):
            js.append(f'tl.to("#red{c_i} .in", {{clipPath:"inset(0 0 100% 0)", duration:0.13, ease:"power3.in"}}, {e - 0.13:.3f});')
        for j in range(len(c['lines'])):
            at = a + 0.06 + j * 0.22
            if c.get('last') and j == len(c['lines']) - 1:
                js += [f'tl.fromTo("#red{c_i} .ln:nth-child({j + 1})", {{opacity:0, scale:1.5}}, {{opacity:1, scale:1, duration:0.2, ease:"power4.out"}}, {at:.3f});',
                       f'tl.fromTo("#red{c_i} .ln:nth-child({j + 1})", {{x:-8}}, {{x:0, duration:0.12, ease:"steps(3)"}}, {at + 0.2:.3f});']
            else:
                js.append(f'tl.fromTo("#red{c_i} .ln:nth-child({j + 1})", {{opacity:0, scale:1.6, filter:"blur(12px)"}}, {{opacity:1, scale:1, filter:"blur(0px)", duration:0.18, ease:"power4.out"}}, {at:.3f});')
        js.append(f'tl.fromTo("#red{c_i} .in", {{scale:1}}, {{scale:1.05, duration:{e - a:.3f}, ease:"none"}}, {a:.3f});')
        sounds.append((max(a - 0.06, 0), snd['whoosh'], 0.5, 0.3))
    # camera pushes
    pts = P['push']
    js.append(f'tl.set("#cam-move", {{scale:{pts[0][1]}}}, 0);')
    for (ta, sa), (tb, sb) in zip(pts, pts[1:]):
        if tb - ta > 0.05:
            js.append(f'tl.fromTo("#cam-move", {{scale:{sa}}}, {{scale:{sb}, duration:{tb - ta:.3f}, ease:"sine.inOut", immediateRender:false}}, {ta:.3f});')
    body.append('      <div id="grain"></div>')
    body.append('      ' + project.audio_tags(sounds, total))
    project.write(work, project.page(W, H, total, css, '\n'.join(body), js), 'reelfx-signature')
    log(f'signature: {len(P["cards"])} red cards, {len(red)} red words')
    times = [0.3] + [c['t0'] + 0.3 for c in P['cards']] + [c['t1'] + 0.4 for c in P['cards'][:2]] + [dur * 0.5, total - 0.2]
    return sorted({round(min(max(t, 0.1), total - 0.1), 2) for t in times})
