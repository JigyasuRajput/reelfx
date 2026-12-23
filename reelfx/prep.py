"""Shared pipeline: transcribe -> cut silences -> reframe/normalise -> person cutout (aligned to the cam frames).

Every step caches its output in <work>/build so re-running a look (or trying a new theme) is fast.
All times after cutting are in OUTPUT seconds (the cut timeline)."""
import re
import json, math, os, re, subprocess, wave, array
from . import model
from .util import FPS, log, run, npx_hf, probe, whisper_model, whisper_program, fresh, no_runtime, RUNTIME

PRE, POST, MAXGAP = 0.08, 0.14, 0.32   # padding kept around speech; gaps longer than MAXGAP are cut
FORMATS = {'9:16': (1080, 1920), '16:9': (1920, 1080), '4:5': (1080, 1350)}


# ---------------------------------------------------------------- the language of the captions
LANG = dict(want='auto')                    # --lang: auto, en, hinglish or hi
LANGS = ('auto', 'en', 'hinglish', 'hi')
# Whisper told "English" and shown a line of Hinglish writes Hindi as it is said, in English letters, and leaves English as it is.
# (Told only "English", it translates; told "Hindi", it writes Hindi letters.)
HINGLISH = 'Haan bhai, aaj main aapko bataunga ki yeh kaise karte hain. Yeh video bilkul free hai, toh comment karo.'
AS_SPOKEN = ('es', 'fr', 'de', 'pt', 'it', 'nl', 'id', 'ms', 'tr', 'pl', 'sv', 'da', 'no', 'fi', 'ro', 'cs', 'hu', 'vi', 'tl')   # auto: written in their own words


def spoken(wav, b):
    """The language to write what is said in (LANGS without auto, or one of AS_SPOKEN). Whisper listens to 30 s from the start and, in a
    longer video, 30 s from the middle: many reels open in English and go on in Hindi. Hindi and Urdu become Hinglish."""
    with wave.open(wav) as w:
        dur = w.getnframes() / w.getframerate()
    found = []
    for at in [0] + ([dur / 2] if dur > 45 else []):
        part = f'{b}/lang.wav'
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{at:.2f}', '-i', wav, '-t', '30', part])
        r = subprocess.run([whisper_program(), '-m', whisper_model(), '-f', part, '-dl'], capture_output=True, text=True, encoding='utf-8', errors='replace')
        os.remove(part)
        m = re.search(r'auto-detected language: (\w+) \(p = ([\d.]+)', r.stderr + r.stdout)
        if m and float(m[2]) >= 0.5:
            found.append(m[1])
        if m and m[1] in ('hi', 'ur') and float(m[2]) >= 0.4:         # (the hint does not change English, so a wrong guess costs nothing)
            return 'hinglish'
    return found[0] if found and found[0] in AS_SPOKEN and len(set(found)) == 1 else 'en'


def written(b):
    """{want, lang}: the language build/words_src.json is in. Before there was a choice it was always English."""
    try:
        return json.load(open(f'{b}/lang.json'))
    except (OSError, ValueError):
        return dict(want=None, lang='en')


def write_lang(b, lang):
    """Remember it, and drop the saved plans when it changed: their words are in the other language."""
    import glob
    if written(b)['lang'] != lang:
        for p in glob.glob(os.path.join(glob.escape(b), 'plan_*.json')):
            os.remove(p)
    json.dump(dict(want=LANG['want'], lang=lang), open(f'{b}/lang.json', 'w'))


# ---------------------------------------------------------------- transcription
def hear(wav, b, lead=0.0, lang='en'):
    """Whisper on a wav -> [{w, t0, t1}]. lead: seconds of silence put in front first (the times are without it)."""
    src = wav
    if lead:
        src = f'{b}/lead.wav'
        run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-af', f'adelay={round(lead * 1000)}', src])
    threads = str(min(os.cpu_count() or 4, 8))        # whisper's default is 4; CPU-only machines (most Windows PCs) gain the most
    tongue = ['-l', 'en', '--prompt', HINGLISH] if lang == 'hinglish' else ['-l', lang]
    run([whisper_program(), '-m', whisper_model(), '-f', src, *tongue, '-t', threads, '-ml', '1', '-sow', '-oj', '-of', f'{b}/whisper', '-np', '-pp'],   # -pp: progress, for the app
        heavy=True, stdout=subprocess.DEVNULL)
    if lead:
        os.remove(src)
    words = []
    for seg in json.load(open(f'{b}/whisper.json', encoding='utf-8', errors='replace'))['transcription']:
        txt = seg['text'].strip()
        if not txt or txt.startswith('['):
            continue
        t0, t1 = max(seg['offsets']['from'] / 1000 - lead, 0), max(seg['offsets']['to'] / 1000 - lead, 0)
        if not re.search(r'\w', txt) and words:            # bare punctuation -> glue to previous word
            words[-1]['w'] += txt
            continue
        words.append(dict(w=txt, t0=round(t0, 3), t1=round(max(t1, t0 + 0.05), 3)))
    return words


def unheard(words, db, hop=0.01, longest=1.2):
    """Seconds that sound like talking but have no word. A word counts for 1.2 s at most: whisper can stretch one over all it skipped."""
    if not db:
        return 0.0
    thr, said = voice_level(db), [False] * len(db)
    for w in words:
        for i in range(int(w['t0'] / hop), min(int(min(w['t1'], w['t0'] + longest) / hop) + 1, len(db))):
            said[i] = True
    return sum(1 for v, s in zip(db, said) if v > thr and not s) * hop


def transcribe(src, b):
    wav, out = f'{b}/src.wav', f'{b}/words_src.json'
    wkey = f'{b}/src.wav.key'                            # which file the audio came from (trimmed or the whole video)
    if not (fresh(wav, src) and os.path.exists(wkey) and open(wkey).read() == src):
        run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vn', '-ac', '1', '-ar', '16000', wav])
        open(wkey, 'w').write(src)
    have, was = fresh(out, wav), written(b)
    if have and (was['want'] == LANG['want'] or no_runtime()):
        return json.load(open(out))
    if LANG['want'] in ('hinglish', 'hi') and not no_runtime():
        model.get(hindi=True)                             # turbo would translate it; from here on every step finds the better model
    # shared cache: the same audio is only ever transcribed once per language (analyze, preview, export, any template)
    import hashlib, shutil
    h = hashlib.sha1(open(wav, 'rb').read()).hexdigest()[:20] + '_' + os.path.basename(whisper_model()).replace('.bin', '')
    d = os.path.expanduser('~/.reelfx/cache/transcripts'); os.makedirs(d, exist_ok=True)
    lang = LANG['want']
    if lang == 'auto':
        f = os.path.join(d, h + '.lang')
        lang = open(f).read().strip() if os.path.exists(f) else ''
        if not lang and not no_runtime():
            lang = spoken(wav, b)
            open(f, 'w').write(lang)
        lang = lang or 'en'
    if not (have and was['lang'] == lang):                 # (write_lang comes after the words: stopped halfway, the old ones keep their language)
        cache = os.path.join(d, h + ('' if lang == 'en' else f'_{lang}') + '.json')
        if os.path.exists(cache):
            shutil.copy(cache, out)
            write_lang(b, lang)
            log('transcript reused from cache')
            return json.load(open(out))
        if no_runtime():
            raise SystemExit('reelfx: ' + RUNTIME)
        db = loudness(wav)
        words = hear(wav, b, lang=lang)
        lost = unheard(words, db)
        if lost > 1.5 and len(db) < 300 * 100:             # speech from the very first moment: whisper sometimes skips most of it. Silence in front helps
            log(f'transcript: {lost:.0f} s of talking have no words, listening again')
            again = hear(wav, b, lead=0.4, lang=lang)
            if len(again) > len(words) and unheard(again, db) < lost * 0.6:
                words = again
        refine(words, db)
        json.dump(words, open(out, 'w'), indent=0)
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        shutil.copy(out, cache)
    write_lang(b, lang)
    return json.load(open(out))


def whole_file(src, lang='en'):
    """Where a whole video's transcript is remembered, so a short cut from it uses the same words (names heard with their
    context, and no second transcription)."""
    import hashlib
    st = os.stat(src)
    h = hashlib.sha1(f'{os.path.abspath(src)}|{st.st_size}|{st.st_mtime}|{os.path.basename(model.find() or model.NAME)}'.encode()).hexdigest()[:20]
    return os.path.join(os.path.expanduser('~/.reelfx/cache/transcripts'), f'whole_{h}{"" if lang == "en" else "_" + lang}.json')


def remember_whole(orig, words, was):
    """Keep the whole video's transcript for shorts cut from it. Written aside and swapped in, so nobody reads half a file; the same
    words again change nothing."""
    f = whole_file(orig, was['lang'])
    if was['want'] == 'auto':
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(whole_file(orig, 'is'), 'w').write(was['lang'])
    try:
        if json.load(open(f)) == words:
            return
    except (OSError, ValueError):
        pass
    os.makedirs(os.path.dirname(f), exist_ok=True)
    part = f'{f}.{os.getpid()}.part'
    with open(part, 'w') as fh:
        json.dump(words, fh)
    os.replace(part, f)


def cut_transcript(orig, start, end, b, trimmed):
    """The words of one part of an already transcribed video -> build/words_src.json. False when there is no transcript yet."""
    lang, kf = LANG['want'], f'{b}/words_from.key'
    try:
        if lang == 'auto':
            lang = open(whole_file(orig, 'is')).read().strip()
        f = whole_file(orig, lang)
        whole = json.load(open(f))
        key = json.dumps([f, os.path.getmtime(f), start, end])
    except (OSError, ValueError):                          # none yet, or unreadable: transcribe this part as usual
        return False
    wav, out = f'{b}/src.wav', f'{b}/words_src.json'
    if (written(b) == dict(want=LANG['want'], lang=lang) and os.path.exists(kf) and open(kf).read() == key and os.path.exists(out) and fresh(wav, trimmed)
            and os.path.exists(f'{wav}.key') and open(f'{wav}.key').read() == trimmed and fresh(out, wav)):
        return True                                        # already these words (and any you corrected since)
    a = float(start or 0); z = float(end) if end is not None else 1e9
    ws = [dict(w, t0=round(max(w['t0'] - a, 0), 3), t1=round(min(w['t1'], z) - a, 3)) for w in whole
          if (w['t0'] + w['t1']) / 2 > a and (w['t0'] + w['t1']) / 2 < z]
    if not ws:
        return False
    run(['ffmpeg', '-v', 'error', '-y', '-i', trimmed, '-vn', '-ac', '1', '-ar', '16000', wav])
    open(f'{wav}.key', 'w').write(trimmed)
    with open(out, 'w') as fh:
        json.dump(ws, fh, indent=0)
    write_lang(b, lang)
    open(kf, 'w').write(key)
    log('transcript: this part of the whole video')
    return True


def apply_fixes(words, src, off=0.0, lang='en'):
    """Your corrections of misheard words (<video>.fixes.json, written by the app when you double-click a word):
    [{"t0", "t1", "from", "w"}] in seconds of the full video. Whisper's timings shift a little between runs (another
    trim, another template), so the fix goes to the nearby word that still reads `from` (or already reads `w`);
    failing that, to the word it overlaps most. Whisper's timing stays. A fix belongs to the caption language it was made in."""
    f = src + '.fixes.json'
    if not words or not os.path.exists(f):
        return False
    key = lambda t: re.sub(r"[^\w\u0900-\u0dff'$%-]", '', t).lower()
    changed = False
    for fx in json.load(open(f, encoding='utf-8')):
        if fx.get('lang', 'en') != lang:
            continue
        a, z = fx['t0'] - off, fx['t1'] - off
        mid = (a + z) / 2
        near = [w for w in words if w['t1'] > a - 0.8 and w['t0'] < z + 0.8]
        same = [w for w in near if key(w['w']) in (key(fx.get('from', '')), key(fx['w'])) and key(w['w'])]
        if same:
            best = min(same, key=lambda w: abs((w['t0'] + w['t1']) / 2 - mid))
        else:
            best, ov = None, 0.0
            for w in near:
                o = min(z, w['t1']) - max(a, w['t0'])
                if o > ov:
                    best, ov = w, o
            if best is not None and ov < 0.5 * min(z - a, best['t1'] - best['t0']):
                best = None
        if best is not None:
            new = best['w'][:len(best['w']) - len(best['w'].lstrip())] + fx['w']
            changed |= new != best['w']
            best['w'] = new
    return changed


def loudness(wav, hop=0.01):
    """RMS in dBFS every 10 ms of a 16 kHz mono wav."""
    w = wave.open(wav)
    x = array.array('h', w.readframes(w.getnframes()))
    n = int(w.getframerate() * hop)
    out = []
    for i in range(0, len(x), n):
        seg = x[i:i + n]
        r = math.sqrt(sum(v * v for v in seg) / max(len(seg), 1)) / 32768
        out.append(20 * math.log10(r + 1e-6))
    return out


def refine(words, db, hop=0.01):
    """Whisper word starts are often early: slide each start to where speech energy actually begins, and store loudness."""
    if not db:
        return
    thr = max(-48, sorted(db)[int(len(db) * 0.9)] - 26)
    for k, w in enumerate(words):
        i = int(w['t0'] / hop)
        lim = min(int((w['t0'] + 0.18) / hop), int(w['t1'] / hop) - 2)
        while i < lim and i < len(db) and db[i] < thr:
            i += 1
        w['t0'] = round(max(i * hop, words[k - 1]['t0'] + 0.04) if k else i * hop, 3)
        w['t1'] = round(max(w['t1'], w['t0'] + 0.05), 3)   # a start pushed past its own end would drop the word from the captions
        span = db[int(w['t0'] / hop):max(int(w['t1'] / hop), int(w['t0'] / hop) + 1)]
        w['db'] = round(max(span) if span else -60, 1)


def voice_level(db):
    """dB above which a clip counts as heard: well under the voice, a little over the room."""
    s = sorted(db); loud, floor = s[int(len(s) * 0.9)], s[int(len(s) * 0.1)]
    return min(max(loud - 23, floor + 7, -50), loud - 14)


def drop_silence(segs, db, hop=0.01, longest=0.34, keep=0.11):
    """Take real silence out of the kept parts, also when it hides inside a word's time: a breath stays on both sides."""
    if not db:
        return segs
    thr, quiet, r = voice_level(db), [], None
    on = [max(db[max(k - 1, 0):k + 2]) > thr for k in range(len(db))]
    k = 0
    while k < len(on):                                     # a click or a bump (under 50 ms) in the middle of a pause is not voice
        if on[k]:
            e = k
            while e < len(on) and on[e]:
                e += 1
            if e - k < 8 and not any(on[max(k - 15, 0):k]) and not any(on[e:e + 15]):
                on[k:e] = [False] * (e - k)
            k = e
        else:
            k += 1
    for k, v in enumerate(on + [True]):
        if not v and r is None:
            r = k
        elif v and r is not None:
            if (k - r) * hop > longest:
                quiet.append((r * hop + keep, k * hop - keep))
            r = None
    for a, b in quiet:
        nxt = []
        for x, y in segs:
            if b <= x or a >= y:
                nxt.append((x, y)); continue
            if a - x > 0.1:
                nxt.append((x, round(a, 3)))
            if y - b > 0.1:
                nxt.append((round(b, 3), y))
        segs = nxt
    return segs


def tighten(words, db, hop=0.01):
    """Whisper stretches a word over the silence after it (or before it), so that pause was never cut. Each word is held to the part
    of it that can be heard; a lone click or bump after the voice has stopped does not count as voice. -> the words, new times."""
    if not db or not words:
        return words
    thr = voice_level(db)
    out = []
    for w in words:
        i, j = int(w['t0'] / hop), min(int(w['t1'] / hop), len(db)); on = [k for k in range(i, j) if max(db[max(k - 1, 0):k + 2]) > thr]
        w = dict(w)
        if on:
            runs = [[on[0], on[0]]]
            for k in on[1:]:
                if k - runs[-1][1] > 12:
                    runs.append([k, k])
                runs[-1][1] = k
            keep = [r for r in runs if r[1] - r[0] >= 7] or [max(runs, key=lambda r: r[1] - r[0])]
            while len(keep) > 1 and keep[-1][0] - keep[-2][1] > 30:      # voice, then a third of a second of nothing: the word is over
                a, b = keep[-2], keep[-1]
                keep.remove(b if a[1] - a[0] >= 0.5 * (b[1] - b[0]) else a)
            a, b = keep[0][0] * hop, (keep[-1][1] + 1) * hop
            if a - w['t0'] > 0.12:
                w['t0'] = round(a - 0.02, 3)
            if w['t1'] - b > 0.12:
                w['t1'] = round(max(b + 0.03, w['t0'] + 0.05), 3)
        out.append(w)
    return out


# ---------------------------------------------------------------- silence cut
def segments(words, dur, cut=True):
    if not cut or not words:
        return [(0.0, round(dur, 3))]
    spans = []
    for w in words:
        a, b = max(0, w['t0'] - PRE), min(dur, w['t1'] + POST)
        if spans and a - spans[-1][1] < MAXGAP - PRE - POST:      # word gap shorter than MAXGAP -> keep it
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in spans if b - a > 0.12]


# What you cut out or brought back by hand, in seconds of the whole video (the CLI's --drop and --keep; the app's timeline). It wins over
# the automatic cuts, in every template.
MINE = dict(drop=[], keep=[])


def without(segs, a, b):
    """segs with a-b taken out; crumbs under 0.12 s go too."""
    out = []
    for x, y in segs:
        if b <= x or a >= y:
            out.append((x, y)); continue
        if a - x > 0.12:
            out.append((x, round(a, 3)))
        if y - b > 0.12:
            out.append((round(b, 3), y))
    return out


def by_hand(segs, off, dur):
    """The kept parts with your own cuts: `keep` back in, then `drop` out. off: where this part starts in the whole video."""
    part = lambda k: [(round(max(a - off, 0), 3), round(min(b - off, dur), 3)) for a, b in MINE[k] if min(b - off, dur) - max(a - off, 0) > 0.02]
    out = []
    for a, b in sorted([*segs, *part('keep')]):
        if out and a <= out[-1][1] + 0.001:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    for a, b in part('drop'):
        out = without(out, a, b)
    if not out:
        raise SystemExit('reelfx: everything in this part is cut out. Bring something back.')
    return out


def cutmap(segs):
    m, o = [], 0.0
    for a, b in segs:
        m.append((a, b, round(o, 3)))
        o += b - a
    return m, round(o, 3)


def to_cut(t, m, total):
    for a, b, o in m:
        if t < a:
            return round(o, 3)
        if t <= b:
            return round(o + t - a, 3)
    return total


# ---------------------------------------------------------------- reframe
def shot_cuts(src, thresh=0.1):
    """Source times of hard camera cuts (multi-cam talks and podcasts), from ffmpeg scene detection. A cut is one lone jump in the
    picture; a fast handheld pan is many in a row, and is not a cut."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-vf', f"scale=320:-2,select='gt(scene,{thresh})',metadata=print:key=lavfi.scene_score:file=-",
                        '-an', '-f', 'null', '-'], capture_output=True, text=True)
    hits = [(float(t), float(v)) for t, v in re.findall(r'pts_time:([0-9.]+)\s+lavfi\.scene_score=([0-9.]+)', r.stdout)]
    groups = []
    for h in hits:
        if groups and h[0] - groups[-1][-1][0] <= 0.15:
            groups[-1].append(h)
        else:
            groups.append([h])
    out = []
    for g in groups:
        top = max(range(len(g)), key=lambda q: g[q][1])
        t, v = g[top]
        rest = sorted(x for q, (_, x) in enumerate(g) if q != top)
        if len(g) >= 3 and v < 2.2 * rest[len(rest) // 2]:
            continue                                 # a pan (a real cut inside one still stands well above it)
        if not out or t - out[-1] > 0.4:             # ignore flashes: shots shorter than 0.4 s
            out.append(round(t, 3))
    return out


def heads(a):
    """The people in one matte (rows x cols, 0..1) -> [(x of the head, y of its top, size)], fractions of the frame. Heads are the
    high points of the outline, so two people still count as two when an arm or a shoulder joins them."""
    import numpy as np
    h, w = a.shape
    on = a > 0.5
    n = max(3, round(w * 0.02)) | 1
    top = np.where(on.any(0), on.argmax(0), h).astype(np.float32)
    top = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(top, n // 2, mode='edge'), n), axis=1)
    fill = on.sum(0) / h
    out = []
    for c in np.argsort(top, kind='stable'):               # the highest points first
        if top[c] > h * 0.85:
            break
        if any(abs(c / w - x) < 0.11 for x, _, _ in out):
            continue
        l, r = max(0, c - round(w * 0.09)), min(w, c + round(w * 0.09) + 1)
        sides = [top[max(0, c - round(w * 0.1))] if c > w * 0.1 else h, top[min(w - 1, c + round(w * 0.1))] if c < w * 0.9 else h]
        size = float(fill[l:r].mean())
        if max(sides) - top[c] < h * 0.04 or min(sides) < top[c] - h * 0.02 or size < 0.12:     # a slope of someone else, or a speck
            continue
        band = on[int(top[c]):int(top[c] + h * 0.14) + 1, l:r].sum(0)
        x = float((band * np.arange(l, r)).sum() / max(band.sum(), 1) / w)
        out.append((x, float(top[c] / h), size))
    return out[:4]


def follow(found):
    """One head per probe: the biggest person, without hopping to someone else for a moment. found: [[(x, y, size), ...], ...]"""
    cost, back = [], []
    for k, hs in enumerate(found):
        row, b = [], []
        for x, y, s in hs or [(None, None, 0)]:
            own = -2.2 * s + (0.5 if x is not None and not 0.06 < x < 0.94 else 0)
            if not k:
                row.append(own); b.append(0); continue
            steps = [c + (0.3 if x is None or p[0] is None else min(abs(x - p[0]) * 5, 2.2)) for c, p in zip(cost[-1], found[k - 1] or [(None, None, 0)])]
            m = min(range(len(steps)), key=steps.__getitem__)
            row.append(own + steps[m]); b.append(m)
        cost.append(row); back.append(b)
    out, m = [], min(range(len(cost[-1])), key=cost[-1].__getitem__) if cost else 0
    for k in range(len(found) - 1, -1, -1):
        out.append(found[k][m] if found[k] else None)
        m = back[k][m]
    return out[::-1]


def mattes(src, ts, b, info, tag='probe'):
    """The people in single frames of a video, at the times ts -> [frame][row][col] 0..1, 360 rows high."""
    import numpy as np
    for f in os.listdir(b):
        if re.fullmatch(tag + r'_\d+\.png', f):
            os.remove(os.path.join(b, f))
    for i, t in enumerate(ts):                             # exactly one frame per time
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', src, '-frames:v', '1', '-vf', 'scale=-2:360', f'{b}/{tag}_{i:03d}.png'], quiet=i > 0)
    run(['ffmpeg', '-v', 'error', '-y', '-framerate', '1', '-i', f'{b}/{tag}_%03d.png', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-r', '1', f'{b}/{tag}.mp4'])
    npx_hf('remove-background', f'{b}/{tag}.mp4', '-o', f'{b}/{tag}.webm', heavy=True, stdout=subprocess.DEVNULL)
    w = round(360 * info['w'] / info['h'] / 2) * 2
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-i', f'{b}/{tag}.webm', '-vf', f'scale={w}:360,format=rgba',
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 360, w, 4)[..., 3].astype(np.float32) / 255


def steady(runs, least, found):
    """Drop framings that last less than `least` probes: the one before (or after) is held instead, so the picture doesn't flicker.
    Not when that person has left: an empty frame is worse than a quick cut. found: every head, per probe."""
    def stays(q, to):                                      # is the person of run `to` still there during run q?
        xs = [x for _, x in (runs[to] if to < q else runs[to][::-1]) if x is not None]
        return bool(xs) and sum(any(abs(h[0] - xs[-1]) < 0.2 for h in found[i]) for i, _ in runs[q]) * 2 >= len(runs[q])
    while len(runs) > 1:
        opts = []
        for q in range(len(runs)):
            near = [to for to in (q - 1, q + 1) if 0 <= to < len(runs) and stays(q, to)]
            if len(runs[q]) < least and near:
                opts.append((len(runs[q]), q, max(near, key=lambda t: len(runs[t]))))
        if not opts:
            break
        _, k, to = min(opts)
        blank = [(i, None) for i, _ in runs[k]]
        runs[to] = runs[to] + blank if to < k else blank + runs[to]
        runs.pop(k)
        q = 0
        while q + 1 < len(runs):                           # the same person on both sides of what was dropped: one run again
            a = [x for _, x in runs[q] if x is not None][-1:]; z = [x for _, x in runs[q + 1] if x is not None][:1]
            if a and z and abs(a[0] - z[0]) <= 0.27:
                runs[q] += runs.pop(q + 1)
            else:
                q += 1
    return runs


def speaker_x(src, b, info):
    """Where the speaker is, as [[source s, fraction of frame width, shot], ...]. A new shot number is a hard cut: the camera cut,
    or the frame jumps from one person to the other."""
    out = f'{b}/speaker_x.json'
    if fresh(out, src):
        d = json.load(open(out))
        if d.get('v') == 4:
            return d['shots']
    # shared cache: the same footage is only scanned once, whatever the template (the scan is a background removal)
    import hashlib
    hsh = hashlib.sha1(f'heads4|{os.path.getsize(src)}'.encode())
    with open(src, 'rb') as fh:
        hsh.update(fh.read(4 << 20)); fh.seek(max(0, os.path.getsize(src) - (4 << 20))); hsh.update(fh.read())
    cache = os.path.join(os.path.expanduser('~/.reelfx/cache/speaker'), hsh.hexdigest()[:24] + '.json')
    if os.path.exists(cache):
        try:
            d = json.load(open(cache))
            json.dump(d, open(out, 'w'))
            log('speaker keyframes reused from cache')
            return d['shots']
        except Exception:
            pass
    starts = [0.0] + [t for t in shot_cuts(src) if 0.3 < t < info['dur'] - 0.3]
    ends = starts[1:] + [info['dur']]
    every = 0.25 if info['dur'] <= 45 else 0.5             # a short clip is looked at more often: handheld cameras move fast
    ts, owner = [], []
    for k, (a, e) in enumerate(zip(starts, ends)):         # probes inside each shot, so the crop can follow the head
        n = max(1, int(round((e - a) / every)))
        for j in range(n):
            ts.append(a + (e - a) * (j + 0.5) / n); owner.append(k)
    A = mattes(src, ts, b, info)
    import numpy as np
    found = [heads(a) for a in A[:len(ts)]] + [[]] * max(len(ts) - len(A), 0)
    keys, shot = [], 0
    seen = [h[0] for hs in found for h in hs[:1]]
    last = float(np.median(seen)) if seen else 0.5
    for k, a in enumerate(starts):
        own = [i for i, o in enumerate(owner) if o == k]
        path = follow([found[i] for i in own])
        # cut where the frame changes person; in between, a smoothed glide (median of 3, then a 1-2-1 blur)
        runs, cur, prev = [], [], None
        for i, h in zip(own, path):
            if h and prev is not None and abs(h[0] - prev) > 0.27 and cur:
                runs.append(cur); cur = []
            cur.append((i, h[0] if h else None))
            prev = h[0] if h else prev
        runs.append(cur)
        runs = steady(runs, round(0.9 / every), found)
        for q, rn in enumerate(runs):
            known = [(i, x) for i, x in rn if x is not None]
            vals = [x if x is not None else min(known, key=lambda e: abs(e[0] - i))[1] if known else last for i, x in rn]
            last = vals[-1]
            med = [float(np.median(vals[max(0, i - 1):i + 2])) for i in range(len(vals))]
            sm = [(med[max(i - 1, 0)] + 2 * med[i] + med[min(i + 1, len(med) - 1)]) / 4 for i in range(len(med))]
            t0 = a if not q else (ts[rn[0][0]] + ts[rn[0][0] - 1]) / 2     # each run starts exactly at its cut
            keys += [[round(t0 if not n else ts[i], 3), round(x, 3), shot] for n, ((i, _), x) in enumerate(zip(rn, sm))]
            shot += 1
    d = {'shots': keys, 'v': 4}
    json.dump(d, open(out, 'w'))
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    json.dump(d, open(cache, 'w'))
    log(f'speaker keyframes: {len(keys)} over {shot} shot(s)')
    return keys


# ---------------------------------------------------------------- cam render
def render_cam(src, b, assets, info, segs, W, H, cx):
    out = f'{assets}/cam.mp4'
    key = f'{b}/cam.key'
    sig = json.dumps([segs, W, H, cx if isinstance(cx, list) else round(cx, 3)])
    if os.path.exists(out) and os.path.exists(key) and open(key).read() == sig and fresh(out, src):
        return out
    sw, sh = info['w'], info['h']
    full = f'{b}/cam_full.mp4'
    if sw / sh > W / H + 0.01:                       # source wider than target -> crop around the speaker
        fh = min(sh, 1080) // 2 * 2; fw = int(sw * fh / sh) // 2 * 2
        cw = int(fh * W / H) // 2 * 2
        keys = cx if isinstance(cx, list) else [[0.0, cx, 0]]
        keys = [k if len(k) == 3 else [k[0], k[1], i] for i, k in enumerate(keys)]
        m, total = cutmap(segs)
        xs = [(to_cut(a, m, total), int(min(max(f * fw - cw / 2, 0), fw - cw)), sh) for a, f, sh in keys]
        # crop x (output time): glides between keyframes of the same shot, jumps at camera cuts
        pieces = []
        for k in range(len(xs) - 1):
            (t0, x0, s0), (t1, x1, s1) = xs[k], xs[k + 1]
            pieces.append(f'{x0}+({x1 - x0})*(t-{t0:.3f})/{max(t1 - t0, 0.01):.3f}' if s0 == s1 else str(x0))
        pieces.append(str(xs[-1][1]))

        def tree(lo, hi):                            # balanced if() tree: ffmpeg's parser rejects ~97 nested if()s (a wide clip over ~48 s)
            if lo == hi:
                return pieces[lo]
            mid = (lo + hi) // 2
            return f'if(lt(t,{xs[mid + 1][0]:.3f}),{tree(lo, mid)},{tree(mid + 1, hi)})'
        expr = tree(0, len(pieces) - 1)
        expr = f'trunc(({expr})/2)*2'
        geo = f"crop={cw}:{fh}:'{expr}':0,scale={W}:{H}:flags=lanczos"
        pre = f'scale={fw}:{fh}:flags=lanczos,fps={FPS},setsar=1,format=yuv420p,split[vf][vs];[vs]'
        # the person matte is cut on this full frame (segmentation is much cleaner with the whole scene in view)
        open(f'{b}/matte_geo.txt', 'w').write(geo)
    else:
        geo = f'scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}'
        pre = None
        if os.path.exists(f'{b}/matte_geo.txt'):
            os.remove(f'{b}/matte_geo.txt')
    fc, cat = [], ''
    for i, (a, bb) in enumerate(segs):
        d = bb - a
        fc.append(f'[0:v]trim={a}:{bb},setpts=PTS-STARTPTS[v{i}]')
        fc.append(f'[0:a]atrim={a}:{bb},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={max(d - 0.015, 0):.3f}:d=0.015[a{i}]')
        cat += f'[v{i}][a{i}]'
    fc.append(f'{cat}concat=n={len(segs)}:v=1:a=1[vc][a]')
    if pre:
        fc.append(f'[vc]{pre}{geo},setsar=1,format=yuv420p[v]')
    else:
        fc.append(f'[vc]{geo},fps={FPS},setsar=1,format=yuv420p[v]')
    enc = ['-c:v', 'libx264', '-crf', '15', '-preset', 'medium']
    cmd = ['ffmpeg', '-v', 'error', '-y', '-i', src, '-filter_complex', ';'.join(fc), '-map', '[v]', '-map', '[a]',
           *enc, '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', out]
    if pre:
        cmd += ['-map', '[vf]', *enc, '-an', full]
    run(cmd)
    open(key, 'w').write(sig)
    return out


# ---------------------------------------------------------------- cutout + frame alignment
def cutout(b, assets, W, H):
    cam, raw, out = f'{assets}/cam.mp4', f'{b}/cutout_raw.webm', f'{assets}/cutout.webm'
    geo = f'scale={W}:{H}'
    if os.path.exists(f'{b}/matte_geo.txt'):          # reframed: matte the full frame, then crop it like the cam
        cam, geo = f'{b}/cam_full.mp4', open(f'{b}/matte_geo.txt').read()
    if not fresh(raw, cam):
        # shared cache: the same clip (same source, trim, cuts and format) is only ever cut out once, whatever the template
        import hashlib, shutil
        sig = ''.join(open(f'{b}/{k}').read() for k in ('src_trim.key', 'cam.key', 'matte_geo.txt') if os.path.exists(f'{b}/{k}'))
        h = hashlib.sha1(f'{sig}|{os.path.basename(cam)}|{os.path.getsize(cam)}'.encode()).hexdigest()[:24]
        cache = os.path.join(os.path.expanduser('~/.reelfx/cache/cutouts'), h + '.webm')
        if os.path.exists(cache) and os.path.getsize(cache) > 0:
            shutil.copy(cache, raw)
            log('cutout reused from cache')
        else:
            npx_hf('remove-background', cam, '-o', raw, '--quality', 'balanced', heavy=True)
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            shutil.copy(raw, cache)
    if not fresh(out, raw):
        align(cam, raw, out, W, H, geo)
    return out


def align(cam, raw, out, W, H, geo):
    """remove-background can drop/duplicate frames, so the matte drifts behind the cam (looks like a shaky head).
    Pair every cam frame with its best-matching cutout frame (smoothed, monotonic) and re-encode at constant 30 fps."""
    import numpy as np
    pi = probe(cam)
    sw, sh = (68, 120) if pi['h'] > pi['w'] else (120, 68)

    def dec(pre, f):
        r = subprocess.run(['ffmpeg', '-v', 'error'] + pre + ['-i', f, '-fps_mode', 'passthrough', '-vf', f'scale={sw}:{sh},format=rgba',
                            '-f', 'rawvideo', '-'], capture_output=True).stdout
        return np.frombuffer(r, np.uint8).reshape(-1, sh, sw, 4)
    camf, cutf = dec([], cam), dec(['-c:v', 'libvpx-vp9'], raw)
    mp = []
    for i in range(len(camf)):
        best = None
        c = camf[i][..., :3].astype(np.float32)
        for j in range(max(0, i - 3), min(len(cutf), i + 9)):
            a = cutf[j][..., 3:].astype(np.float32) / 255
            e = float((np.abs(cutf[j][..., :3].astype(np.float32) - c) * a).sum() / (a.sum() + 1))
            if best is None or e < best[0]:
                best = (e, j)
        mp.append(best[1] if best else min(i, len(cutf) - 1))
    off = np.array([j - i for i, j in enumerate(mp)])
    sm = np.maximum.accumulate(np.array([int(np.median(off[max(0, i - 6):i + 7])) for i in range(len(off))]))
    src = [min(i + o, len(cutf) - 1) for i, o in enumerate(sm)]
    log(f'cutout alignment: {len(camf)} cam frames, {len(cutf)} matte frames, max offset {int(sm.max()) if len(sm) else 0}')
    fs = W * H * 4
    d = subprocess.Popen(['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-i', raw, '-fps_mode', 'passthrough', '-vf', geo,
                          '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'], stdout=subprocess.PIPE)
    e = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-b:v', '8M', '-auto-alt-ref', '0', '-row-mt', '1',
                          '-deadline', 'good', '-cpu-used', '5', out], stdin=subprocess.PIPE)
    k, cur = -1, None
    for want in src:
        while k < want:
            fr = d.stdout.read(fs)
            if len(fr) < fs:
                break
            cur, k = keep_body(fr, W, H), k + 1
        e.stdin.write(cur)
    e.stdin.close(); e.wait(); d.kill()


def keep_body(frame, W, H, s=8):
    """Drop matte blobs not connected to the bottom edge (posters, people in artwork, lamps the model grabbed)."""
    import numpy as np
    f = np.frombuffer(frame, np.uint8).reshape(H, W, 4)
    al = np.pad(f[..., 3], ((0, -H % s), (0, -W % s)))          # sizes like 1350 aren't multiples of s
    a = al.reshape(al.shape[0] // s, s, al.shape[1] // s, s).max(axis=(1, 3)) > 40
    seed = np.zeros_like(a); seed[-1] = a[-1]
    if not seed.any():
        return frame
    while True:
        g = seed.copy()
        g[1:] |= seed[:-1]; g[:-1] |= seed[1:]; g[:, 1:] |= seed[:, :-1]; g[:, :-1] |= seed[:, 1:]
        g &= a
        if (g == seed).all():
            break
        seed = g
    if seed.sum() == a.sum():
        return frame
    for _ in range(2):                                  # small margin so hair edges survive
        g = seed.copy(); g[1:] |= seed[:-1]; g[:-1] |= seed[1:]; g[:, 1:] |= seed[:, :-1]; g[:, :-1] |= seed[:, 1:]; seed = g
    m = np.repeat(np.repeat(seed, s, axis=0), s, axis=1)[:H, :W]
    out = f.copy(); out[..., 3] = out[..., 3] * m
    return out.tobytes()


def alpha_at(path, t, W, H, scale=8):
    """Person matte at time t (low-res numpy array 0-1), used to place effects next to the head."""
    import numpy as np
    w, h = W // scale, H // scale
    r = subprocess.run(['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-ss', f'{t:.3f}', '-i', path, '-frames:v', '1',
                        '-vf', f'scale={w}:{h},format=rgba', '-f', 'rawvideo', '-'], capture_output=True).stdout
    if len(r) < w * h * 4:                              # past the end of the cutout: an empty frame
        return np.zeros((h, w), np.float32), scale
    return np.frombuffer(r[:w * h * 4], np.uint8).reshape(h, w, 4)[..., 3].astype(np.float32) / 255, scale


# ---------------------------------------------------------------- entry point
def prepare(src, work, fmt='9:16', cut=True, cut_person=True, start=None, end=None, smart=False, lock=False, light=False):
    """light=True: transcript and timeline only (no face scan, no reframed cam, no cutout), for analysing long videos."""
    src = orig = os.path.abspath(src)
    b, assets = f'{work}/build', f'{work}/assets'
    os.makedirs(b, exist_ok=True); os.makedirs(assets, exist_ok=True)
    if start is not None or end is not None:            # work on a sub-range of the source
        trimmed, key = f'{b}/src_trim.mp4', f'{b}/src_trim.key'
        sig = json.dumps([src, start, end])
        if not (fresh(trimmed, src) and os.path.exists(key) and open(key).read() == sig):
            a = ['-ss', str(start or 0)] + (['-to', str(end)] if end is not None else [])
            run(['ffmpeg', '-v', 'error', '-y', *a, '-i', src, '-c:v', 'libx264', '-crf', '12', '-preset', 'fast',
                 '-c:a', 'aac', '-b:a', '256k', trimmed])
            open(key, 'w').write(sig)
        cut_transcript(orig, start, end, b, trimmed)        # (also when this part was cut before the whole video was transcribed)
        src = trimmed
    part = f'{b}/part.key'                              # trimmed before and whole now (or the other way): what was heard and seen in the other one is not true here
    if not os.path.exists(part) or open(part).read() != src:
        for f in ('heard.wav', 'speaker_x.json'):
            if os.path.exists(f'{b}/{f}'):
                os.remove(f'{b}/{f}')
        open(part, 'w').write(src)
    info = probe(src)
    if fmt == 'source':
        fmt = '9:16' if info['h'] >= info['w'] else '16:9'
    W, H = FORMATS[fmt]
    words = transcribe(src, b) if info['audio'] else []
    if src == orig and words:                           # remember the whole video's transcript for shorts cut from it
        remember_whole(orig, words, written(b))
    if apply_fixes(words, orig, float(start or 0), written(b)['lang']):     # words you corrected in the app
        json.dump(words, open(f'{b}/words_src.json', 'w'), indent=0)
    heard = None
    if cut and words:                                   # pauses are cut by what is heard, not by where Whisper says a word ends
        wav = f'{b}/heard.wav'
        if not fresh(wav, src):
            run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vn', '-ac', '1', '-ar', '16000', wav])
        heard = loudness(wav); words = tighten(words, heard)
    cuts = []
    if smart and words:                                 # editor brain: drop fillers and retakes, then cut those spans out
        from .brain import smart_cut
        spoken = words
        words, cuts = smart_cut(words)
        back = lambda w: any(a <= float(start or 0) + (w['t0'] + w['t1']) / 2 < b for a, b in MINE['keep'])
        words = sorted([w for w in words if not back(w)] + [w for w in spoken if back(w)], key=lambda w: w['t0'])      # a filler you brought back
        json.dump(cuts, open(f'{b}/cuts.json', 'w'), indent=1)
        log(f'smart cut: {len(cuts)} fillers/retakes removed')
    segs = segments(words, info['dur'], cut)
    if heard:
        segs = drop_silence(segs, heard)
    for c in cuts:                                      # subtract each cut span from the kept segments
        a0, a1 = c['t0'] - 0.02, c['t1'] + 0.02
        segs = without(segs, a0, a1)
    if MINE['drop'] or MINE['keep']:
        off = float(start or 0)
        words = [w for w in words if not any(a <= off + (w['t0'] + w['t1']) / 2 < b for a, b in MINE['drop'])]
        segs = by_hand(segs, off, info['dur'])
    m, dur = cutmap(segs)
    cx = speaker_x(src, b, info) if not light and info['w'] / info['h'] > W / H + 0.01 else 0.5
    if lock and isinstance(cx, list):                   # locked-off camera inside each shot (effects that need a still background)
        med = {}
        for t, x, k in cx:
            med.setdefault(k, []).append(x)
        cx = [[t, round(sorted(med[k])[len(med[k]) // 2], 3), k] for t, x, k in cx]
    if not light:
        render_cam(src, b, assets, info, segs, W, H, cx)
    cw = []
    for w in words:
        t0, t1 = to_cut(w['t0'], m, dur), to_cut(w['t1'], m, dur)
        if t1 - t0 > 0.02:
            cw.append(dict(w=w['w'], t0=t0, t1=t1, db=w.get('db', -30)))
    json.dump(dict(segments=m, duration=dur, W=W, H=H, words=cw), open(f'{b}/timeline.json', 'w'), indent=0)
    log(f'{fmt} {W}x{H}: {info["dur"]:.1f}s -> {dur:.1f}s after silence cut, {len(cw)} words')
    if cut_person and not light:
        cutout(b, assets, W, H)
    shots = []                                          # output times where the camera shot changes
    if isinstance(cx, list):
        prev = None
        for t, x, k in cx:
            if k != prev and t > 0:
                shots.append(to_cut(t, m, dur))
            prev = k
    return dict(W=W, H=H, dur=dur, words=cw, work=work, assets=assets, build=b, src=src, segs=m, src_words=words, cuts=cuts, shots=shots)
