"""Write a HyperFrames project around a generated index.html, then check / snapshot / render it."""
import json, os, shutil, subprocess
from .util import PKG, HF, log, npx_hf, tool

GSAP = 'https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js'


def write(work, index_html, name):
    os.makedirs(f'{work}/assets/fonts', exist_ok=True)
    for f in os.listdir(f'{PKG}/assets/fonts'):
        if f.endswith('.ttf') and not os.path.exists(f'{work}/assets/fonts/{f}'):
            shutil.copy(f'{PKG}/assets/fonts/{f}', f'{work}/assets/fonts/{f}')
    json.dump({'$schema': 'https://hyperframes.heygen.com/schema/hyperframes.json',
               'paths': {'blocks': 'compositions', 'components': 'compositions/components', 'assets': 'assets'},
               'media': {'autoProxy': True}}, open(f'{work}/hyperframes.json', 'w'), indent=2)
    json.dump({'name': name, 'private': True, 'type': 'module',
               'scripts': {k: f'npx --yes {HF} {k}' for k in ['check', 'render', 'snapshot']} | {'dev': f'npx --yes {HF} preview'}},
              open(f'{work}/package.json', 'w'), indent=2)
    open(f'{work}/index.html', 'w').write(index_html)


def check(work):
    r = subprocess.run([tool('npx'), '--yes', HF, 'check', work], capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-12:]
    log('check:\n  ' + '\n  '.join(tail))
    return r.returncode == 0


def software_gl(work):
    """Some 3D effects lose the hardware WebGL context in headless Chrome on macOS; they opt into SwiftShader."""
    return os.path.exists(f'{work}/.software-gl')


def snapshot(work, times):
    out = f'{work}/snapshots'
    npx_hf('snapshot', work, '--at', ','.join(f'{t:.2f}' for t in times), '--no-end', '-o', out,
           *(['--no-browser-gpu'] if software_gl(work) else []), stdout=subprocess.DEVNULL)
    return out


def render(work, out_mp4, quality='looks'):
    fps = os.environ.get('REELFX_RENDER_FPS')            # previews render at a lower frame rate (about 2x faster)
    npx_hf('render', work, '-o', os.path.abspath(out_mp4), '-q', quality, '--quiet', *(['--fps', fps] if fps else []),
           *(['--no-browser-gpu'] if software_gl(work) else []), heavy=True)
    log('rendered', out_mp4)
    return out_mp4


def audio_tags(sfx, dur, track0=40):
    """sfx: list of (time, path, length, volume). REELFX_SFX scales every effect sound (default 0.4: under the voice)."""
    gain = float(os.environ.get('REELFX_SFX', '0.4'))
    out = []
    for k, (t, f, d, v) in enumerate(sorted(sfx)):
        if t >= dur - 0.05:
            continue
        out.append(f'<audio id="sx{k}" class="clip" src="{f}" data-start="{t:.3f}" data-duration="{min(d, dur - t):.3f}" '
                   f'data-track-index="{track0 + k % 4}" data-volume="{round(v * gain, 3)}"></audio>')
    return '\n      '.join(out)


def page(W, H, dur, css, body, js):
    return f'''<!doctype html>
<html lang="en" data-resolution="{'portrait' if H > W else 'landscape'}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="{GSAP}"></script>
    <style>
      @font-face {{ font-family:"Anton"; src:url("assets/fonts/Anton-Regular.ttf"); }}
      @font-face {{ font-family:"Montserrat"; src:url("assets/fonts/Montserrat.ttf"); font-weight:100 900; }}
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ margin:0; width:{W}px; height:{H}px; overflow:hidden; background:#000; }}
      #root {{ position:relative; width:{W}px; height:{H}px; overflow:hidden; background:#000; }}
      .full {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; object-fit:cover; }}
{css}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="{W}" data-height="{H}">
{body}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
{chr(10).join('      ' + j for j in js)}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
'''
