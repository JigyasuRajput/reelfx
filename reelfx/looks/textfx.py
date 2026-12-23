"""Text effects: caption styles that can run on the whole video or on any time range of it.

Each style is render(groups, W, H, keys, prefix) -> (css, html, js):
  groups: caption groups, each a list of words {w, t0, t1} (output seconds), only the words inside the range
  keys:   word start times to emphasise (hero words)
Styles (id: look):
  bold       uppercase karaoke, black outline, the spoken word turns yellow
  cinema     film subtitles: sentence case, words brighten as they are spoken
  creator    heavy outlined Montserrat typed on, hero words in a white box, keywords yellow
  studio     wide geometric lowercase (Unbounded), dim -> white word by word
  signature  tall condensed Anton rising out of a blur, hero words red
  story      big lowercase typed on the voice with a blinking cursor
  neon       party: italic words pop in with a neon glow that cycles pink / cyan / lime
  pop        party: each word bounces in on its own colour pill"""
import html
from .common import letters

STYLES = {
    'bold': 'Bold karaoke', 'cinema': 'Cinema subtitles', 'creator': 'Creator (outlined + white box)', 'studio': 'Studio (clean wide)',
    'signature': 'Signature (Anton + red)', 'story': 'Story (typed + cursor)', 'neon': 'Neon party', 'pop': 'Pop pills',
    'boxed': 'Boxed (text on a black box)', 'highlight': 'Highlight (moving colour pill)', 'zoom': 'Sudden zoom (one word)',
    'bounce': 'Bounce', 'colorbox': 'Colour box (bg changes each phrase)', 'slide': 'Slide in', 'typewriter': 'Typewriter (mono)',
    'glitch': 'Glitch', 'gradient': 'Gradient shimmer', 'outline': 'Outline fill',
}
GROUP = {'zoom': (1, 14), 'story': (6, 30), 'typewriter': (5, 26), 'colorbox': (3, 18), 'boxed': (4, 24)}   # words, chars per caption
FONTS = '''      @font-face { font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }
      @font-face { font-family:"JBMono"; src:url("assets/fonts/JetBrainsMono.ttf"); font-weight:100 800; }'''


def _esc(w):
    return html.escape(w.strip())


def _span_times(g_i, groups, dur_end):
    g = groups[g_i]
    t0 = g[0]['t0']
    t1 = min(g[-1]['t1'] + 0.3, groups[g_i + 1][0]['t0'] - 0.04) if g_i + 1 < len(groups) else min(g[-1]['t1'] + 0.5, dur_end)
    return t0, max(t1, t0 + 0.2)


def render(style, groups, W, H, keys=(), prefix='tx', dur_end=1e9, track=60, stops=()):
    k = min(W, H) / 1080
    port = H > W
    key = lambda w: any(abs(w['t0'] - t) < 0.02 for t in keys)
    css, body, js = '', [], []
    P = prefix
    top = {'bold': 0.72, 'cinema': 0.86, 'creator': 0.78, 'studio': 0.80, 'signature': 0.70, 'story': 0.70, 'neon': 0.66, 'pop': 0.66,
           'boxed': 0.74, 'highlight': 0.72, 'zoom': 0.60, 'bounce': 0.70, 'colorbox': 0.70, 'slide': 0.72, 'typewriter': 0.72,
           'glitch': 0.70, 'gradient': 0.70, 'outline': 0.70}[style]
    if not port:
        top = min(top + 0.06, 0.88)
    from ..safezone import cap_box, applies
    if applies(W, H):                                  # 9:16: low styles sit on the safe caption line, the rest keep clear of the buttons
        box = (f'position:absolute; {cap_box(W, H)}' if top >= 0.68 else
               f'position:absolute; left:{round(W * 0.115)}px; right:{round(W * 0.115)}px; top:{round(H * top)}px;') + ' z-index:40; text-align:center;'
    else:
        box = f'position:absolute; left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * top)}px; z-index:40; text-align:center;'
    if style == 'bold':
        css = f'''      .{P} {{ {box} font-family:"Montserrat"; font-weight:900; font-size:{round(74 * k)}px; line-height:1.05; text-transform:uppercase; color:#fff;
               -webkit-text-stroke:{max(2, round(5 * k))}px #000; paint-order:stroke fill; text-shadow:0 6px 18px rgba(0,0,0,.5); }}
      .{P} .w {{ display:inline-block; margin:0 0.2em; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => {{ tl.set(w, {{color:"#FFD400", scale:1.08}}, +w.dataset.t); tl.set(w, {{color:"#ffffff", scale:1}}, +w.dataset.e); }});')
    elif style == 'cinema':
        css = f'''      .{P} {{ {box} font-family:"Montserrat"; font-weight:500; font-size:{round(44 * k)}px; color:#fff; text-shadow:0 2px 10px rgba(0,0,0,.7); }}
      .{P} .w {{ opacity:.38; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => tl.to(w, {{opacity:1, duration:0.12}}, +w.dataset.t));')
    elif style == 'creator':
        css = f'''      .{P} {{ {box} font-family:"Montserrat"; font-weight:900; font-size:{round(60 * k)}px; line-height:1.1; text-transform:uppercase; color:#fff;
               -webkit-text-stroke:{max(2, round(3 * k))}px rgba(0,0,0,.9); paint-order:stroke fill; text-shadow:0 4px 0 rgba(0,0,0,.5), 0 10px 34px rgba(0,0,0,.65); }}
      .{P} .w {{ display:inline-block; margin:0 0.12em; opacity:0; }}
      .{P} .w.k {{ color:#0d0d0d; -webkit-text-stroke:0; text-shadow:none; background:#fff; padding:0 0.14em; border-radius:0.12em; font-size:1.25em; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => tl.fromTo(w, {{opacity:0, scale:0.5, y:18}}, {{opacity:1, scale:1, y:0, duration:0.22, ease:"back.out(2.2)"}}, +w.dataset.t - 0.03));')
    elif style == 'studio':
        css = f'''      .{P} {{ {box} font-family:"Unbounded"; font-weight:500; font-size:{round(44 * k)}px; color:#fff; text-shadow:0 2px 12px rgba(0,0,0,.55); }}
      .{P} .w {{ color:rgba(255,255,255,.38); }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => tl.to(w, {{color:"#ffffff", duration:0.12}}, +w.dataset.t - 0.02));')
    elif style == 'signature':
        css = f'''      .{P} {{ {box} font-family:"Anton"; font-size:{round(78 * k)}px; line-height:1.08; text-transform:uppercase; color:#f7f4ef; text-shadow:0 4px 0 rgba(0,0,0,.5), 0 0 28px rgba(0,0,0,.75); }}
      .{P} .w {{ display:inline-block; white-space:pre; opacity:0; }}
      .{P} .w.k {{ color:#ff2a44; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => tl.fromTo(w, {{opacity:0, y:20, filter:"blur(6px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:0.24, ease:"power2.out"}}, +w.dataset.t - 0.04));')
    elif style == 'story':
        css = f'''      .{P} {{ {box} text-align:left; font-family:"Montserrat"; font-weight:800; font-size:{round(70 * k)}px; line-height:1.08; letter-spacing:-0.02em; text-transform:lowercase; color:#fff; text-shadow:0 3px 14px rgba(0,0,0,.55); }}
      .{P} .w {{ display:none; }}
      .{P} .cur {{ display:inline-block; width:{max(4, round(8 * k))}px; height:1.0em; background:#fff; vertical-align:-0.12em; margin-left:0.06em; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => tl.set(w, {{display:"inline"}}, +w.dataset.t - 0.02));')
    elif style == 'neon':
        css = f'''      .{P} {{ {box} font-family:"Montserrat"; font-weight:900; font-style:italic; font-size:{round(76 * k)}px; line-height:1.05; text-transform:uppercase; color:#fff; }}
      .{P} .w {{ display:inline-block; margin:0 0.1em; opacity:0; }}
      .{P} .w.c0 {{ text-shadow:0 0 8px #fff, 0 0 22px #ff2bd6, 0 0 46px #ff2bd6; }}
      .{P} .w.c1 {{ text-shadow:0 0 8px #fff, 0 0 22px #2be8ff, 0 0 46px #2be8ff; }}
      .{P} .w.c2 {{ text-shadow:0 0 8px #fff, 0 0 22px #b6ff2b, 0 0 46px #b6ff2b; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w, i) => tl.fromTo(w, {{opacity:0, scale:1.8, rotation:(i % 2 ? 6 : -6)}}, {{opacity:1, scale:1, rotation:0, duration:0.25, ease:"back.out(2.4)"}}, +w.dataset.t - 0.03));')
    elif style == 'pop':
        css = f'''      .{P} {{ {box} font-family:"Montserrat"; font-weight:900; font-size:{round(62 * k)}px; line-height:1.35; text-transform:uppercase; color:#111; }}
      .{P} .w {{ display:inline-block; margin:0.06em 0.08em; padding:0.02em 0.28em; border-radius:0.3em; opacity:0; box-shadow:0 6px 18px rgba(0,0,0,.35); }}
      .{P} .w.c0 {{ background:#ffd400; }} .{P} .w.c1 {{ background:#ff5ec8; color:#fff; }} .{P} .w.c2 {{ background:#3df0c6; }} .{P} .w.c3 {{ background:#ffffff; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w, i) => tl.fromTo(w, {{opacity:0, y:40, scale:0.6, rotation:(i % 2 ? 5 : -5)}}, {{opacity:1, y:0, scale:1, rotation:(i % 2 ? 2 : -2), duration:0.3, ease:"back.out(2.6)"}}, +w.dataset.t - 0.03));')
    base = f'font-family:"Montserrat"; font-weight:900; text-transform:uppercase; color:#fff;'
    if style == 'boxed':
        css = f'''      .{P} {{ {box} font-family:"Montserrat"; font-weight:800; font-size:{round(52 * k)}px; line-height:1.5; color:#fff; }}
      .{P} .ln {{ background:#0b0b0d; padding:0.12em 0.42em; border-radius:0.22em; box-decoration-break:clone; -webkit-box-decoration-break:clone; }}
      .{P} .w {{ opacity:.55; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => {{ tl.set(w, {{opacity:1, color:"#FFD400"}}, +w.dataset.t); tl.set(w, {{color:"#ffffff"}}, +w.dataset.e); }});')
        js.append(f'document.querySelectorAll(".{P} .ln").forEach((l) => tl.fromTo(l, {{scale:0.85, opacity:0}}, {{scale:1, opacity:1, duration:0.16, ease:"back.out(2)"}}, +l.parentNode.dataset.start));')
    elif style == 'highlight':
        css = f'''      .{P} {{ {box} {base} font-size:{round(64 * k)}px; line-height:1.25; text-shadow:0 4px 18px rgba(0,0,0,.55); }}
      .{P} .w {{ display:inline-block; margin:0 0.04em; padding:0 0.16em; border-radius:0.18em; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => {{ tl.set(w, {{backgroundColor:"#7c5cff", scale:1.06}}, +w.dataset.t); tl.set(w, {{backgroundColor:"rgba(0,0,0,0)", scale:1}}, +w.dataset.e); }});')
    elif style == 'zoom':
        css = f'''      .{P} {{ {box} {base} font-size:{round(150 * k)}px; line-height:1; text-shadow:0 10px 40px rgba(0,0,0,.6); }}
      .{P} .w.k {{ color:#FFD400; }}'''
        js.append(f'document.querySelectorAll(".{P}").forEach((c) => {{ const t = +c.dataset.start; tl.fromTo(c, {{scale:3.2, opacity:0, filter:"blur(14px)"}}, {{scale:1, opacity:1, filter:"blur(0px)", duration:0.13, ease:"power4.out"}}, t); tl.fromTo(c, {{x:-8}}, {{x:0, duration:0.12, ease:"steps(3)"}}, t + 0.13); }});')
    elif style == 'bounce':
        css = f'''      .{P} {{ {box} {base} font-size:{round(66 * k)}px; line-height:1.1; -webkit-text-stroke:{max(2, round(3 * k))}px #000; paint-order:stroke fill; }}
      .{P} .w {{ display:inline-block; margin:0 0.1em; opacity:0; }}
      .{P} .w.k {{ color:#3df0c6; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => tl.fromTo(w, {{opacity:0, y:-70}}, {{opacity:1, y:0, duration:0.45, ease:"bounce.out"}}, +w.dataset.t - 0.05));')
    elif style == 'colorbox':
        css = f'''      .{P} {{ {box} {base} font-size:{round(66 * k)}px; line-height:1.15; }}
      .{P} .ln {{ display:inline-block; padding:0.12em 0.4em; border-radius:0.2em; box-shadow:0 10px 30px rgba(0,0,0,.4); }}
      .{P}.b0 .ln {{ background:#FFD400; color:#111; }} .{P}.b1 .ln {{ background:#ff2e4d; }} .{P}.b2 .ln {{ background:#1f6bff; }} .{P}.b3 .ln {{ background:#fff; color:#111; }}'''
        js.append(f'document.querySelectorAll(".{P} .ln").forEach((l, i) => tl.fromTo(l, {{scale:0.6, rotation:(i % 2 ? 4 : -4), opacity:0}}, {{scale:1, rotation:(i % 2 ? 1.5 : -1.5), opacity:1, duration:0.22, ease:"back.out(2.4)"}}, +l.parentNode.dataset.start));')
    elif style == 'slide':
        css = f'''      .{P} {{ {box} font-family:"Montserrat"; font-weight:800; font-size:{round(60 * k)}px; line-height:1.15; color:#fff; text-shadow:0 4px 18px rgba(0,0,0,.6); }}
      .{P} .w {{ display:inline-block; margin:0 0.1em; opacity:0; }}
      .{P} .w.k {{ color:#FFD400; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w, i) => tl.fromTo(w, {{opacity:0, x:(i % 2 ? 120 : -120), filter:"blur(8px)"}}, {{opacity:1, x:0, filter:"blur(0px)", duration:0.28, ease:"power3.out"}}, +w.dataset.t - 0.05));')
    elif style == 'typewriter':
        css = f'''      .{P} {{ {box} font-family:"JBMono", monospace; font-weight:700; font-size:{round(50 * k)}px; line-height:1.3; color:#fff; text-shadow:0 2px 12px rgba(0,0,0,.7); }}
      .{P} .ch {{ display:none; }}
      .{P} .cur {{ display:inline-block; width:0.55em; height:1.05em; background:#3df0c6; vertical-align:-0.15em; margin-left:0.05em; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => {{ const cs = w.querySelectorAll(".ch"), a = +w.dataset.t, d = Math.max(+w.dataset.e - a, 0.12); cs.forEach((c, i) => tl.set(c, {{display:"inline"}}, a + d * i / cs.length)); }});')
        js.append(f'document.querySelectorAll(".{P} .cur").forEach((c) => tl.to(c, {{opacity:0, duration:0.01, repeat:9, yoyo:true, repeatDelay:0.3}}, +c.parentNode.dataset.start));')
    elif style == 'glitch':
        css = f'''      .{P} {{ {box} {base} font-size:{round(68 * k)}px; line-height:1.1; }}
      .{P} .w {{ display:inline-block; margin:0 0.1em; opacity:0; text-shadow:0 4px 18px rgba(0,0,0,.6); }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => {{ const t = +w.dataset.t - 0.03; tl.set(w, {{opacity:1, x:6, textShadow:"-6px 0 #ff2bd6, 6px 0 #2be8ff"}}, t); tl.set(w, {{x:-5, skewX:12}}, t + 0.04); tl.set(w, {{x:3, skewX:-6, textShadow:"-3px 0 #ff2bd6, 3px 0 #2be8ff"}}, t + 0.08); tl.set(w, {{x:0, skewX:0, textShadow:"0 4px 18px rgba(0,0,0,.6)"}}, t + 0.13); }});')
    elif style == 'gradient':
        css = f'''      .{P} {{ {box} {base} font-size:{round(72 * k)}px; line-height:1.1; filter:drop-shadow(0 6px 16px rgba(0,0,0,.55)); }}
      .{P} .w {{ display:inline-block; margin:0 0.1em; opacity:0; background:linear-gradient(90deg,#ff2bd6,#ffd400,#3df0c6,#7c5cff,#ff2bd6); background-size:300% 100%;
               -webkit-background-clip:text; background-clip:text; color:transparent; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => {{ tl.fromTo(w, {{opacity:0, y:20}}, {{opacity:1, y:0, duration:0.2}}, +w.dataset.t - 0.03); tl.fromTo(w, {{backgroundPosition:"0% 0%"}}, {{backgroundPosition:"100% 0%", duration:2, ease:"none"}}, +w.dataset.t - 0.03); }});')
    elif style == 'outline':
        css = f'''      .{P} {{ {box} {base} font-size:{round(78 * k)}px; line-height:1.05; color:transparent; -webkit-text-stroke:{max(2, round(3 * k))}px #fff; }}
      .{P} .w {{ display:inline-block; margin:0 0.1em; }}'''
        js.append(f'document.querySelectorAll(".{P} .w").forEach((w) => tl.to(w, {{color:"#ffffff", scale:1.05, duration:0.1}}, +w.dataset.t - 0.02));')
    n = 0
    for g_i, g in enumerate(groups):
        t0, t1 = _span_times(g_i, groups, dur_end)
        nxt = [x for x in stops if x > t0 + 0.01]          # never overlap the next caption, whatever style it is in
        if nxt:
            t1 = max(min(t1, min(nxt) - 0.04), t0 + 0.2)
        spans = []
        for w in g:
            cls = 'w' + (' k' if key(w) else '') + (f' c{n % (4 if style == "pop" else 3)}' if style in ('neon', 'pop') else '')
            text = _esc(w['w']) + (' ' if style in ('cinema', 'studio', 'story', 'signature', 'boxed') else '')
            if style == 'typewriter':
                text = ''.join(f'<span class="ch">{html.escape(c)}</span>' for c in letters(w['w'].strip() + ' '))
            spans.append(f'<span class="{cls}" data-t="{w["t0"]:.3f}" data-e="{w["t1"]:.3f}">{text}</span>')
            n += 1
        inner = ''.join(spans)
        if style in ('boxed', 'colorbox'):
            inner = f'<span class="ln">{inner}</span>'
        cur = '<i class="cur"></i>' if style in ('story', 'typewriter') else ''
        extra = f' b{g_i % 4}' if style == 'colorbox' else ''
        body.append(f'<div id="{P}{g_i}" class="clip {P}{extra}" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{t1 - t0 + 0.03:.3f}" data-track-index="{track + g_i % 2}">{inner}{cur}</div>')
    return css, body, js
