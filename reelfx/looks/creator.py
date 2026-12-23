"""CREATOR look: the author's energetic talking-head style (from the "two minds" and "desk" reels).

- a hook title types on at the top for the opening line (or --hook "TEXT")
- heavy Montserrat Black uppercase captions with a thick black outline, typed on letter by letter
- hero words land in a white box (black text, bigger); one strong keyword per block turns yellow and bigger
- blocks with a hero word jump beside the speaker, stacked big; the rest sit low and centred
- emoji spring in above blocks whose words have an obvious one (mind 🧠, money 💰, fast ⚡, win 🏆, no ❌ ...)
- a soft white flash and a punch-in on every hero word; pop/click SFX under the voice

Plan (editable): <work>/build/plan_creator.json - "hook", "blocks" (t0, t1, words, side, emoji), "heroes",
"keys" (yellow words). Delete it or pass --replan to regenerate."""
import html, json, os, re
from ..safezone import cap_box
from .. import mine, project, sfx as SFX
from ..util import log
from .common import clean, groups, letters, score, STOP

YELLOW = '#FFD60A'
EMOJI = [  # (word stems, emoji) - first match wins; kept to obvious, literal ones
    (('mind', 'brain', 'smart', 'think', 'idea'), '🧠'), (('money', 'rich', 'paisa', 'paise', 'dollar', 'salary', 'earn'), '💰'),
    (('fast', 'faster', 'quick', 'speed', 'instant'), '⚡'), (('win', 'winner', 'advantage', 'best', 'champion'), '🏆'),
    (('no', 'not', 'never', 'wrong', 'na', 'nahi', 'fail', 'failure'), '❌'), (('time', 'late', 'years', 'saal', 'clock'), '⏰'),
    (('love', 'heart', 'pyaar'), '❤️'), (('fire', 'crazy', 'insane', 'hot'), '🔥'), (('ai', 'robot', 'chatgpt', 'machine'), '🤖'),
    (('see', 'look', 'watch', 'proof', 'dekho'), '👀'), (('secret', 'quiet', 'hidden'), '🤫'), (('goal', 'target', 'aim'), '🎯'),
    (('laugh', 'funny', 'joke'), '😂'), (('creative', 'art', 'design'), '🎨'), (('work', 'job', 'naukri'), '💼'),
    (('why', 'what', 'how', 'kya', 'kyun'), '🤔'),
]


def emoji_for(words):
    for w in words:
        c = clean(w).lower()
        for stems, e in EMOJI:
            if c in stems:
                return e
    return None


def plan(tl, dur, words=None, hook=None):
    ws = tl['words']
    if not ws:
        return dict(hook=hook or '', hook_t1=1.8, blocks=[], heroes=[], keys=[])
    med = sorted(x.get('db', -30) for x in ws)[len(ws) // 2]
    want = {w.upper() for w in words} if words else None
    # hook: the opening sentence (max 7 words), shown at the top while it is spoken
    first = []
    for w in ws:
        first.append(w)
        if w['w'].rstrip()[-1:] in '.?!' or len(first) >= 7:
            break
    hook_t1 = min(max(first[-1]['t1'] + 0.3, 1.6), 3.0)
    hook = hook or ' '.join(clean(w['w']) for w in first)
    heroes = [round(w['t0'], 3) for w in ws if want and clean(w['w']).upper() in want]
    if not want:                                         # auto: the strongest word every ~4 s
        cand = sorted(ws, key=lambda w: -score(w, med))
        for w in cand:
            if score(w, med) > 12 and all(abs(w['t0'] - h) > 4 for h in heroes):
                heroes.append(round(w['t0'], 3))
        heroes.sort()
    blocks, keys, side_n = [], [], 0
    gs = groups(ws, max_words=4, max_chars=24)
    for i, g in enumerate(gs):
        t0 = g[0]['t0']
        t1 = min(g[-1]['t1'] + 0.3, gs[i + 1][0]['t0'] - 0.05) if i + 1 < len(gs) else min(g[-1]['t1'] + 0.6, dur)
        has_hero = any(abs(w['t0'] - h) < 0.02 for w in g for h in heroes)
        side = None
        if has_hero:
            side = 'L' if side_n % 2 == 0 else 'R'; side_n += 1
        else:                                            # one yellow keyword in a block, if it's a strong word
            best = max(g, key=lambda w: score(w, med))
            if score(best, med) > 11 and clean(best['w']).lower() not in STOP:
                keys.append(round(best['t0'], 3))
        blocks.append(dict(t0=round(t0, 3), t1=round(t1, 3), side=side, emoji=emoji_for([w['w'] for w in g]),
                           words=[dict(w=clean(w['w']) or w['w'].strip(), t=round(w['t0'], 3)) for w in g]))
    # emoji: at most one every ~4 s, never the same one twice in a row, so they stay a punctuation mark
    last, prev = -9, None
    for b in blocks:
        if b['emoji'] and b['t0'] - last >= 4.0 and b['t0'] > hook_t1 and b['emoji'] != prev:
            last, prev = b['t0'], b['emoji']
        else:
            b['emoji'] = None
    return dict(hook=hook, hook_t1=round(hook_t1, 3), blocks=blocks, heroes=heroes, keys=keys)


def build(r, replan=False, captions=True, words=None, hook=None):
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    pf = f'{b}/plan_creator.json'
    if replan or words or hook or not os.path.exists(pf):
        json.dump(plan(tl, dur, words, hook), open(pf, 'w'), indent=1)
    P = mine.words(json.load(open(pf)), work)
    k = min(W, H) / 1080
    wide = W > H
    snd = SFX.write_all(A)
    stroke = f'-webkit-text-stroke:{max(2, round(3 * k))}px rgba(0,0,0,.9); paint-order:stroke fill;'
    css = f'''      #cam {{ transform-origin:50% 35%; }}
      .tx {{ font-family:"Montserrat", sans-serif; font-weight:900; text-transform:uppercase; color:#fff; letter-spacing:-0.01em; line-height:1.1;
             {stroke} text-shadow:0 {round(4 * k)}px 0 rgba(0,0,0,.5), 0 {round(10 * k)}px {round(34 * k)}px rgba(0,0,0,.65); }}
      .wd {{ display:inline-block; white-space:nowrap; margin:0 0.12em; }}
      .wd.key {{ color:{YELLOW}; font-size:1.25em; }}
      .wd.bx {{ color:#0d0d0d; -webkit-text-stroke:0; text-shadow:none; font-size:1.32em; padding:0 0.14em; margin:0.06em 0.1em; border-radius:0.12em;
                background-image:linear-gradient(#fff,#fff); background-repeat:no-repeat; background-size:100% 100%; box-shadow:0 10px 30px rgba(0,0,0,.35); }}
      .blk {{ position:absolute; z-index:20; }}
      .blk.low {{ {cap_box(W, H, H * 0.80)} text-align:center; font-size:{round((58 if not wide else 66) * k)}px; }}
      .blk.L, .blk.R {{ top:{round(H * (0.50 if not wide else 0.30))}px; width:{round(W * (0.62 if not wide else 0.42))}px; font-size:{round((80 if not wide else 84) * k)}px; line-height:1.05; }}
      .blk.L {{ left:{round(36 * k)}px; text-align:left; }}
      .blk.R {{ right:{round(W * 0.12) if H > W * 1.5 else round(36 * k)}px; text-align:right; }}
      .blk.L .wd, .blk.R .wd {{ display:table; margin:0.04em 0; }}
      .blk.R .wd {{ margin-left:auto; }}
      .ic {{ display:block; font-size:{round(150 * k)}px; line-height:1; margin-bottom:{round(14 * k)}px; filter:drop-shadow(0 12px 26px rgba(0,0,0,.5)); -webkit-text-stroke:0; text-shadow:none; }}
      .blk.low .ic {{ margin:0 auto {round(14 * k)}px; }}
      .blk.R .ic {{ margin-left:auto; }}
      #hook {{ position:absolute; left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * (0.125 if H > W * 1.5 else 0.075))}px; text-align:center; z-index:25; font-size:{round(min(112 * k, W * 0.9 / max(len(P["hook"]) * 0.32, 1)))}px; line-height:1.0; letter-spacing:-0.02em; }}
      #flash {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:#fff; opacity:0; z-index:40; }}'''
    body = [f'      <video id="cam" class="clip full" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video>']
    js, sounds = [], []
    heroes, keys = P['heroes'], P['keys']
    chars = lambda s: ''.join(f'<span class="c">{html.escape(ch)}</span>' for ch in letters(s))
    if P['hook']:
        body.append(f'      <div id="hook" class="clip tx" data-start="0" data-duration="{P["hook_t1"] + 0.2:.3f}" data-track-index="8">{chars(P["hook"].upper())}</div>')
        js += [f'tl.fromTo("#hook .c", {{opacity:0}}, {{opacity:1, duration:0.01, stagger:{min(0.04, P["hook_t1"] * 0.5 / max(len(P["hook"]), 1)):.3f}, ease:"none"}}, 0.1);',
               f'tl.to("#hook", {{opacity:0, filter:"blur(8px)", duration:0.16, ease:"power2.in"}}, {P["hook_t1"]:.3f});']
    if captions:
        for i, bl in enumerate(P['blocks']):
            if bl['t1'] <= P['hook_t1'] - 0.05 and bl['side'] is None and P['hook']:
                continue                                 # the hook already says the opening words
            cls = bl['side'] or 'low'
            spans = []
            for w in bl['words']:
                kind = 'bx' if any(abs(w['t'] - h) < 0.02 for h in heroes) else 'key' if any(abs(w['t'] - x) < 0.02 for x in keys) else ''
                spans.append(f'<span class="wd {kind}" data-t="{w["t"]:.3f}">{chars(w["w"].upper())}</span>')
            ic = f'<span class="ic">{bl["emoji"]}</span>' if bl.get('emoji') else ''
            fit = ''
            if cls in ('L', 'R'):                          # a long word beside you must fit its column (and stay clear of the app's buttons)
                widest = max(len(w['w']) * (1.32 if 'bx' in sp else 1.25 if 'key' in sp else 1) for w, sp in zip(bl['words'], spans))
                base = (80 if not wide else 84) * k
                need = widest * 0.74 * base
                col = W * (0.62 if not wide else 0.42)
                if need > col:
                    fit = f' style="font-size:{base * col / need:.0f}px"'
            body.append(f'      <div id="b{i}" class="blk clip tx {cls}"{fit} data-start="{bl["t0"]:.3f}" data-duration="{max(bl["t1"] - bl["t0"], 0.1):.3f}" data-track-index="{10 + i % 2}">{ic}{"".join(spans)}</div>')
            n = sum(len(w['w']) for w in bl['words'])
            st = min(0.026, max(bl['t1'] - bl['t0'] - 0.2, 0.1) * 0.5 / max(n, 1))
            if bl.get('emoji'):
                js.append(f'tl.fromTo("#b{i} .ic", {{scale:0, rotation:-18}}, {{scale:1, rotation:0, duration:0.4, ease:"back.out(2.4)"}}, {bl["t0"]:.3f});')
                sounds.append((bl['t0'], snd['pop'], 0.15, 0.3))
            if cls == 'low':
                js.append(f'tl.fromTo("#b{i} .c", {{opacity:0}}, {{opacity:1, duration:0.01, stagger:{st:.3f}, ease:"none"}}, {bl["t0"] + 0.02:.3f});')
            else:                                        # side blocks: words spring in one by one, on their own time
                js.append(f'document.querySelectorAll("#b{i} .wd").forEach((w) => tl.fromTo(w, {{opacity:0, scale:0.4, y:24}}, {{opacity:1, scale:1, y:0, duration:0.32, ease:"back.out(2.2)"}}, Math.max(+w.dataset.t - 0.05, {bl["t0"]:.3f})));')
                js.append(f'tl.set("#b{i} .c", {{opacity:1}}, {bl["t0"]:.3f});')
            js.append(f'document.querySelectorAll("#b{i} .wd.key, #b{i} .wd.bx").forEach((w) => tl.fromTo(w, {{scale:1.3}}, {{scale:1, duration:0.3, ease:"expo.out", immediateRender:false}}, +w.dataset.t));')
            js.append(f'document.querySelectorAll("#b{i} .wd.bx").forEach((w) => tl.fromTo(w, {{backgroundSize:"0% 100%"}}, {{backgroundSize:"100% 100%", duration:0.25, ease:"power3.out", immediateRender:false}}, +w.dataset.t));')
            js.append(f'tl.to("#b{i}", {{opacity:0, filter:"blur(6px)", duration:0.14, ease:"power2.in"}}, {max(bl["t1"] - 0.14, bl["t0"]):.3f});')
    # hero moments: a soft white flash and a punch-in that eases back out
    body.append(f'      <div id="flash" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="30"></div>')
    for h in heroes:
        js += [f'tl.fromTo("#flash", {{opacity:0.32}}, {{opacity:0, duration:0.22, ease:"power2.out", immediateRender:false}}, {h:.3f});',
               f'tl.fromTo("#cam", {{scale:1.0}}, {{scale:1.09, duration:0.18, ease:"power3.out", immediateRender:false}}, {h:.3f});',
               f'tl.to("#cam", {{scale:1.0, duration:0.9, ease:"power2.inOut"}}, {h + 1.2:.3f});']
        sounds.append((max(h - 0.02, 0), snd['click'], 0.5, 0.5))
    js.insert(0, 'tl.set("#cam", {scale:1}, 0); tl.set("#flash", {opacity:0}, 0);')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-creator')
    log(f'creator: hook "{P["hook"]}", {len(P["blocks"])} blocks, {len(heroes)} heroes, {sum(1 for x in P["blocks"] if x.get("emoji"))} emoji')
    sides = [x['t0'] + 0.5 for x in P['blocks'] if x['side']][:3]
    emo = [x['t0'] + 0.45 for x in P['blocks'] if x.get('emoji')][:2]
    times = [0.8] + sides + emo + [dur * 0.5, dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
