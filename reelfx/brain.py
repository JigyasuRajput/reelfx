"""The editor brain: reads a transcript and decides what an editor would do, with a reason for every decision.

  smart cut   fillers (um, uh, "like" between pauses, matlab...) and retakes (the speaker restarts a phrase) are cut
  hook        is the opening line strong? (question, number, contrast, "you"...) - suggests one if not
  heroes      the words that carry the idea, ~one per 3-4 s
  moments     contrast, reveal, money, number, list, question, surprise, fail, punchline, tech, fire, celebrate ...
  sfx / vfx   each moment maps to a sound / overlay by meaning, resolved against the asset library; when the
              library has nothing that fits, the cue says what to fetch (`reelfx assets fetch "<query>"`)
  look        which reelfx look/style suits the clip, and why
  clips       on long videos: the best 20-60 s windows to cut as shorts

Rules come from the author's own editing (sfx-library README): rotate swooshes and never repeat one back to back,
at most ONE cinematic boom per video, vine-boom only for deadpan punchlines, record-scratch for "wait, what?",
sad-trombone for fails, pops for text/emoji, keep every effect sound under the voice."""
import json, re
from .looks.common import clean, score, STOP

DOUBLES = {'very', 'really', 'bahut', 'never', 'please', 'super', 'more', 'okay', 'right', 'yeah', 'haha', 'come', 'wait', 'stop', 'go'}
WEAK = {'because', 'behind', 'although', 'through', 'without', 'between', 'before', 'after', 'about', 'second', 'first', 'third',
        'anyways', 'anyway', 'maybe', 'probably', 'something', 'someone', 'everything', 'anything', 'reason', 'thing', 'things',
        'one', 'ever', 'people', 'having', 'going', 'doing', 'getting', 'saying', 'feel', 'feels', 'think', 'thats', 'theres', 'hogi', 'hota', 'raha'}
FILLERS = {'um', 'umm', 'uh', 'uhh', 'uhm', 'er', 'erm', 'ah', 'hmm', 'mm', 'mhm'}
SOFT_FILLERS = {'like', 'basically', 'literally', 'actually', 'matlab', 'so', 'yeah', 'okay', 'right'}   # only between pauses

# moment type: (trigger words / phrases, sfx query, vfx query or None, priority)
MOMENTS = [
    ('reveal',    ['the truth is', 'here is why', "here's why", 'the secret', 'the reason', 'turns out', 'the answer', 'guess what', 'asli baat', 'sach'], 'riser', 'light leak flash', 9),
    ('surprise',  ['wait', 'what?', 'seriously', 'no way', 'plot twist', 'kya?'], 'record scratch', None, 8),
    ('contrast',  ['but', 'however', 'instead', 'vs', 'versus', 'lekin', 'magar', 'whereas', 'on the other hand'], 'swoosh', None, 7),
    ('money',     ['money', 'dollar', 'dollars', 'rupees', 'paisa', 'paise', 'salary', 'rich', 'million', 'billion', 'lakh', 'crore', 'cash', 'profit'], 'cha ching cash register', 'coins money', 7),
    ('fail',      ['fail', 'failed', 'failure', 'zero', 'nobody', 'rejected', 'lost', 'broke'], 'sad trombone', None, 6),
    ('fire',      ['fire', 'burn', 'burned', 'burning', 'on fire', 'lit'], 'fire whoosh', 'fire embers burst', 6),
    ('explode',   ['explode', 'exploded', 'blast', 'mind blown', 'boom', 'destroyed', 'insane'], 'cinematic boom impact', 'explosion small', 6),
    ('celebrate', ['win', 'won', 'success', 'celebrate', 'finally', 'congrats', 'jeet'], 'pop', 'confetti burst', 5),
    ('speed',     ['fast', 'faster', 'speed', 'quick', 'instantly', 'rush', 'jaldi'], 'swoosh', 'speed lines', 5),
    ('tech',      ['ai', 'code', 'coding', 'computer', 'hack', 'hacker', 'software', 'app', 'chatgpt', 'robot', 'algorithm'], 'keyboard typing', 'glitch hud', 5),
    ('error',     ['error', 'broken', 'glitch', 'crash', 'bug', 'breakdown'], 'glitch', 'glitch bars', 6),
    ('idea',      ['idea', 'realised', 'realized', 'realize', 'suddenly', 'clicked', 'samajh'], 'shimmer', 'light leak flash', 5),
    ('memory',    ['remember', 'years ago', 'back then', 'childhood', 'used to', 'pehle'], 'paper flip', 'film burn', 4),
    ('awkward',   ['awkward', 'silence', 'crickets', 'nothing happened'], 'crickets awkward', None, 4),
    ('list',      ['first', 'second', 'third', 'number one', 'number two', 'step one', 'step', 'pehla', 'doosra', 'teesra'], 'mouse click', None, 4),
    ('question',  [], 'pop', None, 3),       # sentences ending in "?"
    ('number',    [], 'mouse click', None, 3),  # digits / percentages
]


def _norm(w):
    return clean(w).lower().replace("'", '')


def smart_cut(words):
    """-> (kept words, cuts). Drops filler words and the first attempt of retakes. Works on source-time words."""
    cuts, drop = [], set()
    n = len(words)
    for i, w in enumerate(words):
        c = _norm(w['w'])
        gap_b = w['t0'] - words[i - 1]['t1'] if i else 9
        gap_a = words[i + 1]['t0'] - w['t1'] if i + 1 < n else 9
        if c in FILLERS:
            drop.add(i); cuts.append(dict(t0=w['t0'], t1=w['t1'], why=f'filler "{c}"'))
        elif c in SOFT_FILLERS and gap_b > 0.18 and gap_a > 0.18 and not w['w'].rstrip().endswith(('?', '!')):
            drop.add(i); cuts.append(dict(t0=w['t0'], t1=w['t1'], why=f'filler "{c}" between pauses'))
    # retakes: the same 1-5 word run said twice in a row ("I think I think we", "the best the best way")
    toks = [_norm(w['w']) for w in words]
    i = 0
    while i < n:
        hit = 0
        for L in (5, 4, 3, 2, 1):
            a, b = toks[i:i + L], toks[i + L:i + 2 * L]
            if len(a) == L and a == b and all(a) and (L > 1 or (len(a[0]) >= 4 and a[0] not in DOUBLES)):
                hit = L; break
        if hit and not any(k in drop for k in range(i, i + hit)):
            for k in range(i, i + hit):
                drop.add(k)
            cuts.append(dict(t0=words[i]['t0'], t1=words[i + hit - 1]['t1'], why=f'retake: "{" ".join(toks[i:i + hit])}" said twice'))
            i += hit
        else:
            i += 1
    return [w for k, w in enumerate(words) if k not in drop], sorted(cuts, key=lambda c: c['t0'])


def sentences(words, most=None):
    """Runs of words ending on punctuation or a pause. most: split longer ones (s) at their widest pause (talk with no full stops)."""
    out, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        if w['w'].rstrip()[-1:] in '.?!' or not nxt or nxt['t0'] - w['t1'] > 0.7:
            out.append(cur); cur = []
    if most:
        todo, out = out[::-1], []
        while todo:
            s = todo.pop()
            if s[-1]['t1'] - s[0]['t0'] <= most or len(s) < 4:
                out.append(s); continue
            mid = (s[0]['t0'] + s[-1]['t1']) / 2            # the widest pause, the more central one when they are alike
            k = max(range(1, len(s)), key=lambda q: s[q]['t0'] - s[q - 1]['t1'] - abs(s[q]['t0'] - mid) / most * 0.1)
            todo += [s[k:], s[:k]]
    return out


def hook_score(s):
    txt = ' '.join(_norm(w['w']) for w in s)
    pts, why = 0, []
    if s and s[-1]['w'].rstrip().endswith('?'):
        pts += 3; why.append('question')
    if re.search(r'\d', txt):
        pts += 3; why.append('number')
    if re.search(r'\b(you|your|tum|aap)\b', txt):
        pts += 2; why.append('talks to the viewer')
    if re.search(r'\b(but|vs|versus|never|nobody|everyone|stop|mistake|secret|truth|why|how)\b', txt):
        pts += 2; why.append('tension word')
    if len(s) > 16:
        pts -= 2; why.append('long')
    return pts, why


def analyze(words, dur, shots=None):
    """words: output-time words (after cuts). -> edit decision list (dict)."""
    if not words:
        return dict(hook=None, heroes=[], moments=[], sfx=[], vfx=[], look=dict(name='punchy', why='no speech'))
    med = sorted(w.get('db', -30) for w in words)[len(words) // 2]
    S = sentences(words)
    # hook
    hs, why = hook_score(S[0])
    best = max(S[:6], key=lambda s: hook_score(s)[0])
    hook = dict(text=' '.join(w['w'].strip() for w in S[0]), score=hs, why=why,
                advice='strong opening' if hs >= 3 else f'weak opening; consider opening with: "{" ".join(w["w"].strip() for w in best)}"'
                if best is not S[0] else 'weak opening; add a hook title (creator --hook "...")')
    # moments
    moments = []
    lower = [_norm(w['w']) for w in words]
    for typ, trig, sq, vq, pr in MOMENTS:
        for k, w in enumerate(words):
            hit = None
            for t in trig:
                parts = t.split()
                if lower[k:k + len(parts)] == [_norm(p) for p in parts]:
                    hit = t; break
            if typ == 'question' and w['w'].rstrip().endswith('?'):
                s = next(s for s in S if w in s); w = s[0]; hit = 'question'
            if typ == 'number' and re.search(r'\d', w['w']):
                hit = w['w'].strip()
            if hit and (typ != 'contrast' or k > 0):
                moments.append(dict(t=round(w['t0'], 3), type=typ, word=clean(w['w']), trigger=hit, sfx=sq, vfx=vq, pr=pr))
    # punchline: a short sentence after a pause, or the last sentence
    for k, s in enumerate(S):
        if (len(s) <= 4 and k and s[0]['t0'] - S[k - 1][-1]['t1'] > 0.35) or (k == len(S) - 1 and len(S) > 2 and len(s) <= 6):
            moments.append(dict(t=round(s[0]['t0'], 3), type='punchline', word=clean(s[0]['w']), trigger=' '.join(w['w'] for w in s),
                                sfx='vine boom', vfx=None, pr=5))
    moments.sort(key=lambda m: (m['t'], -m['pr']))
    # keep the strongest moment when two land within 0.6 s
    kept = []
    for m in moments:
        if kept and m['t'] - kept[-1]['t'] < 0.6:
            if m['pr'] > kept[-1]['pr']:
                kept[-1] = m
            continue
        kept.append(m)
    moments = kept
    # heroes: the strongest word every ~3.5 s (prefer moment words)
    mt = {m['t'] for m in moments}
    heroes, win = [], 3.5
    t = 0
    while t < dur:
        cand = [w for w in words if t <= w['t0'] < t + win and _norm(w['w']) not in STOP | WEAK and len(_norm(w['w'])) > 2
                and not (_norm(w['w']).endswith('ly') and len(_norm(w['w'])) > 6)]
        if cand:
            h = max(cand, key=lambda w: score(w, med) + (4 if round(w['t0'], 3) in mt else 0))
            heroes.append(dict(t=round(h['t0'], 3), word=clean(h['w']).upper()))
        t += win
    # sound + overlay cues by meaning, with the author's rules
    sfx, vfx, last_s, last_v, booms, vines = [], [], -9, -9, 0, -99
    reveal = max((m for m in moments if m['type'] in ('reveal', 'explode')), key=lambda m: m['pr'], default=None)
    for m in moments:
        q = m['sfx']
        if m['type'] == 'punchline':
            if m['t'] - vines < 15:
                continue
            vines = m['t']
        if 'boom' in q and 'vine' not in q:
            if booms >= 1:
                q = 'swoosh'
            booms += 1
        if m['t'] - last_s >= 0.8:
            pre = 1.2 if q == 'riser' else 0.06 if 'swoosh' in q else 0.0
            sfx.append(dict(t=round(max(m['t'] - pre, 0), 3), query=q, why=f'{m["type"]}: "{m["trigger"]}"'))
            last_s = m['t']
        if m['vfx'] and m['t'] - last_v >= 4.0:
            vfx.append(dict(t=m['t'], query=m['vfx'], dur=1.6, why=f'{m["type"]}: "{m["trigger"]}"'))
            last_v = m['t']
    if reveal and booms == 0:
        sfx.append(dict(t=reveal['t'], query='cinematic boom impact', why='the one big hit of the video (biggest reveal)'))
    last_cut = -9
    for s in shots or []:                                   # real camera changes get a soft swoosh; jump cuts mostly don't
        if all(abs(s - x['t']) > 2.0 for x in sfx) and s - last_cut >= 8:
            sfx.append(dict(t=round(max(s - 0.06, 0), 3), query='swoosh', why='camera cut'))
            last_cut = s
    sfx.sort(key=lambda x: x['t'])
    # look
    wps = len(words) / max(dur, 1)
    kinds = [m['type'] for m in moments]
    strong = sum(1 for m in moments if m['type'] == 'contrast' and m['trigger'] in ('vs', 'versus', 'instead', 'whereas', 'on the other hand'))
    if strong >= 1 or kinds.count('contrast') >= 3:
        look = dict(name='cinematic', why=f'{kinds.count("contrast")} contrasts: a two-worlds split sells "X vs Y"')
    elif wps > 2.8 or kinds.count('number') + kinds.count('list') >= 3:
        look = dict(name='creator', why=f'fast talk ({wps:.1f} words/s) with lists/numbers: outlined captions, white-box words, emoji')
    elif wps < 2.3:
        look = dict(name='signature', why=f'slow, reflective delivery ({wps:.1f} words/s): red title cards land the big words')
    else:
        look = dict(name='punchy', why='general talking head: giant word behind the head + bold captions')
    for m in moments:
        m.pop('pr', None)
    return dict(hook=hook, heroes=heroes, moments=moments, sfx=sfx, vfx=vfx, look=look, words_per_sec=round(wps, 2))


def best_clips(words, dur, n=3, lo=20, hi=60):
    """Best self-contained windows on a long video: sentence aligned, scored by hook strength, energy and moments."""
    S = sentences(words, most=20)
    if not S:
        return []
    med = sorted(w.get('db', -30) for w in words)[len(words) // 2]
    out = []
    for i in range(len(S)):
        for j in range(i, len(S)):
            a, b = S[i][0]['t0'], S[j][-1]['t1']
            if b - a > hi:
                break
            if b - a < lo:
                continue
            ws = [w for s in S[i:j + 1] for w in s]
            hk = hook_score(S[i])[0]
            energy = sum(score(w, med) for w in ws) / len(ws)
            end = 2 if S[j][-1]['w'].rstrip()[-1:] in '.!?' else -2
            out.append((hk * 2 + energy + end, a, b, ' '.join(w['w'].strip() for w in S[i])[:80]))
    out.sort(key=lambda x: -x[0])
    picks = []
    for s, a, b, txt in out:
        if all(b <= p['start'] or a >= p['end'] for p in picks):
            picks.append(dict(start=round(max(a - 0.2, 0), 2), end=round(b + 0.3, 2), score=round(s, 1), opens_with=txt))
        if len(picks) >= n:
            break
    return picks


def resolve(edl, items=None):
    """Attach a library asset to every cue, or a fetch suggestion when nothing local fits."""
    from . import library
    items = items if items is not None else library.index()
    used_last = {}
    for kind, cues in (('sfx', edl['sfx']), ('vfx', edl['vfx'])):
        for c in cues:
            res = library.search(c['query'], kind, n=6, items=items)
            if kind == 'vfx':
                res = [r for r in res if r.get('blend') in ('screen', 'alpha')]   # full-frame backgrounds are cutaways, not overlays
            if res:
                fam = re.sub(r'[-_ ]?\d+$', '', res[0]['id'].rsplit('.', 1)[0])
                same = [r for r in res if re.sub(r'[-_ ]?\d+$', '', r['id'].rsplit('.', 1)[0]) == fam]
                pick = next((r for r in same if r['id'] != used_last.get(fam)), same[0])   # rotate swoosh-1..4 etc.
                used_last[fam] = pick['id']
                c['asset'] = pick['id']; c['path'] = pick['path']; c['builtin'] = pick.get('builtin'); c['blend'] = pick.get('blend')
            else:
                c['asset'] = None
                c['fetch'] = f'reelfx assets fetch "{c["query"]}" --kind {kind}'
    return edl


def report(edl, cuts=None, clips=None):
    L = []
    if cuts is not None:
        L.append(f'CUTS ({len(cuts)})')
        L += [f'  {c["t0"]:6.2f}-{c["t1"]:.2f}  {c["why"]}' for c in cuts] or ['  none']
    h = edl.get('hook') or {}
    L.append(f'HOOK  score {h.get("score")}  ({", ".join(h.get("why", [])) or "-"})  {h.get("advice", "")}')
    L.append(f'  "{h.get("text", "")}"')
    L.append('HEROES  ' + ', '.join(f'{x["word"]}@{x["t"]:.1f}' for x in edl['heroes']))
    L.append(f'MOMENTS ({len(edl["moments"])})')
    L += [f'  {m["t"]:6.2f}  {m["type"]:<10} "{m["trigger"]}"' for m in edl['moments']]
    L.append(f'SFX ({len(edl["sfx"])})')
    L += [f'  {c["t"]:6.2f}  {c.get("asset") or "MISSING -> " + c.get("fetch", c["query"]):<46} {c["why"]}' for c in edl['sfx']]
    L.append(f'VFX ({len(edl["vfx"])})')
    L += [f'  {c["t"]:6.2f}  {c.get("asset") or "MISSING -> " + c.get("fetch", c["query"]):<46} {c["why"]}' for c in edl['vfx']]
    L.append(f'LOOK  {edl["look"]["name"]}  - {edl["look"]["why"]}')
    if clips:
        L.append('BEST CLIPS')
        L += [f'  --start {c["start"]} --end {c["end"]}  (score {c["score"]})  "{c["opens_with"]}"' for c in clips]
    return '\n'.join(L)
