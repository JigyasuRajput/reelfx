"""Procedurally synthesised sound effects, so the repo ships no third-party audio (no licence questions).
Each function returns a mono float array at 44.1 kHz; write_all() renders them to <assets>/sfx/*.wav."""
import os, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def _t(d):
    return np.arange(int(SR * d)) / SR


def _lp(x, cut):
    """One-pole low-pass with a per-sample (array) or fixed cutoff in Hz."""
    cut = np.broadcast_to(np.asarray(cut, dtype=np.float64), x.shape)
    a = 1 - np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x); s = 0.0
    for i in range(len(x)):
        s += a[i] * (x[i] - s); y[i] = s
    return y


def _norm(x, peak=0.9):
    return x / (np.abs(x).max() + 1e-9) * peak


def whoosh(d=0.5):
    t = _t(d); u = t / d
    n = rng.standard_normal(len(t))
    cut = 300 + 5200 * np.sin(np.pi * u) ** 2
    x = _lp(n, cut) - _lp(n, 180)
    return _norm(x * np.sin(np.pi * u) ** 3, 0.8)


def pop(d=0.12):
    t = _t(d)
    f = 950 * np.exp(-t * 28) + 260
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38)
    x[:60] += rng.standard_normal(60) * np.linspace(0.6, 0, 60)
    return _norm(x, 0.8)


def punch(d=0.42):
    t = _t(d)
    f = 150 * np.exp(-t * 9) + 42
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
    click = _lp(rng.standard_normal(len(t)), 2400) * np.exp(-t * 90)
    return _norm(np.tanh(1.8 * (body + 0.7 * click)), 0.9)


def riser(d=1.6):
    t = _t(d); u = t / d
    n = _lp(rng.standard_normal(len(t)), 600 + 7000 * u ** 2)
    f = 180 + 900 * u ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    return _norm((n + tone) * u ** 2.2, 0.75)


def boom(d=2.6):
    t = _t(d)
    f = 70 * np.exp(-t * 3) + 30
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.8)
    rum = _lp(rng.standard_normal(len(t)), 300) * np.exp(-t * 2.4) * 2.5
    hit = _lp(rng.standard_normal(len(t)), 4000) * np.exp(-t * 30)
    x = np.tanh(1.5 * (sub + rum + hit))
    for dl, g in [(0.071, 0.35), (0.113, 0.25), (0.191, 0.18)]:      # cheap room
        k = int(dl * SR); x[k:] += g * x[:-k]
    return _norm(x, 0.9)


def shimmer(d=2.0):
    t = _t(d); x = np.zeros_like(t)
    for k, f in enumerate([1760, 2217, 2637, 3520, 4186, 5274]):
        x += np.sin(2 * np.pi * f * t + k) * (0.6 + 0.4 * np.sin(2 * np.pi * (5 + k) * t)) / (1 + k * 0.3)
    env = np.minimum(t / 0.15, 1) * np.exp(-t * 1.6)
    return _norm(x * env, 0.5)




def click(d=0.06):
    """A soft, clean UI click: a short band-limited tick with a tiny body, no boom."""
    t = _t(d)
    tick = _lp(np.random.default_rng(3).standard_normal(len(t)), 6000) * np.exp(-t * 900)
    body = np.sin(2 * np.pi * 1850 * t) * np.exp(-t * 160) * 0.5
    return _norm(tick + body, 0.7)


def tick(d=0.04):
    """An even lighter tick for every word landing on a timeline."""
    t = _t(d)
    return _norm(np.sin(2 * np.pi * 2600 * t) * np.exp(-t * 260), 0.4)


def snip(d=0.11):
    """Scissor blades closing: a bright metallic scrape into a tight click with a short ring."""
    t = _t(d); g = np.random.default_rng(11)
    scrape = (_lp(g.standard_normal(len(t)), 9000) - _lp(g.standard_normal(len(t)), 2500)) * np.clip(t / 0.05, 0, 1) * np.exp(-np.maximum(t - 0.05, 0) * 120)
    k = int(0.05 * SR); hit = np.zeros_like(t); hit[k:] = np.exp(-(t[k:] - t[k]) * 260)
    ring = (np.sin(2 * np.pi * 3150 * t) + 0.6 * np.sin(2 * np.pi * 4870 * t)) * hit * 0.35
    clickn = _lp(g.standard_normal(len(t)), 7000) * hit
    return _norm(scrape * 0.5 + clickn + ring, 0.75)


def paper(d=0.55):
    """Paper rustle: dense crackle with a soft body, swelling and settling (a sheet being moved)."""
    t = _t(d); u = t / d; g = np.random.default_rng(5)
    crackle = np.zeros_like(t)
    idx = g.choice(len(t), size=int(260 * d), replace=False)
    crackle[idx] = g.uniform(-1, 1, len(idx))
    crackle = _lp(crackle, 6500) * 6
    body = _lp(g.standard_normal(len(t)), 1800) - _lp(g.standard_normal(len(t)), 300)
    env = np.sin(np.pi * u) ** 1.5
    return _norm((crackle + 0.5 * body) * env, 0.7)


def stamp(d=0.09):
    """A paper cut-out landing: a dry low tap with a little paper flick."""
    t = _t(d); g = np.random.default_rng(9)
    tap = _lp(g.standard_normal(len(t)), 900) * np.exp(-t * 70) * 3
    flick = _lp(g.standard_normal(len(t)), 5000) * np.exp(-t * 220)
    return _norm(np.tanh(tap + 0.6 * flick), 0.7)


def glitch(d=0.5):
    """A digital stutter: noise and a square buzz chopped into short, uneven pieces."""
    t = _t(d); g = np.random.default_rng(13); x = np.zeros_like(t); k = 0
    while k < len(t):
        n = int(SR * g.uniform(0.015, 0.06)); j = min(k + n, len(t))
        if g.random() < 0.7:
            x[k:j] = np.sign(np.sin(2 * np.pi * g.choice([90, 220, 740, 1500]) * t[k:j])) * 0.5 + g.standard_normal(j - k) * 0.35
        k = j
    return _norm(_lp(x, 6000) * np.exp(-t * 3), 0.6)


ALL = dict(glitch=glitch, whoosh=whoosh, pop=pop, punch=punch, riser=riser, boom=boom, shimmer=shimmer, click=click, tick=tick, snip=snip, paper=paper, stamp=stamp)


# real CC0 recordings that stand in for the synthesised sounds (reelfx/sounds, see its README for sources)
BUNDLED = dict(glitch='glitch.mp3', whoosh='whoosh.mp3', pop='pop.mp3', punch='punch.mp3', riser='riser.mp3', boom='boom.mp3', shimmer='shimmer.mp3',
               click='soft-click.mp3', tick='tick.mp3', snip='scissors-snip.mp3', paper='paper-slide.mp3', stamp='stamp.mp3')
SOUNDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sounds')


def write_all(assets):
    """-> {name: path inside the project}. A bundled CC0 recording when there is one, else the synthesised sound."""
    import shutil
    d = os.path.join(assets, 'sfx'); os.makedirs(d, exist_ok=True)
    out = {}
    for name, fn in ALL.items():
        real = os.path.join(SOUNDS_DIR, BUNDLED.get(name, '-'))
        if os.environ.get('REELFX_SYNTH_SFX') != '1' and os.path.exists(real):
            p = os.path.join(d, f'{name}.mp3')
            if not os.path.exists(p):
                shutil.copy(real, p)
            out[name] = f'assets/sfx/{name}.mp3'
            continue
        p = os.path.join(d, f'{name}.wav')
        if not os.path.exists(p):
            x = (np.clip(fn(), -1, 1) * 32767).astype('<i2')
            st = np.stack([x, x], axis=1).tobytes()
            w = wave.open(p, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st); w.close()
        out[name] = f'assets/sfx/{name}.wav'
    return out
