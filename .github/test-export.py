"""CI: the export behind "Cut into a story", end to end. Make an edit from clip.mp4 (as the app does), put pieces and B-roll on its timeline,
export it with and without captions, and check the files: length, size, sound, and that the captions were really drawn."""
import json, os, subprocess, sys, time
sys.path.insert(0, os.getcwd())
from reelfx import export, footage

clip = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'clip.mp4')
e = footage.new()
for name in ('talk.mp4', 'broll.mp4'):
    size = os.path.getsize(clip)
    with open(clip, 'rb') as f:
        footage.add(e['id'], name, f.read, size)           # each clip is prepared in the background, as in the page
for _ in range(600):
    e = footage.opened(e['id'])
    if all(c['state'] in ('ready', 'error') and c.get('film') is not None for c in e['clips']):
        break
    time.sleep(0.5)
talk, broll = e['clips']
assert talk['state'] == 'ready' and talk.get('playable'), talk
print('heard:', talk.get('text', '')[:80])
footage.arrange(e['id'], dict(shape='9:16', main=[dict(clip=talk['id'], **{'in': 0.5, 'out': 4.0}), dict(clip=talk['id'], **{'in': 5.0, 'out': 8.0}, fit='whole')],
                              over=[dict(clip=broll['id'], **{'in': 1.0, 'out': 2.5}, at=1.0, mute=False)]))
lines = export.captions(e['id'])
print(len(lines), 'caption lines:', [' '.join(w['w'] for w in l['words']) for l in lines][:6])
assert lines, 'no captions: nothing was heard in the clip'
assert export.can_draw_text(), 'this ffmpeg cannot draw captions (no libass)'

out = {}
for caps in (True, False):
    t = time.time()
    out[caps] = export.run(e['id'], with_captions=caps, out=os.path.abspath(f'export-{"captions" if caps else "plain"}.mp4'), said_=lambda p, w: None)
    info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_streams', out[caps]], capture_output=True, text=True, check=True).stdout)
    v = next(s for s in info['streams'] if s['codec_type'] == 'video'); a = next(s for s in info['streams'] if s['codec_type'] == 'audio')
    print(f'captions={caps}: {v["width"]}x{v["height"]}, video {float(v["duration"]):.2f} s, sound {float(a["duration"]):.2f} s, made in {time.time() - t:.1f} s')
    assert (v['width'], v['height']) == (1080, 1920)
    assert abs(float(v['duration']) - 6.5) < 0.05 and abs(float(a['duration']) - float(v['duration'])) < 0.05


def caption_area(t):
    """How many pixels of the caption band (above the app's username area on 9:16) differ between the two exports at second t."""
    grab = lambda f: subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', f, '-frames:v', '1', '-vf', 'crop=1080:400:0:1150,format=gray',
                                     '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    a, b = grab(out[True]), grab(out[False])
    return sum(abs(x - y) > 60 for x, y in zip(a, b))


best = max(caption_area((l['t0'] + l['t1']) / 2) for l in lines)
print(f'{best} pixels of the caption band change where a line is shown')
assert best > 2000, 'the captions were not drawn'
print('export: ok')
