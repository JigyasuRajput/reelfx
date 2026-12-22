"""HALO, sat back: the flying camera. Words are pinned in the room at different places and depths, and the camera travels to them.

No AI: every line of the talk becomes one shot, picked from what is said and from the free space round the speaker:
    dive      the first line: its words hang at different depths, the camera flies through them and its key word rises behind you
    arc       a short line round your head, the camera close
    side      tall white words beside you, the last one on an orange tile (crossed out when the line says "not", "no", "never")
    hero      the key word huge behind you, small words above it, the rest on a glowing curve across you
    scatter   a list ("the words, the cuts, the camera"): each thing has its own place, the camera flies from one to the next
    timeline  "clips", "footage": moments of your own video drop onto a timeline
    cta       "follow", "comment X": the ask, as big as the frame
    message   "I'll send you...": typed in a message bubble
Plan (editable): <work>/build/plan_halo.json, "shots": [{t0, t1, shot, words: [{t, w}], key: [index, ...], cross, flash}]"""
import json, os, re, shutil, subprocess
from ... import project, sfx as SFX, brain
from ...util import log
from ..common import clean, score

HERE = os.path.dirname(os.path.abspath(__file__))
ACCENTS = {'ember': ('#ffab2b', ['#ffdc5e', '#f8a01f', '#ef8412', '#ffd84f', '#fff08a', '#f59a1c', '#ee7f10'], '#a34d00', '#fff3c4'),
           'volt': ('#c6f135', ['#f0ff7a', '#c6f135', '#93cc12', '#e6ff66', '#fbffb0', '#b2e021', '#8cc40e'], '#4b6b00', '#fbffd6'),
           'ice': ('#5cc4ff', ['#c4ecff', '#5cc4ff', '#2394ea', '#a4e0ff', '#e6f7ff', '#48b2f5', '#1f8be0'], '#0b4a80', '#eefaff'),
           'rose': ('#ff6f9c', ['#ffc4d6', '#ff6f9c', '#ec3f76', '#ffb0c8', '#ffe6ee', '#fb5d8d', '#e53a70'], '#8a1440', '#fff0f5')}
SOUNDS = {'fly': ['zoom-in-swoosh', 'swoosh', 'whoosh'], 'snap': ['shutter-click', 'camera-shutter', 'soft-click'], 'type': ['keyboard-typing', 'keyboard', 'tick'], 'open': ['key-collect', 'shimmer', 'pop']}
NEG = re.compile(r"\b(not|no|never|without|don'?t|isn'?t|nahi|nahin|bina)\b", re.I)
ASK = re.compile(r'\b(follow|comment|subscribe|share|save this|link in)\b', re.I)
SEND = re.compile(r"\b(send|dm|message|bhej\w*)\b", re.I)
FILM = re.compile(r'\b(clips?|footage|timeline|raw video)\b', re.I)


JOIN = {'and', 'but', 'so', 'because', 'then', 'aur', 'lekin', 'toh', 'phir'}
THE = {'the', 'a', 'an', 'your', 'my', 'our'}


def heard(ws):
    """What the most common call to action is misheard as: "comment EDIT" comes out as "comment at it"."""
    out = []
    for w in ws:
        lw = clean(w['w']).lower()
        if out and lw == 'it' and clean(out[-1]['w']).lower() in ('at', 'add', 'ed') and len(out) > 1 and clean(out[-2]['w']).lower() in ('comment', 'type', 'write'):
            out[-1] = dict(out[-1], w='EDIT' + (w['w'].strip()[-1] if w['w'].strip()[-1:] in '.,!?' else ''), t1=w['t1'])
        elif out and re.search(r'\d', out[-1]['w']) and re.fullmatch(r'(hundred|thousand|lakhs?|crores?|millions?|billions?|trillion|k|percent)', lw) and out[-1]['w'].rstrip()[-1:] not in ',;:?!':
            out[-1] = dict(out[-1], w=out[-1]['w'].strip() + ' ' + w['w'].strip(), t1=w['t1'])      # "10 billion" is one thing
        else:
            out.append(dict(w))
    return out


def chunks(ws, cuts=()):
    """The talk in lines of 2 to 9 words: at full stops, at your pauses (cuts: where one was taken out), before "and" or a second
    "not". Whisper often writes no punctuation at all, so the pauses and the words have to be enough. A list stays together."""
    n = len(ws); w_ = [clean(w['w']).lower() for w in ws]; last = [w['w'].rstrip()[-1:] for w in ws]; stop = [0] * n      # how strongly a line ends after word i
    for i in range(n - 1):
        gap = ws[i + 1]['t0'] - ws[i]['t1']; cut = any(ws[i]['t0'] + 0.03 < c <= ws[i + 1]['t0'] + 0.13 for c in cuts)
        stop[i] = 3 if last[i] in '.?!' and last[i] else 2 if cut or gap > 0.3 else 1.5 if last[i] in ',;:' and last[i] else 1 if w_[i + 1] in JOIN or NEG.fullmatch(w_[i + 1] or '') else 0
    for i in range(1, n - 1):
        if w_[i - 1] == 'comment' and w_[i] not in JOIN | THE:      # the ask stands alone
            stop[i] = max(stop[i], 2)
    # "the words the cuts the camera": three things in a row are a list, with or without commas
    lists, i = [], 0
    while i < n - 3:
        if w_[i] in THE:
            q, c = i, 0
            while q < n - 1 and w_[q] in THE and w_[q + 1] not in THE:
                c += 1; q += 2
                if q < n and w_[q] in ('and', 'aur'):
                    q += 1
            if c >= 3:
                lists.append((i, q - 1)); i = q; continue
        i += 1
    for a, b in lists:
        for i in range(a, min(b, n - 1)):
            stop[i] = 0
        if b < n - 1:
            stop[b] = max(stop[b], 2)
    out, cur = [], []
    for i, w in enumerate(ws):
        cur.append(i); inside = any(a <= i < b for a, b in lists); m = len(cur); rest = n - 1 - i
        if i == n - 1 or stop[i] >= 3 or stop[i] >= 2 and m >= 2 or stop[i] >= 1.5 and m >= 3 or stop[i] >= 1 and m >= 3 and rest >= 2 or m >= 9 and not inside:
            out.append(cur); cur = []
    k = 0
    while k + 1 < len(out):                                # a lone word joins the line it is nearest to; short things with commas join up
        a, b = out[k], out[k + 1]; A, B = ' '.join(w_[i] for i in a), ' '.join(w_[i] for i in b)
        listy = last[a[-1]] == ',' and len(b) <= 3 and len(a) <= 4 and not NEG.search(A) and not NEG.search(B)
        lone = (len(a) == 1 or len(b) == 1) and len(a) + len(b) <= 7 and stop[a[-1]] < 3 and ws[b[0]]['t0'] - ws[a[-1]]['t1'] < 0.5
        if listy or lone:
            out[k:k + 2] = [a + b]
        else:
            k += 1
    return [[ws[i] for i in g] for g in out], [[i for i in range(a, b + 1)] for a, b in lists]


def plan(ws, dur, want, STOP, cuts=()):
    ws = heard(ws)
    med = sorted(w.get('db', -30) for w in ws)[len(ws) // 2] if ws else -30; want = {clean(w).lower() for w in want or []}
    word = lambda w: clean(w['w']).lower(); val = lambda w: score(w, med) - (12 if word(w) in STOP else 0) + (60 if word(w) in want else 0) + (7 if re.search(r'\d', w['w']) else 0)
    (L, lists), base = chunks(ws, cuts), 0
    out, used, flash = [], {'message': 0, 'timeline': 0}, 0.0
    for n, g in enumerate(L):
        text = ' '.join(w['w'].strip() for w in g); chars = sum(len(clean(w['w'])) + 1 for w in g); end = L[n + 1][0]['t0'] if n + 1 < len(L) else dur
        tell = [i for i, w in enumerate(g) if word(w) not in STOP and len(clean(w['w'])) > 2]; best = max(range(len(g)), key=lambda i: val(g[i]) + i * 0.6)
        mine = next((q for q in lists if base <= q[0] < base + len(g)), None); here = base; base += len(g)
        items = []                                         # a list: the telling word before every comma
        a = 0
        for i, w in enumerate(g):
            if w['w'].rstrip()[-1:] in ',.!?' or i == len(g) - 1:
                c = [q for q in range(a, i + 1) if q in tell]
                if c:
                    items.append(max(c, key=lambda q: (val(g[q]), q)))
                a = i + 1
        if mine:
            items = [q - here for q in mine if q - here < len(g) and word(g[q - here]) not in THE | JOIN]
        neg, prev = bool(NEG.search(text)), out[-1]['shot'] if out else None; key, cross = [best], False; span = end - g[0]['t0']
        if n == 0 and len(g) >= 3:
            shot = 'dive'; key = [max(tell or [best], key=lambda i: (i >= len(g) - 2, i))]
        elif (mine or len(items) >= 3) and len(items) >= 2 and len(g) >= 4 and (mine or text.count(',') >= 1) and all(len(clean(g[i]['w'])) <= 11 for i in items) and span > 1.2:
            shot, key = 'scatter', items[:3]
        elif ASK.search(text) and span > 0.8:
            m = next((i for i, w in enumerate(g) if word(w) in ('comment', 'write', 'type')), None); f = next((i for i, w in enumerate(g) if word(w) in ('follow', 'subscribe', 'share')), None)
            shot = 'cta'; key = [i for i in (f if f is not None else m, None) if i is not None] or [best]
            if m is not None and m + 1 < len(g):
                key = ([f] if f is not None else []) + [m, len(g) - 1]
        elif SEND.search(text) and not used['message'] and 3 <= len(g) <= 9:
            shot = 'message'; used['message'] = 1
        elif FILM.search(text) and not used['timeline'] and len(g) <= 7 and span > 0.8:
            shot = 'timeline'; used['timeline'] = 1; key = [next(i for i, w in enumerate(g) if FILM.search(w['w']) or i == len(g) - 1)]
        elif neg and len(g) <= 5:
            shot = 'side' if prev == 'arc' or chars > 24 else 'arc'; cross = shot == 'side'; key = [tell[-1] if tell else best]
        elif chars <= 24 and prev != 'arc' and (n == len(L) - 1 or (prev == 'hero' and span > 0.6) or not tell):
            shot = 'arc'; key = [tell[-1]] if tell else []
        elif len(g) <= 4 and prev in ('hero', 'dive') and span > 0.7:
            shot = 'side'; key = [tell[-1] if tell else best]
        elif tell:
            shot = 'hero'
        else:
            shot = 'arc'
        fl = shot == 'hero' and prev in ('scatter', 'timeline', 'side', 'hero') and g[0]['t0'] - flash > 4.5
        if fl:
            flash = g[0]['t0']
        out.append(dict(t0=round(max(g[0]['t0'] - 0.06, 0), 3), t1=round(min(max(end - 0.05, g[-1]['t1']), g[-1]['t1'] + 1.0, dur), 3), shot=shot, key=key, cross=cross, flash=fl, words=[dict(t=round(w['t0'], 3), w=w['w'].strip()) for w in g]))
    return dict(accent='ember', camera='fly', shots=out)


show = lambda w: re.sub(r'[.,;:!?]+$', '', w['w'].strip()).strip('"“”')


def draw(P, W, H, dur, head, luma, A):
    """The plan -> the camera's stops and everything pinned in the room. head(t) -> (x of the head, top of the hair, chin)."""
    k = min(W, H) / 1080; K, O, F, snd, tiles, dive, blur = [], [], [], [], [], None, None; tall = H / W > 1.6
    top = H * (0.158 if tall else 0.08); low = H * (0.735 if tall else 0.9)      # what the apps leave free, seen with the camera wide
    fit = lambda text, most, fs, em=0.53: min(fs, most / (max(len(text), 1) * em)); add = lambda **o: O.append({a: round(b, 3) if isinstance(b, float) else b for a, b in o.items()})
    big = [0.0]

    def fly(t, v=0.5, gap=1.1):                            # the big moves have a sound, but never one on top of another
        if t - big[0] > gap or not snd:
            snd.append((t, 'fly', v)); big[0] = t
    small = lambda w, x, y, z, fs=46, L='L3': add(type='text', k='s', text=show(w), t=max(w['t'] - 0.05, 0), z=z, x=float(x), y=float(y), fs=fs * k, L=L)
    white = lambda w, x, y, z, fs, **o: add(type='text', k=o.pop('k', 'w'), text=show(w), t=max(w['t'] - 0.05, 0), z=z, x=float(x), y=float(y), fs=float(fs), **o)
    hero = lambda text, t, z, x, y, w, h, **o: add(type='hero', k='h', text=text.upper(), t=t, z=z, x=float(x), y=float(y), w=float(w), h=float(h), fs=200, L=o.pop('L', 'L1'), **{'in': .01}, **o)
    S = P['shots']
    for n, s in enumerate(S):
        ws, t0, t1, keys = s['words'], s['t0'], s['t1'], [q for q in s.get('key') or [] if 0 <= q < len(s['words'])] or [len(s['words']) - 1]
        cx, hair, chin = head((t0 + t1) / 2); hh = chin - hair; at = lambda q: max(ws[q]['t'] - 0.05, 0); sh = s['shot']; z = t1; left = cx >= W * 0.42      # more room on your left or right
        sg = -1 if left else 1; X = lambda d: cx + sg * d * W                     # d: how far towards the free side
        near = min(max(H * 0.21 / hh, 1.25), 1.9); hb = hair + hh * 0.27; wall = max(top, hb - H * 0.25)
        # the big word behind you: from the wall down to your hair
        def behind(q, t, z, room=0.0, **o):
            txt = show(ws[q]); w = min(W * 0.76, max(len(txt), 2) * 0.62 * (hb - wall - room) * 0.62 + W * 0.1); hero(txt, t, z, min(max(cx, w / 2 + W * 0.09), W * 0.91 - w / 2), (wall + room + hb) / 2, w, hb - wall - room, **o)
        def curve(rest, z, glow=True):
            if not rest:
                return
            a, b = (cx - W * 0.4, min(chin + H * 0.205, low)), (cx + W * 0.37, min(chin + H * 0.055, low - H * 0.13)); a, b = (max(a[0], W * 0.05), a[1]), (min(b[0], W * 0.94), b[1]); d = f'M{a[0]:.0f},{a[1]:.0f} C{a[0] + W * .2:.0f},{a[1] + H * .05:.0f} {b[0] - W * .22:.0f},{a[1] + H * .02:.0f} {b[0]:.0f},{b[1]:.0f}'
            n_ = sum(len(show(w)) + 1 for w in rest); fs = min(W * 0.155, W * 0.84 / (n_ * 0.5)); t = max(rest[0]['t'] - 0.06, 0)
            if chin + H * 0.09 > low:                      # you sit low in the frame: no chest to write on, so the words cross your hair, never your face
                fs = min(fs, W * 0.105); a, b = (max(cx - W * 0.42, W * 0.06), hair + hh * 0.13), (min(cx + W * 0.42, W * 0.93), hair - H * 0.035); glow = False
                d = f'M{a[0]:.0f},{a[1]:.0f} Q{(a[0] + b[0]) / 2:.0f},{a[1] + H * .012:.0f} {b[0]:.0f},{b[1]:.0f}'
            if glow:
                dd = f'M{a[0] - W * .03:.0f},{a[1] + fs * .3:.0f} C{a[0] + W * .19:.0f},{a[1] + H * .05 + fs * .36:.0f} {b[0] - W * .18:.0f},{a[1] + H * .02 + fs * .36:.0f} {b[0] + W * .05:.0f},{b[1]:.0f}'
                add(type='line', d=[dd], color='HOT', wd=11 * k, lit=1, draw=.34, t=t, z=z, **{'in': .01})
            add(type='curve', d=d, fs=float(fs), words=[dict(w=show(w), t=round(max(w['t'] - 0.03, 0), 3), hot=0) for w in rest], t=t, z=z, **{'in': .01})
        if s.get('flash'):                                 # overexposed for a moment, then a quiet close shot that opens up again
            F.append(round(t0 + 0.02, 3)); K.append([round(t0, 3), cx, chin - hh * .28, near, 0, .01, .02])
        if sh == 'dive':
            q = keys[0]; pre = ws[:q][-4:]; tq = at(q); m = len(pre); K += [[0, cx, chin - hh * .05, max(near, 1.6), 0, .01, 0], [.03, cx + W * .05, H * .515, 1.24, 0, .36, 0]]
            y = hair - H * .05; row = []
            for i, w in enumerate(pre):                    # each nearer and bigger than the one before
                fs = fit(show(w), W * .8, W * (.122 if m == 1 else .122 + .1 * i / (m - 1)), .5); y += fs * .42 if i else 0
                x = W * .5 + (W * .06 if i % 2 else -W * .05) * (1 if i else 1.4); row.append((w, x, y, fs, 1.62 - .62 * i / max(m - 1, 1))); y += fs * .46
            if m:
                w, x, y_, fs, far = row[0]; a = min(max(pre[-1]['t'] + .06, tq - .36), max(tq - .3, .25)); e = max(tq + .06, a + .32); dive = dict(a=round(a, 3), z=round(e, 3), far=1.62, x=x + len(show(w)) * fs * .2, y=y_ + fs * .06)
                for i, (w, x, y_, fs, dep) in enumerate(row):
                    white(w, x, y_, e + .03, fs, r=(-7, 3, -3, 4)[i % 4], dep=dep, **{'from': [dict(s=1.6, b=20, dy=-H * .22, rr=-22), dict(s=1.7, b=22, dy=-H * .23, rr=14), dict(s=2, b=22, dx=W * .4, rr=8)][min(i, 2)]})
                blur = [round(max(row[0][0]['t'] - .02, .05), 3), round(e - .2, 3)]; K.append([round(max(a - .05, .4), 3), cx - W * .06, H * .492, 1.13, 0, .62, .05]); snd += [(row[0][0]['t'], 'open', .9), (tq, 'fly', .9)]; big[0] = tq
            behind(q, tq + (.03 if m else 0), z + .12, box=1); curve(ws[q + 1:], z, False); snd.append((tq + .1, 'snap', 1))
        elif sh == 'arc':
            K.append([round(t0 - .05, 3), cx, chin - hh * .24, near, -1 if n % 2 else 1, .46, .05]); R = max(hh * .5, W * .1) + 44 * k; n_ = sum(len(show(w)) + 1 for w in ws); fs = min(58 * k, R * 3.14 * .8 / (n_ * .54)); y = hair + R * .72; hold = z
            if n + 1 < len(S) and S[n + 1]['shot'] == 'side':
                hold = S[n + 1]['t1']                      # it stays round your head while the camera moves on
            add(type='curve', d=f'M{cx - R:.0f},{y:.0f} A{R:.0f},{R:.0f} 0 0 1 {cx + R:.0f},{y:.0f}', fs=float(fs), turn=[cx, y], words=[dict(w=show(w), t=round(max(w['t'] - .03, 0), 3), hot=int(i in keys)) for i, w in enumerate(ws)], t=t0, z=hold, **{'in': .01}); fly(t0 + .05, .4)
        elif sh == 'side':
            K.append([round(t0 - .08, 3), X(.124), chin + H * .036, 1.34, -1.2 * sg, .48, -.04]); fly(t0, .4); q = keys[-1]; rest = [w for i, w in enumerate(ws) if i != q]; x = (0 if left else W) - sg * abs((cx if left else W - cx) - W * .15) * .5; x = min(max(x, W * .16), W * .84); y = chin - H * .012
            for i, w in enumerate(rest[-3:]):
                fs = fit(show(w), W * .33, 164 * k, .4); white(w, x + sg * -1 * (0 if i % 2 == 0 else 1) * W * .06, y, z, fs, k='c', sy=1.25, **{'from': dict(dx=sg * W * .32, b=18) if i % 2 == 0 else dict(dy=H * .16, b=18)}); y += fs * 1.02
            tx = show(ws[q]); w_, h_ = 236 * k, 200 * k; y = min(y + h_ * .46, low - h_ * .5); xx = x - sg * W * .06; fs = min(64 * k, w_ * .86 / (len(tx) * .46)); add(type='tile', text=tx, x=xx, y=y, w=w_, h=h_, fs=fs, r=-4, t=at(q), z=z, L='L3', **{'from': dict(dy=H * .13, s=.6, b=14, rr=18)})
            if s.get('cross'):
                c = min(at(q) + .18, z - .2); a_, b_ = w_ * .62, h_ * .42; add(type='line', d=[f'M{xx - a_:.0f},{y + b_:.0f} C{xx - a_ * .4:.0f},{y + b_ * .4:.0f} {xx + a_ * .4:.0f},{y - b_ * .3:.0f} {xx + a_:.0f},{y - b_:.0f}', f'M{xx - a_:.0f},{y - b_:.0f} C{xx - a_ * .4:.0f},{y - b_ * .3:.0f} {xx + a_ * .4:.0f},{y + b_ * .4:.0f} {xx + a_:.0f},{y + b_:.0f}'], color='#fff', wd=17 * k, draw=.12, t=c, z=z, **{'in': .01}); snd.append((c + .03, 'snap', 1))
        elif sh == 'scatter':
            P3 = [(X(.176), hair + H * .014, W * .4, H * .123, 'L1', (X(.117), hair + H * .06, 1.34, 1.2)), (X(-.235), chin + H * .112, W * .33, H * .115, 'L3', (X(-.112), chin + H * .036, 1.38, -1.2)), (W * .525, max(hair - H * .148, top + H * .06), W * .55, H * .123, 'L1', (W * .52, max(hair - H * .086, H * .27), 1.4, .8))]
            first = min(keys); lead = ws[:max(first - 1, 0)]; K.append([round(t0 - .05, 3), cx - W * .03, chin - H * .005, 1.22, 0, .42, .02])
            for i, w in enumerate(lead[-4:]):
                small(w, X(.32 - .026 * i), chin - H * .034 + i * 40 * k, z)
            for i, q in enumerate(keys):
                x, y, w_, h_, lay, (a, b_, c_, d_) = P3[i]; x = min(max(x, w_ / 2 + W * .02), W * .98 - w_ / 2); t = at(q); K.append([round(t - .1, 3), a, b_, c_, d_, .42, .03]); fly(t, .5, .5)
                if q and q - 1 not in keys and q - 1 >= len(lead):
                    small(ws[q - 1], x - w_ * .32, y - h_ * .5 - 26 * k, z, 40, lay)
                cuts = i == 1; hero(show(ws[q]), t, z, x, y, w_, h_, L=lay, **({'slice': 1} if cuts else {})); snd.append((t + .05, 'snap', .9)) if cuts else None
                if cuts:
                    img = f'{A}/face{n}.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{min(t + .1, dur - .1):.2f}', '-i', f'{A}/cam.mp4', '-frames:v', '1', '-vf', f'scale={W}:{H}', '-q:v', '3', img], check=True); tiles.append(dict(t=round(t, 3), x=cx, y=hair + hh * .5, g=hh * .32, src=f'assets/face{n}.jpg'))
                if i == 2:
                    add(type='finder', x=x, y=y, w=w_ + W * .06, h=h_ + 44 * k, t=t + .05, z=z, L='L1', **{'in': .12})
        elif sh == 'timeline':
            K.append([round(t0 - .1, 3), cx, min(chin + H * .128, H * .62), 1.32, -.6, .5, .02]); fly(t0 + .02, .4); y = min(chin + H * .215, low - H * .06); w_, h_ = W * .65, 226 * k; q = keys[0]
            for i, w in enumerate([w for i, w in enumerate(ws) if i != q][-4:]):
                fs = fit(show(w), W * .5, (150 if i % 2 else 108) * k); white(w, W * .5 + (-W * .22, -W * .11, W * .09, W * .2)[i % 4], y - h_ * .5 - (3.1 - min(i, 2)) * 92 * k, z, fs, **{'from': dict(dx=(-1 if i < 2 else 1) * W * .42, b=20)})
            add(type='panel', x=W * .52, y=y, w=w_, h=h_, t=t0 + .02, z=z, L='L3', **{'in': .34, 'from': dict(dy=H * .22, b=14)})
            for i in range(3):                             # three moments of this very video
                img = f'{A}/shot{i}.jpg'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{dur * (.12 + .33 * i):.2f}', '-i', f'{A}/cam.mp4', '-frames:v', '1', '-vf', 'scale=480:-2', '-q:v', '4', img], check=True)
                add(type='shot', x=W * .52 + (i - 1) * w_ * .315, y=y - h_ * .06, w=w_ * .3, h=h_ * .41, src=f'assets/shot{i}.jpg', py=round(min(max((hair + hh * .5) / H * 100, 0), 100)), t=min(at(q) - .15, z - .6) + i * .13, z=z, L='L3', **{'in': .24, 'from': dict(dy=-H * .27, rr=(-16, 12, 20)[i], s=1.35, b=8)})
            add(type='bar', x=W * .24, y=y, h=h_ * 1.05, t=t0 + .4, z=z, L='L3', run=[W * .23, W * .8, t0 + .45, z], **{'in': .08}); snd.append((at(q), 'snap', .9))
        elif sh == 'cta':
            K.append([round(t0, 3), cx, H * .5, 1.08, 0, .4, .02]); fly(t0 + .05, .5); q = keys[0]; m = keys[1:] if len(keys) > 1 else []
            if len(keys) == 3 or not m:
                behind(q, at(q), z, H * .05)           # the camera moves in on the ask: this leaves the app's top bar free
            else:
                m = keys
            y = chin + H * .052
            for w in [w for i, w in enumerate(ws) if i not in keys][-3:]:
                small(w, cx + W * .2, y - 104 * k, z, 48)
            if m:
                K.append([round(at(m[0]) - .02, 3), cx + W * .03, H * .513, 1.12, -.8, .45, .01]); fs = fit(show(ws[m[0]]), W * .66, 170 * k, .5); white(ws[m[0]], W * .55, y, z, fs, **{'from': dict(dx=W * .6, b=24)})
                txt = 'EDIT' if show(ws[m[-1]]).lower() == 'edit' else show(ws[m[-1]]).upper(); fs = fit(txt, W * .78, 372 * k, .44); add(type='text', k='c', text=txt, t=at(m[-1]), z=z, x=W * .53, y=min(y + 60 * k + fs * .42, low - fs * .3), fs=float(fs), **{'from': dict(dx=W * .28, s=2.4, b=28), 'to': dict(s=1.8, b=18)}); K.append([round(at(m[-1]) - .02, 3), cx + W * .02, H * .521, 1.15, .6, .3, .02]); snd.append((at(m[-1]) + .05, 'snap', 1.1))
            else:
                curve([w for i, w in enumerate(ws) if i > q], z)
        elif sh == 'message':
            K.append([round(t0 - .04, 3), min(cx + W * .045, W * .6), chin - H * .02, 1.42, 0, .45, .03]); text = ' '.join(show(w) for w in ws); fs = min(50 * k, W * .6 / (len(text) * .5)); add(type='bubble', left=1, text=text, x=W * .5 - len(text) * fs * .24 - fs * .7, y=min(chin + H * .084, low), fs=float(fs), cps=round(len(text) / max(z - t0 - .35, .3), 1), t=t0, z=z, L='L3', **{'in': .26, 'from': dict(s=.3, b=12, dy=H * .06)}); snd.append((t0 + .05, 'type', z - t0 - .3))
        else:                                              # hero
            K.append([round(t0 + (.3 if s.get('flash') else -.06), 3), cx, H * .5, 1.075, 0, .4, .035]); fly(t0 + (.36 if s.get('flash') else 0), .42); q = keys[0]; pre = ws[:q][-5:]
            wd = [len(show(w)) * 48 * k * .52 for w in pre]; gap_ = (W * .75 - sum(wd)) / max(len(pre) - 1, 1); x = W * .115      # spread wide above the big word
            for i, w in enumerate(pre):
                small(w, W * .5 if len(pre) == 1 else x + wd[i] / 2, wall + 4 * k, z, 48); x += wd[i] + max(gap_, 14 * k)
            behind(q, at(q), z, 44 * k if pre else 0); curve(ws[q + 1:], z)
            if len(pre) >= 3:
                snd.append((t0 + .02, 'type', min(ws[q]['t'] - t0, 1.2)))
            if n % 2:
                snd.append((at(q) + .06, 'snap', .8))
    K.sort(key=lambda a: a[0]); K = [[round(float(v), 3) for v in a] for a in K]
    if not K or K[0][0] > 0:
        K.insert(0, [0, W / 2, H / 2, 1.08, 0, .01, 0])
    return dict(W=W, H=H, dur=round(dur, 3), cams=K, objs=O, flash=F, dive=dive, blur=blur, tiles=tiles), snd


def build(r, P, head, accent=None):
    """r, plan, head(t) -> page. Returns snapshot times."""
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']; k = W / 1080
    hot, grad, dark, light = ACCENTS.get(accent or P.get('accent'), ACCENTS['ember'])
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{A}/cam.mp4', '-vf', f'fps={6 / max(dur, 1):.4f},crop=iw:ih*0.45:0:0,scale=16:16,format=gray', '-frames:v', '5', '-f', 'rawvideo', '-'], capture_output=True).stdout
    luma = sum(raw) / max(len(raw), 1) / 255; dim = round(min(max(luma * 0.95 - 0.08, 0.12), 0.52), 2)      # white words need a wall darker than they are
    # a face in the shade (the light at your side, or behind you) is lifted a little
    cx, hair, chin = head(dur / 2); bw, bh = max(int((chin - hair) * .6), 32), max(int((chin - hair) * .55), 32); fx, fy = int(min(max(cx - bw / 2, 0), W - bw)), int(min(hair + (chin - hair) * .42, H - bh))
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{A}/cam.mp4', '-vf', f'fps={8 / max(dur, 1):.4f},scale={W}:{H},crop={bw}:{bh}:{fx}:{fy},scale=12:12,format=gray', '-frames:v', '7', '-f', 'rawvideo', '-'], capture_output=True).stdout
    shade = sorted(raw)[int(len(raw) * .6)] / 255 if raw else .5; lift = round(min(max(.40 / max(shade, .05), 1), 1.28), 2)
    D, snd = draw(P, W, H, dur, head, luma, A); D['hot'] = hot
    for o in D['objs']:
        if o.get('color') == 'HOT':
            o['color'] = hot
    shutil.copy(f'{HERE}/InterTight-700.woff2', f'{A}/InterTight-700.woff2')
    g = ','.join(f'{c} {p}%' for c, p in zip(grad, (0, 22, 42, 50, 56, 66, 100)))
    css = f'''      @font-face {{ font-family:"Anton"; src:url("assets/fonts/Anton-Regular.ttf"); }}
      @font-face {{ font-family:"Inter Tight"; src:url("assets/InterTight-700.woff2") format("woff2"); font-weight:700; }}
      #cam, #cut {{ filter:brightness({lift}) contrast(1.03) saturate({1 + (lift - 1) * .5:.2f}); }}
      .lay {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; transform-origin:0 0; }}
      #stage {{ position:absolute; overflow:hidden; left:{-38 * k:.1f}px; top:{-38 * k:.1f}px; width:{W + 76 * k:.1f}px; height:{H + 76 * k:.1f}px; }} #stage > .lay {{ left:{38 * k:.1f}px; top:{38 * k:.1f}px; }}
      #dim {{ position:absolute; inset:0; background:linear-gradient(180deg, rgba(16,9,4,{min(dim + .1, .62):.2f}), rgba(16,9,4,{dim}) 55%, rgba(16,9,4,{min(dim + .12, .62):.2f})); }}
      .e {{ position:absolute; left:0; top:0; white-space:nowrap; opacity:0; transform-origin:50% 50%; }} .e svg {{ position:absolute; left:0; top:0; overflow:visible; }}
      .w, .s, .t text, .card {{ font-family:"Inter Tight", sans-serif; font-weight:700; color:#fff; line-height:1; }} .w {{ letter-spacing:-.045em; }} .s {{ letter-spacing:-.03em; text-shadow:0 .04em .2em rgba(0,0,0,.5); }} .t text {{ letter-spacing:-.035em; filter:drop-shadow(0 {5 * k:.0f}px {14 * k:.0f}px rgba(0,0,0,.5)); }}
      .c {{ font-family:"Anton", sans-serif; color:#fff; line-height:1; letter-spacing:-.01em; }}
      .h {{ font-family:"Anton", sans-serif; line-height:1; letter-spacing:-.005em; display:flex; }} .h i {{ position:relative; display:block; font-style:normal; transform-origin:50% 100%; white-space:pre; }} .h i b {{ font-weight:400; display:block; }} .h i b.x {{ position:absolute; left:0; top:0; }}
      .h .d {{ color:{dark}; transform:translate(.022em,.016em); }} .h .l {{ color:{light}; transform:translate(-.012em,-.008em); }}
      .h .g {{ position:relative; background:linear-gradient(112deg,{g}); background-size:320% 100%; -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent; }}
      .card {{ background:linear-gradient(150deg,{grad[3]},{grad[1]} 40%,{grad[2]}); box-shadow:0 0 {46 * k:.0f}px {hot}66, inset 0 0 0 {2 * k:.0f}px {light}88; display:flex; align-items:center; justify-content:center; letter-spacing:-.03em; }}
      #flash {{ position:absolute; inset:0; opacity:0; background:radial-gradient(circle at 50% 42%,#fff,#fff6e6 60%,#ffe9c8); }}'''
    vid = f'data-start="0" data-media-start="0" data-duration="{dur:.3f}"'
    from ..papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'halo'); gain = float(os.environ.get('REELFX_SFX', '0.4')); snds = []
    peaks = {c: [_peak(f'{work}/{f}') for f, _ in v] for c, v in lib.items()}
    for i, (t, c, v) in enumerate(sorted(snd)):             # every sound lands on its moment, loud enough to be heard next to a voice
        if c not in lib:
            continue
        j = next((q for q, (f_, _) in enumerate(lib[c]) if os.path.basename(f_) == 'keyboard-typing.mp3'), 0) if c == 'type' else 0; f, d = lib[c][j]; at_, level = peaks[c][j]; length = min(d or 1, v if c == 'type' else 1.6)
        want = {'fly': .42 * v / .5, 'snap': .5 * v, 'type': .42, 'open': .5}[c]
        snds.append((max(t - (at_ if c in ('fly', 'snap') else 0), 0), f, max(length, .15), min(want / max(level, .05), 2.4) / .4))
    body = f'''      <svg width="0" height="0" style="position:absolute"><filter id="mb" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur id="mbg" stdDeviation="0 0"/></filter></svg>
      <div id="stage"><div class="lay" id="L0"><video id="cam" class="clip full" src="assets/cam.mp4" playsinline {vid} data-track-index="1" data-has-audio="true"></video><div id="dim"></div></div><div class="lay" id="L1"></div>
      <div class="lay" id="L2"><video id="cut" class="clip full" src="assets/cutout.webm" muted playsinline {vid} data-track-index="2" data-layout-allow-occlusion></video><div id="tiles"></div></div><div class="lay" id="L3"></div></div><div id="flash"></div>
      {project.audio_tags(snds, dur)}'''
    with open(f'{HERE}/flight.js', encoding='utf-8') as f:
        js = [f'const DATA = {json.dumps(D, ensure_ascii=False)};'.replace('</', '<\\/'), f.read()]
    project.write(work, project.page(W, H, dur, css, body, js), 'reelfx-halo')
    log(f'halo: face lifted {lift}x, room dimmed {dim}')
    log('halo, flying camera: ' + ', '.join(s['shot'] + ' ' + '+'.join(show(s['words'][q]) for q in s['key'] if q < len(s['words'])) for s in P['shots']))
    return sorted({round(min(max(s['t1'] - .2, s['t0'] + .1), dur - .1), 2) for s in P['shots']} | {.1, .5})


def _peak(path):
    """-> (second of the loudest moment, its level 0..1), so a sound can be put exactly on a cut and at a known loudness."""
    import array
    a = array.array('h', subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '8000', '-t', '4', '-f', 's16le', '-'], capture_output=True).stdout); n = 160
    e = [max(map(abs, a[i:i + n])) / 32768 for i in range(0, max(len(a) - n, 1), n)] if len(a) else [1]
    return e.index(max(e)) * .02, max(e)
