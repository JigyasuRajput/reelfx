"""Pieces both looks share: word cleanup, emphasis scoring, karaoke caption groups, head position."""
import html, re

STOP = set('''a an the and or but so if then than that this these those to of in on at by for with from as is are was were be been
being am i you he she it we they me him her us them my your his its our their what which who whom whose when where why how
all any both each few more most other some such no nor not only own same too very s t can will just don should now do does
did doing have has had having would could there here up down out off over under again further once like um uh yeah okay oh
gonna wanna kind sort really actually basically literally get got go going im youre thats dont its
ive ill id youve youll weve theyre theres heres whats lets cant wont isnt arent wasnt didnt doesnt been also
think thinking know mean say said thing things make way well right lot also even still want need much many
main hai hain ho hoga hogi hoti hota hu hun hoon tha thi ka ki ke ko mein se ne pe aur ya toh bhi hi na nahi nahin mat ye yeh yah wo woh voh
kya kyun kyu kaise kab kaun kuch koi sab jo jab tab agar phir fir ab abhi bas bahut bohot apna apne apni mera mere meri tera tere teri
tum tumhe tumhare tumhara aap aapko apko aapka aapke hum humne maine mujhe tumne unka uska uske uski iska iske iski isko usko isse usse
kar karo karke karna karte karta karti kare karenge raha rahe rahi gaya gaye gayi wala wale wali haan bhai matlab liye sirf
है हैं हो होगा होगी होता होती हूँ हूं था थी थे का की के को में से ने पे पर और या तो भी ही न नहीं मत ये यह वो वह क्या क्यों कैसे कब कौन
कुछ कोई सब जो जब तब अगर फिर अब अभी बस बहुत अपना अपने अपनी मेरा मेरे मेरी तुम तुम्हें आप आपको आपका आपके हम मैं मैंने मुझे इस उस इसका उसका
कर करो करके करना करते करता करती करे रहा रहे रही गया गए गई वाला वाले वाली हाँ हां भाई मतलब लिए सिर्फ'''.split())


_LETTER = re.compile('(?:[\u0915-\u0939]\u093c?\u094d)*.[\u0900-\u0903\u093a-\u093c\u093e-\u094f\u0951-\u0957\u0962\u0963]*', re.S)


def letters(s):
    """The letters of a text, for effects that move them one by one. A Hindi letter keeps its vowel signs and joined half letters."""
    return _LETTER.findall(s)


def clean(w):
    return re.sub(r"[^\w\u0900-\u0dff'$%&+-]", '', w).strip("'।॥")      # (Indic vowel signs are not \w)


def score(w, med_db):
    c = clean(w['w']); lc = c.lower().replace("'", '')
    if not c:
        return -99
    s = min(len(c), 10) + (0 if lc in STOP else 8) + (w.get('db', med_db) - med_db) * 0.35
    if any(ch.isdigit() for ch in c) or '$' in c:
        s += 4
    if w['w'].rstrip().endswith(('!', '?')):
        s += 2
    return s


def groups(words, max_words=3, max_chars=18):
    """Caption groups: break on punctuation, pauses, or size."""
    gs, g = [], []
    for k, w in enumerate(words):
        if g and (len(g) >= max_words or w['t0'] - g[-1]['t1'] > 0.45 or g[-1]['w'].rstrip()[-1:] in '.,?!;:'
                  or sum(len(x['w']) + 1 for x in g) + len(w['w']) > max_chars):
            gs.append(g); g = []
        g.append(w)
    if g:
        gs.append(g)
    return gs


def caption_markup(gs, dur, hi, track, prefix='cg', style='bold'):
    """-> (html, js) for word-by-word karaoke captions. gs: list of groups of words (dicts w,t0,t1).
    style 'bold' = punchy uppercase karaoke; 'cinema' = film subtitles (sentence case, words brighten as spoken)."""
    if style == 'cinema':
        return cinema_markup(gs, dur, track, prefix)
    body, js = [], []
    for i, g in enumerate(gs):
        t0 = g[0]['t0']
        t1 = gs[i + 1][0]['t0'] if i + 1 < len(gs) else min(dur, g[-1]['t1'] + 0.6)
        t1 = min(t1, g[-1]['t1'] + 0.9)
        if t1 - t0 < 0.05:
            continue
        spans = ''.join(f'<span class="cw" id="{prefix}{i}w{k}">{html.escape(clean_cap(w["w"]))}</span> ' for k, w in enumerate(g))
        body.append(f'<div id="{prefix}{i}" class="clip cap" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{track}">{spans}</div>')
        js.append(f'tl.fromTo("#{prefix}{i}", {{scale:0.72, y:24, opacity:0}}, {{scale:1, y:0, opacity:1, duration:0.16, ease:"back.out(2.2)"}}, {t0:.3f});')
        for k, w in enumerate(g):
            end = g[k + 1]['t0'] if k + 1 < len(g) else t1
            js.append(f'tl.fromTo("#{prefix}{i}w{k}", {{color:"#FFFFFF", scale:1}}, {{color:"{hi}", scale:1.08, duration:0.07, ease:"power2.out", immediateRender:false}}, {w["t0"]:.3f});')
            if k + 1 < len(g):
                js.append(f'tl.to("#{prefix}{i}w{k}", {{color:"#FFFFFF", scale:1, duration:0.07}}, {end:.3f});')
    return '\n      '.join(body), js


def cinema_markup(gs, dur, track, prefix):
    body, js = [], []
    for i, g in enumerate(gs):
        t0 = g[0]['t0']
        t1 = gs[i + 1][0]['t0'] if i + 1 < len(gs) else min(dur, g[-1]['t1'] + 0.8)
        t1 = min(t1, g[-1]['t1'] + 1.0)
        if t1 - t0 < 0.05:
            continue
        spans = ''.join(f'<span class="cw" id="{prefix}{i}w{k}">{html.escape(w["w"].strip())}</span> ' for k, w in enumerate(g))
        body.append(f'<div id="{prefix}{i}" class="clip cap" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{track}">{spans}</div>')
        js.append(f'tl.fromTo("#{prefix}{i}", {{opacity:0, y:6}}, {{opacity:1, y:0, duration:0.3, ease:"power2.out"}}, {max(t0 - 0.05, 0):.3f});')
        for k, w in enumerate(g):
            js.append(f'tl.fromTo("#{prefix}{i}w{k}", {{opacity:0.38}}, {{opacity:1, duration:0.18, ease:"power1.out", immediateRender:false}}, {w["t0"]:.3f});')
            js.append(f'tl.set("#{prefix}{i}w{k}", {{opacity:0.38}}, 0);')
    return '\n      '.join(body), js


def cinema_css(W, H, y_frac=0.885):
    fs = round(min(W, H) * 0.042)
    from ..safezone import cap_box
    return f'''      .cap {{ position:absolute; {cap_box(W, H, H * y_frac)} text-align:center;
              font-family:"Montserrat", sans-serif; font-weight:500; font-size:{fs}px; line-height:1.2; color:#f4f1ec;
              letter-spacing:0.035em; text-shadow:0 2px 10px rgba(0,0,0,.8); }}
      .cw {{ display:inline-block; margin:0 0.06em; }}'''


def clean_cap(w):
    return re.sub(r'[.,;:]+$', '', w.strip()).upper()


def caption_css(W, H, y_frac=0.70, size_frac=0.074):
    fs = round(W * size_frac) if H > W else round(H * 0.075)
    from ..safezone import cap_box
    return f'''      .cap {{ position:absolute; {cap_box(W, H, H * y_frac)} text-align:center;
              font-family:"Montserrat", sans-serif; font-weight:900; font-size:{fs}px; line-height:1.08; color:#fff;
              -webkit-text-stroke:{max(6, fs // 9)}px #000; paint-order:stroke fill; letter-spacing:-0.01em;
              text-shadow:0 6px 18px rgba(0,0,0,.55); transform-origin:50% 50%; }}
      .cw {{ display:inline-block; transform-origin:50% 60%; margin:0 0.09em; }}'''


def head_box(alpha, scale):
    """From a low-res person matte -> (centre x, head top y, head bottom y) in full-res pixels."""
    import numpy as np
    rows = np.where(alpha.sum(axis=1) > alpha.shape[1] * 0.08)[0]
    if len(rows) == 0:
        h, w = alpha.shape
        return w * scale / 2, h * scale * 0.25, h * scale * 0.45
    top = rows[0]
    band = alpha[top:top + max(4, int(alpha.shape[0] * 0.12))]
    col = band.sum(axis=0)
    cx = float((col * np.arange(alpha.shape[1])).sum() / max(col.sum(), 1e-6))
    return cx * scale, top * scale, (top + alpha.shape[0] * 0.2) * scale
