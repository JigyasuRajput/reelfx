"""The speech model (whisper.cpp's large-v3, compressed: 1.1 GB, once): found on this computer, or downloaded the first time it is needed.

A dropped connection costs nothing: the download goes on from where it stopped, now or on the next run. The file is checked before
it is used, so half a model never counts as one. Two jobs that need it at the same time share one download.

Not turbo, which reelfx used to download: it hears mixed Hindi and English as English, and translates the Hindi (0 of 5 real clips
right; this one 5 of 5). Turbo stays in use where it is, until someone picks Hinglish or Hindi: see get()."""
import hashlib, http.client, io, os, shutil, ssl, sys, time, urllib.error, urllib.request, zipfile
from .util import WIN, log, whisper_cli

DIR = os.path.expanduser('~/.cache/reelfx')
NAME = 'ggml-large-v3-q5_0.bin'
SIZE = 1081140203
SHA = 'd75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1'
GB = f'{SIZE / 1e9:.1f} GB'
HINDI = ['ggml-large-v3.bin', NAME]                        # the ones that write Hinglish as it is said
NAMES = HINDI + ['ggml-large-v3-turbo.bin', 'ggml-medium.en.bin', 'ggml-medium.bin', 'ggml-small.en.bin', 'ggml-base.en.bin']
WHOLE = {NAME: SIZE, 'ggml-large-v3-turbo.bin': 1624555275}
URL = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/' + NAME
TRIES = 8                                                  # drops in a row without one new byte before giving up
AGAIN = 'What is there is kept: try again and it goes on from there.'


def find(names=NAMES):
    """The best model on this computer, or None. $REELFX_WHISPER_MODEL wins."""
    m = os.environ.get('REELFX_WHISPER_MODEL')
    if m:
        return os.path.expanduser(m)
    for name in names:
        for d in [os.path.expanduser('~/.cache/whisper'), DIR, os.path.expanduser('~/models'), '/opt/homebrew/share/whisper-cpp']:
            p = os.path.join(d, name)
            if os.path.exists(p) and not (d == DIR and os.path.getsize(p) < WHOLE.get(name, 0)):      # (an older reelfx could leave half a file)
                return p
    return None


def _size(p):
    return os.path.getsize(p) if os.path.exists(p) else 0


def _lock(f):
    """True when this process now holds the download."""
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _certs():
    """The computer's certificates, plus pip's: the Python from python.org comes with none on a Mac."""
    c = ssl.create_default_context()
    try:
        from pip._vendor import certifi
        c.load_verify_locations(certifi.where())
    except Exception:
        pass
    return c


def _say(n, last):
    """Tells the percentage when it changed (the app reads these lines)."""
    pct = min(n * 100 // SIZE, 100)
    if pct != last:
        if sys.stderr.isatty():
            print(f'\r[reelfx] speech model: {pct}% of {GB}', end='\n' if pct == 100 else '', file=sys.stderr, flush=True)
        else:
            log(f'speech model: {pct}% of {GB}')
    return pct


def _pull(part):
    """One connection: adds to `part` from where it ends."""
    have = _size(part)
    req = urllib.request.Request(URL, headers={'User-Agent': 'reelfx', **({'Range': f'bytes={have}-'} if have else {})})
    with urllib.request.urlopen(req, timeout=30, context=_certs()) as r:
        if have and r.status != 206:                       # this network's proxy cannot resume: from the start
            have = 0
        last = -1
        with open(part, 'ab' if have else 'wb') as f:
            while have < SIZE and (chunk := r.read(1 << 18)):
                f.write(chunk); have += len(chunk)
                last = _say(have, last)


def _whole(part):
    h = hashlib.sha256()
    with open(part, 'rb') as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
    return h.hexdigest() == SHA


def _download(part, dest):
    if _size(dest) and _size(dest) > _size(part):          # half a file that an older reelfx took for a whole one
        os.replace(dest, part)
    if _size(part) > SIZE:
        os.remove(part)
    free = shutil.disk_usage(DIR).free
    if free < SIZE - _size(part) + (200 << 20):
        sys.exit(f'reelfx: the speech model needs {GB} and this disk has {free / 1e9:.1f} GB free. Make some room and try again.')
    log(f'speech model: downloading it ({GB}, only this once)')
    idle, fresh_start = 0, False
    while True:
        before, why = _size(part), ''
        if before < SIZE:
            try:
                _pull(part)
            except urllib.error.HTTPError as e:
                why = f'the server answered {e.code}'
            except (urllib.error.URLError, http.client.HTTPException, ssl.SSLError, ConnectionError, TimeoutError) as e:
                why = str(getattr(e, 'reason', e)) or type(e).__name__
            except OSError as e:
                sys.exit(f'reelfx: could not save the speech model in {DIR}: {e.strerror or e}')
        if _size(part) >= SIZE:
            if _whole(part):
                os.replace(part, dest)
                log('speech model: ready')
                return dest
            os.remove(part)
            if fresh_start:
                sys.exit('reelfx: the speech model arrives damaged on this network. Try another one (a phone hotspot works).')
            fresh_start, idle = True, 0
            log('speech model: the file was damaged, getting it again')
            continue
        idle = 0 if _size(part) > before else idle + 1
        if idle >= TRIES:
            sys.exit(f'reelfx: the speech model could not be downloaded ({why or "the connection closed"}). Check your internet. {AGAIN}')
        if sys.stderr.isatty():
            print(file=sys.stderr)
        log(f'speech model: the connection dropped ({why or "closed early"}), going on from {_size(part) * 100 // SIZE}%')
        time.sleep(min(2 ** idle, 15))


def get(hindi=False):
    """The model's path; downloads it first when this computer has none (hindi: none that can write Hinglish)."""
    names = HINDI if hindi else NAMES
    m = find(names)
    if m:
        return m
    os.makedirs(DIR, exist_ok=True)
    dest, part = os.path.join(DIR, NAME), os.path.join(DIR, NAME + '.part')
    with open(part + '.lock', 'w') as f:
        last = -1
        while not _lock(f):                                # someone else is getting it: wait, and show how far it is
            last = _say(_size(part), last)
            time.sleep(1)
        return find(names) or _download(part, dest)             # (closing the file, or the process ending, lets go of the lock)


# whisper.cpp itself, the program that runs the model. The installers get it; on Windows a missing or half one is fetched here.
HOME = os.path.expanduser('~/.reelfx/whisper')
TAG = 'b5907'
ZIPS = {'x64': ('whisper-bin-x64.zip', 'ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b'),
        'arm64': ('whisper-bin-win-cpu-arm64.zip', '4e522946827dcbc517d3cd7ee8d6cfe760e8143076924ac8513622694aa3ccfd')}


def _fetch(url, sha):
    """A small file, checked -> its bytes."""
    why = ''
    for n in range(5):
        if n:
            time.sleep(2 ** n)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'reelfx'}), timeout=30, context=_certs()) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() == sha:
                return data
            why = 'it arrived damaged'
        except urllib.error.HTTPError as e:
            why = f'the server answered {e.code}'
        except (http.client.HTTPException, OSError) as e:
            why = str(getattr(e, 'reason', e)) or type(e).__name__
    sys.exit(f'reelfx: the speech program (whisper.cpp) could not be downloaded ({why}). Check your internet and try again.')


def get_program():
    """whisper.cpp's program: downloads it on Windows. Elsewhere it says the one command that installs it."""
    if not WIN:
        sys.exit('reelfx: the speech program (whisper.cpp) is missing. ' + ('Open Terminal, run: brew install whisper-cpp, then try again.'
                 if sys.platform == 'darwin' else 'Install it from https://github.com/ggml-org/whisper.cpp, then try again.'))
    os.makedirs(HOME, exist_ok=True)
    with open(HOME + '.lock', 'w') as f:
        while not _lock(f):                                # the app gets it in the background: wait for that one
            time.sleep(0.5)
        if whisper_cli():
            return whisper_cli()
        name, sha = ZIPS['arm64' if 'ARM' in os.environ.get('PROCESSOR_ARCHITECTURE', '').upper() else 'x64']
        log('speech program: downloading it (9 MB, only this once)')
        data = _fetch(f'https://github.com/ggml-org/whisper.cpp/releases/download/{TAG}/{name}', sha)
        try:
            zipfile.ZipFile(io.BytesIO(data)).extractall(os.path.join(HOME, TAG))      # beside an older or half copy, which is then passed over
        except OSError as e:
            sys.exit(f'reelfx: could not save the speech program in {HOME}: {e.strerror or e}')
        p = whisper_cli()
        if not p:
            sys.exit(f'reelfx: the speech program was removed right after the download, most likely by your antivirus. Allow the folder {HOME} in it, then try again.')
        log('speech program: ready')
        return p
