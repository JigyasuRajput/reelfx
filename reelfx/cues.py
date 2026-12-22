"""Cue layer: puts the brain's SFX and overlay VFX on top of any look's composition.

Reads <work>/build/edl.json (written by `reelfx plan` / `--smart`, editable by hand or by the agent), copies the
chosen library assets into <work>/assets/lib/, and injects <audio>/<video> clips into the built index.html.
Screen-blend overlays (fire, light leaks, confetti on black) use mix-blend-mode:screen; alpha .webm drop in as is."""
import json, os, shutil
from . import project, sfx as SFX
from .util import log

MARK = '\n    </div>\n    <script>'
TL_MARK = '      window.__timelines["main"] = tl;'


def inject(work, W, H, dur, edl=None, own=False):
    """own=True: the effects you put on top of a template (over.py), above everything and beside the plan's own cues."""
    tag, v, x, z, track = ('data-reelfx-owncues', 'overv', 'overx', 85, 94) if own else ('data-reelfx-cues', 'cv', 'cx', 35, 60)
    edl = edl or json.load(open(f'{work}/build/edl.json'))
    html_path = f'{work}/index.html'
    page = open(html_path).read()
    if tag in page or MARK not in page:
        return 0
    A = f'{work}/assets'
    os.makedirs(f'{A}/lib', exist_ok=True)
    synth = SFX.write_all(A)
    sounds, vids, js = [], [], []
    for c in edl.get('sfx', []):
        if c.get('builtin'):
            src, vol = synth[c['builtin']], 0.5
        elif c.get('path') and os.path.exists(c['path']):
            name = os.path.basename(c['path'])
            if not os.path.exists(f'{A}/lib/{name}'):
                shutil.copy(c['path'], f'{A}/lib/{name}')
            src, vol = f'assets/lib/{name}', 0.35 * (0.6 if 'glass' in name or 'boom' in name else 1)
        else:
            continue
        sounds.append((float(c['t']), src, float(c.get('len', 2.5)), float(c.get('vol', vol))))
    for k, c in enumerate(edl.get('vfx', [])):
        if not (c.get('path') and os.path.exists(c['path'])):
            continue
        name = os.path.basename(c['path'])
        if not os.path.exists(f'{A}/lib/{name}'):
            shutil.copy(c['path'], f'{A}/lib/{name}')
        t, d = float(c['t']), min(float(c.get('dur', 1.6)), dur - float(c['t']))
        if d <= 0.1:
            continue
        blend = 'mix-blend-mode:screen;' if (c.get('blend') or 'screen') == 'screen' else ''
        vids.append(f'<video id="{v}{k}" class="clip" src="assets/lib/{name}" data-start="{t:.3f}" data-media-start="0" data-duration="{d:.3f}" '
                    f'data-track-index="{track + 10 + k % 3}" muted data-layout-allow-overlap style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;'
                    f'object-fit:cover;{blend}opacity:0;z-index:{z};pointer-events:none"></video>')
        js += [f'tl.fromTo("#{v}{k}", {{opacity:0}}, {{opacity:{c.get("opacity", 0.7 if "light" in name or "leak" in name else 0.85)}, duration:0.12}}, {t:.3f});',
               f'tl.to("#{v}{k}", {{opacity:0, duration:0.35}}, {t + d - 0.35:.3f});']
    block = '\n      <!-- ' + tag + ': sound + overlay cues from build/edl.json -->\n      ' + '\n      '.join(vids) + \
            '\n      ' + project.audio_tags(sounds, dur, track0=track, prefix=x)
    page = page.replace(MARK, block + MARK, 1)
    if js:
        page = page.replace(TL_MARK, '\n'.join('      ' + j for j in js) + '\n' + TL_MARK, 1)
    open(html_path, 'w').write(page)
    log(f'cues: {len(sounds)} sounds, {len(vids)} overlays from the edit plan')
    return len(sounds) + len(vids)
