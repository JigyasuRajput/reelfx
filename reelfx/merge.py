"""Join several clips into one video, so any template can edit them as one.

- every clip is fitted to one frame size (the first clip's shape, at most 1920 px on the long side, or --format):
  a clip of another shape sits whole in the middle over a blurred, zoomed copy of itself (no black bars)
- one frame rate (30 fps), one audio format (48 kHz stereo); a clip with no sound gets silence
- joined back to back, or with a short crossfade (picture and sound) between clips
- writes <out>.clips.json next to the video: where each clip starts and ends in the joined video
"""
import json, os, subprocess
from .util import log, probe, run, FPS

FORMATS = {'9:16': (1080, 1920), '16:9': (1920, 1080), '4:5': (1080, 1350), '1:1': (1080, 1080)}


def frame_size(first, fmt=None):
    if fmt in FORMATS:
        return FORMATS[fmt]
    w, h = first['w'], first['h']
    s = min(1.0, 1920 / max(w, h))
    return int(w * s) // 2 * 2, int(h * s) // 2 * 2


def merge(inputs, out, crossfade=0.0, fmt=None, cuts=None):
    """cuts: [(from, to), ...] seconds of each clip to use (the app's clip list), instead of all of it."""
    if len(inputs) < 2 and not (inputs and cuts):
        raise SystemExit('reelfx merge: give two or more clips')
    infos = []
    for f in inputs:
        if not os.path.exists(f):
            raise SystemExit(f'reelfx merge: no such file: {f}')
        try:
            infos.append(probe(f))
        except Exception:
            raise SystemExit(f'reelfx merge: not a video ffmpeg can read: {f}')
    W, H = frame_size(infos[0], fmt)
    durs = [i['dur'] for i in infos]
    cuts = [(max(0.0, a), min(b, d)) for (a, b), d in zip(cuts, durs)] if cuts else [(0.0, d) for d in durs]
    durs = [b - a for a, b in cuts]
    if min(durs) < 0.1:
        raise SystemExit('reelfx merge: one of the clips has nothing left in it')
    xf = max(0.0, min(float(crossfade or 0), 1.5, min(durs) / 3))
    fc, args = [], []
    for k, (f, i) in enumerate(zip(inputs, infos)):
        d = durs[k]
        args += [*(['-ss', f'{cuts[k][0]:.3f}', '-t', f'{d:.3f}'] if cuts[k] != (0.0, i['dur']) else []), '-i', f]
        same = abs(i['w'] / i['h'] - W / H) < 0.02
        if same:
            fc.append(f'[{k}:v]scale={W}:{H},setsar=1,fps={FPS},format=yuv420p,trim=0:{d:.3f},setpts=PTS-STARTPTS[v{k}]')
        else:                                 # whole clip in the middle, over a blurred zoomed copy of itself
            fc.append(f'[{k}:v]split[b{k}][f{k}];'
                      f'[b{k}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:2,eq=brightness=-0.08[bb{k}];'
                      f'[f{k}]scale={W}:{H}:force_original_aspect_ratio=decrease[ff{k}];'
                      f'[bb{k}][ff{k}]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={FPS},format=yuv420p,trim=0:{d:.3f},setpts=PTS-STARTPTS[v{k}]')
        if i['audio']:
            fc.append(f'[{k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{d:.3f},asetpts=PTS-STARTPTS[a{k}]')
        else:
            fc.append(f'anullsrc=r=48000:cl=stereo,atrim=0:{d:.3f},aformat=sample_fmts=fltp:channel_layouts=stereo[a{k}]')
    n = len(inputs)
    clips, t = [], 0.0
    if xf <= 0:
        fc.append(''.join(f'[v{k}][a{k}]' for k in range(n)) + f'concat=n={n}:v=1:a=1[v][a]')
        for k in range(n):
            clips.append(dict(file=os.path.basename(inputs[k]), start=round(t, 3), end=round(t + durs[k], 3))); t += durs[k]
    else:                                     # crossfades: each clip starts xf seconds before the last one ends
        v, a, t = 'v0', 'a0', durs[0]
        clips.append(dict(file=os.path.basename(inputs[0]), start=0.0, end=round(durs[0], 3)))
        for k in range(1, n):
            off = t - xf
            fc.append(f'[{v}][v{k}]xfade=transition=fade:duration={xf:.3f}:offset={off:.3f}[vx{k}]')
            fc.append(f'[{a}][a{k}]acrossfade=d={xf:.3f}[ax{k}]')
            v, a = f'vx{k}', f'ax{k}'
            clips.append(dict(file=os.path.basename(inputs[k]), start=round(off, 3), end=round(off + durs[k], 3)))
            t = off + durs[k]
        fc[-2] = fc[-2][:fc[-2].rindex('[')] + '[v]'
        fc[-1] = fc[-1][:fc[-1].rindex('[')] + '[a]'
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    log(f'merge: joining {n} clips -> {W}x{H}' + (f', {xf:.2f} s crossfades' if xf > 0 else ''))
    run(['ffmpeg', '-v', 'error', '-y', *args, '-filter_complex', ';'.join(fc), '-map', '[v]', '-map', '[a]',
         '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
         '-movflags', '+faststart', out], heavy=True)
    json.dump(dict(size=[W, H], crossfade=xf, clips=clips), open(os.path.splitext(out)[0] + '.clips.json', 'w'), indent=1)
    log(f'merge: {n} clips, {clips[-1]["end"]:.1f} s -> {out}')
    return out
