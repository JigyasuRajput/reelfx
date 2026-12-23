"""Effect preview clips for the app's Effects tab: every caption style, glow/3D effect, overlay and motion effect,
rendered on one sample clip and cut into short looping clips (~/.reelfx/previews/fx/<kind>_<id>.mp4).

  reelfx previews clip.mp4      (a 40 s+ talking-head clip works best)

Renders three sampler videos with the Custom template (effects back to back), then cuts each effect's window."""
import json, os, subprocess, sys
from ..looks.textfx import STYLES
from ..util import SELF

OUT = os.path.expanduser('~/.reelfx/previews/fx')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# keep these in step with the Effects tab in static/index.html
TEXT = ['bold', 'cinema', 'creator', 'studio', 'signature', 'story', 'boxed', 'highlight', 'pop', 'bounce']
GLOW = ['focus', 'bgcolor']
SHADE = ['outline', 'halftone', 'thermal', 'silver', 'paper', 'galaxy']
OVER = ['light leak', 'speed lines']
MOTION = ['glitch', 'flash', 'confetti', 'zoom', 'shake', 'bw']


def _dur(v):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', v], capture_output=True, text=True).stdout or 0)


def build(video):
    os.makedirs(OUT, exist_ok=True)
    work = os.path.expanduser('~/.reelfx/previews/_work')
    os.makedirs(work, exist_ok=True)
    total = _dur(video)
    batches = [('text', [('text', s) for s in TEXT if s in STYLES], 2.2, 'none'),
               ('glow', [(g, None) for g in GLOW], 2.5, 'bold'),
               ('shade', [(g, None) for g in SHADE], 2.5, 'none'),
               ('over', [('overlay', q) for q in OVER] + [(m, None) for m in MOTION], 2.2, 'bold')]
    for name, items, step, base in batches:
        n = len(items)
        segs, wins = [], []
        for i, (kind, val) in enumerate(items):
            a = (i * step) % max(total - step, step)
            b = a + step
            seg = dict(type=kind, t0=round(a, 2), t1=round(b, 2))
            if kind == 'text':
                seg['style'] = val
            if kind == 'overlay':
                seg['query'] = val
            segs.append(seg); wins.append((kind, val, a, b))
        end = min(total, max(w[3] for w in wins) + 0.2)
        ef = os.path.join(work, f'{name}.json')
        json.dump(dict(captions=base, segments=segs), open(ef, 'w'))
        out = os.path.join(work, f'{name}.mp4')
        print(f'[previews] rendering {name} ({n} effects)', flush=True)
        subprocess.run(SELF + ['custom', video, '--work', os.path.join(work, name), '--end', f'{end:.2f}',
                        '--edits', ef, '-o', out, '--draft'], check=True, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for kind, val, a, b in wins:
            key = f'{"text_" + val if kind == "text" else "overlay_" + val.replace(" ", "-") if kind == "overlay" else kind}'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a + 0.05:.2f}', '-t', f'{b - a - 0.1:.2f}', '-i', out, '-an',
                            '-vf', 'scale=270:-2', '-c:v', 'libx264', '-crf', '28', '-preset', 'fast', '-movflags', '+faststart',
                            os.path.join(OUT, key + '.mp4')], check=True)
    print(f'[previews] done -> {OUT}', flush=True)


if __name__ == '__main__':
    build(sys.argv[1])
