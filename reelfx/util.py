"""Small helpers: running tools, probing media, the optional heavy-job lock, config from env."""
import json, os, shlex, shutil, subprocess, sys

PKG = os.path.dirname(os.path.abspath(__file__))
HF = os.environ.get('REELFX_HYPERFRAMES', 'hyperframes@0.9.46')   # pinned HyperFrames CLI (npx)
FPS = 30
WIN = os.name == 'nt'
ROOT = os.path.dirname(PKG)
# reelfx itself as a command (the app, MCP server and preview builder run it); works the same on macOS, Linux and Windows
SELF = [sys.executable] + (['-X', 'utf8'] if WIN else []) + ['-m', 'reelfx.cli']


def tool(name):
    """A program's full path (on Windows `npx` is npx.cmd and `ffmpeg` is ffmpeg.exe), or the bare name."""
    return shutil.which(name) or name


def whisper_cli():
    """whisper.cpp's command-line program: $REELFX_WHISPER_CLI, on PATH, or where install.ps1 puts it on Windows."""
    if os.environ.get('REELFX_WHISPER_CLI'):
        return os.path.expanduser(os.environ['REELFX_WHISPER_CLI'])
    home = os.path.expanduser('~/.reelfx/whisper')
    for n in ('whisper-cli', 'whisper-cpp', 'whisper'):
        p = shutil.which(n)
        if p and _whole_program(p, home):
            return p
    for dp, _, fs in os.walk(home) if os.path.isdir(home) else []:
        for f in ('whisper-cli.exe', 'whisper-cli'):
            if f in fs and _whole_program(os.path.join(dp, f), home):
                return os.path.join(dp, f)
    return None


def _whole_program(p, home):
    """False for a copy of ours on Windows with files missing (an install that stopped halfway, or an antivirus): it would not start."""
    d = os.path.dirname(os.path.abspath(p))
    if not WIN or not os.path.normcase(d).startswith(os.path.normcase(os.path.abspath(home))):
        return True
    fs = [f.lower() for f in os.listdir(d)]
    return all(f in fs for f in ('whisper.dll', 'ggml.dll', 'ggml-base.dll')) and any(f.startswith('ggml-cpu') for f in fs)


def whisper_program():
    """The same, and on Windows it is downloaded when it is missing (see model.py)."""
    from . import model
    return whisper_cli() or model.get_program()


RUNTIME = ('Windows is missing the Microsoft C++ runtime, which the speech program needs. Install it from https://aka.ms/vs/17/release/vc_redist.'
           + ('arm64' if 'ARM' in os.environ.get('PROCESSOR_ARCHITECTURE', '') else 'x64') + '.exe, then try again.')


def no_runtime():
    """True on a Windows PC without Microsoft's C++ runtime (many do not have it; install.ps1 adds it)."""
    d = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32')
    return WIN and not all(os.path.exists(os.path.join(d, f)) for f in ('msvcp140.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'vcomp140.dll'))


def log(*a):
    print('[reelfx]', *a, file=sys.stderr, flush=True)


def run(cmd, heavy=False, quiet=False, **kw):
    """Run a command. heavy=True wraps it in $REELFX_LOCK (e.g. a script that holds a machine-wide build lock)."""
    if heavy and os.environ.get('REELFX_LOCK'):
        cmd = shlex.split(os.environ['REELFX_LOCK']) + list(cmd)
    if not quiet:
        log('$', ' '.join(shlex.quote(str(c)) for c in cmd)[:300])
    cmd = [str(c) for c in cmd]
    cmd[0] = tool(cmd[0])
    return subprocess.run(cmd, check=True, **kw)


def npx_hf(*args, heavy=False, **kw):
    return run(['npx', '--yes', HF, *args], heavy=heavy, **kw)


def probe(path):
    """-> dict(w, h, dur, fps, audio) with rotation applied (phone footage is often stored sideways)."""
    out = subprocess.run(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_streams', '-show_format', path],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d['streams'] if s['codec_type'] == 'video')
    w, h = int(v['width']), int(v['height'])
    rot = 0
    for sd in v.get('side_data_list', []) or []:
        if 'rotation' in sd:
            rot = int(float(sd['rotation']))
    rot = int(v.get('tags', {}).get('rotate', rot))
    if abs(rot) % 180 == 90:
        w, h = h, w
    num, den = (v.get('avg_frame_rate') or '30/1').split('/')
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return dict(w=w, h=h, dur=float(d['format']['duration']), fps=fps,
                audio=any(s['codec_type'] == 'audio' for s in d['streams']))


def which_or(env, *candidates):
    if os.environ.get(env):
        return os.path.expanduser(os.environ[env])
    for c in candidates:
        p = shutil.which(c) if '/' not in c else (os.path.expanduser(c) if os.path.exists(os.path.expanduser(c)) else None)
        if p:
            return p
    return None


def whisper_model():
    """The speech model's path. Downloads it the first time (see model.py)."""
    from . import model
    return model.get()


def theme(name):
    from .themes import THEMES
    if name not in THEMES:
        sys.exit(f'reelfx: unknown theme {name!r}. Pick one of: {", ".join(THEMES)}')
    return THEMES[name]


def fresh(target, *sources):
    """True if target exists and is newer than every source (lets steps be cached between runs)."""
    if not os.path.exists(target):
        return False
    t = os.path.getmtime(target)
    return all(not os.path.exists(s) or os.path.getmtime(s) <= t for s in sources)
