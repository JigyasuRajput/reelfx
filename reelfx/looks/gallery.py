"""GALLERY look: your own pictures, screenshots or clips stand up in 3D behind you while you talk.

- your room stays as it is; on a few moments your pictures stand up one by one on a curve behind you and turn past
- wide clips (16:9): the camera first pulls back inside your own footage, so there is room around you for the cards; the
  wall above the shot is continued from the top edge of the footage. Vertical clips: the cards stand behind you as you are
- the wall turns one card at a time, on the words you say, then sweeps away and the camera comes back to you
- clean captions, the spoken word lit
- needs the cutout (like Studio). No pictures given: moments from your own video are used

Plan (editable): <work>/build/plan_gallery.json - "walls" (t0, t1, steps = the times the wall turns, first = index of the first
picture), "pull" (how wide the camera goes, 1 = not at all). Delete it or pass --replan to regenerate."""
import html, json, os, shutil, subprocess
from .. import project, sfx as SFX, brain
from ..util import log, probe
from .common import clean, groups
from ..safezone import cap_box

IMG = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif')
VID = ('.mp4', '.mov', '.webm', '.m4v')
SOUNDS = {'whoosh': ['swoosh', 'whoosh'], 'stand': ['paper slide', 'paper flip', 'swoosh'], 'turn': ['camera shutter', 'mouse click', 'click']}
GAP = 24                                               # degrees between two cards on the curve


def files(paths):
    """The user's pictures: files, or folders of them, in order. Anything that isn't a picture or a clip is refused."""
    out = []
    for p in paths or []:
        p = os.path.abspath(os.path.expanduser(p.strip()))
        if os.path.isdir(p):
            out += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith(IMG + VID) and not f.startswith('.')]
        elif os.path.isfile(p) and p.lower().endswith(IMG + VID):
            out.append(p)
        else:
            raise SystemExit(f'reelfx gallery: not a picture or a clip: {p}')
    return out


def collect(paths, r):
    """Copy the pictures into the project, small enough to render fast -> [(rel path, is clip, seconds)]."""
    A, dur = r['assets'], r['dur']
    d = f'{A}/gallery'
    src = files(paths)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    out = []
    for i, f in enumerate(src[:24]):
        if f.lower().endswith(VID):
            o = f'{d}/g{i}.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-t', '8', '-i', f, '-an', '-vf', "scale='min(720,iw)':-2,fps=30", '-c:v', 'libx264',
                            '-crf', '18', '-g', '15', '-pix_fmt', 'yuv420p', o], check=True)
            out.append((f'assets/gallery/g{i}.mp4', True, probe(o)['dur']))
        else:
            o = f'{d}/g{i}.jpg'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-frames:v', '1', '-vf', "scale='min(1100,iw)':-2", '-q:v', '2', o], check=True)
            out.append((f'assets/gallery/g{i}.jpg', False, 0))
    if not out:                                        # none given: moments from the video itself
        for i in range(6):
            o = f'{d}/g{i}.jpg'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{dur * (i + 0.5) / 6:.2f}', '-i', f'{A}/cam.mp4', '-frames:v', '1', '-vf', 'scale=720:-2', '-q:v', '2', o], check=True)
            out.append((f'assets/gallery/g{i}.jpg', False, 0))
    return out


def plan(tl, dur, n, words=None):
    """Where the wall comes up: on your words, else on the strongest lines; ~4.5 s each, with you alone in between."""
    ws = tl['words']
    if words:
        want = {clean(w).upper() for w in words}
        cand = [w['t0'] for w in ws if clean(w['w']).upper() in want]
    else:
        cand = [h['t'] for h in (brain.analyze(ws, dur)['heroes'] if ws else [])]
    walls, i = [], 0
    for t in sorted(cand) or [1.2]:
        a = max(round(t - 0.35, 3), 0.9)
        if walls and a < walls[-1]['t1'] + 2.6:
            continue
        z = min(a + 4.8, dur - 0.3)
        if z - a < 2.6:
            continue
        # the wall turns on word starts, about once a second, after everything is standing
        steps, last = [], a + 1.0
        for w in ws:
            if w['t0'] >= last + 0.75 and w['t0'] < z - 0.8:
                steps.append(round(w['t0'], 3)); last = w['t0']
        walls.append(dict(t0=a, t1=round(z, 3), steps=steps, first=i % max(n, 1)))
        i += len(steps) + 1
    return dict(walls=walls[:max(2, round(dur / 8))], pull=None)


def build(r, wide=None, replan=False, captions=True, words=None, images=None):
    """r: the prepared clip in the output format. wide: the same clip prepared in 16:9 (wide sources on vertical output)."""
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    k = min(W, H) / 1080
    port = H >= W
    pics = collect(images, r)
    pf = f'{b}/plan_gallery.json'
    if replan or words or not os.path.exists(pf):
        json.dump(plan(tl, dur, len(pics), words), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = json.load(open(pf))
    from .fx3d import track
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'gallery')

    def tracked(cut, w, h, name):
        f = f'{b}/{name}.json'
        if not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(cut):
            json.dump(track(cut, w, h, dur), open(f, 'w'))
        return json.load(open(f))
    near = lambda trk, t: min(trk, key=lambda row: abs(row[0] - t))
    trk = tracked(f'{A}/cutout.webm', W, H, 'track_gallery')
    # ---- the world the camera moves in: the wide shot (px of its own), or the clip itself when there is nothing wider
    if wide:
        w0, h0 = wide['W'], wide['H']
        for n_, o in (('cam.mp4', 'wide.mp4'), ('cutout.webm', 'wide_cut.webm')):
            if not os.path.exists(f'{A}/{o}') or os.path.getmtime(f'{A}/{o}') < os.path.getmtime(f'{wide["assets"]}/{n_}'):
                shutil.copy(f'{wide["assets"]}/{n_}', f'{A}/{o}')
        wtrk = tracked(f'{A}/wide_cut.webm', w0, h0, 'track_gallery_wide')
        S = H / h0                                     # the scale at which the wide shot matches the normal one
        base, cut = 'wide', 'wide_cut'
    else:
        w0, h0, wtrk, S, base, cut = W, H, trk, 1.0, 'cam', 'cutout'
    pull = P.get('pull') or (0.6 if wide else 1.0)

    def at(t, back):
        """(x, y, scale) of the world at time t: lined up with the normal shot, or pulled back with you low in the middle."""
        hw, hn = near(wtrk, t), near(trk, t)
        if not back:
            return hn[1] - hw[1] * S, hn[2] - hw[2] * S if wide else 0, S
        s = max(S * pull, W / w0)
        x = min(0, max(W - w0 * s, W / 2 - hw[1] * s)) if wide else 0
        return x, H - h0 * s, s

    css = [f'''      .view {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; opacity:0; }}
      .world {{ position:absolute; left:0; top:0; width:{w0}px; height:{h0}px; transform-origin:0 0; will-change:transform; }}
      .world video {{ position:absolute; left:0; top:0; width:{w0}px; height:{h0}px; }}
      .up {{ position:absolute; left:0; bottom:{h0 - round(h0 * 0.05)}px; width:{w0}px; height:{round(H * 1.2)}px; object-fit:fill;
             -webkit-mask-image:linear-gradient(0deg, transparent 0, #000 {round(h0 * 0.045)}px); }}
      .soft {{ position:absolute; inset:0; background:radial-gradient(ellipse at 50% 42%, rgba(0,0,0,.02) 20%, rgba(0,0,0,.34) 100%); opacity:0; }}
      .deck {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; perspective:{round(1500 * k)}px; }}
      .ring {{ position:absolute; left:50%; width:0; height:0; transform-style:preserve-3d; }}
      .slot {{ position:absolute; left:0; top:0; width:0; height:0; transform-style:preserve-3d; }}
      .pic {{ position:absolute; border-radius:{round(16 * k)}px; overflow:hidden; background:#111; transform-origin:50% 100%; backface-visibility:hidden;
              box-shadow:0 {round(46 * k)}px {round(90 * k)}px rgba(0,0,0,.5), 0 {round(8 * k)}px {round(22 * k)}px rgba(0,0,0,.35); }}
      .pic img, .pic video {{ position:absolute; left:0; top:0; width:100%; height:100%; object-fit:cover; }}
      .pic i {{ position:absolute; inset:0; background:linear-gradient(115deg, rgba(255,255,255,.28), rgba(255,255,255,0) 32%); box-shadow:inset 0 0 0 {max(2, round(3 * k))}px rgba(255,255,255,.28); border-radius:inherit; }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.82)} text-align:center; z-index:50; font-family:"Montserrat", sans-serif; font-weight:800;
              font-size:{round((62 if port else 52) * k)}px; line-height:1.12; color:rgba(255,255,255,.5); text-shadow:0 {round(3 * k)}px {round(18 * k)}px rgba(0,0,0,.7); }}
      .cap .w {{ display:inline-block; margin:0 0.12em; }}
      #cam {{ transform-origin:50% 40%; }}''']
    body, js, sounds = [], [], []
    body.append(f'      <video id="cam" class="clip full" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video>')
    # between the walls the shot pushes in slowly, so it never sits still
    edges = [0.0] + [w['t1'] for w in P['walls']]
    for i, e in enumerate(edges):
        nxt = P['walls'][i]['t0'] if i < len(P['walls']) else dur
        if nxt - e > 0.6:
            js.append(f'tl.fromTo("#cam", {{scale:1}}, {{scale:1.05, duration:{nxt - e:.3f}, ease:"none", immediateRender:false}}, {e:.3f});')
            js.append(f'tl.set("#cam", {{scale:1}}, {nxt:.3f});')
    if wide:                                           # the wall above a wide shot: its top rows, stretched up and softened
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{dur / 2:.2f}', '-i', f'{A}/wide.mp4', '-frames:v', '1',
                        '-vf', f'crop=iw:10:0:2,scale=96:4,scale={w0 // 2}:64:flags=bicubic,gblur=8', '-q:v', '2', f'{A}/up.jpg'], check=True)

    for i, w in enumerate(P['walls']):
        a, z = w['t0'], w['t1']
        d = z - a
        x0, y0, s0 = at(a, False); x1, y1, s1 = at((a + z) / 2, True); x2, y2, s2 = at(z, False)
        s0 *= 1.0 if wide else 1.0
        head = near(wtrk, (a + z) / 2)
        top = y1 + head[2] * s1                         # where the top of your head is once the camera is back
        ch = round(min(H * 0.31, W * 0.56) if port else H * 0.56); cw = round(ch * 0.8)
        cy = min(max(top - ch * 0.06, H * 0.3), H * 0.45) if port else H * 0.42
        R = cw * 1.12 / (2 * 0.2126)                    # tan(12 deg): neighbours almost touch, with a small gap
        zc = R - 220 * k
        # the rows: the main one around your head; with wall to spare above it, a second one that turns the other way
        rows = [(cy, 1, 0.0)] + ([(cy - ch * 1.1, -1, 0.5)] if port and len(pics) > 3 and cy - ch * 1.1 > -ch * 0.2 else [])
        n = len(w['steps']) + 7                         # enough cards for the turns, plus the ones in view on each side
        rings = ''
        for q, (ry, way, half) in enumerate(rows):
            slots = ''
            for j in range(n):
                f, clip, ln = pics[(w['first'] + j - 3 + q * (len(pics) // 2)) % len(pics)]
                off = way * (j - 3 + half) * GAP
                media = (f'<video id="v{i}_{q}_{j}" class="clip" src="{f}" muted playsinline data-start="{a:.3f}" data-media-start="0" data-duration="{min(d, ln - 0.05):.3f}" data-track-index="{30 + (q * 9 + j) % 18}"></video>'
                         if clip else f'<img src="{f}">')
                slots += (f'<div class="slot" style="transform:rotateY({off}deg) translateZ({-R:.0f}px)"><div class="pic" id="p{i}_{q}_{j}" '
                          f'style="left:{-cw // 2}px;top:{-ch // 2}px;width:{cw}px;height:{ch}px">{media}<i></i></div></div>')
                if j < 7:                                # they stand up one after the other, the middle one first
                    t = a + 0.28 + abs(j - 3) * 0.07 + q * 0.14
                    js.append(f'tl.fromTo("#p{i}_{q}_{j}", {{rotationX:-74, y:{round(ch * 0.2)}}}, {{rotationX:0, y:0, duration:0.62, ease:"back.out(1.5)"}}, {t:.3f});')
                    js.append(f'tl.fromTo("#p{i}_{q}_{j}", {{opacity:0}}, {{opacity:1, duration:0.16, ease:"power1.in"}}, {t + 0.06:.3f});')
            rings += f'<div class="ring" id="ring{i}_{q}" style="top:{ry:.0f}px">{slots}</div>'
        up = f'<img id="up{i}" data-shot="cam" class="up" src="assets/up.jpg">' if wide else ''
        vid = lambda q, name, tr, extra='': (f'<video id="{q}{i}" data-shot="cam" class="clip" src="assets/{name}.{"webm" if "cut" in name else "mp4"}" muted playsinline data-start="{a:.3f}" '
                                             f'data-media-start="{a:.3f}" data-duration="{d:.3f}" data-track-index="{tr}" {extra}></video>')
        body.append(f'      <div id="view{i}" class="view" style="z-index:10"><div class="world" id="bg{i}">{vid("wb", base, 2)}{up}</div><div class="soft" id="sh{i}"></div>'
                    f'<div class="deck">{rings}</div>'
                    f'<div class="world" id="fg{i}">{vid("wc", cut, 3, "data-layout-allow-occlusion")}</div></div>')
        js.append(f'tl.set("#view{i}", {{opacity:1}}, {a:.3f}); tl.set("#view{i}", {{opacity:0}}, {z:.3f});')
        go, back = 0.75, 0.5
        for q in ('bg', 'fg'):
            js.append(f'tl.fromTo("#{q}{i}", {{x:{x0:.1f}, y:{y0:.1f}, scale:{s0:.4f}}}, {{x:{x1:.1f}, y:{y1:.1f}, scale:{s1:.4f}, duration:{go}, ease:"power3.inOut"}}, {a:.3f});')
            js.append(f'tl.to("#{q}{i}", {{x:{x2:.1f}, y:{y2:.1f}, scale:{s2:.4f}, duration:{back}, ease:"power3.inOut"}}, {z - back:.3f});')
        # your room goes slightly out of focus behind the cards
        js.append(f'tl.fromTo("#bg{i}", {{filter:"blur(0px)"}}, {{filter:"blur({round(7 * k)}px)", duration:0.5, ease:"power2.out"}}, {a + 0.15:.3f}); tl.to("#bg{i}", {{filter:"blur(0px)", duration:0.35}}, {z - 0.4:.3f});')
        js.append(f'tl.fromTo("#sh{i}", {{opacity:0}}, {{opacity:1, duration:0.5}}, {a + 0.15:.3f}); tl.to("#sh{i}", {{opacity:0, duration:0.35}}, {z - 0.4:.3f});')
        # the turns: one card per step, each landing on a word, with a slow drift between them
        for q, (ry, way, half) in enumerate(rows):
            ring = f'#ring{i}_{q}'
            ang, t = way * GAP * 0.35, a + 0.3
            js.append(f'tl.set("{ring}", {{z:{zc:.0f}, rotationY:{ang:.1f}}}, 0);')
            for m, st in enumerate(w['steps'] + [z - 0.55]):
                ang -= way * GAP * 0.16
                js.append(f'tl.to("{ring}", {{rotationY:{ang:.1f}, duration:{max(st - 0.12 - t, 0.1):.3f}, ease:"none"}}, {t:.3f});')
                if m < len(w['steps']):
                    ang -= way * GAP * 0.84
                    js.append(f'tl.to("{ring}", {{rotationY:{ang:.1f}, duration:0.42, ease:"power3.inOut"}}, {st - 0.12:.3f});')
                    if not q:
                        sounds.append((st,) + cue(lib, 'turn', m, 0.4, 0.22))
                    t = st + 0.3
            # and away: the whole wall sweeps past as the camera comes back
            js.append(f'tl.to("{ring}", {{rotationY:{ang - way * 75:.1f}, z:{zc + 500 * k:.0f}, duration:0.5, ease:"power3.in"}}, {z - 0.5:.3f});')
        sounds.append((max(a - 0.02, 0),) + cue(lib, 'whoosh', i, 0.9, 0.34))
        sounds.append((a + 0.42,) + cue(lib, 'stand', i, 0.7, 0.3))
        sounds.append((z - 0.45,) + cue(lib, 'whoosh', i + 1, 0.8, 0.3))

    if captions:
        gs = groups(tl['words'], max_words=4, max_chars=22)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.04) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.6, dur)
            spans = ''.join(f'<span class="w" id="c{g_i}w{j}">{html.escape(w["w"].strip())}</span>' for j, w in enumerate(g))
            body.append(f'      <div id="c{g_i}" class="clip cap" data-start="{max(t0 - 0.05, 0):.3f}" data-duration="{max(t1 - t0 + 0.05, 0.1):.3f}" data-track-index="{50 + g_i % 2}">{spans}</div>')
            js.append(f'tl.fromTo("#c{g_i}", {{y:{round(16 * k)}, opacity:0}}, {{y:0, opacity:1, duration:0.16, ease:"power2.out"}}, {max(t0 - 0.05, 0):.3f});')
            for j, w in enumerate(g):
                js.append(f'tl.to("#c{g_i}w{j}", {{color:"#ffffff", duration:0.08}}, {w["t0"]:.3f});')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, '\n'.join(css), '\n'.join(body), js), 'reelfx-gallery')
    log(f'gallery: {len(pics)} pictures, {len(P["walls"])} walls ({", ".join(str(w["t0"]) + "-" + str(w["t1"]) for w in P["walls"])}), camera {"pulls back" if wide else "stays"}')
    times = [t for w in P['walls'][:4] for t in (w['t0'] + 0.4, w['t0'] + 0.75, w['t0'] + 1.5, (w['t0'] + w['t1']) / 2 + 0.4, w['t1'] - 0.2)] + [0.4]
    return sorted({round(min(max(t, 0.05), dur - 0.1), 2) for t in times})
