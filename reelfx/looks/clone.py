"""CLONE look: you, twice (or three times) in the same shot. Film on a fixed camera: one take where you stand and talk,
then takes in other spots saying the other lines. reelfx cuts the clones out of their takes and drops them into the
first one, so the room stays the same and only you multiply.

- the background plate is your main take (pieces of it joined, cuts hidden under the flashes)
- each clone appears with a white glow flash: a soft white bloom over the frame, the clone burns white and settles,
  a short hologram flicker, and a shimmer + soft hit sound
- each voice plays on its own line; captions follow the speaker, each speaker in their own colour
- an end card holds the last frame with your call to action ("Comment EDIT")

Plan (build/plan_clone.json, or --plan FILE), times in seconds of the source video:
{
  "plate":  [[28.9, 31.5], [31.5, 33.9], [36.8, 39.8]],          # pieces of the main take, in order
  "clones": [{"src": [57.45, 61.9], "at": 2.45, "tail": 1.1},     # where the clone comes from and when it appears;
             {"src": [66.95, 70.0], "at": 4.95}],                 #   tail = seconds played back-and-forth at the end
  "lines":  [{"who": 0, "src": [28.9, 31.5], "at": 0,    "text": "Ye reel kisi EDITOR ne edit nahi ki"},
             {"who": 1, "src": [57.6, 59.8], "at": 2.6,  "text": "Ye reel us SOFTWARE ne edit kiya hai"},
             {"who": 2, "src": [67.0, 70.0], "at": 5.0,  "text": "Jo ki maine banaya hai, aur koi MAZAAK nahi hai"}],
  "outro":  {"title": "Comment EDIT", "sub": "link DM mein aa jayega", "dur": 1.9},
  "colors": ["#ffffff", "#7fe8ff", "#ffd23b"]                     # caption colour per speaker (0 = you)
}
Words in CAPITALS in a line are its hero words (bigger, in the speaker's colour)."""
import html, json, os, re, subprocess
from .. import project, sfx as SFX
from ..util import log, run, npx_hf, fresh, FPS
from ..safezone import cap_box

SOUNDS = {'appear': ['shimmer', 'sparkle', 'magic'], 'hit': ['cinematic impact', 'impact', 'boom'], 'pop': ['pop']}


def _sig(*parts):
    import hashlib
    return hashlib.sha1(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:12]


def _plate(src, P, A, W, H, hold):
    """The main take: the plan's pieces joined, plus a held last frame for the end card."""
    out = f'{A}/plate.mp4'
    key = f'{A}/plate.key'; sig = _sig(src, P['plate'], W, H, hold)
    if os.path.exists(out) and os.path.exists(key) and open(key).read() == sig:
        return out
    fc, n = [], len(P['plate'])
    for i, (a, b) in enumerate(P['plate']):
        fc.append(f'[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1[p{i}]')
    fc.append(''.join(f'[p{i}]' for i in range(n)) + f'concat=n={n}:v=1:a=0,tpad=stop_mode=clone:stop_duration={hold:.2f}[v]')
    run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-filter_complex', ';'.join(fc), '-map', '[v]', '-an',
         '-c:v', 'libx264', '-crf', '15', '-preset', 'medium', '-pix_fmt', 'yuv420p', out], heavy=True)
    open(key, 'w').write(sig)
    return out


def _clone(src, c, i, b, A, W, H, hold):
    """One clone: its piece of the footage (with an optional back-and-forth tail so it stays on screen), cut out."""
    out = f'{A}/clone{i}.webm'
    key = f'{A}/clone{i}.key'; sig = _sig(src, c, W, H, hold)
    if os.path.exists(out) and os.path.exists(key) and open(key).read() == sig:
        return out
    a, z = c['src']; tail = float(c.get('tail', 0))
    cam = f'{b}/clone{i}_cam.mp4'
    base = f'[0:v]trim={a:.3f}:{z:.3f},setpts=PTS-STARTPTS,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1'
    if tail > 0:                                       # play the last `tail` seconds backwards, so the clone keeps standing there
        fc = (f'{base},split[f][t];[t]trim={max(z - a - tail, 0):.3f},setpts=PTS-STARTPTS,reverse[r];'
              f'[f][r]concat=n=2:v=1:a=0,tpad=stop_mode=clone:stop_duration={hold:.2f}[v]')
    else:
        fc = f'{base},tpad=stop_mode=clone:stop_duration={hold:.2f}[v]'
    run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-filter_complex', fc, '-map', '[v]', '-an',
         '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', cam], heavy=True)
    raw = f'{b}/clone{i}_raw.webm'
    npx_hf('remove-background', cam, '-o', raw, '--quality', 'best', heavy=True)
    from ..prep import align
    align(cam, raw, out, W, H, f'scale={W}:{H}')        # the matte can drop or repeat frames: pair it back with the picture
    open(key, 'w').write(sig)
    return out


def _words(src, ln, i, b):
    """Word timings for one line (source seconds -> line seconds). Your spelling from `text`, whisper's timing."""
    wav = f'{b}/line{i}.wav'
    a, z = ln['src']
    run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-to', f'{z:.3f}', '-i', src, '-vn', '-ac', '1', '-ar', '16000', wav])
    text = (ln.get('text') or '').split()
    ws = []
    try:
        from ..util import whisper_cli, whisper_model
        lang = ln.get('lang', 'auto')
        run([whisper_cli(), '-m', whisper_model(), '-f', wav, '-l', lang, '-ml', '1', '-sow', '-oj', '-of', f'{b}/line{i}', '-np'],
            stdout=subprocess.DEVNULL)
        raw = json.loads(open(f'{b}/line{i}.json', 'rb').read().decode('utf-8', 'replace'))
        ws = [dict(w=s['text'].strip(), t0=s['offsets']['from'] / 1000, t1=s['offsets']['to'] / 1000)
              for s in raw['transcription'] if s['text'].strip()]
    except Exception as e:
        log(f'clone: no word timing for line {i + 1} ({e}); spreading the words evenly')
    d = z - a
    if text and len(ws) == len(text):
        return [dict(w=t, t0=w['t0'], t1=w['t1']) for t, w in zip(text, ws)]
    if text:                                           # spread your words over the spoken span
        t0 = ws[0]['t0'] if ws else 0.05; t1 = ws[-1]['t1'] if ws else d - 0.05
        step = (t1 - t0) / len(text)
        return [dict(w=t, t0=t0 + k * step, t1=t0 + (k + 1) * step) for k, t in enumerate(text)]
    return ws


def build(r, plan_file=None, captions=True):
    src, W, H, work = r['src'], r['W'], r['H'], r['work']
    A, b = f'{work}/assets', f'{work}/build'
    os.makedirs(A, exist_ok=True); os.makedirs(b, exist_ok=True)
    pf = f'{b}/plan_clone.json'
    if plan_file:
        json.dump(json.load(open(plan_file)), open(pf, 'w'), indent=1, ensure_ascii=False)
    if not os.path.exists(pf):
        raise SystemExit('reelfx clone: give --plan plan.json (which parts are you, which are the clones, and the lines); '
                         'see reelfx/looks/clone.py or skills/reelfx-clone/SKILL.md')
    P = json.load(open(pf))
    k = min(W, H) / 1080
    main = sum(b_ - a_ for a_, b_ in P['plate'])
    outro = P.get('outro') or {}
    od = float(outro.get('dur', 0)) if outro else 0
    dur = round(main + od, 3)
    plate = _plate(src, P, A, W, H, od + 0.5)
    clones = []
    for i, c in enumerate(P['clones']):
        live = (c['src'][1] - c['src'][0]) + float(c.get('tail', 0))
        hold = max(dur - c['at'] - live, 0) + 0.5
        clones.append(_clone(src, c, i, b, A, W, H, hold))
    for i, ln in enumerate(P['lines']):
        a, z = ln['src']
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-to', f'{z:.3f}', '-i', src, '-vn', '-ac', '2', '-ar', '48000',
             '-af', 'afade=t=in:d=0.02,afade=t=out:st=' + f'{max(z - a - 0.04, 0):.3f}' + ':d=0.04', f'{A}/line{i}.wav'])
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'clone')
    cols = P.get('colors') or ['#ffffff', '#7fe8ff', '#ffd23b', '#b6ff5c']

    css = f'''      .lay {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      .cl {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; opacity:0; will-change:filter, transform, opacity; }}
      #flash {{ position:absolute; inset:0; background:radial-gradient(circle at var(--fx, 70%) 45%, #ffffff, #ffffffcc 35%, #ffffff00 75%);
                opacity:0; z-index:30; pointer-events:none; mix-blend-mode:screen; }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.8)} text-align:center; z-index:40;
              font-family:"Montserrat", sans-serif; font-weight:900; font-size:{round(66 * k)}px; line-height:1.12; text-transform:uppercase;
              -webkit-text-stroke:{max(5, round(7 * k))}px #000; paint-order:stroke fill; text-shadow:0 {round(6 * k)}px {round(18 * k)}px rgba(0,0,0,.55); }}
      .cap .w {{ display:inline-block; margin:0 0.1em; opacity:.92; }}
      .cap .w.h {{ font-size:1.22em; }}
      #outro {{ position:absolute; inset:0; z-index:50; display:flex; flex-direction:column; align-items:center; justify-content:center; opacity:0;
                background:radial-gradient(ellipse at 50% 55%, rgba(0,0,0,.25), rgba(0,0,0,.72)); }}
      #outro .t {{ font-family:"Anton", sans-serif; font-size:{round(150 * k)}px; color:#fff; letter-spacing:0.01em; line-height:1;
                   text-shadow:0 0 {round(40 * k)}px rgba(255,255,255,.55), 0 {round(10 * k)}px {round(30 * k)}px rgba(0,0,0,.6); }}
      #outro .t b {{ color:{cols[2] if len(cols) > 2 else "#ffd23b"}; font-weight:400; }}
      #outro .s {{ margin-top:{round(22 * k)}px; font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round(52 * k)}px; color:#fff;
                   background:rgba(255,255,255,.14); border:{max(2, round(3 * k))}px solid rgba(255,255,255,.55); border-radius:99px; padding:{round(14 * k)}px {round(34 * k)}px; }}
      #outro .ar {{ margin-top:{round(26 * k)}px; font-size:{round(90 * k)}px; }}'''
    body, js, sounds = [], [], []
    body.append(f'      <video id="plate" class="clip lay" src="assets/plate.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" muted></video>')
    for i, c in enumerate(P['clones']):
        a = float(c['at'])
        body.append(f'      <video id="cl{i}" class="clip cl" src="assets/clone{i}.webm" data-start="{a:.3f}" data-media-start="0" '
                    f'data-duration="{dur - a:.3f}" data-track-index="{10 + i}" muted data-layout-allow-occlusion></video>')
        # the entrance: white flash over the frame, the clone burns white and settles, a short hologram flicker
        fx = '70%' if i % 2 == 0 else '30%'
        js += [f'tl.set("#flash", {{"--fx":"{fx}"}}, {a - 0.06:.3f});',
               f'tl.fromTo("#flash", {{opacity:0}}, {{opacity:0.92, duration:0.07, ease:"none", immediateRender:false}}, {a - 0.06:.3f});',
               f'tl.to("#flash", {{opacity:0, duration:0.45, ease:"power2.out"}}, {a + 0.02:.3f});',
               f'tl.set("#cl{i}", {{opacity:1, filter:"brightness(4) saturate(0) drop-shadow(0 0 {round(40 * k)}px #fff)", scale:1.03}}, {a:.3f});',
               f'tl.to("#cl{i}", {{filter:"brightness(1) saturate(1) drop-shadow(0 0 {round(26 * k)}px rgba(255,255,255,.55))", scale:1, duration:0.55, ease:"power2.out"}}, {a + 0.03:.3f});',
               # two clean blinks (fully off, fully on), like a teleport; never half-transparent (the wall would show through)
               f'tl.set("#cl{i}", {{opacity:0}}, {a + 0.17:.3f});', f'tl.set("#cl{i}", {{opacity:1}}, {a + 0.22:.3f});',
               f'tl.set("#cl{i}", {{opacity:0}}, {a + 0.31:.3f});', f'tl.set("#cl{i}", {{opacity:1}}, {a + 0.34:.3f});',
               f'tl.to("#cl{i}", {{filter:"brightness(1) saturate(1) drop-shadow(0 0 0px rgba(255,255,255,0))", duration:0.9, ease:"power1.out"}}, {a + 0.6:.3f});']
        sounds.append((max(a - 0.25, 0),) + cue(lib, 'appear', i, 1.6, 0.55))
        sounds.append((max(a - 0.02, 0),) + cue(lib, 'hit', i, 1.4, 0.3))
    body.append(f'      <div id="flash" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="20"></div>')
    # voices, one clip per line
    for i, ln in enumerate(P['lines']):
        d = ln['src'][1] - ln['src'][0]
        body.append(f'      <audio id="vo{i}" class="clip" src="assets/line{i}.wav" data-start="{float(ln["at"]):.3f}" data-duration="{d:.3f}" data-track-index="{30 + i}"></audio>')
    # captions: each speaker in their own colour; CAPITAL words are hero words
    if captions:
        caps = []                                      # (start, end, colour, words with line-relative times, line start)
        for i, ln in enumerate(P['lines']):
            ws = _words(src, ln, i, b)
            col = cols[ln.get('who', 0) % len(cols)]
            at = float(ln['at'])
            g = []
            groups_ = []
            for w in ws:
                if g and (len(g) >= 3 or sum(len(x['w']) + 1 for x in g) + len(w['w']) > 18 or g[-1]['w'].rstrip()[-1:] in ',.!?'):
                    groups_.append(g); g = []
                g.append(w)
            if g:
                groups_.append(g)
            end_line = at + ln['src'][1] - ln['src'][0]
            for j, gr in enumerate(groups_):
                caps.append([at + gr[0]['t0'], min(end_line + 0.25, dur), col, gr, at])
        caps.sort(key=lambda c: c[0])
        for j in range(len(caps) - 1):                 # one caption at a time: each ends just before the next starts
            caps[j][1] = min(max(caps[j][1], caps[j][0] + 0.1), caps[j + 1][0] - 0.05)
        for gi, (t0, t1, col, gr, at) in enumerate(caps):
            spans = ''.join(f'<span class="w{" h" if re.sub(r"[^A-Za-z]", "", w["w"]).isupper() and len(re.sub(r"[^A-Za-z]", "", w["w"])) > 2 else ""}" '
                            f'id="cw{gi}_{m}" style="color:{col if re.sub(r"[^A-Za-z]", "", w["w"]).isupper() else "#fff"}">{html.escape(w["w"].strip(",."))}</span>'
                            for m, w in enumerate(gr))
            body.append(f'      <div id="cg{gi}" class="clip cap" data-start="{max(t0 - 0.04, 0):.3f}" data-duration="{max(t1 - t0 + 0.04, 0.1):.3f}" '
                        f'data-track-index="{40 + gi % 2}" style="--c:{col}">{spans}</div>')
            js.append(f'tl.fromTo("#cg{gi}", {{scale:0.85, opacity:0}}, {{scale:1, opacity:1, duration:0.14, ease:"back.out(2)"}}, {max(t0 - 0.04, 0):.3f});')
            for m, w in enumerate(gr):
                js.append(f'tl.to("#cw{gi}_{m}", {{color:"{col}", opacity:1, duration:0.05}}, {at + w["t0"]:.3f});')
    # the end card
    if outro:
        t = html.escape(outro.get('title', 'Comment EDIT'))
        t = re.sub(r'\b([A-Z]{2,})\b', r'<b>\1</b>', t)
        body.append(f'      <div id="outro" class="clip" data-start="{main:.3f}" data-duration="{od:.3f}" data-track-index="60">'
                    f'<div class="t">{t}</div><div class="s">{html.escape(outro.get("sub", ""))}</div><div class="ar">👇</div></div>')
        js += [f'tl.fromTo("#outro", {{opacity:0}}, {{opacity:1, duration:0.25}}, {main:.3f});',
               f'tl.fromTo("#outro .t", {{scale:1.4, opacity:0}}, {{scale:1, opacity:1, duration:0.35, ease:"back.out(1.8)"}}, {main + 0.05:.3f});',
               f'tl.fromTo("#outro .s", {{y:{round(40 * k)}, opacity:0}}, {{y:0, opacity:1, duration:0.3, ease:"power3.out"}}, {main + 0.3:.3f});',
               f'tl.fromTo("#outro .ar", {{y:-{round(20 * k)}}}, {{y:{round(20 * k)}, duration:0.45, repeat:-1, yoyo:true, ease:"sine.inOut"}}, {main + 0.4:.3f});']
        sounds.append((main + 0.05,) + cue(lib, 'pop', 0, 0.5, 0.45))
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-clone')
    log(f'clone: {len(P["clones"])} clone(s), {len(P["lines"])} line(s), {dur:.1f} s' + (f' with a {od:.1f} s end card' if od else ''))
    times = [0.3] + [float(c['at']) + d for c in P['clones'] for d in (0.05, 0.5)] + [float(ln['at']) + 0.6 for ln in P['lines']] + ([main + 0.8] if od else [])
    return sorted({round(min(max(x, 0.05), dur - 0.05), 2) for x in times})
