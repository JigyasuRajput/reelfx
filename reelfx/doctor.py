"""`reelfx doctor`: check every dependency and say exactly how to fix what's missing.
`reelfx doctor --fix` also downloads a Whisper model when none is found."""
import os, shutil, subprocess, sys
from . import model

_C = sys.stdout.isatty()
OK, BAD, WARN = [f'\033[{c}m{m}\033[0m' if _C else m for c, m in (('32', '✓'), ('31', '✗'), ('33', '!'))]


def _ver(cmd, timeout=20):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr).strip() else ''
    except Exception:
        return ''


def main(fix=False):
    rows, bad = [], 0

    def check(name, ok, detail, hint='', optional=False):
        nonlocal bad
        mark = OK if ok else (WARN if optional else BAD)
        bad += (not ok and not optional)
        rows.append(f' {mark} {name:<14} {detail}' + (f'\n      -> {hint}' if not ok and hint else ''))

    py = sys.version_info
    check('python', py >= (3, 10), f'{py.major}.{py.minor}.{py.micro}', 'install Python 3.10+')
    try:
        import numpy
        check('numpy', True, numpy.__version__)
    except ImportError:
        check('numpy', False, 'not installed', 'run the installer again (it creates .venv with numpy)')
    from .util import whisper_cli, no_runtime, RUNTIME
    win = os.name == 'nt'
    hints = ({'ffmpeg': 'winget install Gyan.FFmpeg', 'node': 'winget install OpenJS.NodeJS.LTS', 'whisper-cli': 'reelfx gets it by itself with your first video. To get it now: reelfx doctor --fix'} if win else
             {'ffmpeg': 'brew install ffmpeg', 'node': 'brew install node  (Node 22+)', 'whisper-cli': 'brew install whisper-cpp'})
    for t, hint in [('ffmpeg', hints['ffmpeg']), ('ffprobe', hints['ffmpeg']), ('node', hints['node']), ('npx', hints['node'])]:
        p = shutil.which(t)
        check(t, bool(p), (_ver([p, '-version' if t.startswith('ff') else '--version'])[:60] or p) if p else 'not found', hint)
    if shutil.which('ffmpeg'):
        from .export import can_draw_text, ffmpeg
        check('captions in exports', can_draw_text(), ffmpeg() if can_draw_text() else 'this ffmpeg has no libass',
              'brew install ffmpeg-full' if not win else 'install an ffmpeg built with libass (gyan.dev builds have it)')
    wc = whisper_cli()
    if not wc and fix and win:
        try:
            wc = model.get_program()
        except SystemExit as e:
            print(e)
    check('whisper-cli', bool(wc), wc or 'not found', hints['whisper-cli'] + ', or set REELFX_WHISPER_CLI')
    if win:
        check('c++ runtime', not no_runtime(), 'missing' if no_runtime() else 'ready', RUNTIME)
    if shutil.which('node'):
        v = _ver([shutil.which('node'), '--version']).lstrip('v')
        major = int(v.split('.')[0]) if v[:1].isdigit() else 0
        if major and major < 22:
            check('node version', False, v, 'Node 22+ needed for HyperFrames: ' + hints['node'])

    m = model.find()
    if not m and fix:
        try:
            m = model.get()
        except SystemExit as e:                            # (the rest is still worth checking)
            print(e)
    check('whisper model', bool(m), m or 'none found',
          'reelfx gets it by itself with your first video (' + model.GB + ', once). To get it now: reelfx doctor --fix')

    from .util import HF
    if shutil.which('npx'):
        v = _ver([shutil.which('npx'), '--yes', HF, '--version'], timeout=300)    # the first run downloads it
        check('hyperframes', bool(v), f'{HF} {v}'.strip(), 'needs network the first time: npx --yes ' + HF + ' --version')

    pose = os.path.exists(os.path.expanduser('~/.reelfx/pose/Scripts/python.exe' if win else '~/.reelfx/pose/bin/python')) and os.path.exists(os.path.expanduser('~/.reelfx/pose_landmarker_lite.task'))
    task = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task'
    check('pose tracker', pose, 'ready' if pose else 'not set up (only for fx xray)',
          (f'py -3.12 -m venv %USERPROFILE%\\.reelfx\\pose && %USERPROFILE%\\.reelfx\\pose\\Scripts\\pip install mediapipe && curl.exe -L -o %USERPROFILE%\\.reelfx\\pose_landmarker_lite.task {task}' if win else
           f'python3.12 -m venv ~/.reelfx/pose && ~/.reelfx/pose/bin/pip install mediapipe && curl -L -o ~/.reelfx/pose_landmarker_lite.task {task}'), optional=True)
    from . import fetch
    if fix and not fetch.ytdlp():
        try:
            fetch.setup()
        except SystemExit as e:
            print(e)
    yv = fetch.version()
    check('link downloads', True, f'ready (yt-dlp {yv})' if yv else 'ready (reelfx gets the downloader with your first link)')
    from . import library
    n = len(library.index())
    check('asset library', True, f'{n} assets ({len(library.dirs())} folders)' + ('' if library.dirs() else ' - add yours: reelfx library add DIR'))
    for k, what in (('FREESOUND_API_KEY', 'fetch SFX'), ('PIXABAY_API_KEY', 'fetch VFX overlays')):
        check(k.lower().replace('_api_key', ' key'), bool(os.environ.get(k)), 'set' if os.environ.get(k) else f'not set (only to {what})',
              f'free key, then ' + (f'setx {k} ...' if win else f'export {k}=...'), optional=True)
    flux = shutil.which('mflux-generate') or os.path.exists(os.path.expanduser('~/.venvs/flux/bin/mflux-generate'))
    if not win:                                   # mflux runs on Apple silicon only; on Windows pass your own images (--bg)
        check('mflux', flux, 'found' if flux else 'not found (only for worldswap --prompt)', 'pip install mflux', optional=True)
    gain = os.environ.get('REELFX_SFX', '0.4 (default)')
    rows.append(f'   {"sfx gain":<14} {gain}')

    print('reelfx doctor\n' + '\n'.join(rows))
    print(f'\n{"all good - ready to edit." if not bad else f"{bad} problem(s) - fix the lines marked ✗ and run reelfx doctor again."}')
    return 1 if bad else 0
