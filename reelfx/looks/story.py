"""STORY look: the storytime format, done properly.

- the clip plays in a rounded card floating on a rich colour background (grain + soft light), not full screen
- the card breathes: it pops in, settles with a slight tilt, punches on hero words and re-tilts between sentences
- receipts (screenshots you pass with --proof file.png@seconds) slap onto the card like stickers: tilt, shadow,
  pop sound, then peel away; an optional hand-drawn circle marks the key spot
- captions are big, clean, lowercase, typed word by word on the voice with a blinking cursor bar
- the background colour shifts between chapters (each sentence after a long pause), so a long story has rhythm

Plan (editable): <work>/build/plan_story.json - "palette", "chapters" (t, colour), "proofs" (t0, t1, img, side, tilt),
"punches" (times), "tilts" (t, deg)."""
import colorsys, html, json, os, shutil, subprocess
from .. import project, sfx as SFX, brain
from ..util import log
from ..safezone import cap_box
from .common import clean, groups

PALETTES = {   # (background, accent) per chapter
    'royal': [('#0d1f8f', '#ffd84d'), ('#3b0e8f', '#ffd84d'), ('#0b5b5b', '#ffe08a')],
    'sunset': [('#d4462c', '#fff1c1'), ('#8f1d3b', '#ffd3a0'), ('#2c1a5a', '#ffb36b')],
    'mint': [('#0f6b4f', '#f5ff9e'), ('#0e4d6b', '#c8ff9e'), ('#2c2c6b', '#f5ff9e')],
    'mono': [('#141414', '#f5f5f5'), ('#262626', '#ffd84d'), ('#0f0f0f', '#f5f5f5')],
}


def auto_palette(cam):
    """Pick the palette that contrasts with the footage's dominant hue (warm footage -> cool background)."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '1', '-i', cam, '-frames:v', '1', '-vf', 'scale=1:1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True).stdout
    r, g, b = (raw[:3] if len(raw) >= 3 else b'\x80\x80\x80')
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if s < 0.12:
        return 'royal'
    return 'royal' if (h < 0.17 or h > 0.9) else 'sunset' if 0.45 < h < 0.75 else 'mint' if h < 0.45 else 'royal'


def plan(tl, dur, palette, proofs=None):
    ws = tl['words']
    edl = brain.analyze(ws, dur) if ws else dict(heroes=[])
    S = brain.sentences(ws) if ws else []
    pal = PALETTES[palette]
    chapters, c = [dict(t=0.0, bg=pal[0][0], accent=pal[0][1])], 0
    for k in range(1, len(S)):
        if S[k][0]['t0'] - chapters[-1]['t'] > 5.0:     # a new chapter at a sentence start every ~5 s
            c += 1
            chapters.append(dict(t=round(S[k][0]['t0'] - 0.05, 3), bg=pal[c % len(pal)][0], accent=pal[c % len(pal)][1]))
    tilts = [dict(t=round(s[0]['t0'], 3), deg=(-1.6, 1.2, -0.8, 1.8)[i % 4]) for i, s in enumerate(S)]
    pr = []
    for i, p in enumerate(proofs or []):
        img, _, t = p.partition('@')
        t0 = float(t) if t else round(dur * (0.25 + 0.4 * i), 2)
        pr.append(dict(t0=round(t0, 3), t1=round(min(t0 + 2.6, dur), 3), img=os.path.expanduser(img), side='R' if i % 2 == 0 else 'L',
                       tilt=(3.5, -4, 2.5)[i % 3], circle=None))
    return dict(palette=palette, chapters=chapters, tilts=tilts, punches=[h['t'] for h in edl['heroes']], proofs=pr)


def build(r, replan=False, captions=True, proofs=None, palette=None):
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    pf = f'{b}/plan_story.json'
    if replan or proofs or palette or not os.path.exists(pf):
        json.dump(plan(tl, dur, palette or auto_palette(f'{A}/cam.mp4'), proofs), open(pf, 'w'), indent=1)
    P = json.load(open(pf))
    if 'focus' not in P:
        sx = f'{b}/speaker_x.json'
        P['focus'] = 0.5
        try:
            from ..prep import speaker_x
            from ..util import probe
            keys = speaker_x(r['src'], b, probe(r['src'])) if probe(r['src'])['w'] > probe(r['src'])['h'] else None
            if keys:
                P['focus'] = round(sorted(x for _, x, _ in keys)[len(keys) // 2], 3)
        except Exception:
            pass
        json.dump(P, open(pf, 'w'), indent=1)
    k = W / 1080
    snd = SFX.write_all(A)
    os.makedirs(f'{A}/proof', exist_ok=True)
    # the card keeps the clip's own shape, as big as fits the upper 62% of the frame
    vw, vh = [int(x) for x in subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                                                 '-of', 'csv=p=0', f'{A}/cam.mp4'], capture_output=True, text=True).stdout.strip().split(',')[:2]]
    asp = min(max(vw / vh, 0.56), 0.8)              # a portrait-ish card: wide clips are cropped round the speaker
    cw = min(W * 0.8, H * 0.6 * asp); ch = cw / asp
    cx, cy = (W - cw) / 2, H * 0.08 + (H * 0.6 - ch) / 2
    rad = round(36 * k)
    css = f'''      #bgc {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:{P["chapters"][0]["bg"]}; }}
      #glow {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:radial-gradient(ellipse at 50% 30%, rgba(255,255,255,.16), rgba(255,255,255,0) 60%), radial-gradient(ellipse at 50% 110%, rgba(0,0,0,.35), rgba(0,0,0,0) 60%); }}
      #grain {{ position:absolute; inset:-50%; opacity:0.07; mix-blend-mode:overlay; pointer-events:none;
        background:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); }}
      #card {{ position:absolute; left:{cx:.0f}px; top:{cy:.0f}px; width:{cw:.0f}px; height:{ch:.0f}px; border-radius:{rad}px; overflow:hidden;
               box-shadow:0 {round(30 * k)}px {round(80 * k)}px rgba(0,0,0,.45), 0 0 0 {max(2, round(4 * k))}px rgba(255,255,255,.9); transform-origin:50% 60%; }}
      #cam {{ position:absolute; left:0; top:0; width:100%; height:100%; object-fit:cover; object-position:{P.get("focus", 0.5) * 100:.0f}% 40%; }}
      .proof {{ position:absolute; z-index:20; width:{round(W * 0.58)}px; background:#fff; padding:{round(10 * k)}px; border-radius:{round(10 * k)}px;
                box-shadow:0 {round(20 * k)}px {round(50 * k)}px rgba(0,0,0,.45); }}
      .proof img {{ display:block; width:100%; border-radius:{round(6 * k)}px; }}
      .cap {{ position:absolute; {cap_box(W, H, cy + ch + H * 0.035)} z-index:22; color:#fff;
              font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round(78 * k)}px; line-height:1.08; letter-spacing:-0.02em; text-transform:lowercase; }}
      .cap .w {{ display:none; }}
      .cap .cur {{ display:inline-block; width:{max(4, round(9 * k))}px; height:1.05em; background:#fff; vertical-align:-0.15em; margin-left:0.08em; opacity:0; }}'''
    body = [f'      <div id="bgc" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="1"></div>',
            f'      <div id="glow" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="2"></div>',
            f'      <div id="card" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="3"><video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" '
            f'data-duration="{dur:.3f}" data-track-index="4" data-has-audio="true"></video></div>']
    js = ['tl.fromTo("#card", {scale:0.6, opacity:0, rotation:-6, y:80}, {scale:1, opacity:1, rotation:-1.6, y:0, duration:0.6, ease:"back.out(1.6)"}, 0);']
    sounds = [(0.0, snd['whoosh'], 0.5, 0.3)]
    for c in P['chapters'][1:]:
        js.append(f'tl.to("#bgc", {{backgroundColor:"{c["bg"]}", duration:0.5, ease:"power2.inOut"}}, {c["t"]:.3f});')
        sounds.append((c['t'], snd['whoosh'], 0.5, 0.2))
    for tt in P['tilts'][1:]:
        js.append(f'tl.to("#card", {{rotation:{tt["deg"]}, duration:0.45, ease:"power3.out"}}, {tt["t"]:.3f});')
    for t in P['punches']:
        js += [f'tl.to("#card", {{scale:1.045, duration:0.12, ease:"power2.out"}}, {t:.3f});',
               f'tl.to("#card", {{scale:1, duration:0.5, ease:"power2.inOut"}}, {t + 0.12:.3f});']
    for i, p in enumerate(P['proofs']):
        if not os.path.exists(p['img']):
            log(f'story: proof image not found, skipped: {p["img"]}'); continue
        name = f'proof{i}{os.path.splitext(p["img"])[1]}'
        shutil.copy(p['img'], f'{A}/proof/{name}')
        x = round(W * (0.36 if p['side'] == 'R' else 0.06)); y = round(max(cy - H * 0.075, H * 0.02))
        body.append(f'      <div id="p{i}" class="clip proof" data-start="{p["t0"]:.3f}" data-duration="{p["t1"] - p["t0"]:.3f}" data-track-index="{10 + i % 2}" style="left:{x}px;top:{y}px">'
                    f'<img src="assets/proof/{name}"></div>')
        js += [f'tl.fromTo("#p{i}", {{scale:1.6, opacity:0, rotation:{p["tilt"] * 3}}}, {{scale:1, opacity:1, rotation:{p["tilt"]}, duration:0.32, ease:"back.out(2)"}}, {p["t0"]:.3f});',
               f'tl.to("#card", {{x:{-12 if p["side"] == "R" else 12}, duration:0.15, yoyo:true, repeat:1}}, {p["t0"] + 0.05:.3f});',
               f'tl.to("#p{i}", {{y:-H*0, x:{W if p["side"] == "R" else -W}, rotation:{p["tilt"] * 4}, duration:0.4, ease:"power3.in"}}, {p["t1"] - 0.4:.3f});'.replace('-H*0', '0')]
        sounds.append((p['t0'], snd['pop'], 0.15, 0.45))
    if captions:                                    # typed on the voice, with a cursor after the last word
        gs = groups(tl['words'], max_words=5, max_chars=26)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.35, gs[g_i + 1][0]['t0'] - 0.04) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.6, dur)
            spans = ''.join(f'<span class="w" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())} </span>' for w in g)
            body.append(f'      <div id="c{g_i}" class="clip cap" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{max(t1 - t0, 0.1):.3f}" data-track-index="{24 + g_i % 2}">{spans}<i class="cur"></i></div>')
            js += [f'tl.set("#c{g_i} .cur", {{opacity:1}}, {max(t0 - 0.03, 0):.3f});',
                   f'tl.to("#c{g_i} .cur", {{opacity:0, duration:0.01, repeat:{max(1, int((t1 - t0) / 0.5))}, yoyo:true, repeatDelay:0.25}}, {t0 + 0.1:.3f});']
        js.append('document.querySelectorAll(".cap .w").forEach((w) => tl.set(w, {display:"inline"}, Math.max(+w.dataset.t - 0.02, 0)));')
    body.append(f'      <div id="grain" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="30"></div>')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-story')
    log(f'story: palette {P["palette"]}, {len(P["chapters"])} chapters, {len(P["proofs"])} proofs, {len(P["punches"])} punches')
    times = [0.7] + [p['t0'] + 0.5 for p in P['proofs']] + [c['t'] + 0.6 for c in P['chapters'][1:3]] + [dur * 0.5, dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
