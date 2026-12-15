"""Your music for templates that have a beat (Phonk). Tracks live in ~/.reelfx/music on this computer; none ship with reelfx.

  reelfx music                  list your tracks (* = used when you don't pick one)
  reelfx music add track.mp3    add a track and make it the default
  reelfx music use NAME         pick the default: a track, beat (the plain built-in beat) or none"""
import filecmp, os, re, shutil, uuid


DIR = os.path.expanduser('~/.reelfx/music')
EXT = ('.mp3', '.m4a', '.wav', '.aac', '.flac', '.ogg')


def tracks():
    return sorted(f for f in os.listdir(DIR) if f.lower().endswith(EXT)) if os.path.isdir(DIR) else []


def default():
    try:
        d = open(os.path.join(DIR, 'default.txt'), encoding='utf-8').read().strip()
    except OSError:
        return 'beat'
    return d if d in ('beat', 'none') or d in tracks() else 'beat'


def use(name):
    if name not in ('beat', 'none') and name not in tracks():
        raise ValueError(f'no such track: {name} (you have: {", ".join(tracks()) or "none yet"})')
    os.makedirs(DIR, exist_ok=True)
    part = os.path.join(DIR, f'default.{uuid.uuid4().hex}.part')
    with open(part, 'w', encoding='utf-8') as f:
        f.write(name)
    os.replace(part, os.path.join(DIR, 'default.txt'))
    return name


def safe_name(name):
    stem, ext = os.path.splitext(os.path.basename(name))
    if ext.lower() not in EXT:
        raise ValueError(f'not a music file: {name} (use {", ".join(e[1:] for e in EXT)})')
    return (re.sub(r'[^\w\-]+', '-', stem).strip('-')[:60] or 'track') + ext.lower()


def check(path):
    """Raise unless ffmpeg can read sound from it."""
    import subprocess
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_type', '-of', 'csv=p=0', path], capture_output=True, text=True)
    if 'audio' not in r.stdout:
        raise ValueError('that file has no sound ffmpeg can read')


def keep(part, name):
    """Put a checked copy (a .part file in DIR) among the tracks and make it the default. A stored track is never replaced: the same
    file again is the same track, another one with the same name gets a number."""
    check(part)
    stem, ext = os.path.splitext(name)
    for n in range(1, 1000):
        to = os.path.join(DIR, name if n == 1 else f'{stem}-{n}{ext}')
        if os.path.exists(to):
            if filecmp.cmp(part, to, shallow=False):
                break
            continue
        os.replace(part, to)
        break
    else:
        raise ValueError(f'too many tracks called {stem}; rename the file')
    return use(os.path.basename(to))


def add(path):
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(path):
        raise ValueError(f'no such file: {path}')
    os.makedirs(DIR, exist_ok=True)
    part = os.path.join(DIR, f'{uuid.uuid4().hex}.part')
    try:
        shutil.copy(path, part)
        return keep(part, safe_name(path))
    finally:
        if os.path.exists(part):
            os.remove(part)


def resolve(x):
    """--music -> a file path, 'none', or None for the built-in beat. Nothing given: your default track."""
    x = x or default()
    if x in ('beat', 'none'):
        return None if x == 'beat' else x
    if x in tracks():
        return os.path.join(DIR, x)
    p = os.path.abspath(os.path.expanduser(x))
    if not os.path.isfile(p):
        raise SystemExit(f'reelfx: no such music file: {x}')
    return p
