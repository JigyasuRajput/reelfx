"""CLEAN look: a giant word behind the speaker's head + word-by-word karaoke captions,
punch-in zooms with a small shake on emphasis words, and synthesised SFX on the beats.

Plan (editable): <work>/build/plan_clean.json — change any beat's "word", drop or move a "punches" time,
fix caption text, then re-run with the same arguments; delete it (or pass --replan) to regenerate."""
import html, json, os, statistics
from .. import mine, project, sfx as SFX
from ..prep import alpha_at
from ..util import theme as get_theme, log
from .common import STOP, clean, score, groups, caption_markup, caption_css, head_box


def plan(tl, W, H, dur):
    words = tl['words']
    med = statistics.median([w.get('db', -30) for w in words]) if words else -30
    gs = groups(words)
    # beats: runs of caption groups ~1.6-3.2 s long, broken at sentence ends; each gets one hero word
    beats, cur = [], []
    for g in gs:
        cur.append(g)
        span = cur[-1][-1]['t1'] - cur[0][0]['t0']
        if span > 1.0 and (g[-1]['w'].rstrip()[-1:] in '.?!,' or span > 1.8):
            beats.append(cur); cur = []
    if cur:
        if beats and cur[-1][-1]['t1'] - cur[0][0]['t0'] < 1.0:
            beats[-1] += cur
        else:
            beats.append(cur)
    B = []
    for bt in beats:
        ws = [w for g in bt for w in g]
        hero = max(ws, key=lambda w: score(w, med))
        B.append(dict(t0=round(ws[0]['t0'] if not B else hero['t0'] - 0.04, 3), word=clean(hero['w']).upper(),
                      at=hero['t0'], db=hero.get('db', med)))
    if B:
        B[0]['t0'] = 0.0
    for k, b in enumerate(B):
        b['t1'] = B[k + 1]['t0'] if k + 1 < len(B) else dur
    # punch-ins: the loudest hero words, at least 2.4 s apart (and always the hook)
    cands = sorted(B, key=lambda b: -(b['db'] + len(b['word']) * 0.4))
    punches = []
    for b in [B[0]] + cands if B else []:
        t = round(max(b['at'], 0.05), 3)
        if all(abs(t - p) >= 2.4 for p in punches) and t < dur - 0.6:
            punches.append(t)
    punches.sort()
    return dict(beats=[{k: b[k] for k in ('t0', 't1', 'word')} for b in B], punches=punches,
                captions=[[dict(w=w['w'], t0=w['t0'], t1=w['t1']) for w in g] for g in gs])


def build(r, theme='yellow', replan=False, captions=True):
    W, H, dur, work = r['W'], r['H'], r['dur'], r['work']
    tl = json.load(open(f'{r["build"]}/timeline.json'))
    pf = f'{r["build"]}/plan_clean.json'
    if replan or not os.path.exists(pf):
        json.dump(plan(tl, W, H, dur), open(pf, 'w'), indent=1)
    P = mine.words(json.load(open(pf)), work)
    th = get_theme(theme)
    snd = SFX.write_all(r['assets'])

    # where's the head? sample the matte at a few beats and take the median
    import numpy as np
    boxes = [head_box(*alpha_at(f'{r["assets"]}/cutout.webm', t, W, H)) for t in np.linspace(0.3, max(dur - 0.5, 0.4), 5)]
    hx = float(np.median([b[0] for b in boxes])); htop = float(np.median([b[1] for b in boxes]))
    fs0 = min(H * (0.25 if H > W else 0.42), W * 0.80 / (0.47 * 6))
    top0 = H * (0.125 if H > W * 1.5 else 0.035)           # on 9:16 the giant word stays below the app's top bar
    gy = min(max(htop + H * 0.02, top0 + fs0 * 0.43), H * 0.48)    # giant word centre: top half pokes out above the head
    log(f'head x={hx:.0f} top={htop:.0f} -> giant word centre y={gy:.0f}')

    css, body, js, sounds = [], [], [], []
    css.append(f'''      #cam {{ filter:{th['bg']}; }}
      .giant {{ position:absolute; left:0; width:{W}px; top:0; height:{H}px; display:flex; align-items:center; justify-content:center;
                pointer-events:none; }}
      .giant.front span {{ text-shadow:0 10px 0 rgba(0,0,0,.35), 0 18px 60px rgba(0,0,0,.6); }}
      .giant span {{ display:block; font-family:"Anton", sans-serif; line-height:0.86; text-transform:uppercase; white-space:nowrap;
                     letter-spacing:-0.01em; text-shadow:0 14px 50px rgba(0,0,0,.35); transform-origin:50% 50%; }}
      #push, #shake, #world {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #world {{ transform-origin:{hx:.0f}px {htop + H * 0.1:.0f}px; }}
      #vig {{ background:radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 55%, rgba(0,0,0,.45) 100%); }}''')
    if captions:
        css.append(caption_css(W, H, 0.70 if H > W else 0.80))

    # giant words
    gw, gf = [], []
    for k, b in enumerate(P['beats']):
        word = b['word'] or ' '
        d = round(b['t1'] - b['t0'], 3)
        if d <= 0.04:
            continue
        fs = min(H * (0.25 if H > W else 0.42), W * 0.80 / (0.47 * max(len(word), 2)))
        am, sc = alpha_at(f'{r["assets"]}/cutout.webm', min(b['t0'] + min(d, 1.0) / 2, dur - 0.1), W, H)
        _, top_k, _ = head_box(am, sc)
        top_k = 0.5 * top_k + 0.5 * htop                    # follow the head per beat, damped toward the median
        gy_k = min(max(top_k + H * 0.02, top0 + fs * 0.43), H * 0.48)
        ww = 0.47 * fs * len(word)                          # would the head hide most of the word? then put it in front
        box = am[int((gy_k - fs * 0.36) / sc):int((gy_k + fs * 0.36) / sc), int((W - ww) / 2 / sc):int((W + ww) / 2 / sc)]
        front = box.size and float(box.mean()) > 0.6
        col = th['word'][k % len(th['word'])]
        (gf if front else gw).append(f'<div id="gw{k}" class="clip giant{" front" if front else ""}" data-start="{b["t0"]:.3f}" data-duration="{d}" data-track-index="{11 if front else 2}" '
                  f'style="top:{gy_k - H / 2:.0f}px"><span style="font-size:{fs:.0f}px;color:{col}">{html.escape(word)}</span></div>')
        js.append(f'tl.fromTo("#gw{k} span", {{scale:1.38, opacity:0, filter:"blur(16px)"}}, {{scale:1, opacity:1, filter:"blur(0px)", duration:0.22, ease:"power3.out"}}, {b["t0"]:.3f});')
        js.append(f'tl.to("#gw{k} span", {{scale:1.07, duration:{max(d - 0.22, 0.05):.3f}, ease:"none"}}, {b["t0"] + 0.22:.3f});')
        if k:
            sounds.append((max(b['t0'] - 0.12, 0), snd['whoosh'], 0.5, 0.18))

    # camera: slow push + punch-ins with a short shake
    js.append(f'tl.fromTo("#push", {{scale:1}}, {{scale:1.05, duration:{dur:.3f}, ease:"none", transformOrigin:"{hx:.0f}px {htop + H * 0.1:.0f}px"}}, 0);')
    pts = P['punches']
    for i, p in enumerate(pts):
        nxt = pts[i + 1] if i + 1 < len(pts) else dur
        hold = max(min(1.0, nxt - p - 0.45), 0.25)
        z = 1.16 if i % 2 == 0 else 1.11
        js.append(f'tl.to("#world", {{scale:{z}, duration:0.09, ease:"power3.out"}}, {p:.3f});')
        js.append(f'tl.to("#world", {{scale:1, duration:0.34, ease:"power2.inOut"}}, {p + hold:.3f});')
        amp = W * 0.008
        kf = ','.join(f'{{x:{amp * s[0]:.1f}, y:{amp * s[1]:.1f}, duration:0.034}}' for s in [(1, -0.7), (-0.8, 0.6), (0.6, 0.4), (-0.4, -0.3), (0.2, 0.2), (0, 0)])
        js.append(f'tl.to("#shake", {{keyframes:[{kf}], ease:"none"}}, {p:.3f});')
        sounds.append((max(p - 0.01, 0), snd['punch'], 0.42, 0.42))

    cap_html, cap_js = caption_markup(P['captions'], dur, th['hi'], 20) if captions else ('', [])
    js += cap_js
    body = f'''      <div id="push"><div id="shake"><div id="world" data-layout-allow-overflow data-layout-allow-overlap>
        <video id="cam" class="clip full" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video>
        {chr(10).join('        ' + g for g in gw).strip()}
        <video id="cut" class="clip full" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="10" muted data-layout-allow-occlusion></video>
        {chr(10).join('        ' + g for g in gf).strip()}
      </div></div></div>
      <div id="vig" class="clip full" data-start="0" data-duration="{dur:.3f}" data-track-index="15"></div>
      {cap_html}
      {project.audio_tags(sounds, dur)}'''
    project.write(work, project.page(W, H, dur, '\n'.join(css), body, js), 'reelfx-clean')
    times = [0.5] + [b['t0'] + 0.4 for b in P['beats'][1:4]] + [p + 0.12 for p in pts[1:3]]
    return sorted(t for t in times if t < dur)
