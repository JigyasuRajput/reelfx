"""KEYNOTE look: cinematic, professional product-film editing with live motion graphics behind the speaker.

The kit (all drawn in code):
  film       the clip full frame: cinematic grade, letterbox bars that slide in, film grain, an anamorphic flare streak,
             a slow push-in
  stage      the speaker cut out (rim light, contact shadow) in front of motion graphics drawn on a canvas every frame:
             perspective grid floor moving toward the camera, hologram rings turning around the speaker, flowing wave
             lines, a light beam behind the head, drifting light particles, a scan line; the hero word as giant
             outlined type scrolling behind the speaker
  titles     a small-caps kicker over a big serif-italic word with a thin rule (film beats)
  name       a lower third that draws itself (--name / --title)
  stats      numbers that are said count up in thin display type with a rule and a label
  flare      light-leak transition: a warm bloom sweeps across with an exposure lift
  subtitles  refined sentence-case subtitles that brighten word by word
  sounds     swooshes on transitions, soft clicks on titles (asset library)

Plan (editable, OUTPUT seconds): <work>/build/plan_keynote.json
  palette  ion | ember | mono
  beats    [{t0, t1, scene: film|stage, in: cut|flare|zoom}]
  words    [{text, kicker, t0, t1, place: behind|title}]
  stats    [{text, label, t0, t1}]
  name     {text, title, t0, t1} or null
  captions true/false"""
import html, json, math, os, re
from ..safezone import cap_box, safe_top
from .. import mine, project, sfx as SFX
from ..util import log
from .common import clean, groups, STOP
from . import papercut

PALETTES = {
    'ion': dict(accent='#7fd8ff', deep='#04070f', glow='rgba(110,200,255,.9)', warm='#ffb070'),
    'ember': dict(accent='#ff8a3d', deep='#0b0604', glow='rgba(255,140,60,.9)', warm='#ffd39a'),
    'mono': dict(accent='#e8e8e8', deep='#050505', glow='rgba(255,255,255,.85)', warm='#ffffff'),
}
SOUNDS = {'whoosh': ['swoosh'], 'click': ['soft click', 'click'], 'flap': ['split flap', 'tick']}
UNITS = {'million': 'M', 'millions': 'M', 'billion': 'B', 'billions': 'B', 'thousand': 'K', 'percent': '%'}


def plan(tl, dur, trk, W, H, palette='ember', words=None, rolls=(), name=None, title=None):
    P = papercut.plan(tl, dur, trk, W, H, 'kraft', words, rolls)
    in_roll = lambda b: sum(max(0, min(b['t1'], z) - max(b['t0'], a)) for a, z in rolls) > (b['t1'] - b['t0']) * 0.5
    trans = {'scissors': 'flare', 'stack': 'zoom', 'cut': 'cut'}
    beats = [dict(t0=b['t0'], t1=b['t1'], scene='film' if in_roll(b) or b['scene'] != 'sticker' else 'stage',
                  **{'in': trans.get(b.get('in'), 'cut')}) for b in P['beats']]
    if beats and beats[0]['scene'] == 'stage':
        beats[0]['scene'] = 'film'
    ws = tl['words']
    out_words = []
    for w in P['words']:
        k = min(range(len(ws)), key=lambda i: abs(ws[i]['t0'] - w['t0'] - 0.08)) if ws else 0
        kick = ' '.join(clean(x['w']).lower() for x in ws[max(0, k - 3):k] if clean(x['w']) and clean(x['w']).lower() not in STOP)[:28]
        out_words.append(dict(text=w['text'], kicker=kick, t0=w['t0'], t1=w['t1'], place='behind' if w['place'] == 'behind' else 'title'))
    stats, last = [], -9.0
    for k, w in enumerate(ws):
        c = clean(w['w'])
        if not re.search(r'\d', c) or w['t0'] - last < 4 or w['t0'] > dur - 1.2:
            continue
        nxt = clean(ws[k + 1]['w']).lower() if k + 1 < len(ws) else ''
        label = ' '.join(clean(x['w']).lower() for x in ws[k + 1 + (1 if nxt in UNITS else 0):k + 4] if clean(x['w']))[:26]
        stats.append(dict(text=c + UNITS.get(nxt, ''), label=label, t0=round(w['t0'] - 0.05, 3), t1=round(min(w['t0'] + 2.6, dur - 0.05), 3)))
        last = w['t0']
    nm = dict(text=name, title=title or '', t0=0.9, t1=round(min(4.4, dur - 0.2), 3)) if name else None
    # the spiral: one whole sentence of 2.6-4.8 s in the middle of the clip, its words on a turning 3D helix
    from .. import brain
    spiral = None
    cands = []
    for sn in (brain.sentences(ws) if ws else []):
        a, z = sn[0]['t0'], sn[-1]['t1']
        if a >= max(4.0, dur * 0.2) and z <= dur - 2.0 and 2.6 <= z - a <= 4.8 and 5 <= len(sn) <= 14:
            cands.append((abs((a + z) / 2 - dur * 0.55), sn))
    if not cands:                                       # no clean sentence: take ~3.5 s of words from the middle
        mid = [w for w in ws if dur * 0.4 <= w['t0'] <= dur * 0.4 + 3.6]
        if len(mid) >= 5:
            cands = [(0, mid)]
    if cands:
        sn = min(cands, key=lambda c: c[0])[1]
        a, z = round(sn[0]['t0'] - 0.25, 3), round(min(sn[-1]['t1'] + 0.35, dur - 0.5), 3)
        spiral = dict(t0=a, t1=z, words=[dict(w=clean(w['w']) or w['w'].strip(), t=round(w['t0'], 3)) for w in sn])
        nb = []
        for bt in beats:                                 # carve the spiral out of the beats
            if bt['t1'] <= a or bt['t0'] >= z:
                nb.append(bt); continue
            if bt['t0'] < a - 0.6:
                nb.append(dict(bt, t1=a))
            if bt['t1'] > z + 0.6:
                nb.append(dict(bt, t0=z, **{'in': 'flare'}))
        nb.append(dict(t0=a, t1=z, scene='spiral', **{'in': 'cut'}))
        nb.sort(key=lambda x: x['t0'])
        for i in range(len(nb) - 1):                     # keep them contiguous
            nb[i]['t1'] = nb[i + 1]['t0']
        nb[-1]['t1'] = round(dur, 3)
        beats = nb
        out_words = [w for w in out_words if not (a - 0.3 <= w['t0'] <= z)]
        stats = [x for x in stats if not (a - 0.3 <= x['t0'] <= z)]
    if not any(bt['scene'] == 'stage' for bt in beats):
        ok = [i for i, bt in enumerate(beats) if i > 0 and bt['scene'] == 'film' and not in_roll(bt) and bt['t1'] - bt['t0'] >= 2.2
              and not any(x['scene'] == 'spiral' and abs(j - i) <= 1 for j, x in enumerate(beats))]
        if ok:
            i = max(ok, key=lambda i: beats[i]['t1'] - beats[i]['t0'])
            beats[i]['scene'] = 'stage'
    for w in out_words:
        sc = next((bt['scene'] for bt in beats if bt['t0'] <= w['t0'] < bt['t1']), 'film')
        w['place'] = 'behind'                            # cinematic type behind the head, in film and stage beats alike
    return dict(palette=palette, captions=True, beats=beats, words=out_words, stats=stats, name=nm, spiral=spiral)


MG_JS = r'''
(function(){
  const cv = document.getElementById("mg"); if (!cv) return;
  const g = cv.getContext("2d"), W = cv.width, H = cv.height, K = W / 1080;
  const A = MG.accent, R = MG.rgb;
  let s = 7; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  const parts = Array.from({length: 90}, () => ({x: rnd() * W, y: rnd() * H, r: 0.6 + rnd() * 2.6, v: 8 + rnd() * 26, p: rnd() * 6.28}));
  function draw(t){
    g.clearRect(0, 0, W, H);
    // deep background with a glow behind the speaker
    let bg = g.createRadialGradient(W / 2, H * 0.42, 10, W / 2, H * 0.45, H * 0.75);
    bg.addColorStop(0, "rgba(" + R + ",0.42)"); bg.addColorStop(0.45, "rgba(" + R + ",0.12)"); bg.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = MG.deep; g.fillRect(0, 0, W, H); g.fillStyle = bg; g.fillRect(0, 0, W, H);
    // light beam from above
    g.save(); g.globalCompositeOperation = "screen";
    let bm = g.createLinearGradient(W / 2, 0, W / 2, H * 0.8);
    bm.addColorStop(0, "rgba(" + R + "," + (0.38 + 0.08 * Math.sin(t * 1.3)) + ")"); bm.addColorStop(1, "rgba(" + R + ",0)");
    g.fillStyle = bm; g.beginPath(); g.moveTo(W * 0.42, 0); g.lineTo(W * 0.58, 0); g.lineTo(W * 0.92, H * 0.8); g.lineTo(W * 0.08, H * 0.8); g.closePath(); g.fill();
    g.restore();
    // flowing wave lines (upper half)
    g.lineWidth = 1.4 * K;
    for (let i = 0; i < 22; i++) {
      const y0 = H * (0.08 + i * 0.022), a = 0.12 + 0.22 * Math.sin(i * 0.5 + t * 0.6) ** 2;
      g.strokeStyle = "rgba(" + R + "," + a.toFixed(3) + ")"; g.beginPath();
      for (let x = 0; x <= W; x += 12 * K) {
        const y = y0 + Math.sin(x / (170 * K) + t * 0.9 + i * 0.35) * 26 * K * Math.sin(t * 0.4 + i * 0.2) + Math.sin(x / (61 * K) - t * 1.4 + i) * 6 * K;
        x ? g.lineTo(x, y) : g.moveTo(x, y);
      }
      g.stroke();
    }
    // perspective grid floor moving toward the camera
    const hy = H * 0.55, vx = W / 2;
    g.save(); g.beginPath(); g.rect(0, hy, W, H - hy); g.clip();
    let fl = g.createLinearGradient(0, hy, 0, H); fl.addColorStop(0, "rgba(" + R + ",0)"); fl.addColorStop(1, "rgba(" + R + ",0.12)");
    g.fillStyle = fl; g.fillRect(0, hy, W, H - hy);
    g.lineWidth = 1.2 * K;
    for (let i = -14; i <= 14; i++) {
      g.strokeStyle = "rgba(" + R + ",0.45)"; g.beginPath(); g.moveTo(vx, hy); g.lineTo(vx + i * W * 0.16, H * 1.05); g.stroke();
    }
    const off = (t * 0.55) % 1;
    for (let j = 0; j < 14; j++) {
      const z = (j + off) / 14, y = hy + (H - hy) * Math.pow(z, 2.2);
      g.strokeStyle = "rgba(" + R + "," + (0.1 + 0.6 * z).toFixed(3) + ")"; g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke();
    }
    g.restore();
    // hologram rings turning around the speaker
    const cx = W / 2, cy = H * 0.66;
    for (let r = 0; r < 3; r++) {
      const rx = W * (0.36 + r * 0.12), ry = rx * 0.2;
      g.save(); g.translate(cx, cy); g.rotate(Math.sin(t * 0.3 + r) * 0.05);
      g.setLineDash([18 * K + r * 8 * K, 12 * K]); g.lineDashOffset = -t * (40 + r * 25) * K * (r % 2 ? -1 : 1);
      g.strokeStyle = "rgba(" + R + "," + (0.85 - r * 0.15) + ")"; g.lineWidth = (3.2 - r * 0.6) * K;
      g.shadowColor = A; g.shadowBlur = 12 * K;
      g.beginPath(); g.ellipse(0, 0, rx, ry, 0, 0, 6.2832); g.stroke(); g.restore();
    }
    g.setLineDash([]);
    // scan line
    const sy = ((t / 3.2) % 1) * H;
    let sl = g.createLinearGradient(0, sy - 40 * K, 0, sy + 2 * K); sl.addColorStop(0, "rgba(" + R + ",0)"); sl.addColorStop(1, "rgba(" + R + ",0.28)");
    g.fillStyle = sl; g.fillRect(0, sy - 40 * K, W, 42 * K);
    // particles drifting up
    g.save(); g.globalCompositeOperation = "screen";
    for (const p of parts) {
      const y = ((p.y - t * p.v * K) % H + H) % H, a = 0.25 + 0.55 * Math.abs(Math.sin(t * 1.7 + p.p));
      g.fillStyle = "rgba(" + R + "," + a.toFixed(2) + ")"; g.beginPath(); g.arc(p.x + Math.sin(t * 0.7 + p.p) * 10 * K, y, p.r * K, 0, 6.2832); g.fill();
    }
    g.restore();
  }
  draw(0);
  tl.to({}, {duration: MG.dur, ease: "none", onUpdate: () => draw(tl.time())}, 0);
})();
'''


def build(r, replan=False, captions=True, words=None, palette=None, name=None, title=None):
    from .fx3d import track
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    trk_f = f'{b}/track.json'
    if not os.path.exists(trk_f) or os.path.getmtime(trk_f) < os.path.getmtime(f'{A}/cutout.webm') or len(json.load(open(trk_f))[0]) < 5:
        json.dump(track(f'{A}/cutout.webm', W, H, dur), open(trk_f, 'w'))
    trk = json.load(open(trk_f))
    rf = f'{b}/broll.json'
    if not os.path.exists(rf) or os.path.getmtime(rf) < os.path.getmtime(f'{A}/cutout.webm'):
        json.dump(papercut.rolls_from(f'{A}/cutout.webm', W, H, dur), open(rf, 'w'))
    rolls = json.load(open(rf))
    pf = f'{b}/plan_keynote.json'
    if replan or words or palette or name or not os.path.exists(pf):
        json.dump(plan(tl, dur, trk, W, H, palette or 'ember', words, rolls, name, title), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    pal = PALETTES.get(P.get('palette'), PALETTES['ember'])
    rgb = ','.join(str(int(pal['accent'][i:i + 2], 16)) for i in (1, 3, 5))
    port = H > W; k = W / 1080 if port else H / 1080
    snd = papercut.library_sounds(A, SFX.write_all(A), SOUNDS, 'keynote')
    cue = lambda nm, i, length, vol: papercut.cue(snd, nm, i, length, vol) if nm in snd else None
    beats = sorted(P['beats'], key=lambda x: x['t0'])
    scene_at = lambda t: next((bt['scene'] for bt in beats if bt['t0'] <= t < bt['t1']), beats[-1]['scene'])
    head = lambda t: min(trk, key=lambda row: abs(row[0] - t))
    bar = round(H * (0.075 if port else 0.1))
    noise = ("url(\"data:image/svg+xml,%3Csvg viewBox='0 0 300 300' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' "
             "baseFrequency='0.95' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")")
    css = f'''      @font-face {{ font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }}
      @font-face {{ font-family:"Playfair"; src:url("assets/fonts/PlayfairDisplay-Italic.ttf"); font-style:italic; font-weight:400 900; }}
      .layer {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #camwrap {{ transform-origin:50% 40%; }}
      #cam {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; object-fit:cover; }}
      #mg {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #cutwrap {{ filter:drop-shadow(0 0 {max(1, round(2 * k))}px rgba({rgb},.55)) drop-shadow(0 0 {round(18 * k)}px rgba({rgb},.25)) drop-shadow(0 {round(40 * k)}px {round(50 * k)}px rgba(0,0,0,.6)); }}
      #cut {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; transform:scale(0.8); transform-origin:50% 100%; }}
      .bar {{ position:absolute; left:0; width:{W}px; height:{bar}px; background:#000; }}
      #grain {{ background:{noise}; background-size:{round(260 * k)}px; opacity:.09; mix-blend-mode:overlay; pointer-events:none; }}
      #vig {{ background:radial-gradient(ellipse at 50% 45%, rgba(0,0,0,0) 50%, rgba(0,0,0,.5) 100%); pointer-events:none; }}
      .streak {{ position:absolute; left:-30%; width:160%; height:{max(2, round(4 * k))}px; mix-blend-mode:screen; pointer-events:none;
                 background:linear-gradient(90deg, rgba({rgb},0), rgba({rgb},.0) 20%, rgba({rgb},.85) 50%, rgba({rgb},0) 80%);
                 box-shadow:0 0 {round(20 * k)}px rgba({rgb},.8); opacity:0; }}
      .flare {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; mix-blend-mode:screen; pointer-events:none; opacity:0;
                background:radial-gradient(ellipse 40% 60% at 50% 50%, rgba(255,240,220,.95), rgba(255,170,90,.55) 35%, rgba(255,120,60,0) 70%); }}
      .bigword {{ position:absolute; left:0; white-space:nowrap; font-family:"Unbounded", sans-serif; font-weight:900; line-height:1; letter-spacing:-0.02em;
                  color:rgba({rgb},.10); -webkit-text-stroke:{max(2, round(4 * k))}px rgba({rgb},.95); text-shadow:0 0 {round(40 * k)}px rgba({rgb},.55); }}
      .title {{ position:absolute; left:{round(W * 0.08)}px; color:#fff; }}
      .title .kick {{ font-family:"Montserrat", sans-serif; font-weight:600; font-size:{round(26 * k)}px; letter-spacing:0.42em; text-transform:uppercase; opacity:.85; }}
      .title .rule {{ width:{round(W * 0.22)}px; height:{max(1, round(2 * k))}px; background:{pal["accent"]}; margin:{round(18 * k)}px 0 {round(10 * k)}px; transform-origin:0 50%; box-shadow:0 0 {round(12 * k)}px {pal["glow"]}; }}
      .title .big {{ font-family:"Playfair", serif; font-style:italic; font-weight:700; line-height:0.95; text-shadow:0 {round(6 * k)}px {round(30 * k)}px rgba(0,0,0,.55); }}
      .lower {{ position:absolute; left:{round(W * 0.08)}px; color:#fff; }}
      .lower .n {{ font-family:"Montserrat", sans-serif; font-weight:700; font-size:{round(40 * k)}px; letter-spacing:0.02em; }}
      .lower .t {{ font-family:"Montserrat", sans-serif; font-weight:500; font-size:{round(24 * k)}px; letter-spacing:0.3em; text-transform:uppercase; opacity:.8; margin-top:{round(8 * k)}px; }}
      .lower .rule {{ width:{round(W * 0.3)}px; height:{max(1, round(2 * k))}px; background:{pal["accent"]}; margin-bottom:{round(14 * k)}px; transform-origin:0 50%; box-shadow:0 0 {round(12 * k)}px {pal["glow"]}; }}
      .stat {{ position:absolute; right:{round(W * 0.08)}px; text-align:right; color:#fff; }}
      .stat .n {{ font-family:"Unbounded", sans-serif; font-weight:200; font-size:{round(130 * k)}px; line-height:1; letter-spacing:-0.04em; }}
      .stat .rule {{ height:{max(1, round(2 * k))}px; background:{pal["accent"]}; margin:{round(14 * k)}px 0 {round(10 * k)}px auto; width:{round(W * 0.3)}px; transform-origin:100% 50%; }}
      .stat .l {{ font-family:"Montserrat", sans-serif; font-weight:600; font-size:{round(24 * k)}px; letter-spacing:0.34em; text-transform:uppercase; opacity:.85; }}
      .sub {{ position:absolute; {cap_box(W, H, H * 0.82)} text-align:center;
              font-family:"Montserrat", sans-serif; font-weight:600; font-size:{round((44 if port else 38) * k)}px; line-height:1.25; color:#fff;
              letter-spacing:0.01em; text-shadow:0 {round(2 * k)}px {round(14 * k)}px rgba(0,0,0,.85); }}
      .sub .w {{ opacity:.45; }}
      .bh {{ position:absolute; left:0; width:{W}px; text-align:center; color:#fff; white-space:nowrap; }}
      .bh .kick {{ font-family:"Montserrat", sans-serif; font-weight:600; font-size:{round(30 * k)}px; letter-spacing:0.5em; text-transform:uppercase; opacity:.9; }}
      .bh .big {{ font-family:"Playfair", serif; font-style:italic; font-weight:800; line-height:0.9; letter-spacing:-0.01em;
                  text-shadow:0 0 {round(40 * k)}px {pal["glow"]}, 0 {round(8 * k)}px {round(30 * k)}px rgba(0,0,0,.45); }}
      #orange {{ background:radial-gradient(ellipse at 25% 20%, #ffd2a8 0%, #ff8a3d 38%, #f2601a 75%, #c9440d 100%); }}
      #orange .ray {{ position:absolute; left:-20%; top:-30%; width:70%; height:160%; transform:rotate(22deg); mix-blend-mode:soft-light;
                      background:linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,.55), rgba(255,255,255,0)); }}
      #orange .lines {{ position:absolute; inset:0; opacity:.18;
                        background:repeating-linear-gradient(90deg, rgba(255,255,255,.7) 0 {max(1, round(1.5 * k))}px, rgba(255,255,255,0) {max(1, round(1.5 * k))}px {round(120 * k)}px); }}
      #camwrap {{ overflow:hidden; }}
      #spiral {{ perspective:{round(1300 * k)}px; }}
      #spiral .hx {{ position:absolute; left:{round(W * 0.3)}px; top:{round(H * 0.47)}px; width:0; height:0; transform-style:preserve-3d; }}
      #spiral .sw {{ position:absolute; left:0; top:0; white-space:nowrap; backface-visibility:hidden; -webkit-backface-visibility:hidden;
                     font-family:"Unbounded", sans-serif; font-weight:800; text-transform:uppercase; color:#fff; opacity:.4;
                     text-shadow:0 {round(6 * k)}px {round(24 * k)}px rgba(120,30,0,.45); }}'''
    body = ['      <div id="stage" class="layer" data-layout-allow-overflow data-layout-allow-overlap>',
            f'      <canvas id="mg" class="clip" width="{W}" height="{H}" data-start="0" data-duration="{dur:.3f}" data-track-index="1"></canvas>']
    js, late, sounds = [], [], []
    # giant outlined words scrolling behind the speaker (stage beats)
    for i, wd in enumerate(P.get('words', [])):
        if wd.get('place') != 'behind' or scene_at(wd['t0'] + 0.05) != 'stage':
            continue
        a, z = wd['t0'], wd['t1']
        fs = H * (0.2 if port else 0.3)
        tw = len(wd['text']) * fs * 0.78
        top = safe_top(W, H, max(H - (H - head(a + 0.3)[2]) * 0.8 - fs * 0.55, bar + H * 0.01))
        txt = html.escape(wd['text'])
        body.append(f'      <div id="bw{i}" class="clip bigword" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{2 + i % 2}" '
                    f'style="top:{top:.0f}px;font-size:{fs:.0f}px">{txt}&nbsp;&nbsp;{txt}&nbsp;&nbsp;{txt}</div>')
        js += [f'tl.fromTo("#bw{i}", {{x:{W * 0.15:.0f}, opacity:0}}, {{x:{-tw * 0.9:.0f}, opacity:1, duration:{z - a:.3f}, ease:"none"}}, {a:.3f});',
               f'tl.to("#bw{i}", {{opacity:0, duration:0.3}}, {max(z - 0.3, a + 0.4):.3f});']
    body.append(f'      <div id="cutwrap" class="layer"><video id="cut" class="clip" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" '
                f'data-track-index="5" muted data-layout-allow-occlusion></video></div>')
    body.append(f'      <div id="orange" class="layer" style="opacity:0"><div class="lines"></div><div class="ray"></div></div>')
    film_words, film_js = [], []
    for i, wd in enumerate(P.get('words', [])):            # cinematic type behind the head in film beats
        if scene_at(wd['t0'] + 0.05) != 'film':
            continue
        a, z = wd['t0'], wd['t1']
        fs = min(H * (0.13 if port else 0.2), W * 0.92 / max(len(wd['text']) * 0.5, 1))
        top = safe_top(W, H, max(head(a + 0.3)[2] - fs * 0.85, bar + H * 0.012))
        if H > W * 1.5:                                # the camera layer zooms up to 1.28x round 40% height on film beats: stay below the top bar after it
            top = max(top, H * 0.4 + (H * 0.135 - H * 0.4) / 1.28)
        film_words.append(f'<div id="fw{i}" class="bh" style="top:{top:.0f}px;opacity:0"><div class="kick">{html.escape(wd.get("kicker", ""))}</div>'
                          f'<div class="big" style="font-size:{fs:.0f}px">{html.escape(wd["text"].capitalize())}</div></div>')
        film_js += [f'tl.set("#fw{i}", {{opacity:1}}, {a:.3f});', f'tl.set("#cutf", {{opacity:1}}, {a:.3f});',
                    f'tl.fromTo("#fw{i} .kick", {{opacity:0, y:{round(-14 * k)}}}, {{opacity:0.9, y:0, duration:0.7, ease:"power3.out"}}, {a:.3f});',
                    f'tl.fromTo("#fw{i} .big", {{opacity:0, y:{round(40 * k)}, scale:1.08, filter:"blur(14px)"}}, {{opacity:1, y:0, scale:1, filter:"blur(0px)", duration:0.7, ease:"power3.out"}}, {a + 0.1:.3f});',
                    f'tl.to("#fw{i}", {{opacity:0, filter:"blur(10px)", duration:0.35}}, {max(z - 0.35, a + 0.7):.3f});',
                    f'tl.set("#cutf", {{opacity:0}}, {z:.3f});']
        c = cue('click', i, 0.5, 0.3)
        if c:
            sounds.append((a, *c))
    js.append('tl.set("#cutf", {opacity:0}, 0);')
    js += film_js
    body.append(f'      <div id="camwrap" class="layer"><video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" '
                f'data-track-index="6" data-has-audio="true"></video>{"".join(film_words)}'
                f'<video id="cutf" class="clip" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="7" muted '
                f'style="position:absolute;left:0;top:0;width:{W}px;height:{H}px" data-layout-allow-occlusion></video></div>')
    body.append('      </div>')
    for i, bt in enumerate(beats):
        a, z, sc = bt['t0'], bt['t1'], bt['scene']
        fx, fy = head(a + 0.3)[1], (head(a + 0.3)[2] + head(a + 0.3)[4]) / 2
        js += [f'tl.set("#camwrap", {{opacity:{0 if sc == "stage" else 1}, scale:1, x:0, y:0, rotationY:0, borderRadius:0, filter:"blur(0px)", '
               f'transformOrigin:"{fx:.0f}px {fy:.0f}px"}}, {a:.3f});',
               f'tl.set("#mg, #cutwrap", {{opacity:{1 if sc == "stage" else 0}}}, {a:.3f});',
               f'tl.set("#orange, #spiral", {{opacity:{1 if sc == "spiral" else 0}}}, {a:.3f});']
        if sc == 'film' and i == 0:                       # the opening: a slow push straight into the face
            js += [f'tl.fromTo("#camwrap", {{scale:1.0}}, {{scale:1.22, duration:1.1, ease:"power3.inOut", immediateRender:false}}, {a + 0.15:.3f});',
                   f'tl.to("#camwrap", {{scale:1.28, duration:{max(z - a - 1.3, 0.2):.3f}, ease:"sine.inOut"}}, {a + 1.25:.3f});']
        elif sc == 'film' and z - a > 1.2:                # slow push-in
            js.append(f'tl.fromTo("#camwrap", {{scale:1.0}}, {{scale:1.07, duration:{z - a:.3f}, ease:"sine.inOut", immediateRender:false}}, {a:.3f});')
        if sc == 'spiral':                                # orange world: the clip flies to the right as a tilted card, words spiral on the left
            s_ = 0.42 if port else 0.4
            cxp, cyp = W * (0.5 if port else 0.56), H * (0.27 if port else 0.2)
            js += [f'tl.fromTo("#orange", {{clipPath:"circle(0% at 76% 45%)"}}, {{clipPath:"circle(150% at 76% 45%)", duration:0.6, ease:"power3.inOut"}}, {a:.3f});',
                   f'tl.set("#camwrap", {{transformOrigin:"0px 0px", transformPerspective:{round(1600 * k)}}}, {a:.3f});',
                   f'tl.to("#camwrap", {{scale:{s_}, x:{cxp:.0f}, y:{cyp:.0f}, rotationY:-14, borderRadius:{round(60 * k / s_)}, duration:0.7, ease:"power3.inOut"}}, {a:.3f});',
                   f'tl.to("#camwrap", {{rotationY:-8, y:{cyp - H * 0.02:.0f}, duration:{max(z - a - 0.8, 0.2):.3f}, ease:"sine.inOut"}}, {a + 0.72:.3f});']
            c = cue('whoosh', i + 5, 1.0, 0.4)
            if c:
                sounds.append((a, *c))
        if sc == 'stage':
            js.append(f'tl.fromTo("#cutwrap", {{scale:1.04, y:{round(20 * k)}}}, {{scale:1, y:0, duration:{min(1.2, z - a):.3f}, ease:"power3.out", immediateRender:false}}, {a:.3f});')
        if bt.get('in') == 'flare' and i > 0:             # light-leak: a warm bloom sweeps across with an exposure lift
            late.append(f'      <div id="fl{i}" class="clip flare" data-start="{a - 0.3:.3f}" data-duration="0.9" data-track-index="{50 + i % 2}"></div>')
            js += [f'tl.fromTo("#fl{i}", {{opacity:0, x:{-W * 0.6:.0f}, scale:1.2}}, {{opacity:1, x:0, scale:1.6, duration:0.3, ease:"power2.in"}}, {a - 0.3:.3f});',
                   f'tl.to("#fl{i}", {{opacity:0, x:{W * 0.5:.0f}, duration:0.55, ease:"power2.out"}}, {a:.3f});']
            c = cue('whoosh', i, 1.0, 0.35)
            if c:
                sounds.append((a - 0.3, *c))
        elif bt.get('in') == 'zoom' and i > 0 and sc == 'film':
            js.append(f'tl.fromTo("#camwrap", {{scale:1.14, filter:"blur({round(10 * k)}px)"}}, {{scale:1.0, filter:"blur(0px)", duration:0.45, ease:"power3.out", immediateRender:false}}, {a:.3f});')
    # letterbox bars, grain, vignette, anamorphic streak
    late += [f'      <div id="vig" class="clip layer" data-start="0" data-duration="{dur:.3f}" data-track-index="20"></div>',
             f'      <div id="bart" class="clip bar" data-start="0" data-duration="{dur:.3f}" data-track-index="21" style="top:0"></div>',
             f'      <div id="barb" class="clip bar" data-start="0" data-duration="{dur:.3f}" data-track-index="22" style="top:{H - bar}px"></div>',
             f'      <div id="stk" class="clip streak" data-start="0" data-duration="{dur:.3f}" data-track-index="23" style="top:{H * 0.33:.0f}px"></div>']
    js += [f'tl.fromTo("#bart", {{y:{-bar}}}, {{y:0, duration:0.8, ease:"power3.out"}}, 0.1);',
           f'tl.fromTo("#barb", {{y:{bar}}}, {{y:0, duration:0.8, ease:"power3.out"}}, 0.1);']
    for j, t in enumerate([x for x in [0.4] + [bt['t0'] + 0.2 for bt in beats if bt['scene'] == 'film'][1:] if x < dur - 1][:6]):
        js += [f'tl.fromTo("#stk", {{opacity:0, x:{-W * 0.3:.0f}}}, {{opacity:0.9, x:0, duration:0.35, ease:"power2.out", immediateRender:false}}, {t:.3f});',
               f'tl.to("#stk", {{opacity:0, x:{W * 0.3:.0f}, duration:0.6, ease:"power2.in"}}, {t + 0.35:.3f});']
    # name lower third
    nm = P.get('name')
    if nm and nm.get('text'):
        a, z = nm['t0'], nm['t1']
        late.append(f'      <div id="nm" class="clip lower" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="34" style="top:{H * (0.62 if port else 0.7):.0f}px">'
                    f'<div class="rule"></div><div class="n">{html.escape(nm["text"])}</div><div class="t">{html.escape(nm.get("title", ""))}</div></div>')
        js += ['tl.fromTo("#nm .rule", {scaleX:0}, {scaleX:1, duration:0.55, ease:"power3.inOut"}, ' + f'{a:.3f});',
               f'tl.fromTo("#nm .n, #nm .t", {{clipPath:"inset(0 100% 0 0)", x:-12}}, {{clipPath:"inset(0 0% 0 0)", x:0, duration:0.6, stagger:0.12, ease:"power3.out"}}, {a + 0.2:.3f});',
               f'tl.to("#nm", {{opacity:0, x:-20, duration:0.35, ease:"power2.in"}}, {z - 0.35:.3f});']
    # stats that count up
    for i, st in enumerate(P.get('stats', [])):
        a, z = st['t0'], st['t1']
        m = re.match(r'([^\d]*)([\d,.]+)(.*)', st['text'])
        late.append(f'      <div id="st{i}" class="clip stat" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{36 + i % 2}" style="top:{H * 0.2:.0f}px">'
                    f'<div class="n" id="stn{i}">{html.escape(st["text"])}</div><div class="rule"></div><div class="l">{html.escape(st.get("label", ""))}</div></div>')
        js += [f'tl.fromTo("#st{i}", {{opacity:0, y:{round(20 * k)}}}, {{opacity:1, y:0, duration:0.45, ease:"power3.out"}}, {a:.3f});',
               f'tl.fromTo("#st{i} .rule", {{scaleX:0}}, {{scaleX:1, duration:0.5, ease:"power3.inOut"}}, {a + 0.1:.3f});',
               f'tl.to("#st{i}", {{opacity:0, duration:0.3}}, {z - 0.3:.3f});']
        if m:
            try:
                val = float(m.group(2).replace(',', '')); dec = len(m.group(2).split('.')[1]) if '.' in m.group(2) else 0
                js.append(f'(function(){{const o={{v:0}};const el=document.getElementById("stn{i}");tl.to(o,{{v:{val},duration:1.0,ease:"power2.out",'
                          f'onUpdate:()=>{{el.textContent={json.dumps(m.group(1))}+o.v.toFixed({dec}).replace(/\\B(?=(\\d{{3}})+(?!\\d))/g,",")+{json.dumps(m.group(3))};}}}},{a + 0.1:.3f});tl.set(o,{{v:0}},0);}})();')
            except ValueError:
                pass
        c = cue('flap', i, 0.9, 0.25)
        if c:
            sounds.append((a + 0.1, *c))
    sp = P.get('spiral')
    if sp and sp.get('words'):
        th, R = 30, W * (0.17 if port else 0.12)
        fs = round((74 if port else 60) * k); dy = fs * 1.22
        fit = lambda w: min(fs, round(W * 0.44 / max(len(w) * 0.78, 1)))
        spans = ''.join(f'<span class="sw" id="sw{j}" style="font-size:{fit(x["w"])}px;transform:translate(-50%,-50%) rotateY({j * th}deg) translateZ({R:.0f}px) translateY({j * dy:.0f}px)">'
                        f'{html.escape(x["w"])}</span>' for j, x in enumerate(sp['words']))
        # 9:16: the column only shows inside the safe band (fading out at the app's top bar and the caption area);
        # its words are cut off there, which the layout check can't see, so they are marked as allowed
        sz = H > W * 1.5
        clip = (f'clip-path:inset({round(H * 0.125)}px 0 {round(H * 0.235)}px 0);-webkit-mask-image:linear-gradient(180deg, transparent {round(H * 0.125)}px, #000 {round(H * 0.19)}px, #000 {round(H * 0.7)}px, transparent {round(H * 0.765)}px)'
                if sz else f'clip-path:inset({bar}px 0 {bar}px 0)')
        if sz:
            spans = spans.replace('<span class="sw"', '<span class="sw" data-layout-allow-safe-zone')
        late.append(f'      <div id="spiral" class="layer" style="opacity:0;{clip}"><div class="hx" id="hx">{spans}</div></div>')
        js.append(f'tl.set("#hx", {{rotationY:{th}, y:{dy}, rotateX:-8}}, 0);')
        for j, x in enumerate(sp['words']):
            t = max(x['t'] - 0.08, sp['t0'] + 0.05)
            js += [f'tl.to("#hx", {{rotationY:{-j * th}, y:{-j * dy:.0f}, duration:0.32, ease:"power3.out"}}, {t:.3f});',
                   f'tl.to("#sw{j}", {{opacity:1, scale:1.12, duration:0.18}}, {t:.3f});',
                   f'tl.to("#sw{j}", {{opacity:0.75, scale:1, duration:0.3}}, {t + 0.35:.3f});']
    # subtitles
    if P.get('captions', True) and captions and tl['words']:
        gs = groups(tl['words'], max_words=6, max_chars=34)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.35, gs[g_i + 1][0]['t0'] - 0.03) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.6, dur)
            if t1 - t0 < 0.08 or (sp and sp['t0'] - 0.1 <= t0 < sp['t1']):
                continue
            spans = ' '.join(f'<span class="w" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())}</span>' for w in g)
            late.append(f'      <div id="sb{g_i}" class="clip sub" data-start="{max(t0 - 0.05, 0):.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{40 + g_i % 2}">{spans}</div>')
            js.append(f'tl.fromTo("#sb{g_i}", {{opacity:0, y:{round(8 * k)}}}, {{opacity:1, y:0, duration:0.25, ease:"power2.out"}}, {max(t0 - 0.05, 0):.3f});')
        js.append('document.querySelectorAll(".sub .w").forEach((w) => tl.to(w, {opacity:1, duration:0.15}, Math.max(+w.dataset.t - 0.02, 0)));')
    late.append(f'      <div id="grain" class="clip layer" data-start="0" data-duration="{dur:.3f}" data-track-index="60"></div>')
    body += late
    body.append('      ' + project.audio_tags(sounds, dur))
    mg = f'const MG = {{accent:"{pal["accent"]}", rgb:"{rgb}", deep:"{pal["deep"]}", dur:{dur:.3f}}};' + MG_JS
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js + [mg]), 'reelfx-keynote')
    log(f'keynote: palette {P.get("palette")}, {len(beats)} beats ({", ".join(bt["scene"] for bt in beats)}), '
        f'{sum(1 for bt in beats if bt.get("in") == "flare")} flares, {len(P.get("words", []))} words, {len(P.get("stats", []))} stats')
    times = [0.5, 1.2] + [bt['t0'] + 0.8 for bt in beats] + [bt['t0'] - 0.1 for bt in beats if bt.get('in') == 'flare'] \
            + [w['t0'] + 0.9 for w in P.get('words', [])] + [dur - 0.3] \
            + ([P['spiral']['t0'] + 0.35, P['spiral']['t0'] + 1.2, (P['spiral']['t0'] + P['spiral']['t1']) / 2 + 0.6, P['spiral']['t1'] - 0.2] if P.get('spiral') else [])
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
