"""The clip picker: which parts of a long video to cut as shorts. Local rules and public data, no AI needed.

Every run of whole sentences of 8-60 s is a candidate. It is scored on what can be measured:
  replays    the part viewers went back to (YouTube's "most replayed" graph, saved by `reelfx fetch` when the video has one)
  hook       the first line: a question, a number, "you", a tension word; not a line that hangs on what came before ("and it...")
  reactions  shouts, laughter, sudden loud moments compared with the talk around them, best near the end of the clip
  exchange   a question that gets its answer inside the clip (and never a clip that stops on an unanswered question)
  substance  enough different words, spoken with energy, ending on a finished sentence
Each clip says why it was picked and which template suits it. An AI (in the app or over MCP) sees the same list and can do better."""
import json, math, os, re, wave
from .looks.common import score, STOP, clean

HANGS = {'and', 'or', 'it', "it's", 'that', 'this', 'they', 'he', 'she', 'which', 'then', 'also', 'because', 'aur', 'toh', 'woh', 'yeh'}

EMPTY = re.compile(r"^(yo |bro |hey |and |so |but )*(you (know|get|feel|see|follow)\b.*(saying|mean|me)?|what'?s (up|good)|right|okay|ok|yeah|huh|seriously|samjhe|theek hai)( bro| man| guys)?$")    # questions that say nothing


def how_many(dur):
    """Shorts to offer for a video this long (seconds): 5 for 10 minutes, 9 for half an hour, 12 for an hour, 20 at most."""
    return int(min(20, max(3, round(1.6 * math.sqrt(dur / 60)))))


def loudness(wav, step=0.25):
    """-> [dB per step] of the whole recording (so shouts and laughter that are not words count too), or []."""
    if not wav or not os.path.exists(wav):
        return []
    import numpy as np
    w = wave.open(wav)
    if w.getsampwidth() != 2:
        return []
    hop = int(w.getframerate() * step) * w.getnchannels()
    out = []
    while True:                                            # in pieces: an hour of sound is over 100 MB
        x = np.frombuffer(w.readframes(hop * 400 // w.getnchannels()), np.int16).astype(np.float32) / 32768
        if len(x) < hop:
            break
        x = x[:len(x) // hop * hop].reshape(-1, hop)
        out += list(20 * np.log10(np.sqrt((x ** 2).mean(1)) + 1e-4))
    return out


def reactions(db, step=0.25):
    """Times (s) where the sound jumps well above the minute around it and peaks there."""
    import numpy as np
    if len(db) < 40:
        return []
    db = np.array(db); half = int(30 / step); hits = []
    for i in range(0, len(db), 4):                         # the usual level, every second
        around = db[max(0, i - half):i + half]
        usual, wide = np.percentile(around, 60), np.percentile(around, 97)
        j = i + int(db[i:i + 4].argmax())
        if db[j] >= max(usual + 6, wide) and (not hits or j * step - hits[-1][0] > 2):
            hits.append((round(j * step, 2), float(db[j] - usual)))
    hits.sort(key=lambda h: -h[1])                         # only the ones that stand out: about one every 20 s at most
    return sorted(hits[:max(3, int(len(db) * step / 20))])


def heat(src):
    """The "most replayed" graph saved next to a downloaded video: [(t0, t1, 0..1)], or []."""
    f = os.path.join(os.path.dirname(os.path.abspath(src)), 'source.json')
    try:
        d = json.load(open(f))
        if d.get('file') != os.path.basename(src):
            return []
        h = [(float(x['start_time']), float(x['end_time']), float(x['value'])) for x in d.get('heatmap') or []]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return h[2:] if len(h) > 20 else []                    # the first points are everybody pressing play, not a replay


def suits(c, wps):
    """The fast template that fits how the clip sounds."""
    if c['reactions'] and c['end'] - c['start'] <= 22:
        return 'phonk'
    if c['reactions'] or wps > 3.0 or c['numbers'] >= 2:
        return 'creator'
    return 'signature' if wps < 2.0 else 'float'


def find(words, src=None, wav=None, n=None, lo=8, hi=60, loud=None):
    """-> [dict(start, end, score, opens_with, why, template)], best first. words: the whole video's transcript, source seconds.
    loud: its reactions(), when they were measured before (else they are read from wav)."""
    from .brain import sentences, hook_score
    S = sentences(words, most=20)                          # (talk with no full stops is split at its pauses)
    if not S:
        return []
    total = words[-1]['t1']
    n = n or how_many(total)
    med = sorted(w.get('db', -30) for w in words)[len(words) // 2]
    H, R = heat(src) if src else [], reactions(loudness(wav)) if loud is None else [tuple(x) for x in loud]
    base = sorted(v for _, _, v in H)[len(H) // 2] if H else 0
    top = max((v for _, _, v in H), default=1)
    # running totals, so hour-long videos stay quick
    en, cnt = [0.0], [0]
    for s in S:
        en.append(en[-1] + sum(score(w, med) for w in s)); cnt.append(cnt[-1] + len(s))
    says = [' '.join(re.sub(r"[^\w\u0900-\u0dff' ]", '', w['w']).strip().lower() for w in s) for s in S]
    hooks = [0 if EMPTY.match(t) else hook_score(s)[0] for s, t in zip(S, says)]
    asks = [s[-1]['w'].rstrip().endswith('?') for s in S]
    cands = []
    for i in range(len(S)):
        first = clean(S[i][0]['w']).lower()
        hook = hooks[i] * 1.5 - (2.5 if first in HANGS else 0) - (2 if len(S[i]) == 1 else 0)
        for j in range(i, len(S)):
            a, b = S[i][0]['t0'], S[j][-1]['t1']
            L = b - a
            if L > hi:
                break
            if L < lo:
                continue
            nxt = S[j + 1][0]['t0'] if j + 1 < len(S) else total + 9
            why = []
            sc = hook + (en[j + 1] - en[i]) / max(cnt[j + 1] - cnt[i], 1) * 0.6
            if hooks[i] >= 3:
                why.append('strong first line')
            if H:                                          # what real viewers replayed: the peak inside, and how hot the whole clip is
                inside = [(v, min(b, z) - max(a, y)) for y, z, v in H if min(b, z) > max(a, y)]
                if inside:
                    peak = max(v for v, d in inside if d > 1) if any(d > 1 for _, d in inside) else 0
                    mean = sum(v * d for v, d in inside) / sum(d for _, d in inside)
                    sc += 9 * max(peak - base, 0) / (top - base + 1e-6) + 7 * (mean - base) / (top - base + 1e-6)
                    if peak > base + 0.5 * (top - base):
                        why.append('most replayed')
            near = [(t, g) for t, g in R if a + 1 < t < min(b + 1.5, nxt + 0.5)]
            if near:
                late = max(near, key=lambda h: h[1])[0] > b - max(5, L * 0.3)        # the loudest one closes the clip
                sc += 1 + (3 if late else 0)
                why.append('ends on a reaction' if late else 'loud moment')
            q = [k for k in range(i, j) if asks[k] and not asks[k + 1]]
            if q:
                sc += 2
                why.append('question and answer')
            if asks[j]:
                sc -= 3.5                                  # stops before the answer
            last = S[j][-1]['w'].rstrip()
            sc += (-3 if last.endswith(('...', '…', '-')) else 1.5 if last[-1:] in '.!' else -2) + min(nxt - b, 1.2) * 1.2     # a finished line, then a breath
            ws = [clean(w['w']).lower() for s in S[i:j + 1] for w in s]
            uniq = len(set(ws)) / max(len(ws), 1) ** 0.85                      # chants and "bro, bro, bro" say little
            sc += (min(uniq, 1.1) - 0.75) * 7 - (2 if len(ws) / L < 0.9 else 0)
            sc -= max(0, 14 - L) * 0.2 + max(0, L - 25) * 0.14
            cands.append((sc, i, j, a, b, why, len(ws) / L, sum(any(ch.isdigit() for ch in w) for w in ws), bool(near), nxt))
    if not cands:
        return []
    cands.sort(key=lambda x: -x[0])
    floor = cands[0][0] * 0.35 if n > 3 else -99            # a long list stops when the clips stop being good
    picks = []
    for sc, i, j, a, b, why, wps, nums, near, nxt in cands:
        if sc < floor or len(picks) >= n:
            break
        if any(a < p['end'] + 1 and b > p['start'] - 1 for p in picks):
            continue
        late = [t for t, _ in R if b - 0.3 < t < min(b + 1.5, nxt - 0.05)]     # keep the laugh right after the last word
        end = min(max([b + 0.3] + [t + 0.6 for t in late]), max(nxt - 0.04, b - 0.2))       # never into the next word
        prev = S[i - 1][-1]['t1'] if i else 0
        c = dict(start=round(max(a - 0.2, min(prev + 0.02, a - 0.03), 0), 2), end=round(end, 2), score=round(sc, 1), opens_with=' '.join(w['w'].strip() for w in S[i])[:80],
                 why=why[:3] or ['clear, complete thought'], reactions=near, numbers=nums)
        c['template'] = suits(c, wps)
        c.pop('reactions'); c.pop('numbers')
        picks.append(c)
    return picks
