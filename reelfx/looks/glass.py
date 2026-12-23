"""GLASS look: premium frosted-glass editing (tech, AI, business, podcasts).

The kit (all drawn in code):
  backdrop   the clip itself, enlarged and heavily blurred, with soft colour light orbs drifting over it
  pane       the clip inside a floating rounded glass pane (rim light, reflection, a light sweep on entry)
  slab       the speaker cut out in front of a big frosted glass slab (the blurred room shows through it)
  full       the clip full frame
  shatter    the outgoing frame cracks from an impact point and breaks into glass shards that fly apart
  slide      the next scene glides up out of a blur
  words      hero words as glass letters (clear body, white rim, sheen) behind the head in slab scenes,
             or on a frosted glass card above the pane
  pills      captions in a frosted glass pill, words brightening as they are spoken
  chips      small glass chapter chips ("01")
  stats      numbers that are said become a glass card that counts up
  icons      floating glass app-style tiles with the thing being talked about (money, AI, idea, zombie...)
  sounds     glass break, swooshes, soft clicks, split-flap, coins (from your asset library)

Plan (editable, OUTPUT seconds): <work>/build/plan_glass.json
  palette  aurora | clear | gold
  beats    [{t0, t1, scene: pane|slab|full, in: cut|slide|shatter}]
  words    [{text, t0, t1, place: behind|top}]
  chips    [{text, t0, t1}]
  stats    [{text, label, t0, t1, side}]
  icons    [{emoji, t0, t1, side}]
  captions true/false"""
import html, json, math, os, random, re, subprocess
from ..safezone import safe_top
from .. import mine, project, sfx as SFX
from ..util import log
from .common import clean, groups
from . import papercut

PALETTES = {
    'aurora': dict(orbs=['#7c5cff', '#ff5ec8', '#3df0c6'], accent='#d2c2ff', glow='rgba(170,140,255,.85)'),
    'clear': dict(orbs=['#5cc8ff', '#8f9bff', '#d8f3ff'], accent='#a8e8ff', glow='rgba(120,210,255,.85)'),
    'gold': dict(orbs=['#ffb347', '#ff7a59', '#ffe29a'], accent='#ffd68a', glow='rgba(255,200,110,.85)'),
}
ICONS = {   # emoji -> words that bring the tile in
    '💰': {'money', 'cash', 'dollars', 'dollar', 'million', 'millions', 'billion', 'billions', 'rich', 'paid', 'salary', 'price', 'expensive'},
    '🤖': {'ai', 'robot', 'robots', 'chatgpt', 'gpt', 'claude', 'automation'},
    '💡': {'idea', 'ideas', 'creative', 'creativity', 'innovation', 'invent'},
    '🧠': {'brain', 'mind', 'minds', 'smart', 'intelligence', 'genius', 'iq'},
    '🧟': {'zombie', 'zombies', 'undead'},
    '🔥': {'fire', 'viral', 'insane', 'crazy', 'hot'},
    '🚀': {'rocket', 'launch', 'startup', 'startups', 'scale', 'growth'},
    '📈': {'chart', 'stock', 'stocks', 'market', 'invest', 'investing', 'revenue', 'profit'},
    '📱': {'phone', 'iphone', 'app', 'apps', 'instagram', 'tiktok'},
    '🎥': {'video', 'videos', 'camera', 'film', 'movie', 'movies', 'youtube', 'cgi', 'scripted', 'unscripted'},
    '⏰': {'time', 'hours', 'deadline', 'late', 'clock'},
    '🌍': {'world', 'earth', 'planet', 'global', 'country', 'countries'},
    '🎮': {'game', 'games', 'gaming', 'simulation'},
    '🏆': {'win', 'winner', 'champion', 'trophy'},
    '💀': {'kill', 'kills', 'killed', 'dead', 'death', 'die'},
    '😱': {'scary', 'scared', 'scare', 'terrifying', 'horror', 'haunt'},
    '🏙️': {'city', 'town', 'village', 'buildings'},
    '❤️': {'love', 'heart'},
}
SOUNDS = {
    'shatter': ['glass break', 'glass', 'break'],
    'slide': ['swoosh'],
    'chip': ['soft click', 'click'],
    'icon': ['pop soft', 'soft click', 'pop'],
    'stat': ['split flap', 'flap', 'tick'],
    'coin': ['coin drop', 'coin'],
}
UNITS = {'million', 'millions', 'billion', 'billions', 'thousand', 'percent', '%', 'k', 'm', 'x', 'times', 'dollars', 'bucks', 'years', 'days', 'hours'}


def layout(W, H):
    port = H > W
    pane = dict(x=W * 0.07, y=H * 0.1, w=W * 0.86, h=H * 0.56) if port else dict(x=W * 0.2, y=H * 0.08, w=W * 0.6, h=H * 0.74)
    slab = dict(x=W * 0.06, y=H * 0.15, w=W * 0.88, h=H * 0.5) if port else dict(x=W * 0.18, y=H * 0.1, w=W * 0.64, h=H * 0.7)
    return dict(port=port, k=W / 1080 if port else H / 1080, pane=pane, slab=slab, cap_y=H * (0.74 if port else 0.87))


# ---------------------------------------------------------------- planner: the Paper Cut editor brain, mapped to glass pieces

def plan(tl, dur, trk, W, H, palette='aurora', words=None, rolls=()):
    P = papercut.plan(tl, dur, trk, W, H, 'kraft', words, rolls)
    scene = {'card': 'pane', 'sticker': 'slab', 'full': 'full'}
    trans = {'scissors': 'shatter', 'stack': 'slide', 'cut': 'cut'}
    in_roll = lambda b: sum(max(0, min(b['t1'], z) - max(b['t0'], a)) for a, z in rolls) > (b['t1'] - b['t0']) * 0.5
    # glass lives in the device: full frame only for b-roll; the paper planner's 'full' beats become panes
    beats = [dict(t0=b['t0'], t1=b['t1'], scene='full' if in_roll(b) else scene[b['scene']].replace('full', 'pane'),
                  **{'in': trans.get(b.get('in'), 'cut')}) for b in P['beats']]
    for i in range(1, len(beats)):                       # pane to pane: glide, never a hard cut inside the device
        if beats[i]['in'] == 'cut' and beats[i]['scene'] == beats[i - 1]['scene'] == 'pane':
            beats[i]['in'] = 'slide'
    chips = [dict(text=l['text'].replace('No. ', ''), t0=l['t0'], t1=l['t1']) for l in P['labels']]
    ws = tl['words']
    head_x = lambda t: (min(trk, key=lambda r: abs(r[0] - t))[1] / W) if trk else 0.5
    # numbers that are said -> stat cards
    stats, last = [], -9.0
    for k, w in enumerate(ws):
        c = clean(w['w'])
        if not re.search(r'\d', c) or w['t0'] - last < 4 or w['t0'] > dur - 1.2:
            continue
        nxt = clean(ws[k + 1]['w']).lower() if k + 1 < len(ws) else ''
        unit = nxt if nxt in UNITS else ''
        label = ' '.join(clean(x['w']).lower() for x in ws[k + 1 + (1 if unit else 0):k + 4 + (1 if unit else 0)] if clean(x['w']))[:24]
        stats.append(dict(text=c + ({'million': 'M', 'millions': 'M', 'billion': 'B', 'billions': 'B', 'thousand': 'K', 'percent': '%'}.get(unit, ' ' + unit if unit else '')),
                          label=label, t0=round(w['t0'] - 0.05, 3), t1=round(min(w['t0'] + 2.6, dur - 0.05), 3), side='L' if head_x(w['t0']) > 0.5 else 'R'))
        last = w['t0']
    # the things being talked about -> floating glass icon tiles (not on top of a stat card or a hero word)
    busy = [(s['t0'] - 0.5, s['t1']) for s in stats] + [(x['t0'] - 0.3, x['t1']) for x in P['words'] if x['place'] == 'top']
    icons, last = [], -9.0
    for w in ws:
        lc = clean(w['w']).lower()
        em = next((e for e, keys in ICONS.items() if lc in keys), None)
        if not em or w['t0'] - last < 3.2 or w['t0'] > dur - 1.0 or any(a <= w['t0'] <= z for a, z in busy):
            continue
        icons.append(dict(emoji=em, t0=round(max(w['t0'] - 0.1, 0), 3), t1=round(min(w['t0'] + 2.2, dur - 0.05), 3),
                          side='L' if head_x(w['t0']) > 0.5 else 'R'))
        last = w['t0']
    return dict(palette=palette, captions=True, hook='rail', beats=beats, words=P['words'], chips=chips, stats=stats, icons=icons)


# ---------------------------------------------------------------- builder

def blurred(src, out, W, H):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vf', f'scale={int(W * 1.12)}:{int(H * 1.12)},crop={W}:{H},boxblur=38:3,'
                    'eq=brightness=-0.18:saturation=1.3', '-q:v', '3', out], check=True)


def build(r, replan=False, captions=True, words=None, palette=None):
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
    pf = f'{b}/plan_glass.json'
    if replan or words or palette or not os.path.exists(pf):
        json.dump(plan(tl, dur, trk, W, H, palette or 'aurora', words, rolls), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    pal = PALETTES.get(P.get('palette'), PALETTES['aurora'])
    L = layout(W, H); k = L['k']; Pn, Sb = L['pane'], L['slab']
    snd = papercut.library_sounds(A, SFX.write_all(A), SOUNDS, 'glass')
    cue = lambda name, i, length, vol: papercut.cue(snd, name, i, length, vol) if name in snd else None
    os.makedirs(f'{A}/gl', exist_ok=True)
    beats = sorted(P['beats'], key=lambda x: x['t0'])
    scene_at = lambda t: next((bt['scene'] for bt in beats if bt['t0'] <= t < bt['t1']), beats[-1]['scene'])
    head = lambda t: min(trk, key=lambda row: abs(row[0] - t))
    rail_on = P.get('hook', 'rail') == 'rail' and dur > 6
    hook_end = 1.55 if rail_on else 0
    if rail_on:                                           # nothing else lands while the train runs
        def after(items, min_left=0.8):
            out = []
            for x in items:
                x = dict(x)
                if x['t0'] < hook_end:
                    if x['t1'] - hook_end < min_left:
                        continue
                    x['t0'] = hook_end
                out.append(x)
            return out
        P['words'], P['icons'], P['stats'] = after(P.get('words', [])), after(P.get('icons', [])), after(P.get('stats', []))
        P['chips'] = after(P.get('chips', []), 0.6)
    R = round(58 * k); bz = round(24 * k); r_in = max(R - bz, round(18 * k))          # bezel radius, bezel width, screen radius
    px = lambda v: f'{max(1, round(v * k))}px'
    noise = ("url(\"data:image/svg+xml,%3Csvg viewBox='0 0 300 300' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' "
             "baseFrequency='0.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")")
    css = f'''      @font-face {{ font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }}
      .layer {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #base {{ background:#05060b; }}
      #bgv {{ position:absolute; left:-8%; top:-8%; width:116%; height:116%; object-fit:cover; opacity:.55; filter:blur({round(52 * k)}px) brightness(.8) saturate(1.8); }}
      .orb {{ position:absolute; border-radius:50%; mix-blend-mode:screen; opacity:.8; filter:blur({round(70 * k)}px); }}
      #grain {{ background:{noise}; background-size:{round(300 * k)}px; opacity:.07; mix-blend-mode:overlay; pointer-events:none; }}
      #vig {{ background:radial-gradient(ellipse at 50% 42%, rgba(0,0,0,0) 45%, rgba(0,0,0,.55) 100%); pointer-events:none; }}
      /* the glass material: frosted body, bevel light on the top edge, a specular rim, a soft glare */
      .glass {{ position:absolute; overflow:hidden; background:linear-gradient(160deg, rgba(255,255,255,.17), rgba(255,255,255,.05) 46%, rgba(255,255,255,.10));
                backdrop-filter:blur({round(30 * k)}px) saturate(1.9); -webkit-backdrop-filter:blur({round(30 * k)}px) saturate(1.9);
                box-shadow:inset 0 {px(2)} 0 rgba(255,255,255,.78), inset 0 -{px(1.2)} 0 rgba(255,255,255,.16), inset 0 0 0 {px(1.2)} rgba(255,255,255,.2),
                           inset 0 0 {px(40)} rgba(255,255,255,.07), 0 {px(30)} {px(70)} rgba(0,0,0,.55), 0 {px(4)} {px(10)} rgba(0,0,0,.25); }}
      .glass:before {{ content:""; position:absolute; inset:0; border-radius:inherit; padding:{px(1.8)}; pointer-events:none;
                       background:linear-gradient(135deg, rgba(255,255,255,.95), rgba(255,255,255,.12) 32%, rgba(255,255,255,0) 58%, rgba(255,255,255,.45));
                       -webkit-mask:linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0); -webkit-mask-composite:xor; mask-composite:exclude; }}
      .glass:after {{ content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
                      background:radial-gradient(120% 70% at 18% -10%, rgba(255,255,255,.22), rgba(255,255,255,0) 55%); }}
      .tint {{ background:linear-gradient(160deg, rgba(40,36,64,.46), rgba(14,13,24,.34) 55%, rgba(40,36,64,.4)); }}
      .bezel {{ position:absolute; inset:0; border-radius:{R}px; }}
      .screen {{ position:absolute; overflow:hidden; border-radius:{r_in}px; box-shadow:0 0 0 {px(1)} rgba(0,0,0,.6), 0 {px(2)} {px(8)} rgba(0,0,0,.5); }}
      .screen video, .screen img {{ position:absolute; left:0; top:0; width:100%; height:100%; object-fit:cover; object-position:50% 30%; }}
      .glare {{ position:absolute; inset:0; pointer-events:none; background:linear-gradient(128deg, rgba(255,255,255,.16) 0%, rgba(255,255,255,0) 34%, rgba(255,255,255,0) 78%, rgba(255,255,255,.06)); }}
      .sweep {{ position:absolute; top:-20%; height:140%; width:22%; left:0; transform:skewX(-20deg); opacity:0; pointer-events:none;
                background:linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,.34), rgba(255,255,255,0)); mix-blend-mode:screen; }}
      .slab {{ left:{Sb["x"]:.0f}px; top:{Sb["y"]:.0f}px; width:{Sb["w"]:.0f}px; height:{Sb["h"]:.0f}px; border-radius:{round(62 * k)}px;
               background:linear-gradient(160deg, rgba(255,255,255,.24), rgba(255,255,255,.07) 48%, rgba(255,255,255,.14)); }}
      #cutwrap {{ filter:drop-shadow(0 0 {px(2)} rgba(255,255,255,.35)) drop-shadow(0 {px(30)} {px(40)} rgba(0,0,0,.55)); }}
      .gword {{ position:absolute; left:0; overflow:visible; filter:drop-shadow(0 {px(14)} {px(24)} rgba(0,0,0,.5)); }}
      .pill {{ position:absolute; left:0; width:{W}px; text-align:center; top:{L["cap_y"]:.0f}px; }}
      .pill .glass {{ position:relative; display:inline-block; max-width:{round(W * 0.88)}px; padding:{px(16)} {px(36)}; border-radius:{px(34)};
                      font-family:"Montserrat", sans-serif; font-weight:700; font-size:{round((50 if L["port"] else 42) * k)}px; line-height:1.15; color:#fff; }}
      .pill .w {{ opacity:.42; }}
      .chip {{ left:{round(W * 0.06)}px; top:{round(safe_top(W, H, H * 0.032))}px; padding:{px(12)} {px(26)} {px(12)} {px(22)}; border-radius:99px;
               font-family:"Unbounded", sans-serif; font-weight:600; font-size:{round(26 * k)}px; color:#fff; letter-spacing:0.08em; }}
      .chip i {{ display:inline-block; width:{px(14)}; height:{px(14)}; border-radius:50%; background:{pal["accent"]}; box-shadow:0 0 {px(16)} {pal["glow"]};
                 margin-right:{px(12)}; vertical-align:middle; }}
      .stat {{ width:{round(W * (0.42 if L["port"] else 0.24))}px; padding:{px(28)} {px(30)}; border-radius:{px(40)}; color:#fff; }}
      .stat .n {{ position:relative; font-family:"Unbounded", sans-serif; font-weight:800; font-size:{round(86 * k)}px; line-height:1; letter-spacing:-0.03em;
                  background:linear-gradient(180deg, #fff 30%, {pal["accent"]}); -webkit-background-clip:text; background-clip:text; color:transparent; }}
      .stat .l {{ position:relative; font-family:"Montserrat", sans-serif; font-weight:600; font-size:{round(28 * k)}px; opacity:.85; margin-top:{px(10)}; }}
      .icon {{ width:{round(W * (0.2 if L["port"] else 0.12))}px; height:{round(W * (0.2 if L["port"] else 0.12))}px; border-radius:{px(52)};
               display:flex; align-items:center; justify-content:center; font-size:{round(W * (0.115 if L["port"] else 0.068))}px; }}
      .icon span {{ position:relative; filter:drop-shadow(0 {px(8)} {px(10)} rgba(0,0,0,.4)); }}
      .shard {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      .shard .in {{ position:absolute; inset:0; }}'''

    def device(media, ids=True, tilt=0):
        """The glass device: a frosted bezel with the clip on a screen inside it."""
        i = (lambda s: f' id="{s}"') if ids else (lambda s: '')
        return (f'<div{i("device")} style="position:absolute;left:{Pn["x"]:.0f}px;top:{Pn["y"]:.0f}px;width:{Pn["w"]:.0f}px;height:{Pn["h"]:.0f}px;transform:rotate({tilt}deg)">'
                f'<div{i("bezel")} class="glass bezel"></div>'
                f'<div{i("screen")} class="screen" style="left:{bz}px;top:{bz}px;width:{Pn["w"] - 2 * bz:.0f}px;height:{Pn["h"] - 2 * bz:.0f}px">{media}'
                f'<div class="glare"></div><div class="sweep"{i("sweep")}></div></div></div>')

    def scene_still(sc, i, T):
        """The outgoing scene as images, laid out exactly like the live one (for the shatter)."""
        papercut.still(f'{A}/cam.mp4', T - 0.04, f'{A}/gl/cam{i}.jpg')
        if sc == 'full':
            return f'<img src="assets/gl/cam{i}.jpg" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px">'
        blurred(f'{A}/gl/cam{i}.jpg', f'{A}/gl/bg{i}.jpg', W, H)
        bg = (f'<div class="layer" style="background:#05060b"></div><img src="assets/gl/bg{i}.jpg" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;opacity:.6">'
              f'<div class="layer" id="" style="background:radial-gradient(ellipse at 50% 42%, rgba(0,0,0,0) 45%, rgba(0,0,0,.55) 100%)"></div>')
        if sc == 'pane':
            return bg + device(f'<img src="assets/gl/cam{i}.jpg">', ids=False)
        papercut.still(f'{A}/cutout.webm', T - 0.04, f'{A}/gl/cut{i}.png', alpha=True)
        return bg + f'<div class="glass slab"></div><img src="assets/gl/cut{i}.png" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px">'

    body = ['      <div id="stage" class="layer" data-layout-allow-overflow data-layout-allow-overlap>',
            f'      <div id="base" class="clip layer" data-start="0" data-duration="{dur:.3f}" data-track-index="1"></div>',
            f'      <video id="bgv" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="2" muted></video>']
    js, late, sounds = ['tl.set("#device", {transformPerspective:1800}, 0);'], [], []
    for j, c in enumerate(pal['orbs']):                     # vivid light drifting behind the glass
        sz = W * (1.05 - j * 0.18)
        body.append(f'      <div id="orb{j}" class="clip orb" data-start="0" data-duration="{dur:.3f}" data-track-index="{3 + j}" '
                    f'style="width:{sz:.0f}px;height:{sz:.0f}px;left:{W * (-0.35 + 0.6 * (j % 2)):.0f}px;top:{H * (-0.05 + 0.33 * j):.0f}px;background:radial-gradient(circle, {c}, transparent 64%)"></div>')
        js.append(f'tl.to("#orb{j}", {{x:{W * (0.3 if j % 2 == 0 else -0.3):.0f}, y:{H * (0.1 if j else -0.08):.0f}, scale:{1.15 if j % 2 else 0.9}, duration:{dur:.3f}, ease:"sine.inOut"}}, 0);')
    body.append(f'      <div id="vig" class="clip layer" data-start="0" data-duration="{dur:.3f}" data-track-index="6"></div>')
    body.append(f'      <div id="slabbox" class="layer"><div class="glass slab" id="slab"><div class="sweep" id="slabsweep"></div></div></div>')
    # glass words: real lit glass (SVG lighting), behind the head in slab scenes or over the device's top edge
    for i, wd in enumerate(P.get('words', [])):
        place = wd.get('place', 'top')
        if place == 'behind' and (scene_at(wd['t0'] + 0.05) != 'slab' or any(a - 0.2 < wd['t0'] < z for a, z in rolls)):
            place = 'top'
        n = max(len(wd['text']), 1)
        a, z = wd['t0'], wd['t1']
        if place == 'behind':
            fs = min(H * (0.13 if L['port'] else 0.2), W * 0.9 / (n * 0.86))
            top = safe_top(W, H, max(head(a + 0.3)[2] - fs * 0.5, H * 0.03))
        else:
            fs = min(H * (0.085 if L['port'] else 0.13), W * 0.86 / (n * 0.86))
            top = safe_top(W, H, max(Pn['y'] - fs * 0.72, H * 0.01) if scene_at(a + 0.05) != 'slab' else H * 0.04)
        hgt = fs * 1.35
        svg = (f'<svg id="gw{i}" class="clip gword" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{(7 + i % 2) if place == "behind" else (30 + i % 2)}" '
               f'width="{W}" height="{hgt:.0f}" viewBox="0 0 {W} {hgt:.0f}" style="top:{top:.0f}px">'
               f'<defs><linearGradient id="gf{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".46" stop-color="#fff" stop-opacity=".1"/>'
               f'<stop offset=".74" stop-color="{pal["accent"]}" stop-opacity=".28"/><stop offset="1" stop-color="#fff" stop-opacity=".32"/></linearGradient>'
               f'<filter id="gt{i}" x="-5%" y="-30%" width="110%" height="160%" color-interpolation-filters="sRGB">'
               f'<feGaussianBlur in="SourceAlpha" stdDeviation="{max(2, 3.4 * k):.1f}" result="b"/>'
               f'<feSpecularLighting in="b" surfaceScale="{6:.0f}" specularConstant="1.3" specularExponent="24" lighting-color="#ffffff" result="s">'
               f'<fePointLight id="lt{i}" x="{-W * 0.2:.0f}" y="{-fs * 0.8:.0f}" z="{fs * 2.4:.0f}"/></feSpecularLighting>'
               f'<feComposite in="s" in2="SourceAlpha" operator="in" result="si"/>'
               f'<feMorphology in="SourceAlpha" operator="erode" radius="{max(1.2, 2.2 * k):.1f}" result="er"/>'
               f'<feComposite in="SourceAlpha" in2="er" operator="out" result="edge"/>'
               f'<feFlood flood-color="#ffffff" flood-opacity=".9"/><feComposite in2="edge" operator="in" result="ew"/>'
               f'<feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="ew"/><feMergeNode in="si"/></feMerge></filter></defs>'
               f'<text x="{W / 2:.0f}" y="{fs * 1.0:.0f}" text-anchor="middle" font-family="Unbounded" font-weight="800" font-size="{fs:.0f}" letter-spacing="{-fs * 0.02:.1f}" '
               f'fill="url(#gf{i})" filter="url(#gt{i})">{html.escape(wd["text"])}</text></svg>')
        (body if place == 'behind' else late).append('      ' + svg)
        js += [f'tl.fromTo("#gw{i}", {{clipPath:"inset(0 100% 0 0)", filter:"blur({round(14 * k)}px) drop-shadow(0 {round(14 * k)}px {round(24 * k)}px rgba(0,0,0,.5))", scale:1.06}}, '
               f'{{clipPath:"inset(0 0% 0 0)", filter:"blur(0px) drop-shadow(0 {round(14 * k)}px {round(24 * k)}px rgba(0,0,0,.5))", scale:1, duration:0.55, ease:"power3.out"}}, {a:.3f});',
               f'tl.fromTo("#lt{i}", {{attr:{{x:{-W * 0.2:.0f}}}}}, {{attr:{{x:{W * 1.2:.0f}}}, duration:{min(1.6, z - a):.2f}, ease:"power1.inOut"}}, {a + 0.15:.3f});',
               *([] if z >= dur - 0.05 else [f'tl.to("#gw{i}", {{opacity:0, filter:"blur({round(12 * k)}px)", duration:0.3}}, {max(z - 0.3, a + 0.55):.3f});'])]
        if cue('icon', i, 0.6, 0.3):
            sounds.append((a, *cue('icon', i, 0.6, 0.28)))
    body.append('      <div id="devwrap" class="layer">' + device(f'<video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" '
                                                             f'data-duration="{dur:.3f}" data-track-index="9" data-has-audio="true"></video>') + '</div>')
    body.append(f'      <div id="cutwrap" class="layer"><video id="cut" class="clip" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" '
                f'data-track-index="10" muted style="position:absolute;left:0;top:0;width:{W}px;height:{H}px" data-layout-allow-occlusion></video></div>')
    body.append('      </div>')
    dev_pane = f'{{left:{Pn["x"]:.0f}, top:{Pn["y"]:.0f}, width:{Pn["w"]:.0f}, height:{Pn["h"]:.0f}}}'
    dev_full = f'{{left:0, top:0, width:{W}, height:{H}}}'
    scr_pane = f'{{left:{bz}, top:{bz}, width:{Pn["w"] - 2 * bz:.0f}, height:{Pn["h"] - 2 * bz:.0f}, borderRadius:{r_in}}}'
    scr_full = f'{{left:0, top:0, width:{W}, height:{H}, borderRadius:0}}'
    for i, bt in enumerate(beats):
        a, z, sc = bt['t0'], bt['t1'], bt['scene']
        js += [f'tl.set("#devwrap", {{opacity:{0 if sc == "slab" else 1}, y:0, scale:1, filter:"blur(0px)"}}, {a:.3f});',
               f'tl.set("#device", {{...{dev_pane if sc == "pane" else dev_full}, rotationX:0, rotationY:0}}, {a:.3f});',
               f'tl.set("#screen", {scr_pane if sc == "pane" else scr_full}, {a:.3f});',
               f'tl.set("#bezel", {{opacity:{1 if sc == "pane" else 0}}}, {a:.3f});',
               f'tl.set("#slabbox, #cutwrap", {{opacity:{1 if sc == "slab" else 0}, y:0, scale:1, filter:"blur(0px)"}}, {a:.3f});']
        tgt = '#slabbox, #cutwrap' if sc == 'slab' else '#devwrap'
        if not (rail_on and i == 0) and (bt.get('in') == 'slide' or (i == 0 and bt.get('in') != 'cut')):
            js.append(f'tl.fromTo("{tgt}", {{y:{round(H * 0.06)}, scale:0.94, opacity:0, filter:"blur(20px)"}}, {{y:0, scale:1, opacity:1, filter:"blur(0px)", duration:0.55, ease:"power3.out", immediateRender:false}}, {a:.3f});')
            if cue('slide', i, 1, 0.4):
                sounds.append((max(a - 0.08, 0), *cue('slide', i, 1.0, 0.32)))
        a2 = max(a, hook_end) if i == 0 else a
        if sc == 'pane' and z - a2 > 1.6:                   # the device floats: a slow 3D tilt that comes back flat by the cut
            sgn = 1 if i % 2 else -1
            js.append(f'tl.to("#device", {{rotationY:{3.5 * sgn}, rotationX:{-2.2}, duration:{(z - a2) / 2:.3f}, ease:"sine.inOut", yoyo:true, repeat:1}}, {a2:.3f});')
        if sc in ('pane', 'slab'):
            sw, bw = ('#sweep', Pn['w']) if sc == 'pane' else ('#slabsweep', Sb['w'])
            js += [f'tl.fromTo("{sw}", {{x:{-bw * 0.35:.0f}, opacity:1}}, {{x:{bw * 1.25:.0f}, opacity:1, duration:1.0, ease:"power2.inOut", immediateRender:false}}, {a2 + 0.25:.3f});',
                   f'tl.set("{sw}", {{opacity:0}}, {a2 + 1.27:.3f});']
        if bt.get('in') == 'shatter' and i > 0:
            js_s, html_s, snd_s = shatter(i, scene_still(beats[i - 1]['scene'], i, a), a, W, H, k, cue)
            js += js_s; late += html_s; sounds += snd_s
    if rail_on:                                           # the hook: a train of moments rushes up the rail, the live clip zooms forward
        from . import rail
        sc0 = beats[0]['scene']
        tgt = dict(x=Pn['x'] + bz, y=Pn['y'] + bz, w=Pn['w'] - 2 * bz, h=Pn['h'] - 2 * bz) if sc0 == 'pane' else dict(x=0, y=0, w=W, h=H)
        h_html, h_js, h_snd, end = rail.rail_hook(A, W, H, k, dur, tgt, r_in if sc0 == 'pane' else 0, pal['accent'], pal['glow'], snd, cue)
        late += h_html; js += h_js; sounds += h_snd
        js += ['tl.set("#devwrap, #slabbox, #cutwrap", {opacity:0}, 0);',
               f'tl.set("{"#slabbox, #cutwrap" if sc0 == "slab" else "#devwrap"}", {{opacity:1}}, {end - 0.03:.3f});',
               'tl.set("#bezel", {opacity:0}, 0);', f'tl.to("#bezel", {{opacity:1, duration:0.4, ease:"power2.out"}}, {end - 0.05:.3f});']
    # stat cards that count up
    for i, st in enumerate(P.get('stats', [])):
        a, z = st['t0'], st['t1']
        x = round(W * 0.06) if st.get('side', 'R') == 'L' else round(W * (0.52 if L['port'] else 0.7))
        y = round(Pn['y'] + Pn['h'] * 0.55) if L['port'] else round(H * 0.5)
        m = re.match(r'([^\d]*)([\d,.]+)(.*)', st['text'])
        late.append(f'      <div id="st{i}" class="clip glass tint stat" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{32 + i % 2}" style="left:{x}px;top:{y}px">'
                    f'<div class="n" id="stn{i}">{html.escape(st["text"])}</div><div class="l">{html.escape(st.get("label", ""))}</div></div>')
        js.append(f'tl.fromTo("#st{i}", {{opacity:0, y:{round(30 * k)}, scale:0.9, rotationY:{-25 if x < W / 2 else 25}, filter:"blur(10px)"}}, '
                  f'{{opacity:1, y:0, scale:1, rotationY:0, filter:"blur(0px)", duration:0.55, ease:"back.out(1.5)", transformPerspective:1200}}, {a:.3f});')
        if m:
            pre, num, post = m.group(1), m.group(2), m.group(3)
            try:
                val = float(num.replace(',', '')); dec = len(num.split('.')[1]) if '.' in num else 0
                js.append(f'(function(){{const o={{v:0}};const el=document.getElementById("stn{i}");tl.to(o,{{v:{val},duration:0.9,ease:"power2.out",'
                          f'onUpdate:()=>{{el.textContent={json.dumps(pre)}+o.v.toFixed({dec}).replace(/\\B(?=(\\d{{3}})+(?!\\d))/g,",")+{json.dumps(post)};}}}},{a + 0.1:.3f});'
                          f'tl.set(o,{{v:0}},0);}})();')
            except ValueError:
                pass
        js.append(f'tl.to("#st{i}", {{opacity:0, y:-{round(20 * k)}, filter:"blur(8px)", duration:0.3}}, {z - 0.3:.3f});')
        if cue('stat', i, 1, 0.3):
            sounds.append((a + 0.1, *cue('stat', i, 0.9, 0.28)))
    # floating glass icon tiles
    for i, ic in enumerate(P.get('icons', [])):
        a, z = ic['t0'], ic['t1']
        side = ic.get('side', 'R')
        tile = W * (0.2 if L['port'] else 0.12)
        x = round(W * 0.05) if side == 'L' else round(W * 0.95 - tile)
        y = round(Pn['y'] + Pn['h'] * (0.16 + 0.22 * (i % 2))) if L['port'] else round(H * 0.25)
        late.append(f'      <div id="ic{i}" class="clip glass tint icon" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{34 + i % 2}" style="left:{x}px;top:{y}px"><span>{ic["emoji"]}</span></div>')
        js += [f'tl.fromTo("#ic{i}", {{opacity:0, scale:0.4, rotation:{-16 if side == "L" else 16}, rotationY:{-40 if side == "L" else 40}, filter:"blur(10px)"}}, '
               f'{{opacity:1, scale:1, rotation:{-7 if side == "L" else 7}, rotationY:0, filter:"blur(0px)", duration:0.55, ease:"back.out(1.9)", transformPerspective:900}}, {a:.3f});',
               f'tl.to("#ic{i}", {{y:-{round(18 * k)}, rotation:{-3 if side == "L" else 3}, duration:{max((z - a - 0.85) / 2, 0.3):.3f}, ease:"sine.inOut", yoyo:true, repeat:1}}, {a + 0.55:.3f});',
               f'tl.to("#ic{i}", {{opacity:0, scale:0.85, filter:"blur(8px)", duration:0.3}}, {z - 0.3:.3f});']
        name = 'coin' if ic['emoji'] == '💰' and 'coin' in snd else 'icon'
        if cue(name, i, 0.8, 0.3):
            sounds.append((a, *cue(name, i, 0.8, 0.28)))
    # chapter chips
    for i, ch in enumerate(P.get('chips', [])):
        late.append(f'      <div id="ch{i}" class="clip glass tint chip" data-start="{ch["t0"]:.3f}" data-duration="{ch["t1"] - ch["t0"]:.3f}" data-track-index="{36 + i % 2}"><i></i>{html.escape(ch["text"])}</div>')
        js += [f'tl.fromTo("#ch{i}", {{opacity:0, x:-{round(30 * k)}, filter:"blur(8px)"}}, {{opacity:1, x:0, filter:"blur(0px)", duration:0.45, ease:"power3.out"}}, {ch["t0"]:.3f});',
               f'tl.to("#ch{i}", {{opacity:0, filter:"blur(8px)", duration:0.3}}, {ch["t1"] - 0.3:.3f});']
        if cue('chip', i, 0.5, 0.3):
            sounds.append((ch['t0'], *cue('chip', i, 0.5, 0.22)))
    # captions in a frosted glass pill
    if P.get('captions', True) and captions and tl['words']:
        gs = groups(tl['words'], max_words=4, max_chars=24)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.03) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.5, dur)
            if t1 - t0 < 0.08:
                continue
            spans = ' '.join(f'<span class="w" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())}</span>' for w in g)
            late.append(f'      <div id="cp{g_i}" class="clip pill" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{40 + g_i % 2}"><div class="glass tint">{spans}</div></div>')
            js.append(f'tl.fromTo("#cp{g_i} .glass", {{opacity:0, y:{round(12 * k)}, scale:0.97}}, {{opacity:1, y:0, scale:1, duration:0.18, ease:"power2.out"}}, {max(t0 - 0.03, 0):.3f});')
        js.append(f'document.querySelectorAll(".pill .w").forEach((w) => tl.to(w, {{opacity:1, textShadow:"0 0 {round(18 * k)}px {pal["glow"]}", duration:0.12}}, Math.max(+w.dataset.t - 0.02, 0)));')
    body += late
    body.append(f'      <div id="grain" class="clip layer" data-start="0" data-duration="{dur:.3f}" data-track-index="60"></div>')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-glass')
    n_sh = sum(1 for bt in beats if bt.get('in') == 'shatter')
    log(f'glass: palette {P.get("palette")}, {len(beats)} beats ({", ".join(bt["scene"] for bt in beats)}), {n_sh} shatters, '
        f'{len(P.get("words", []))} glass words, {len(P.get("stats", []))} stats, {len(P.get("icons", []))} icons')
    times = [0.7] + [bt['t0'] + 0.8 for bt in beats] + [bt['t0'] - 0.06 for bt in beats if bt.get('in') == 'shatter'] \
            + [bt['t0'] + 0.25 for bt in beats if bt.get('in') == 'shatter'] + [w['t0'] + 0.9 for w in P.get('words', [])] \
            + [x['t0'] + 0.9 for x in P.get('icons', []) + P.get('stats', [])] + [dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})


def shatter(i, inner, T, W, H, k, cue):
    """Cracks spread from an impact point for 0.15 s, then the frame breaks into shards that fly apart."""
    rr = random.Random(100 + i)
    ix, iy = W * rr.uniform(0.42, 0.58), H * rr.uniform(0.36, 0.48)
    D = max(W, H)
    S, rings = 8, [0.11, 0.3, 0.62, 1.2]
    ang0 = [s * 2 * math.pi / S + rr.uniform(-0.22, 0.22) for s in range(S)]
    pts = [[(ix + math.cos(ang0[s] + rr.uniform(-0.08, 0.08)) * D * r * rr.uniform(0.86, 1.14),
             iy + math.sin(ang0[s] + rr.uniform(-0.08, 0.08)) * D * r * rr.uniform(0.86, 1.14)) for s in range(S)] for r in rings]
    polys = []
    for s in range(S):
        polys.append([(ix, iy), pts[0][s], pts[0][(s + 1) % S]])
        for q in range(len(rings) - 1):
            polys.append([pts[q][s], pts[q][(s + 1) % S], pts[q + 1][(s + 1) % S], pts[q + 1][s]])
    dur_f = 0.75
    html_s, js = [], []
    for n, poly in enumerate(polys):
        cx = sum(x for x, _ in poly) / len(poly); cy = sum(y for _, y in poly) / len(poly)
        cp = 'polygon(' + ','.join(f'{x / W * 100:.2f}% {y / H * 100:.2f}%' for x, y in poly) + ')'
        html_s.append(f'      <div id="sh{i}_{n}" class="clip shard" data-start="{T:.3f}" data-duration="{dur_f:.3f}" data-track-index="{50 + n % 6}" '
                      f'style="transform-origin:{cx:.0f}px {cy:.0f}px"><div class="in" style="clip-path:{cp}">{inner}</div>'
                      f'<svg width="{W}" height="{H}" style="position:absolute;left:0;top:0;overflow:visible"><polygon points="{" ".join(f"{x:.0f},{y:.0f}" for x, y in poly)}" '
                      f'fill="rgba(255,255,255,.07)" stroke="rgba(255,255,255,.82)" stroke-width="{max(1.5, 2.4 * k):.1f}" stroke-linejoin="round"/></svg></div>')
        dx, dy = cx - ix, cy - iy; d = math.hypot(dx, dy) or 1
        far = D * rr.uniform(0.25, 0.6) * (0.6 + min(d / D, 1))
        js += [f'tl.to("#sh{i}_{n}", {{x:{dx / d * far:.0f}, duration:{dur_f:.2f}, ease:"power2.out"}}, {T:.3f});',
               f'tl.to("#sh{i}_{n}", {{y:{dy / d * far + D * 0.25:.0f}, duration:{dur_f:.2f}, ease:"power2.in"}}, {T:.3f});',
               f'tl.to("#sh{i}_{n}", {{rotation:{rr.uniform(25, 110) * rr.choice((-1, 1)):.0f}, scale:{rr.uniform(0.85, 1.12):.2f}, duration:{dur_f:.2f}, ease:"power1.in"}}, {T:.3f});',
               f'tl.to("#sh{i}_{n}", {{opacity:0, duration:0.25}}, {T + dur_f - 0.27:.3f});']
    # the cracks, drawn just before the break (over the live scene)
    def jag(a, b, n=5, amp=0.06):                       # a crack is never straight: split it and kick each point sideways
        (x0, y0), (x1, y1) = a, b
        L_ = math.hypot(x1 - x0, y1 - y0) or 1; nx, ny = -(y1 - y0) / L_, (x1 - x0) / L_
        out = []
        for m in range(1, n + 1):
            t = m / n; off = rr.uniform(-amp, amp) * L_ if m < n else 0
            out.append((x0 + (x1 - x0) * t + nx * off, y0 + (y1 - y0) * t + ny * off))
        return out
    lines = []
    for s in range(S):
        path, prev = [(ix, iy)], (ix, iy)
        for q in range(len(rings) - 1):
            path += jag(prev, pts[q][s], 4 + q * 2); prev = pts[q][s]
        lines.append('M' + ' L'.join(f'{x:.0f},{y:.0f}' for x, y in path))
    for q in range(2):
        ring = []
        for s in range(S):
            ring += jag(pts[q][s], pts[q][(s + 1) % S], 4, 0.08)
        lines.append(f'M{pts[q][0][0]:.0f},{pts[q][0][1]:.0f} L' + ' L'.join(f'{x:.0f},{y:.0f}' for x, y in ring))
    t_c = T - 0.16
    sw = max(1.5, round(2.2 * k, 1))
    html_s.append(f'      <svg id="ck{i}" class="clip" data-start="{t_c:.3f}" data-duration="{T - t_c + 0.05:.3f}" data-track-index="58" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
                  f'style="position:absolute;left:0;top:0;overflow:visible">'
                  + ''.join(f'<path d="{d}" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" fill="none" stroke="rgba(255,255,255,.88)" stroke-width="{sw}" stroke-linejoin="round" '
                            f'style="filter:drop-shadow(0 0 {sw * 2}px rgba(255,255,255,.8))"/>' for d in lines)
                  + f'<circle cx="{ix:.0f}" cy="{iy:.0f}" r="{round(60 * k)}" fill="rgba(255,255,255,.9)" style="filter:blur({round(20 * k)}px)" opacity="0"/></svg>')
    js += [f'tl.to("#ck{i} path", {{strokeDashoffset:0, duration:0.12, ease:"power2.out", stagger:0.004}}, {t_c:.3f});',
           f'tl.fromTo("#ck{i} circle", {{opacity:0}}, {{opacity:1, duration:0.05, yoyo:true, repeat:1}}, {T - 0.06:.3f});']
    snd = []
    c = cue('shatter', i, 1.5, 0.5)
    if c:
        snd.append((t_c, *c))
    return js, html_s, snd
