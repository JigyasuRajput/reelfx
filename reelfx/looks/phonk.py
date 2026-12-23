"""PHONK look: the hard fan-edit style. Crushed, sharpened picture with a heavy vignette, small glowing caps typed on
letter by letter in the middle of the frame, a red flash on every shout, and a smeared vertical blur that snaps into a
slow-motion reaction shot with the punchline and a skull when the beat drops.

- picture: baked once with ffmpeg (contrast, clarity, rosy skin, vignette); follows the speaker, slow push-in, resets on each line
- captions: white caps; key words glow red / green / cyan / yellow, and a word keeps its colour through the whole video
- shouts: the screen goes red and clears, with a punch zoom and a shake
- the beat: muffled and quiet just before the ending, full on the drop. Your own track (reelfx music add FILE, or --music FILE): its
  drop is found and lined up with the ending. Else a plain beat arranged from the bundled CC0 sounds; "none" for no beat
- no cutout needed, so it is a fast template

Plan (editable): <work>/build/plan_phonk.json - "label" (the *narrator line* at the start), "colors" (word -> colour), "hits"
(shouts, output s), "cap_y" (captions: top edge,
fraction of the height; raise it when the chest is in frame), "shots" ([{t0, x, cut}], output s: where to frame the source, 0 left .. 1 right, when two people are in the picture; it glides
from one to the next, or jumps when cut is true; empty = follow the speaker),
"end" (at = moment replayed, output s; speed; hold = freeze after this many source
seconds, null = keep moving; zoom, x, y, dur, text, emoji, text_y), "handle". Delete it or pass --replan to regenerate."""
import html, json, os, re, subprocess
from .. import mine, project, sfx as SFX, brain
from ..util import log, run, probe
from .common import clean, groups, score, STOP

COLORS = {'red': '#ff2340', 'green': '#35ff2e', 'cyan': '#2fe9ff', 'yellow': '#ffe81f'}
ORDER = ['red', 'green', 'cyan', 'yellow']
SWEARS = [(r'^f[*u]+[ck*]*', 'F*CK'), (r'^s[h*]+[it*]+$', 'SH*T'), (r'^b[i*]+tch', 'B*TCH')]
BPM = 130
FILLER = {'bro', 'man', 'dude', 'yo', 'hey', 'dawg', 'dog', 'saying', 'yeah', 'nah'}     # never the glowing word of a line
SOUNDS = {'boom': ['cinematic impact', 'impact', 'boom'], 'riser': ['riser']}


def say(w):
    """A caption word in caps, with swear words masked the way these edits do it."""
    raw = re.sub(r"[^\w\u0900-\u0dff'$%&*+-]", '', w).strip("'")      # (Indic vowel signs are not \w)
    for pat, out in SWEARS:
        m = re.match(pat, raw.lower())
        if m and ('*' in raw or raw.lower().startswith(('fuck', 'shit', 'bitch'))):
            return out + raw[m.end():].replace('*', '').upper()
    return raw.upper()


def plan(tl, dur, words=None, hook=None, punch=None, handle=None):
    ws = [w for w in tl['words'] if say(w['w'])]
    med = sorted(w.get('db', -30) for w in ws)[len(ws) // 2] if ws else -30
    heroes = [clean(w).upper() for w in words] if words else [h['word'].upper() for h in (brain.analyze(ws, dur)['heroes'] if ws else [])
                                                                     if h['word'].lower() not in FILLER]
    colors = {}
    for h in heroes:                                       # your words first, each with its own colour
        colors.setdefault(h, ORDER[len(colors) % 4])
    for g in groups(ws, max_words=4, max_chars=20):        # then one strong word in every caption that has none yet
        if any(say(w['w']) in colors for w in g):
            continue
        best = max(g, key=lambda w: score(w, med))
        if '*' in say(best['w']) or clean(best['w']).lower().replace("'", '') not in STOP | FILLER:
            colors[say(best['w'])] = ORDER[len(colors) % 4]
    hits = []                                              # shouts: clearly louder than the rest, or a swear word
    for w in sorted(ws, key=lambda w: -(w.get('db', med) + (6 if '*' in say(w['w']) else 0))):
        loud = w.get('db', med) - med + (6 if '*' in say(w['w']) else 0)
        if loud > 5 and 1.0 < w['t0'] < dur - 0.3 and all(abs(w['t0'] - h) > 3 for h in hits) and len(hits) < max(1, int(dur / 6)):
            hits.append(round(w['t0'], 3))
    if not hits and ws:                                    # nobody shouts: one flash, on the loudest word that stands out a little
        w = max(ws, key=lambda w: w.get('db', med))
        if w.get('db', med) - med > 3 and 1.0 < w['t0'] < dur - 0.3:
            hits.append(round(w['t0'], 3))
    at = max(hits) if hits else max(dur - 1.2, 0)       # the face is on the shout itself: slow into it, then freeze
    # the punchline: your first word, else the one the clip keeps coming back to, above all near its end
    seen = {}
    for w in ws:
        c = clean(w['w']).lower()
        if len(c) > 2 and '*' not in say(w['w']) and c.replace("'", '') not in STOP | FILLER | {'better', 'come', 'always', 'love'}:
            seen[c] = seen.get(c, 0) + (0.4 + w['t0'] / max(dur, 1)) * (1.5 if w['w'].strip()[:1].isupper() else 1) * max(score(w, med), 1)
    top = heroes[0] if words else max(seen, key=seen.get).upper() if seen else ''
    return dict(label=hook or '', label_t1=2.2, colors=colors, hits=sorted(hits), cap_y=0.68 if tl['H'] > tl['W'] * 1.5 else 0.78, shots=[],
                end=dict(at=round(max(min(at - 0.08, dur - 0.6), 0), 3), speed=0.2 if hits else 0.45, hold=0.2 if hits else None, zoom=1.25, x=None, y=0.6, dur=2.2,
                         text=punch or (clean(top).upper() + '?' if top else ''), emoji='💀', text_y=0.645 if tl['H'] > tl['W'] * 1.5 else 0.6),
                handle=handle or '')


# ---------------------------------------------------------------- picture
GRADE = ("unsharp=13:13:0.6:5:5:0,unsharp=5:5:0.7:3:3:0,eq=saturation=0.84,"
         "curves=master='0/0 0.2/0.07 0.46/0.5 0.7/0.9 1/1',colorbalance=rs=0.02:rm=0.09:gm=-0.03:rh=0.05:gh=-0.01:bh=0.01,"
         "vignette=angle=PI/5")
# the ending only: highlights bloom
BLOOM = "split[x][y];[y]curves=master='0/0 0.6/0 1/0.9',gblur=sigma=38[y2];[x][y2]blend=all_mode=screen:all_opacity=0.8"


def to_src(t, segs):
    """Output seconds -> seconds in the source clip (undo the silence cuts). segs: the timeline's cut map."""
    for a, b, o in segs:
        if t <= o + (b - a):
            return a + max(t - o, 0)
    return segs[-1][1] if segs else t


def lead_in(t, hold, segs):
    """-> (output s to start from, source s to play) so that the picture freezes on source time t. When the silence cut removed the
    moment `hold` before t, it starts from the nearest one that was kept."""
    a = max(t - hold, segs[0][0] if segs else 0)
    for x0, x1, o in segs:
        if a < x0:                                         # removed: from the next part if that still comes before t, else the last one
            if x0 < t - 0.03:
                return round(o + 0.001, 3), round(t - x0 - 0.001, 3)
            break
        if a <= x1:
            return round(o + a - x0, 3), round(t - a, 3)
        last = (o + x1 - x0, t - x1)
    return (round(last[0], 3), round(last[1], 3)) if segs else (round(a, 3), round(t - a, 3))


def aim(E, r, port):
    """Find the frame to freeze on: around the shout, the biggest head that is whole in the picture, framed in the upper part."""
    if E.get('x') is not None:
        return
    from ..prep import mattes, heads
    si, st = probe(r['src']), to_src(E['at'], r['segs'])
    ts = [round(st - 0.3 + q * 0.06, 3) for q in range(17)]
    ts = [t for t in ts if 0.05 < t < si['dur'] - 0.05]
    cw = min(1, si['h'] * r['W'] / r['H'] / si['w']) / E['zoom']; ch = min(1, si['w'] * r['H'] / r['W'] / si['h']) / E['zoom']
    try:
        found = [(t, heads(a)) for t, a in zip(ts, mattes(r['src'], ts, r['build'], si, 'freeze'))]
    except (subprocess.CalledProcessError, ValueError) as e:
        log(f'phonk: could not look for the face ({e}); the ending keeps its default framing')
        return
    best = None
    for q, (t, hs) in enumerate(found):
        for h in hs:                                       # whole in the crop, then holding still (a sharp face, not a smear), then big
            side = min(h[0], 1 - h[0])
            moved = max([min([abs(h[0] - o[0]) for o in found[n][1]] or [0.2]) for n in (q - 1, q + 1) if 0 <= n < len(found)] or [0])
            sc = (side > cw * 0.42) - 3 * max(0, cw * 0.42 - side) - 7 * min(moved, 0.1) + h[2] - abs(t - st - 0.1) * 0.15
            if best is None or sc > best[0]:
                best = (sc, t, h)
    if not best:
        return
    _, t, h = best
    if E.get('hold'):
        E['at'], E['hold'] = lead_in(t, E['hold'], r['segs'])
    E['x'], E['y'] = round(h[0], 3), round(h[1] + ch * (0.5 - (0.1 if port else 0.08)), 3)


def picture(r, P, M):
    """-> assets/phonk.mp4: the graded clip, then the slow-motion reaction. Rebuilt only when something it uses changed."""
    W, H, A, b, src = r['W'], r['H'], r['assets'], r['build'], r['src']
    cam, full, out, key = f'{A}/cam.mp4', f'{b}/cam_full.mp4', f'{A}/phonk.mp4', f'{b}/phonk.key'
    E, shots = P['end'], sorted(P.get('shots') or [], key=lambda s: s['t0'])
    sig = json.dumps([E, shots, GRADE, BLOOM, M, os.path.getmtime(cam), W, H])
    if os.path.exists(out) and os.path.exists(key) and open(key).read() == sig:
        return
    wide = os.path.exists(full) and os.path.exists(f'{b}/matte_geo.txt')     # the source was reframed: the whole frame is still here
    main, inp = '[0:v]', ['-i', cam]
    if wide and shots:
        fi = probe(full); cw = int(fi['h'] * W / H) // 2 * 2
        ex = lambda s: str(int(min(max(s['x'] * fi['w'] - cw / 2, 0), fi['w'] - cw)))
        x = ex(shots[-1])
        for p, q in reversed(list(zip(shots, shots[1:]))):
            here = ex(p) if q.get('cut') else f'{ex(p)}+({ex(q)}-{ex(p)})*(t-{p["t0"]:.3f})/{max(q["t0"] - p["t0"], 0.01):.3f}'
            x = f'if(lt(t,{q["t0"]:.3f}),{here},{x})'
        inp += ['-i', full]
        main = f"[1:v]crop={cw}:{fi['h']}:'{x}':0,scale={W}:{H}:flags=lanczos,"
    si = probe(src)
    z = max(float(E.get('zoom') or 1), 1)
    ch = min(si['h'], si['w'] * H / W) / z; cw = ch * W / H
    st = to_src(E['at'], r['segs'])
    fx = E.get('x')
    if fx is None:
        fx = 0.5
        if wide and os.path.exists(f'{b}/speaker_x.json'):
            fx = min(json.load(open(f'{b}/speaker_x.json'))['shots'], key=lambda q: abs(q[0] - st))[1]
    x0 = min(max(fx * si['w'] - cw / 2, 0), si['w'] - cw); y0 = min(max(E.get('y', 0.4) * si['h'] - ch / 2, 0), si['h'] - ch)
    sp = min(max(float(E.get('speed') or 0.45), 0.2), 1)
    n = len(inp) // 2
    inp += ['-ss', f'{st:.3f}', '-t', f'{min(float(E["hold"]) + 1 / si["fps"] if E.get("hold") else 99, E["dur"] * sp + 0.1):.3f}', '-i', src]
    fc = (f"{main}fps=30,trim=0:{M:.3f},setpts=PTS-STARTPTS,setsar=1,{GRADE},format=yuv420p[m];"
          f"[{n}:v]crop={int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{int(x0)}:{int(y0)},scale={W}:{H}:flags=lanczos,setpts=(PTS-STARTPTS)/{sp},fps=30,"
          f"tpad=stop_mode=clone:stop_duration={E['dur'] + 1:.1f},trim=0:{E['dur']:.3f},setpts=PTS-STARTPTS,setsar=1,{GRADE},format=gbrp,{BLOOM},format=yuv420p[e];"
          f"[m][e]concat=n=2:v=1:a=0[v];[0:a]atrim=0:{M:.3f},afade=t=out:st={max(M - 0.08, 0):.3f}:d=0.08,apad=whole_dur={M + E['dur']:.3f}[a]")
    run(['ffmpeg', '-v', 'error', '-y', *inp, '-filter_complex', fc, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '15',
         '-preset', 'medium', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', out])
    open(key, 'w').write(sig)


# ---------------------------------------------------------------- the beat
def pcm(f, sr=44100, filt=None):
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '2', '-ar', str(sr), *(['-af', filt] if filt else []), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def arrange(total, drop, sr=44100):
    """A plain beat from the bundled CC0 one-shots (nothing synthesised), with a bar line exactly on the drop."""
    import numpy as np
    S = SFX.SOUNDS_DIR
    kick = pcm(f'{S}/punch.mp3', filt='lowpass=f=420,bass=g=6')[:int(0.3 * sr)]
    sub = pcm(f'{S}/sub-drop.mp3', filt='lowpass=f=160')
    peak = int(np.abs(sub).sum(1).argmax()); sub = sub[max(peak - int(0.02 * sr), 0):][:int(0.42 * sr)]
    hat = pcm(f'{S}/soft-click.mp3', filt='highpass=f=3500')[:int(0.06 * sr)]
    clap = pcm(f'{S}/stamp.mp3', filt='highpass=f=500')[:int(0.2 * sr)]
    for x in (kick, sub, hat, clap):
        x /= np.abs(x).max() + 1e-6
        n = min(len(x) // 3, int(0.06 * sr)); x[-n:] *= np.linspace(1, 0, n)[:, None]
    out, step = np.zeros((int(total * sr) + sr, 2), np.float32), 60 / BPM / 4

    def put(x, t, g):
        i = int(t * sr)
        if 0 <= i < len(out) - len(x):
            out[i:i + len(x)] += x * g
    for q in range(-int(drop / step), int((total - drop) / step) + 1):     # sixteenths counted from the drop
        t, s = drop + q * step, q % 16
        if s in (0, 6, 10):
            put(kick, t, 0.8); put(sub, t, 0.9)
        if s in (4, 12):
            put(clap, t, 0.45)
        if s % 2 == 0:
            put(hat, t, 0.2 if s % 4 else 0.12)
    return out[:int(total * sr)]


def find_drop(x, sr, need):
    """Where a track's beat drops: the bass is much louder in the 2 s after than in the 3 s before, with room left to play."""
    import numpy as np
    hop = sr // 20
    p = np.concatenate([[0], np.cumsum((x[:len(x) // hop * hop].mean(1).reshape(-1, hop) ** 2).mean(1))])
    rms = lambda i, j: np.sqrt((p[j] - p[i]) / (j - i)) + 1e-3
    full = rms(0, len(p) - 1)
    best = (0.0, 0.0)
    for i in range(60, len(p) - 1 - max(int(need * 20), 40)):
        after = rms(i, i + 40)
        if after > full * 0.8:                             # (a drop is loud, not just louder than silence)
            best = max(best, (float(after / rms(i - 60, i)), i / 20))
    return best[1]


def bed(b, A, M, total, words, music):
    """-> assets/beat.wav: under the voice, muffled and quiet right before the ending, full from the drop on."""
    import numpy as np, wave
    sr = 44100
    if music:
        low, x = pcm(music, filt='lowpass=f=160'), pcm(music)
        start = int((find_drop(low, sr, total - M) - M) * sr)
        x = x[start:] if start >= 0 else np.concatenate([np.zeros((-start, 2), np.float32), x])
    else:
        x = arrange(total, M)
    n = int(total * sr)
    x = np.pad(x[:n], ((0, max(n - len(x), 0)), (0, 0)))
    tmp = f'{b}/beat_dry.wav'

    def save(y, f):
        w = wave.open(f, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype('<i2').tobytes()); w.close()
    if music:                                              # a finished song: one loudness for every track, measured on the drop
        x = np.clip(x * 0.3 / (np.sqrt((x[int(M * sr):] ** 2).mean()) + 1e-4), -1, 1)
        quiet, talking, drop = 0.28, 0.12, 0.95           # low while they talk, full on the ending
    else:
        x = np.tanh(1.6 * x / (np.abs(x).max() + 1e-6)) * 0.9
        quiet, talking, drop = 0.22, 0.1, 0.85
    save(x, tmp)
    muf = pcm(tmp, filt='lowpass=f=260')[:n]
    muf = np.pad(muf, ((0, n - len(muf)), (0, 0)))
    t = np.arange(n) / sr
    hush = np.clip((t - (M - 1.3)) / 0.25, 0, 1) * (t < M)                  # the held breath before the drop
    talk = np.zeros(n)
    for w in words:
        talk[int(max(w['t0'] - 0.15, 0) * sr):int((w['t1'] + 0.4) * sr)] = 1     # (stays low through short pauses, no pumping)
    k = int(0.08 * sr); c = np.cumsum(np.pad(talk, (k, k), mode='edge')); talk = (c[2 * k:] - c[:-2 * k]) / (2 * k)
    g = np.where(t < M, quiet - (quiet - talking) * talk[:n], drop)
    y = x * (g * (1 - hush))[:, None] + muf * (g * hush * 0.8)[:, None]
    f = int(0.25 * sr); y[-f:] *= np.linspace(1, 0, f)[:, None]
    save(y, f'{A}/beat.wav')


# ---------------------------------------------------------------- build
def build(r, replan=False, captions=True, words=None, hook=None, punch=None, music=None, handle=None):
    W, H, work, A, b = r['W'], r['H'], r['work'], r['assets'], r['build']
    from ..music import resolve
    music = resolve(music)
    tl = json.load(open(f'{b}/timeline.json'))
    M = round(r['dur'], 3)
    pf = f'{b}/plan_phonk.json'
    # the plan's times are for this part of the video with these cuts: another --start/--end or format needs a new plan; the same one
    # keeps what you edited
    tk, ff = f'{b}/src_trim.key', f'{b}/plan_phonk.from'
    this = json.dumps([open(tk).read() if r['src'].endswith('src_trim.mp4') and os.path.exists(tk) else r['src'], r['segs'], W, H])
    moved = os.path.exists(ff) and open(ff).read() != this
    if replan or words or hook or punch or handle or moved or not os.path.exists(pf):
        P = plan(tl, M, words, hook, punch, handle)
        aim(P['end'], r, H > W * 1.5)
        with open(pf, 'w') as fh:
            json.dump(P, fh, indent=1, ensure_ascii=False)
    with open(ff, 'w') as fh:                              # only now: a build stopped before this makes the new plan next time
        fh.write(this)
    P = mine.words(json.load(open(pf)), work)
    E = P['end']
    total = M + E['dur']
    k, port = min(W, H) / 1080, H > W * 1.5
    picture(r, P, M)
    if music != 'none':
        bed(b, A, M, total, tl['words'], music)
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'phonk')

    fs = round((62 if port else 56) * k)
    glow = lambda c: f'color:{c};text-shadow:0 0 {round(5 * k)}px #000b, 0 {round(2 * k)}px {round(3 * k)}px #000d, 0 0 {round(12 * k)}px {c}cc, 0 0 {round(26 * k)}px {c}99, 0 {round(3 * k)}px {round(8 * k)}px #000c;'
    css = f'''      #stage {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #cam {{ transform-origin:50% 38%; }}
      .tx {{ position:absolute; text-align:center; font-family:"Montserrat", sans-serif; font-weight:900; text-transform:uppercase; line-height:1.16;
             letter-spacing:-0.005em; {glow("#ffffff").replace("cc,", "44,").replace("99,", "33,")} }}
      .cap {{ left:{round(W * 0.06)}px; right:{round(W * (0.115 if port else 0.06))}px; top:{round(H * P.get('cap_y', 0.68))}px; font-size:{fs}px; z-index:20; }}
      .wd {{ display:inline-block; white-space:nowrap; margin:0 0.14em; }}
      {" ".join(f".wd.{n} {{ {glow(c)} }}" for n, c in COLORS.items())}
      #label {{ left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * (0.155 if port else 0.07))}px; font-size:{round(50 * k)}px; font-style:italic; z-index:21; {glow("#ff8a1f")} }}
      #handle {{ left:0; right:0; top:{round(H * (0.735 if port else 0.9))}px; font-size:{round(30 * k)}px; font-style:italic; opacity:.75; z-index:21; }}
      #red {{ position:absolute; inset:0; background:#f0001c; opacity:0; z-index:10; }}
      #white {{ position:absolute; inset:0; background:radial-gradient(circle at 60% 35%, #fff, #ffd9d9aa 45%, transparent 80%); opacity:0; z-index:40; mix-blend-mode:screen; }}
      #end {{ left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * E.get('text_y', 0.62))}px; font-size:{round(min(96 * k, W * 0.84 / max(len(E["text"]) * 0.72, 1)))}px; z-index:22; }}
      #end .em {{ display:block; font-size:{round(125 * k)}px; line-height:1; margin-bottom:{round(-6 * k)}px; text-shadow:none; filter:drop-shadow(0 0 {round(26 * k)}px #ffffff88); }}'''
    # typed letter by letter; scripts whose letters join (Hindi, Arabic...) come in word by word
    chars = lambda s: ''.join(f'<span class="c">{html.escape(ch)}</span>' for ch in (s if all(ord(x) < 0x250 for x in s) else [s]))
    body, js, sounds = [], [], []
    body.append('      <svg width="0" height="0" style="position:absolute"><filter id="vb" x="0" y="-20%" width="100%" height="140%" color-interpolation-filters="sRGB">'
                '<feGaussianBlur id="vbg" in="SourceGraphic" stdDeviation="0 0" edgeMode="duplicate"/></filter></svg>')
    body.append('      <div id="stage">')
    body.append(f'      <video id="cam" class="clip full" src="assets/phonk.mp4" data-start="0" data-media-start="0" data-duration="{total:.3f}" data-track-index="1" data-has-audio="true"></video>')
    body.append(f'      <div id="red" class="clip" data-start="0" data-duration="{total:.3f}" data-track-index="5"></div>')
    ws = [w for w in tl['words'] if say(w['w'])]
    # ---- the picture: a slow push-in that starts again on every sentence; red flash, punch and shake on a shout
    lines = [0.0] + [w['t0'] for p, w in zip(ws, ws[1:]) if p['w'].rstrip()[-1:] in '.?!' and w['t0'] - p['t1'] > 0.05]
    cuts = [0.0]
    for t in lines[1:]:
        if t - cuts[-1] > 1.6 and M - t > 0.8:
            cuts.append(t)
    js.append('tl.set("#cam", {scale:1, x:0, y:0}, 0); tl.set("#red, #white", {opacity:0}, 0);')
    for i, t in enumerate(cuts):
        z = cuts[i + 1] if i + 1 < len(cuts) else M
        a = 1.0 if i % 2 == 0 else 1.1
        js.append(f'tl.fromTo("#cam", {{scale:{a}}}, {{scale:{a + 0.07:.2f}, duration:{z - t:.3f}, ease:"none", immediateRender:false}}, {t:.3f});')
    for i, t in enumerate(P['hits']):
        js.append(f'tl.fromTo("#red", {{opacity:0.9}}, {{opacity:0, duration:0.95, ease:"power1.in", immediateRender:false}}, {t:.3f});')
        for j, (dx, dy) in enumerate([(-16, 9), (14, -11), (-9, -7), (7, 6), (-3, 2), (0, 0)]):
            js.append(f'tl.set("#cam", {{x:{round(dx * k)}, y:{round(dy * k)}}}, {t + j * 0.045:.3f});')
        sounds.append((max(t - 0.03, 0),) + cue(lib, 'boom', i, 1.2, 0.4))
    # ---- captions, typed as they are said
    if P.get('label'):
        n = max(len(P['label']), 1)
        body.append(f'      <div id="label" class="clip tx" data-start="0" data-duration="{P["label_t1"]:.3f}" data-track-index="8">{chars("*" + P["label"].upper().strip("*") + "*")}</div>')
        js.append(f'tl.fromTo("#label .c", {{opacity:0}}, {{opacity:1, duration:0.08, stagger:{min(0.04, 0.8 / n):.3f}, ease:"none"}}, 0.08);')
        js.append(f'tl.to("#label", {{opacity:0, duration:0.2}}, {P["label_t1"] - 0.2:.3f});')
    gs = groups(ws, max_words=4, max_chars=20) if captions else []
    for i, g in enumerate(gs):
        t0 = max(g[0]['t0'] - 0.04, 0)
        t1 = min(g[-1]['t1'] + 0.35, gs[i + 1][0]['t0'] - 0.04 if i + 1 < len(gs) else M, M)
        if t1 - t0 < 0.1:
            continue
        spans = []
        for j, w in enumerate(g):
            s = say(w['w']); tail = '?' if w['w'].rstrip().endswith('?') else ''
            spans.append(f'<span class="wd {P["colors"].get(s, "")}" id="c{i}w{j}">{chars(s + tail)}</span>')
            step = min(max(w['t1'] - w['t0'], 0.08) * 0.7 / max(len(s), 1), 0.04)
            js.append(f'tl.fromTo("#c{i}w{j} .c", {{opacity:0}}, {{opacity:1, duration:0.07, stagger:{step:.3f}, ease:"none"}}, {max(w["t0"] - 0.03, t0):.3f});')
        body.append(f'      <div id="c{i}" class="clip tx cap" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{10 + i % 2}">{"".join(spans)}</div>')
        js.append(f'tl.to("#c{i}", {{opacity:0, duration:0.1}}, {t1 - 0.1:.3f});')
    if P.get('handle'):
        body.append(f'      <div id="handle" class="clip tx" data-start="0" data-duration="{total:.3f}" data-track-index="9">{chars(P["handle"])}</div>')
        js.append('tl.fromTo("#handle .c", {opacity:0}, {opacity:1, duration:0.05, stagger:0.09, ease:"none"}, 0.5);')
    # ---- the ending: the frame smears up and down, then snaps sharp on the slow-motion reaction
    if E.get('text'):
        tw = E['text'].upper().split()
        cols, free = [P['colors'].get(clean(w).upper()) for w in tw], ['red', 'cyan', 'yellow', 'green']
        free = [c for c in free if c not in cols] or ['red']       # a word with no colour of its own takes one not used yet
        for i, c in enumerate(cols):
            cols[i] = c or (free.pop(0) if len(free) > 1 else free[0])
        em = f'<span class="em">{E["emoji"]}</span>' if E.get('emoji') else ''
        body.append(f'      <div id="end" class="clip tx" data-start="{M:.3f}" data-duration="{E["dur"]:.3f}" data-track-index="12">{em}'
                    + ''.join(f'<span class="wd {c}">{html.escape(w)}</span>' for w, c in zip(tw, cols)) + '</div>')
        js.append(f'tl.fromTo("#end", {{scale:1}}, {{scale:1.06, duration:{E["dur"]:.3f}, ease:"none"}}, {M:.3f});')
    body.append('      </div>')
    body.append(f'      <div id="white" class="clip" data-start="0" data-duration="{total:.3f}" data-track-index="30"></div>')
    js += [f'tl.set("#stage", {{filter:"none"}}, 0); tl.set("#stage", {{filter:"url(#vb)"}}, {M - 0.1:.3f});',
           f'const vb = {{s:0}}, vbg = document.getElementById("vbg"), setVb = () => vbg.setAttribute("stdDeviation", "0 " + vb.s.toFixed(2));',
           f'tl.fromTo(vb, {{s:0}}, {{s:{round(60 * k)}, duration:0.1, ease:"power2.in", onUpdate:setVb, immediateRender:false}}, {M - 0.1:.3f});',
           f'tl.fromTo(vb, {{s:{round(170 * k)}}}, {{s:0, duration:0.8, ease:"power2.out", onUpdate:setVb, immediateRender:false}}, {M:.3f});',
           f'tl.set("#stage", {{filter:"none"}}, {M + 0.81:.3f});',
           f'tl.fromTo("#cam", {{scale:1.18, y:{round(-120 * k)}}}, {{scale:1.02, y:0, duration:0.7, ease:"power3.out", immediateRender:false}}, {M:.3f});',
           f'tl.to("#cam", {{scale:1.1, duration:{max(E["dur"] - 0.7, 0.2):.3f}, ease:"none"}}, {M + 0.7:.3f});',
           f'tl.fromTo("#white", {{opacity:0.55}}, {{opacity:0, duration:0.7, ease:"power2.out", immediateRender:false}}, {M:.3f});']
    sounds.append((max(M - 0.02, 0),) + cue(lib, 'boom', len(P['hits']), 2.2, 0.8))
    audio = project.audio_tags(sounds, total)
    if music != 'none':
        audio += f'\n      <audio id="beat" class="clip" src="assets/beat.wav" data-start="0" data-duration="{total:.3f}" data-track-index="45" data-volume="1"></audio>'
    body.append('      ' + audio)
    project.write(work, project.page(W, H, total, css, '\n'.join(body), js), 'reelfx-phonk')
    log(f'phonk: {len(gs)} captions, {len(P["hits"])} red flashes, ending "{E["text"]}" at {M:.1f} s, '
        f'beat: {"none" if music == "none" else os.path.basename(music) if music else "bundled sounds (add your own with --music)"}')
    times = [0.6] + [h + d for h in P['hits'][:2] for d in (0.05, 0.5)] + [g[-1]['t0'] + 0.15 for g in gs[1::3]][:4] + [M + 0.1, M + 0.35, M + 1.2]
    return sorted({round(min(max(t, 0.05), total - 0.1), 2) for t in times})
