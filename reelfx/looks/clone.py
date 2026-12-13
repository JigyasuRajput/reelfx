"""CLONE look: you, twice (or three times) in the same shot. Film on a fixed camera: one take where you stand and talk,
then takes in other spots saying the other lines (and a few seconds of the empty room). reelfx cuts the clones out of
their takes and drops them into the main one, so the room stays the same and only you multiply.

- opening: it starts zoomed in and punches out while ONLY YOU glitch in (the empty room stays still behind you:
  colour-split ghosts, slices tearing, blinks), with a glitch sound and a camera click when you land
- each clone glitches in the same way (red/cyan split, the body tearing in slices, jitter, two blinks), with a quick
  punch zoom, a glitch sound and a camera click as it lands
- captions in the reelfx style: big bold white words with a thick outline, the spoken word turns red, hero words
  (CAPITALS in the plan) stay red and bigger; one caption at a time, the same look for every speaker
- an end card holds the last frame with your call to action ("Comment EDIT", EDIT in a red box)

Plan (build/plan_clone.json, or --plan FILE), times in seconds of the source video:
{
  "clean":  [0.5, 3.3],                                           # a few seconds of the empty room (for the opening)
  "plate":  [[28.9, 31.5], [31.5, 33.9], [36.8, 39.8]],          # pieces of the main take, in order
  "clones": [{"src": [57.45, 61.9], "at": 2.45, "tail": 1.2},     # where each clone comes from and when it glitches in;
             {"src": [66.95, 70.1], "at": 4.95}],                 #   tail = seconds played back-and-forth at the end
  "lines":  [{"src": [28.9, 31.5], "at": 0,   "text": "Ye reel kisi EDITOR ne edit nahi ki", "lang": "hi"},
             {"src": [57.6, 59.8], "at": 2.6, "text": "Ye reel us SOFTWARE ne edit kiya hai", "lang": "hi"},
             {"src": [67.0, 70.0], "at": 5.0, "text": "Jo ki maine banaya hai, aur koi MAZAAK nahi hai", "lang": "hi"}],
  "intro":  {"glitch": 0.7, "zoom": 1.22},                         # the opening (no "clean": just the zoom)
  "outro":  {"title": "Comment EDIT", "sub": "link DM mein aa jayega", "dur": 1.9}
}"""
import html, json, os, re, subprocess
from .. import project, sfx as SFX
from ..util import log, run, npx_hf, FPS
from ..safezone import cap_box

RED = '#ff2b3d'
SOUNDS = {'glitch': ['glitch'], 'click': ['camera shutter', 'shutter', 'camera'], 'pop': ['pop']}


def _sig(*parts):
    import hashlib
    return hashlib.sha1(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:12]


def _fit(W, H):
    return f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1'


def _video(src, pieces, out, W, H, hold):
    """Pieces of the footage joined into one clip, plus a held last frame."""
    key = out + '.key'; sig = _sig(src, pieces, W, H, hold)
    if os.path.exists(out) and os.path.exists(key) and open(key).read() == sig:
        return out
    fc = [f'[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,{_fit(W, H)}[p{i}]' for i, (a, b) in enumerate(pieces)]
    fc.append(''.join(f'[p{i}]' for i in range(len(pieces))) + f'concat=n={len(pieces)}:v=1:a=0,tpad=stop_mode=clone:stop_duration={hold:.2f}[v]')
    run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-filter_complex', ';'.join(fc), '-map', '[v]', '-an',
         '-c:v', 'libx264', '-crf', '15', '-preset', 'medium', '-pix_fmt', 'yuv420p', out], heavy=True)
    open(key, 'w').write(sig)
    return out


def _cutout(src, c, name, b, A, W, H, hold):
    """A piece of the footage with the person cut out (alpha webm); `tail` plays its last seconds backwards."""
    out = f'{A}/{name}.webm'
    key = out + '.key'; sig = _sig(src, c, W, H, hold)
    if os.path.exists(out) and os.path.exists(key) and open(key).read() == sig:
        return out
    a, z = c['src']; tail = float(c.get('tail', 0))
    cam = f'{b}/{name}_cam.mp4'
    base = f'[0:v]trim={a:.3f}:{z:.3f},setpts=PTS-STARTPTS,{_fit(W, H)}'
    fc = (f'{base},split[f][t];[t]trim={max(z - a - tail, 0):.3f},setpts=PTS-STARTPTS,reverse[r];'
          f'[f][r]concat=n=2:v=1:a=0,tpad=stop_mode=clone:stop_duration={hold:.2f}[v]') if tail > 0 else \
         f'{base},tpad=stop_mode=clone:stop_duration={hold:.2f}[v]'
    run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-filter_complex', fc, '-map', '[v]', '-an',
         '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', cam], heavy=True)
    raw = f'{b}/{name}_raw.webm'
    npx_hf('remove-background', cam, '-o', raw, '--quality', 'best', heavy=True)
    from ..prep import align
    align(cam, raw, out, W, H, f'scale={W}:{H}')        # the matte can drop or repeat frames: pair it back with the picture
    open(key, 'w').write(sig)
    return out


def _words(src, ln, i, b):
    """Word timings for one line (line seconds). Your spelling from `text`, whisper's timing."""
    wav = f'{b}/line{i}.wav'
    a, z = ln['src']
    run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-to', f'{z:.3f}', '-i', src, '-vn', '-ac', '1', '-ar', '16000', wav])
    text = (ln.get('text') or '').split()
    ws = []
    try:
        from ..util import whisper_cli, whisper_model
        run([whisper_cli(), '-m', whisper_model(), '-f', wav, '-l', ln.get('lang', 'auto'), '-ml', '1', '-sow', '-oj',
             '-of', f'{b}/line{i}', '-np'], stdout=subprocess.DEVNULL)
        raw = json.loads(open(f'{b}/line{i}.json', 'rb').read().decode('utf-8', 'replace'))
        ws = [dict(w=s['text'].strip(), t0=s['offsets']['from'] / 1000, t1=s['offsets']['to'] / 1000)
              for s in raw['transcription'] if s['text'].strip()]
    except Exception as e:
        log(f'clone: no word timing for line {i + 1} ({e}); spreading the words evenly')
    if text and len(ws) == len(text):
        return [dict(w=t, t0=w['t0'], t1=w['t1']) for t, w in zip(text, ws)]
    if text:
        t0 = ws[0]['t0'] if ws else 0.05; t1 = ws[-1]['t1'] if ws else z - a - 0.05
        step = (t1 - t0) / len(text)
        return [dict(w=t, t0=t0 + k * step, t1=t0 + (k + 1) * step) for k, t in enumerate(text)]
    return ws


def glitch_in(sel, a, k, end_extra=0.0):
    """GSAP steps that glitch an element in at time a: blinks, red/cyan split, slices tearing, jitter; ~0.42 s."""
    o = round(22 * k)
    split = lambda n: f'drop-shadow({n}px 0 0 rgba(255,30,70,.9)) drop-shadow({-n}px 0 0 rgba(0,235,255,.9))'
    steps = [(0.00, f'opacity:1, x:{o}, filter:"{split(o)}", clipPath:"inset(0% 0% 55% 0%)"'),
             (0.04, 'opacity:0'),
             (0.07, f'opacity:1, x:{-o}, filter:"{split(-o)}", clipPath:"inset(38% 0% 0% 0%)"'),
             (0.11, f'opacity:1, x:{round(o * 0.5)}, filter:"{split(o)}", clipPath:"inset(0% 0% 0% 0%)"'),
             (0.16, 'opacity:0'),
             (0.20, f'opacity:1, x:{-round(o * 0.6)}, filter:"{split(round(o * 0.6))}", clipPath:"inset(12% 0% 30% 0%)"'),
             (0.24, f'opacity:1, x:0, filter:"{split(round(o * 0.4))}", clipPath:"inset(0% 0% 0% 0%)"'),
             (0.30, 'opacity:0'),
             (0.33, f'opacity:1, x:0, filter:"{split(round(o * 0.25))}", clipPath:"inset(0% 0% 0% 0%)"')]
    js = [f'tl.set("{sel}", {{{s}}}, {a + t:.3f});' for t, s in steps]
    js.append(f'tl.to("{sel}", {{filter:"drop-shadow(0px 0 0 rgba(255,30,70,0)) drop-shadow(0px 0 0 rgba(0,235,255,0))", duration:0.25, ease:"power2.out"}}, {a + 0.36:.3f});')
    return js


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
    intro = P.get('intro') or {}
    ig = float(intro.get('glitch', 0.7)) if P.get('clean') else 0
    zoom = float(intro.get('zoom', 1.22))

    _video(src, P['plate'], f'{A}/plate.mp4', W, H, od + 0.5)
    if ig:                                              # the opening: the empty room, with only you glitching in over it
        c0 = P['clean']
        _video(src, [c0], f'{A}/clean.mp4', W, H, max(ig + 0.6 - (c0[1] - c0[0]), 0) + 0.2)
        p0 = P['plate'][0][0]
        _cutout(src, {'src': [p0, p0 + ig + 0.5]}, 'me', b, A, W, H, 0.3)
    for i, c in enumerate(P['clones']):
        live = (c['src'][1] - c['src'][0]) + float(c.get('tail', 0))
        _cutout(src, c, f'clone{i}', b, A, W, H, max(dur - c['at'] - live, 0) + 0.5)
    for i, ln in enumerate(P['lines']):
        a, z = ln['src']
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-to', f'{z:.3f}', '-i', src, '-vn', '-ac', '2', '-ar', '48000',
             '-af', f'afade=t=in:d=0.02,afade=t=out:st={max(z - a - 0.04, 0):.3f}:d=0.04', f'{A}/line{i}.wav'])
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'clone')

    css = f'''      #cam {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; transform-origin:50% 42%; }}
      .lay {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      .cl {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; opacity:0; will-change:filter, transform, opacity, clip-path; }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.8)} text-align:center; z-index:40;
              font-family:"Montserrat", sans-serif; font-weight:900; font-size:{round(84 * k)}px; line-height:1.05; text-transform:uppercase;
              color:#fff; -webkit-text-stroke:{max(7, round(10 * k))}px #000; paint-order:stroke fill; letter-spacing:-0.01em;
              text-shadow:0 {round(7 * k)}px 0 rgba(0,0,0,.55), 0 {round(10 * k)}px {round(26 * k)}px rgba(0,0,0,.5); }}
      .cap .w {{ display:inline-block; margin:0 0.17em; transform-origin:50% 60%; }}
      .cap .w.h {{ color:{RED}; font-size:1.2em; }}
      #outro {{ position:absolute; inset:0; z-index:50; display:flex; flex-direction:column; align-items:center; justify-content:center; opacity:0;
                background:radial-gradient(ellipse at 50% 50%, rgba(0,0,0,.35), rgba(0,0,0,.8)); }}
      #outro .t {{ font-family:"Montserrat", sans-serif; font-weight:900; font-size:{round(124 * k)}px; color:#fff; text-transform:uppercase; line-height:1.12;
                   max-width:{round(W * 0.74)}px;
                   -webkit-text-stroke:{max(6, round(8 * k))}px #000; paint-order:stroke fill; text-align:center; }}
      #outro .t b {{ display:inline-block; color:#fff; background:{RED}; -webkit-text-stroke:0; padding:0.02em 0.22em; border-radius:0.12em; margin-top:0.12em; font-size:1.15em; }}
      #outro .s {{ margin-top:{round(26 * k)}px; font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round(50 * k)}px; color:#fff;
                   -webkit-text-stroke:{max(4, round(6 * k))}px #000; paint-order:stroke fill; }}
      #outro .ar {{ margin-top:{round(22 * k)}px; font-size:{round(96 * k)}px; }}'''
    body, js, sounds = [], [], []
    body.append('      <div id="cam">')
    if ig:
        body.append(f'      <video id="clean" class="clip lay" src="assets/clean.mp4" data-start="0" data-media-start="0" data-duration="{ig + 0.6:.3f}" data-track-index="1" muted></video>')
    body.append(f'      <video id="plate" class="clip lay" src="assets/plate.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="2" muted'
                + (' style="opacity:0"' if ig else '') + '></video>')
    if ig:                                              # only you glitch in; the room stays still
        body.append(f'      <video id="me" class="clip cl" src="assets/me.webm" data-start="0" data-media-start="0" data-duration="{ig + 0.5:.3f}" data-track-index="9" muted data-layout-allow-occlusion></video>')
        js += glitch_in('#me', 0.05, k) + glitch_in('#me', 0.42, k)[:5]
        js += [f'tl.set("#me", {{opacity:1, x:0, clipPath:"inset(0% 0% 0% 0%)", filter:"none"}}, {ig - 0.05:.3f});',
               f'tl.set("#plate", {{opacity:1}}, {ig:.3f});', f'tl.set("#me", {{opacity:0}}, {ig + 0.02:.3f});']
        sounds.append((0.0,) + cue(lib, 'glitch', 0, 0.9, 0.5))
        sounds.append((max(ig - 0.08, 0),) + cue(lib, 'click', 0, 0.6, 0.55))
    js.append(f'tl.fromTo("#cam", {{scale:{zoom}}}, {{scale:1, duration:{max(ig, 0.5) + 0.15:.3f}, ease:"expo.out"}}, 0);')
    for i, c in enumerate(P['clones']):
        a = float(c['at'])
        body.append(f'      <video id="cl{i}" class="clip cl" src="assets/clone{i}.webm" data-start="{a:.3f}" data-media-start="0" '
                    f'data-duration="{dur - a:.3f}" data-track-index="{10 + i}" muted data-layout-allow-occlusion></video>')
        js += glitch_in(f'#cl{i}', a, k)
        js += [f'tl.fromTo("#cam", {{scale:1.08}}, {{scale:1, duration:0.4, ease:"power3.out", immediateRender:false}}, {a:.3f});',
               f'tl.fromTo("#cam", {{x:{round(10 * k)}}}, {{x:0, duration:0.18, ease:"steps(4)", immediateRender:false}}, {a:.3f});']
        sounds.append((max(a - 0.03, 0),) + cue(lib, 'glitch', i + 1, 0.9, 0.5))
        sounds.append((a + 0.3,) + cue(lib, 'click', i + 1, 0.6, 0.55))
    body.append('      </div>')
    for i, ln in enumerate(P['lines']):                 # voices, one clip per line
        d = ln['src'][1] - ln['src'][0]
        body.append(f'      <audio id="vo{i}" class="clip" src="assets/line{i}.wav" data-start="{float(ln["at"]):.3f}" data-duration="{d:.3f}" data-track-index="{30 + i}"></audio>')
    if captions:                                        # white words, the spoken word red; CAPITALS = hero words (red, bigger)
        caps = []
        for i, ln in enumerate(P['lines']):
            ws, at = _words(src, ln, i, b), float(ln['at'])
            groups_, g = [], []
            for w in ws:
                if g and (len(g) >= 3 or sum(len(x['w']) + 1 for x in g) + len(w['w']) > 16 or g[-1]['w'].rstrip()[-1:] in ',.!?'):
                    groups_.append(g); g = []
                g.append(w)
            if g:
                groups_.append(g)
            end_line = at + ln['src'][1] - ln['src'][0]
            caps += [[at + gr[0]['t0'], min(end_line + 0.25, main), gr, at] for gr in groups_]
        caps.sort(key=lambda c: c[0])
        for j in range(len(caps) - 1):                  # one caption at a time
            caps[j][1] = min(max(caps[j][1], caps[j][0] + 0.1), caps[j + 1][0] - 0.05)
        for gi, (t0, t1, gr, at) in enumerate(caps):
            hero = lambda w: len(re.sub(r'[^A-Za-z]', '', w)) > 2 and re.sub(r'[^A-Za-z]', '', w).isupper()
            spans = ''.join(f'<span class="w{" h" if hero(w["w"]) else ""}" id="cw{gi}_{m}">{html.escape(w["w"].strip(",."))}</span>' for m, w in enumerate(gr))
            body.append(f'      <div id="cg{gi}" class="clip cap" data-start="{max(t0 - 0.04, 0):.3f}" data-duration="{max(t1 - t0 + 0.04, 0.1):.3f}" '
                        f'data-track-index="{40 + gi % 2}">{spans}</div>')
            js.append(f'tl.fromTo("#cg{gi}", {{scale:0.8, opacity:0}}, {{scale:1, opacity:1, duration:0.12, ease:"back.out(2.4)"}}, {max(t0 - 0.04, 0):.3f});')
            for m, w in enumerate(gr):
                if hero(w['w']):
                    js.append(f'tl.fromTo("#cw{gi}_{m}", {{scale:1.35}}, {{scale:1, duration:0.2, ease:"back.out(2)", immediateRender:false}}, {at + w["t0"]:.3f});')
                else:                                   # the spoken word turns red, then back to white
                    js += [f'tl.to("#cw{gi}_{m}", {{color:"{RED}", scale:1.08, duration:0.05}}, {at + w["t0"]:.3f});',
                           f'tl.to("#cw{gi}_{m}", {{color:"#ffffff", scale:1, duration:0.1}}, {at + max(w["t1"], w["t0"] + 0.14):.3f});']
    if outro:                                           # the end card: "Comment EDIT", EDIT in a red box
        t = html.escape(outro.get('title', 'Comment EDIT'))
        t = re.sub(r'\b([A-Z]{2,})\b', r'<b>\1</b>', t)
        body.append(f'      <div id="outro" class="clip" data-start="{main:.3f}" data-duration="{od:.3f}" data-track-index="60">'
                    f'<div class="t">{t}</div><div class="s">{html.escape(outro.get("sub", ""))}</div><div class="ar">👇</div></div>')
        js += [f'tl.fromTo("#outro", {{opacity:0}}, {{opacity:1, duration:0.2}}, {main:.3f});',
               f'tl.fromTo("#outro .t", {{scale:1.5, opacity:0}}, {{scale:1, opacity:1, duration:0.32, ease:"back.out(1.8)"}}, {main + 0.04:.3f});',
               f'tl.fromTo("#outro .s", {{y:{round(40 * k)}, opacity:0}}, {{y:0, opacity:1, duration:0.3, ease:"power3.out"}}, {main + 0.28:.3f});',
               f'tl.fromTo("#outro .ar", {{y:-{round(18 * k)}}}, {{y:{round(18 * k)}, duration:0.45, repeat:-1, yoyo:true, ease:"sine.inOut"}}, {main + 0.4:.3f});']
        sounds.append((main + 0.04,) + cue(lib, 'pop', 0, 0.5, 0.45))
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-clone')
    log(f'clone: {len(P["clones"])} clone(s), {len(P["lines"])} line(s), {dur:.1f} s'
        + (f', you glitch in over the empty room' if ig else '') + (f', {od:.1f} s end card' if od else ''))
    times = [0.12, 0.3, ig + 0.2] + [float(c['at']) + d for c in P['clones'] for d in (0.02, 0.09, 0.45)] + \
            [float(ln['at']) + 0.6 for ln in P['lines']] + ([main + 0.8] if od else [])
    return sorted({round(min(max(x, 0.05), dur - 0.05), 2) for x in times})
