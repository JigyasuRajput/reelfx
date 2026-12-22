"""HALO look: no subtitles. Every word you say becomes part of the shot: huge behind you, curved round your head, swept across your chest,
flying past the camera. White type and one accent colour, and the frame goes quiet between the hits.

One line of the talk = one move:
    fly      the line slams at the camera word by word, big and tiny mixed, the room out of focus, then rushes past
    behind   the key word stands huge behind you, the words before it small above, the words after it swept across your chest
    arc      a short line curves round your head and follows it
    sweep    a longer line writes itself along a curve over your chest, with a ribbon that loops round you (behind and in front)
    stack    big and tiny words in a tight block beside you, or on your chest when there is no room beside you
    rest     small quiet words, the camera close: room to breathe before the next hit
Sit back from the camera and it becomes the flying camera instead (looks/flight): words pinned in the room, the camera travelling to them.
The camera changes size on every line. Needs the cutout. No AI: the moves come from the words, the pauses and the room round you.

Plan (editable): <work>/build/plan_halo.json - "accent", "lines": [{t0, t1, move, hero: index of its key word or null, words: [{t, w}],
tiles: true = your face splits into tiles for a moment}]. Delete it or pass --replan to regenerate."""
import html, json, math, os, random, re, subprocess
from .. import project, sfx as SFX, brain
from ..util import log
from .common import STOP as ENGLISH, clean, score

ACCENTS = {'ember': ('#ff5a1f', '#ff8f3d'), 'volt': ('#b7f000', '#f0ff5c'), 'ice': ('#2ea8ff', '#8fe9ff'), 'rose': ('#ff2f6d', '#ff9fb4')}
SOUNDS = {'whoosh': ['swoosh', 'whoosh'], 'hit': ['cinematic impact', 'impact', 'boom']}
STOP = ENGLISH | set('hai hain ho hota hona tha thi the ka ki ke ko se mein me par pe aur ya na nahi toh to bhi hi kya koi kuch bas ek ye yeh wo woh is us tum tumhare tumhara aap apna mera meri karo karna karni wala wale be whenever something anything everything someone anyone maybe quite pretty around'.split())
TIGHT = 0.56                                               # Montserrat 800, lowercase, tight: about this many em a letter


def lines_of(ws):
    """The talk in lines: up to 7 words, ending on punctuation or a pause."""
    out = []
    for S in brain.sentences(ws) if ws else []:
        cur = []
        for i, w in enumerate(S):
            cur.append(w); nxt = S[i + 1] if i + 1 < len(S) else None
            stop = w['w'].rstrip()[-1:] in ',.?!;:' or (nxt and nxt['t0'] - w['t1'] > 0.35)
            if nxt is None or (stop and len(cur) >= 2) or len(cur) >= 7 or (len(cur) >= 5 and len(S) - i - 1 in (3, 4) and clean(nxt['w']).lower() in STOP):
                out.append(cur); cur = []
    k = 0
    while k + 1 < len(out):                                # a lone word joins its neighbour
        if len(out[k]) == 1 and len(out[k + 1]) < 7 and out[k + 1][0]['t0'] - out[k][-1]['t1'] < 0.6:
            out[k:k + 2] = [out[k] + out[k + 1]]
        else:
            k += 1
    return out


def plan(ws, dur, want=None):
    med = sorted(w.get('db', -30) for w in ws)[len(ws) // 2] if ws else -30
    want = {clean(w).lower() for w in want or []}; L = lines_of(ws); out, since, was, arcs = [], 9, None, 0
    for n, g in enumerate(L):
        cand = [(score(w, med) + (50 if clean(w['w']).lower() in want else 0), i) for i, w in enumerate(g) if 3 <= len(clean(w['w'])) <= 11 and clean(w['w']).lower() not in STOP]
        hero = max(cand)[1] if cand else None; chars = sum(len(clean(w['w'])) + 1 for w in g); asked = hero is not None and clean(g[hero]['w']).lower() in want
        end = L[n + 1][0]['t0'] if n + 1 < len(L) else dur; span = end - g[0]['t0']
        if n == 0:
            move = 'fly'
        elif hero is not None and (asked or since >= 2) and was != 'behind' and span > 0.9:
            move = 'behind'
        elif chars <= 24 and was != 'arc':
            move = 'arc'
        elif span > 1.1 and was != 'sweep' and len(g) >= 4:
            move = 'sweep'
        else:
            move = next(m for m in ('stack', 'rest', 'arc') if m != was and (m != 'arc' or chars <= 24))
        if move in ('arc', 'stack') and arcs % 4 == 3:
            move = 'rest' if was != 'rest' else move
        arcs += move != 'behind'; since = 0 if move == 'behind' else since + 1; was = move
        out.append(dict(t0=round(max(g[0]['t0'] - 0.06, 0), 3), t1=round(min(end - 0.04, g[-1]['t1'] + 0.9, dur), 3), move=move, hero=hero, words=[dict(t=round(w['t0'], 3), w=w['w'].strip()) for w in g]))
    mids = [l for l in out[2:-1] if l['move'] in ('rest', 'arc', 'stack') and l['t1'] - l['t0'] > 0.75]
    if mids:                                               # once, somewhere after the middle
        min(mids, key=lambda l: abs(l['t0'] - dur * 0.6))['tiles'] = True
    return dict(accent='ember', lines=out)


def neck_of(a):
    """The neck in a cut-out (rows x cols, 0..1): the narrow row between the head and the shoulders, 0..1 of the height, or None."""
    import numpy as np
    w = np.convolve((a > 0.5).mean(axis=1), np.ones(9) / 9, mode='same'); h = len(w); best = (0.04, None)
    for y in range(int(h * 0.12), int(h * 0.85)):
        up, down = w[max(0, y - int(h * 0.3)):y].max(), w[y:y + int(h * 0.2)].max(); deep = min(up, down) - w[y]
        if w[y] > 0.04 and deep > best[0]:
            best = (float(deep), y / h)
    return best[1]


def plan_flight(ws, dur, want=None, cuts=()):
    from . import flight
    return flight.plan(ws, dur, want, STOP, cuts)


show = lambda w: re.sub(r'[.,;:]+$', '', w.strip())


def mixed(ws, hero, width, big):
    """Big and tiny words in one block -> [(row, size)]: telling words get a row each, the small ones between them share one."""
    rows = []
    if big < width * 0.14:                                 # a quiet line: two or three even rows, like a note
        n = sum(len(show(w['w'])) + 1 for w in ws); per = max(9, math.ceil(n / (2 if n < 26 else 3)) + 2)
        for w in ws:
            if rows and sum(len(show(x['w'])) + 1 for x in rows[-1]) + len(show(w['w'])) <= per:
                rows[-1].append(w)
            else:
                rows.append([w])
        fs = min([big] + [width / (sum(len(show(w['w'])) + 0.6 for w in q) * TIGHT) for q in rows])
        return [(q, fs) for q in rows]
    for i, w in enumerate(ws):
        small = clean(w['w']).lower() in STOP and i != hero
        if small and rows and rows[-1][1] and sum(len(x['w']) + 1 for x in rows[-1][0]) + len(w['w']) < 16:
            rows[-1][0].append(w)
        else:
            rows.append(([w], small))
    out = []
    for r, small in rows:
        n = sum(len(show(w['w'])) + 0.6 for w in r); fs = min(big * (0.5 if small else 1), width / (n * TIGHT))
        out.append((r, fs))
    return out


def build(r, replan=False, words=None, accent=None):
    import numpy as np
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    with open(f'{b}/timeline.json') as f:
        tl = json.load(f); ws = tl['words']
    pf = f'{b}/plan_halo.json'
    P = {}
    if not replan and not words and os.path.exists(pf):
        with open(pf) as f:
            P = json.load(f)
    C1, C2 = ACCENTS.get(accent or P.get('accent'), ACCENTS['ember']); k = min(W, H) / 1080; port = H >= W; e = html.escape
    from .fx3d import track
    from ..prep import alpha_at
    tf, cut = f'{b}/track_halo.json', f'{A}/cutout.webm'
    if not os.path.exists(tf) or os.path.getmtime(tf) < os.path.getmtime(cut):
        with open(tf, 'w') as f:
            json.dump(track(cut, W, H, dur), f)
    with open(tf) as f:
        trk = json.load(f)
    top_safe, low_safe = H * (0.125 if H / W > 1.6 else 0.05), H * (0.76 if H / W > 1.6 else 0.92)

    # the face, measured on a few frames: from the top of the head to the neck. Words never land between the eyebrows and the chin
    probes = []
    for q in range(6):
        t = dur * (q + 0.5) / 6; al, sc0 = alpha_at(cut, t, W, H); n = neck_of(al); row = min(trk, key=lambda z: abs(z[0] - t))
        if n and n * H > row[2] + H * 0.05:
            up = al[int(row[2] / sc0) + 1:int((row[2] + (n * H - row[2]) * 0.6) / sc0)]; probes.append((n * H - row[2], float((up > 0.5).sum(axis=1).max()) * sc0 if up.size else W * 0.3))
    HH = float(np.median([p[0] for p in probes])) if probes else None; HWID = float(np.median([p[1] for p in probes])) if probes else W * 0.3

    def head(t):
        """-> centre x, centre y, height of the head (hair to neck), neck y"""
        _, cx, top, _, neck = min(trk, key=lambda q: abs(q[0] - t)); hh = HH or min(max(neck - top, H * 0.1), H * 0.42)
        return cx, top + hh * 0.5, hh, top + hh

    # sat back, with wall above the head: the camera has somewhere to go, so it flies. Close up it cannot, and the words do the moving
    tops = sorted(q[2] for q in trk); hair = tops[len(tops) // 2] if tops else 0
    if not P:
        P = plan_flight(ws, dur, words, [m[2] for m in tl.get('segments') or []]) if ws and HH and HH <= H * 0.24 and hair >= H * 0.22 else plan(ws, dur, words)
        with open(pf, 'w') as f:
            json.dump(P, f, indent=1, ensure_ascii=False)
    if P.get('shots'):
        from . import flight
        return flight.build(r, P, lambda t: (head(t)[0], head(t)[1] - head(t)[2] * 0.5, head(t)[3]), accent)
    log('halo: you fill the frame, so the words move instead of the camera (sit 2-3 m back, with wall above you, for the flying camera)')

    def clear(cy, hh, need, low=None):
        """Top of a block `need` high that keeps off the face: on the chest when it fits there, else above the head, else above the eyebrows."""
        chin, brow = cy + hh * 0.62, cy - hh * 0.06; y = max(chin, low or 0)
        if y + need <= low_safe:
            return y
        if low_safe - need >= chin:
            return low_safe - need
        hair = cy - hh * 0.5
        if hair - top_safe >= need * 0.9:                  # empty wall above the head
            return max(top_safe, hair - need + 10 * k)
        return max(top_safe, brow - need) if (brow - top_safe) > (low_safe - chin) else max(chin, low_safe - need)
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'halo')
    css = f'''      @font-face {{ font-family:"Anton"; src:url("assets/fonts/Anton-Regular.ttf"); }}
      #world {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; transform-origin:0 0; will-change:transform; }}
      #world > * {{ position:absolute; }}
      .ln {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; pointer-events:none; }}
      .t {{ font-family:"Montserrat", sans-serif; font-weight:800; letter-spacing:-.055em; color:#fff; white-space:nowrap; }}
      .t span {{ display:inline-block; margin:0 .11em; }}
      .hero {{ position:absolute; left:0; width:{W}px; text-align:center; font-family:"Anton", sans-serif; line-height:1; white-space:nowrap; text-transform:uppercase; }}
      .hero b {{ display:inline-block; font-weight:400; background:linear-gradient(180deg, {C2} 0%, {C1} 62%); -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent; transform-origin:50% 100%; }}
      .sh {{ filter:drop-shadow(0 {round(4 * k)}px {round(14 * k)}px rgba(0,0,0,.5)); }}
      svg.c {{ position:absolute; left:0; top:0; overflow:visible; }} svg.c text {{ font-family:"Montserrat", sans-serif; font-weight:800; letter-spacing:-.045em; fill:#fff; }}
      .rib {{ fill:none; stroke:{C1}; stroke-linecap:round; }}
      .blk {{ position:absolute; display:flex; flex-direction:column; }}
      .tile {{ position:absolute; background-repeat:no-repeat; box-shadow:0 {round(6 * k)}px {round(20 * k)}px rgba(0,0,0,.5); }}'''
    back, front, over, js, snd, times = [], [], [], [], [], []
    word_in = lambda sel, t, d=0.12: js.append(f'tl.fromTo("{sel}", {{opacity:0}}, {{opacity:1, duration:{d}, ease:"power2.out"}}, {t:.3f});')

    def curve(i, tag, d, items, fs, t1, into, hero=None, z=40, follow=False):
        """Words on a curve, each appearing as it is said."""
        sp = ' '.join(f'<tspan id="{tag}{j}" style="opacity:0;fill-opacity:0{";fill:" + C1 if j == hero else ""}">{e(show(w["w"]))}</tspan>' for j, w in enumerate(items))
        into.append(f'      <div id="{tag}" class="clip ln sh" style="z-index:{z}" data-start="{L["t0"]:.3f}" data-duration="{t1 - L["t0"]:.3f}" data-track-index="{60 + z % 7 + (i % 2) * 8}">'
                    f'<svg class="c" id="{tag}s" width="{W}" height="{H}"><path id="{tag}p" d="{d}" fill="none"/><text style="font-size:{fs:.0f}px"><textPath href="#{tag}p" startOffset="50%" text-anchor="middle">{sp}</textPath></text></svg></div>')
        for j, w in enumerate(items):
            js.append(f'tl.fromTo("#{tag}{j}", {{opacity:0, fillOpacity:0}}, {{opacity:1, fillOpacity:1, duration:0.1}}, {max(w["t"] - 0.03, L["t0"]):.3f});')
        js.append(f'tl.fromTo("#{tag}s", {{opacity:1}}, {{opacity:0, duration:0.14}}, {t1 - 0.15:.3f});')

    def ribbon(i, t0, t1, cx, y):
        """A line that loops round you: its far half behind you, its near half in front."""
        rx, ry = W * 0.47, H * 0.075
        for q, (dst, a0, a1) in enumerate(((back, math.pi, 2 * math.pi), (front, 0, math.pi))):
            pts = [(cx + math.cos(a0 + (a1 - a0) * u / 40) * rx, y + math.sin(a0 + (a1 - a0) * u / 40) * ry * (1 + 0.25 * u / 40)) for u in range(41)]
            d = 'M' + ' L'.join(f'{x:.0f},{yy:.0f}' for x, yy in pts); n = rx * 2.2
            dst.append(f'      <svg id="r{i}{q}" class="clip c" style="z-index:{4 if q == 0 else 30};transform-origin:{cx:.0f}px {y:.0f}px" width="{W}" height="{H}" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{80 + q + (i % 2) * 2}">'
                       f'<path id="r{i}{q}p" class="rib" d="{d}" stroke-width="{12 * k:.0f}" stroke-dasharray="{n:.0f}" transform="rotate(-11 {cx:.0f} {y:.0f})"/></svg>')
            js.append(f'tl.fromTo("#r{i}{q}p", {{strokeDashoffset:{n:.0f}}}, {{strokeDashoffset:0, duration:0.42, ease:"{"power2.in" if q == 0 else "power2.out"}"}}, {t0 + 0.05 + q * 0.4:.3f});')
            js.append(f'tl.to("#r{i}{q}p", {{strokeDashoffset:{-n:.0f}, duration:0.3, ease:"power2.in"}}, {max(t1 - 0.62 + q * 0.28, t0 + 0.9):.3f});')

    ZOOM, zi = {'fly': (1.0,), 'behind': (1.0, 1.05), 'arc': (1.16, 1.1), 'sweep': (1.04, 1.0), 'stack': (1.0, 1.12), 'rest': (1.3, 1.24)}, {}
    n_sweep = 0; last_sound = -9
    for i, L in enumerate(P['lines']):
        items, t0, t1, mv = L['words'], L['t0'], L['t1'], L['move']; hero = L.get('hero')
        mid = (t0 + t1) / 2; cx, cy, hh, neck = head(mid); used = zi.get(mv, 0); zi[mv] = used + 1; s = ZOOM.get(mv, (1,))[used % len(ZOOM.get(mv, (1,)))]
        if hh > H * 0.3:                                   # already close to the camera: only a little closer
            s = 1 + (s - 1) * 0.45
        x, y = -(s - 1) * cx, -(s - 1) * cy; d = 0.01 if i == 0 else 0.34
        js.append(f'tl.to("#world", {{scale:{s:.3f}, x:{x:.0f}, y:{y:.0f}, duration:{d}, ease:"power3.out"}}, {max(t0 - 0.05, 0):.3f});')
        if t1 - t0 > 0.9:                                  # and it never stands quite still
            s2 = s + 0.035; js.append(f'tl.to("#world", {{scale:{s2:.3f}, x:{-(s2 - 1) * cx:.0f}, y:{-(s2 - 1) * cy:.0f}, duration:{max(t1 - t0 - 0.4, 0.2):.3f}, ease:"none"}}, {t0 + 0.32:.3f});')
        if mv == 'fly':
            rows = mixed(items, hero, W * 0.86, W * 0.2); hgt = sum(fs * 0.84 for _, fs in rows); y0 = max(top_safe, min(H * 0.42 - hgt / 2, low_safe - hgt)); out = []
            for q, (row, fs) in enumerate(rows):
                out.append(f'<div class="t" style="font-size:{fs:.0f}px;line-height:.84;margin-left:{(q % 3 - 1) * 26 * k:.0f}px">' + ''.join(f'<span id="f{i}w{items.index(w)}"{" style=color:" + C1 if items.index(w) == hero else ""}>{e(show(w["w"]))}</span>' for w in row) + '</div>')
            over.append(f'      <div id="f{i}" class="clip ln sh" style="z-index:50" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{60 + (i % 2) * 8}"><div class="blk" id="f{i}b" style="left:0;width:{W}px;top:{y0:.0f}px;align-items:center;transform-origin:50% 60%">{"".join(out)}</div></div>')
            for j, w in enumerate(items):
                js.append(f'tl.fromTo("#f{i}w{j}", {{opacity:0, scale:2.7, filter:"blur({round(22 * k)}px)"}}, {{opacity:1, scale:1, filter:"blur(0px)", duration:0.24, ease:"power3.out"}}, {max(w["t"] - 0.05, t0):.3f});')
            js.append(f'tl.to("#f{i}b", {{scale:3.4, opacity:0, filter:"blur({round(26 * k)}px)", duration:0.24, ease:"power2.in"}}, {t1 - 0.25:.3f});')
            js += [f'tl.fromTo("#blur", {{filter:"blur({round(15 * k)}px)"}}, {{filter:"blur({round(15 * k)}px)", duration:{max(t1 - t0 - 0.3, 0.1):.3f}}}, {t0:.3f});', f'tl.to("#blur", {{filter:"blur(0px)", duration:0.28, ease:"power2.out"}}, {t1 - 0.28:.3f});']
        elif mv == 'behind' and hero is not None:
            w = items[hero]; txt = show(w['w']).upper(); a = max(w['t'] - 0.06, t0)
            m = None
            for t in (a + 0.1, (a + t1) / 2, t1 - 0.1):
                al, sc = alpha_at(cut, max(min(t, dur - 0.1), 0), W, H); m = al if m is None else np.maximum(m, al)
            best = None
            for f in (1.0, 0.88, 0.76, 0.64):              # as big as it can be and still be read round you
                fs = min(W * 0.92 / (max(len(txt), 2) * 0.47), H * 0.27) * f; st = min(1.5, H * 0.3 / fs); hg = fs * 0.86 * st; tw = min(W, len(txt) * 0.47 * fs); x0, x1 = int((W - tw) / 2 / sc), int((W + tw) / 2 / sc)
                for yt in np.arange(top_safe + 62 * k, max(top_safe + 63 * k, cy + hh * 0.1), H * 0.012):
                    c = m[int(yt / sc):int((yt + hg) / sc), x0:x1]; third = c.mean(axis=0) if c.size else np.ones(3); cov = float(c.mean()) if c.size else 1
                    lost = float((third > 0.8).mean())     # letters that vanish behind you completely
                    if cov < 0.36 and lost < 0.17 and (best is None or (v := (1.6 if cov > 0.07 else 1) * (1 + yt / H) * (1 - cov * 0.5)) > best[0]):      # low enough for you to stand in front of it
                        best = ((1.6 if cov > 0.07 else 1) * (1 + yt / H) * (1 - cov * 0.5), fs, st, float(yt), hg)
                if best:
                    break
            if best:
                _, fs, st, yt, hg = best; dst, z = back, 3
            else:                                          # no room behind you: across your chest instead
                fs = min(W * 0.84 / (max(len(txt), 2) * 0.47), H * 0.16); st = 1.12; hg = fs * 0.86 * st; ab = 60 * k if hero else 0; yt = clear(cy, hh, ab + hg + (H * 0.07 if hero + 1 < len(items) else 0)) + ab; dst, z = front, 35
            L['at'] = 'behind' if best else 'front'
            # Anton's capitals sit in the middle of the line box: 0.86 em tall, 0.07 above and below
            dst.append(f'      <div id="h{i}" class="clip hero{"" if best else " sh"}" style="z-index:{z};top:{yt - fs * 0.07 * st:.0f}px;height:{fs * st:.0f}px;font-size:{fs:.0f}px" data-start="{a:.3f}" data-duration="{t1 - a:.3f}" data-track-index="{70 + i % 2}"><div id="h{i}i" style="transform-origin:50% 0;transform:scaleY({st:.3f})"><b id="h{i}b">{e(txt)}</b></div></div>')
            js += [f'tl.fromTo("#h{i}b", {{scaleY:0.05, opacity:0}}, {{scaleY:1, opacity:1, duration:0.3, ease:"back.out(1.5)"}}, {a:.3f});',
                   f'tl.to("#h{i}b", {{opacity:0, scaleY:1.12, duration:0.14, ease:"power1.in"}}, {t1 - 0.15:.3f});']
            pre, post = items[:hero], items[hero + 1:]
            if pre:                                        # small, spread wide above the big word
                n = sum(len(show(q['w'])) for q in pre); fs2 = min(46 * k, W * 0.8 / (n * TIGHT + len(pre) * 0.6))
                front.append(f'      <div id="p{i}" class="clip ln sh" style="z-index:36" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{72 + i % 2}"><div class="t" style="position:absolute;left:{W * 0.1:.0f}px;width:{W * 0.8:.0f}px;top:{max(yt - fs2 * 1.3, top_safe):.0f}px;font-size:{fs2:.0f}px;line-height:1.1;display:flex;justify-content:{"space-between" if len(pre) > 1 else "center"}">' + ''.join(f'<span id="p{i}w{j}">{e(show(q["w"]))}</span>' for j, q in enumerate(pre)) + '</div></div>')
                for j, q in enumerate(pre):
                    word_in(f'#p{i}w{j}', max(q['t'] - 0.04, t0))
                js.append(f'tl.to("#p{i}", {{opacity:0, duration:0.12}}, {t1 - 0.13:.3f});')
            if post:
                n = sum(len(show(q['w'])) + 0.7 for q in post); chest = max(cy + hh * 0.62, neck + hh * 0.2) + H * 0.07; y1 = yt + hg + 62 * k if not best else chest if chest < low_safe - 30 * k else min(yt + hg - 10 * k, cy - hh * 0.12)
                fs2 = min(W * 0.1, W * 0.86 / (n * 0.55)); curve(i, f'q{i}', f'M{W * 0.05:.0f},{y1:.0f} Q{W * 0.55:.0f},{y1 + H * 0.045:.0f} {W * 0.95:.0f},{y1 - H * 0.06:.0f}', post, fs2, t1, front, z=37)
            if a - last_sound > 3:
                snd.append((a,) + cue(lib, 'hit', i, 0.7, 0.16)); last_sound = a
        elif mv == 'arc':
            n = sum(len(show(q['w'])) + 0.7 for q in items); R = min(max(HWID * 0.5, hh * 0.34) + 30 * k, W * 0.43); up = cy - hh * 0.5 + R - 26 * k; fs = min(96 * k, R * math.pi * 0.8 / (n * 0.58))
            top = cy - (cy - top_safe) / (s + 0.035) + 6 * k   # the bar's edge as it will be once the camera has moved in
            if up - R - fs * 0.95 < top:                   # no air above the head: the arc sits on the hair
                up = top + R + fs * 0.95
            curve(i, f'a{i}', f'M{cx - R:.0f},{up:.0f} A{R:.0f},{R:.0f} 0 0 1 {cx + R:.0f},{up:.0f}', items, fs, t1, front, hero=hero, z=38)
            for q in [q for q in trk if t0 < q[0] < t1]:   # it stays with your head
                js.append(f'tl.to("#a{i}s", {{x:{q[1] - cx:.0f}, y:{(q[2] + hh * 0.5) - cy:.0f}, duration:0.25, ease:"none"}}, {q[0] - 0.125:.3f});')
        elif mv == 'sweep':
            n = sum(len(show(q['w'])) + 0.7 for q in items); fs = min(W * 0.105, W * 1.0 / (n * 0.54)); y1 = clear(cy, hh, H * 0.15, max(neck + hh * 0.35, H * 0.5)) + H * 0.09; f = -1 if n_sweep % 2 else 1; n_sweep += 1
            a, z_ = (y1 + H * 0.03, y1 - H * 0.08) if f > 0 else (y1 - H * 0.07, y1 + H * 0.03)
            curve(i, f's{i}', f'M{W * 0.03:.0f},{a:.0f} C{W * 0.32:.0f},{a + H * 0.05:.0f} {W * 0.62:.0f},{z_ + H * 0.09:.0f} {W * 0.97:.0f},{z_:.0f}', items, fs, t1, front, hero=hero, z=37)
            if n_sweep % 2:
                ribbon(i, t0, t1, cx, y1 + H * 0.02)
                if t0 - last_sound > 2:
                    snd.append((t0,) + cue(lib, 'whoosh', i, 0.7, 0.2)); last_sound = t0
        else:                                              # stack, rest
            quiet = mv == 'rest'; m, sc = alpha_at(cut, min(mid, dur - 0.1), W, H); band = m[int((neck - hh * 0.6) / sc):int((neck + hh * 0.3) / sc)]; free = (band > 0.5).any(axis=0) if band.size else np.ones(4, bool); on = np.where(free)[0]
            lft, rgt = (on[0] * sc, W - (on[-1] + 1) * sc) if len(on) else (W * 0.4, W * 0.4); side = 'l' if lft >= rgt else 'r'; room = max(lft, rgt) - W * 0.06
            wide = room if room > W * 0.24 else W * 0.8; rows = mixed(items, hero, max(wide, W * 0.55) if quiet and room <= W * 0.24 else wide, 72 * k if quiet else W * 0.17); hgt = sum(fs * (0.95 if quiet else 0.86) for _, fs in rows)
            if room > W * 0.24:
                y0 = max(top_safe, cy - hgt / 2); pos = f'{"left" if side == "l" else "right"}:{W * 0.05:.0f}px;top:{y0:.0f}px;align-items:flex-{"start" if side == "l" else "end"}'
            else:
                y0 = clear(cy, hh, hgt, max(neck + hh * 0.2, H * 0.5)); pos = f'left:0;width:{W}px;top:{y0:.0f}px;align-items:center'
            out = ''.join(f'<div class="t" style="font-size:{fs:.0f}px;line-height:{0.95 if quiet else 0.86}">' + ''.join(f'<span id="k{i}w{items.index(w)}"{" style=color:" + C1 if items.index(w) == hero else ""}>{e(show(w["w"]))}</span>' for w in row) + '</div>' for row, fs in rows)
            over.append(f'      <div id="k{i}" class="clip ln sh" style="z-index:45" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{62 + (i % 2) * 8}"><div class="blk" style="{pos}">{out}</div></div>')
            for j, w in enumerate(items):
                word_in(f'#k{i}w{j}', max(w['t'] - 0.04, t0)) if quiet else js.append(f'tl.fromTo("#k{i}w{j}", {{opacity:0, y:{round(46 * k)}, filter:"blur({round(9 * k)}px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:0.2, ease:"power3.out"}}, {max(w["t"] - 0.05, t0):.3f});')
            js.append(f'tl.to("#k{i}", {{opacity:0, duration:0.13}}, {t1 - 0.14:.3f});')
        if L.get('tiles') and t1 - t0 > 0.7:               # your face in tiles, for half a second
            a = round(t0 + 0.12, 3); z = round(min(a + 0.6, t1 - 0.05), 3); still = f'{A}/tiles{i}.jpg'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a + 0.2:.3f}', '-i', f'{A}/cam.mp4', '-frames:v', '1', '-vf', f'scale={W}:{H}', '-q:v', '3', still], check=True)
            hx, hy, h2, _ = head(a + 0.2); g = h2 * 0.36; rnd = random.Random(i); bits = ''
            for q in range(9):
                gx, gy = hx + (q % 3 - 1.5) * g, hy + (q // 3 - 1.45) * g
                bits += f'<div class="tile" id="x{i}t{q}" style="left:{gx:.0f}px;top:{gy:.0f}px;width:{g:.0f}px;height:{g:.0f}px;background-image:url(assets/tiles{i}.jpg);background-size:{W}px {H}px;background-position:{-gx:.0f}px {-gy:.0f}px"></div>'
                for u in range(4):
                    amp = g * (0.42, 0.3, 0.18, 0)[u]; js.append(f'tl.set("#x{i}t{q}", {{x:{rnd.uniform(-amp, amp):.0f}, y:{rnd.uniform(-amp, amp):.0f}, opacity:{1 if u < 3 else 0}}}, {a + u * (z - a - 0.02) / 3:.3f});')
            front.append(f'      <div id="x{i}" class="clip ln" style="z-index:32" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="90">{bits}</div>'); times.append(a + 0.1)
        times.append(max(t0 + 0.1, t1 - 0.3))
    with open(pf, 'w') as f:
        json.dump(P, f, indent=1, ensure_ascii=False)
    vid = f'data-start="0" data-media-start="0" data-duration="{dur:.3f}"'
    body = ['      <div id="blur" class="ln"><div id="world">', f'      <video id="cam" class="clip full" src="assets/cam.mp4" {vid} data-track-index="1" data-has-audio="true" style="z-index:1"></video>', *back,
            f'      <video id="cut" class="clip full" src="assets/cutout.webm" {vid} data-track-index="10" muted data-layout-allow-occlusion style="z-index:10"></video>', *front, '      </div></div>', *over, '      ' + project.audio_tags(snd, dur)]
    # sizes above are estimates: once the font is in, anything wider than the frame is made to fit
    js.append(f'document.fonts.ready.then(() => {{ document.querySelectorAll(".hero").forEach((h) => {{ const b = h.querySelector("b"), w = b.offsetWidth, m = {W * 0.94:.0f}; if (w > m) h.style.fontSize = Math.floor(parseFloat(h.style.fontSize) * m / w) + "px"; }});'
              f' document.querySelectorAll("svg.c text").forEach((t) => {{ const p = t.querySelector("textPath"), l = document.querySelector(p.getAttribute("href")).getTotalLength() * 0.97, w = t.getComputedTextLength(); if (w > l) t.style.fontSize = parseFloat(t.style.fontSize) * l / w + "px"; }}); }});')
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-halo')
    log('halo: ' + ', '.join(l['move'] + (f' {show(l["words"][l["hero"]]["w"]).upper()} ({l.get("at")})' if l['move'] == 'behind' else '') for l in P['lines']))
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
