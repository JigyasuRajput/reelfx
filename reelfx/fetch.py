"""Get a video from a link (YouTube, a podcast, a talk, an interview: anything yt-dlp supports), so any command can edit it.

  reelfx fetch URL [-o DIR]        -> prints the downloaded MP4's path

yt-dlp is optional: `reelfx doctor` says how to install it. The best MP4 up to 1080p with sound is downloaded once per link
(~/.reelfx/downloads/<hash>/, reused on the next run), next to a source.json with the link and title.
Only use your own videos or videos you have permission to clip."""
import glob, hashlib, json, os, re, shutil, subprocess, sys
from urllib.parse import urlparse
from .util import log, probe

CACHE = os.path.expanduser('~/.reelfx/downloads')
RIGHTS = 'Only use your own videos or videos you have permission to clip.'


def is_url(s):
    """True for an http(s) link with a host. Nothing else (file:, ftp:, a bare word) counts as a link."""
    if not isinstance(s, str) or not re.match(r'(?i)^https?://', s.strip()):
        return False
    u = urlparse(s.strip())
    return u.scheme.lower() in ('http', 'https') and bool(u.hostname)


def ytdlp():
    """The yt-dlp command as a list ([exe] or [python, -m, yt_dlp]), or None when it is not installed."""
    exe = os.environ.get('REELFX_YTDLP') or shutil.which('yt-dlp')
    if exe:
        return [exe]
    try:
        import yt_dlp  # noqa: F401
        return [sys.executable, '-m', 'yt_dlp']
    except ImportError:
        return None


def install_hint():
    return ('winget install yt-dlp.yt-dlp   (or: py -m pip install yt-dlp)' if os.name == 'nt' else
            'brew install yt-dlp   (or: python3 -m pip install yt-dlp)')


def version():
    cmd = ytdlp()
    if not cmd:
        return None
    try:
        return subprocess.run(cmd + ['--version'], capture_output=True, text=True, timeout=30).stdout.strip() or None
    except Exception:
        return None


def _mb(n):
    return f'{n / 1e6:.0f} MB' if n >= 1e6 else f'{n / 1e3:.0f} KB'


def download(url, dest):
    """Download one link into the folder dest -> the MP4's path. Progress goes to stderr as `fetch: ...` lines."""
    if not is_url(url):
        raise SystemExit(f'reelfx fetch: not an http(s) link: {url!r}')
    cmd = ytdlp()
    if not cmd:
        raise SystemExit(f'reelfx fetch: yt-dlp is not installed. Install it with: {install_hint()}')
    url = url.strip()
    os.makedirs(dest, exist_ok=True)
    log(f'fetch: looking up {url}')
    # --print makes yt-dlp quiet; --progress keeps the progress lines
    args = cmd + ['--no-playlist', '--newline', '--progress', '--no-colors', '--restrict-filenames', '--no-mtime',
                  '-f', 'bv*+ba/b', '-S', 'res:1080,ext:mp4:m4a,vcodec:h264', '--merge-output-format', 'mp4',
                  '-o', os.path.join(dest.replace('%', '%%'), '%(title).60B-%(id)s.%(ext)s'),
                  '--progress-template', 'download:[fetch] %(progress.downloaded_bytes)s %(progress.total_bytes)s %(progress.total_bytes_estimate)s',
                  '--print', 'after_move:[path] %(filepath)s', '--print', 'before_dl:[title] %(title)s',
                  '--print', 'before_dl:[heat] %(heatmap)j',                   # YouTube's "most replayed" graph, for the clip picker
                  '--', url]                                       # a list, never a shell; `--` so the link is never read as an option
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    path, title, part, last, tail, heat = None, None, 0, -1, [], None
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith('[fetch] '):
            got, tot, est = (line.split() + ['NA'] * 3)[1:4]
            try:
                total = float(tot if tot != 'NA' else est)
                pct = int(min(100, float(got) * 100 / total))
            except (ValueError, ZeroDivisionError):
                continue
            if pct < last:                                         # video and sound come as two downloads
                part += 1
            if pct != last:
                last = pct
                log(f'fetch: downloading {pct}% of {_mb(total)}' + (' (sound)' if part else ''))
        elif line.startswith('[path] '):
            path = line[7:].strip()
        elif line.startswith('[heat] '):
            try:
                heat = json.loads(line[7:]) or None                # most videos under ~50,000 views have none
            except ValueError:
                pass
        elif line.startswith('[title] '):
            title = title or line[8:].strip()
        else:
            tail.append(line); tail = tail[-20:]
    if p.wait() != 0 or not path or not os.path.exists(path):
        err = next((l for l in reversed(tail) if 'ERROR' in l), tail[-1] if tail else 'yt-dlp failed')
        err = re.sub(r'^ERROR:\s*(\[[^\]]+\]\s*)?([\w-]+:\s+)?', '', err.strip())    # yt-dlp's "ERROR: [site] id: " prefix
        raise SystemExit(f'reelfx fetch: could not download that link ({err[:200]})')
    try:
        info = probe(path)
    except Exception:
        raise SystemExit('reelfx fetch: that link has no video (an audio-only podcast?). reelfx needs a video with a person talking.')
    if not info['audio']:
        log('fetch: warning: the video has no sound, so there is nothing to transcribe')
    part = os.path.join(dest, 'source.json.part')           # written whole or not at all
    with open(part, 'w', encoding='utf-8') as fh:
        json.dump(dict(url=url, title=title or os.path.basename(path), file=os.path.basename(path), duration=round(info['dur'], 2),
                       w=info['w'], h=info['h'], heatmap=heat), fh, indent=1, ensure_ascii=False)
    os.replace(part, os.path.join(dest, 'source.json'))
    log(f'fetch: done {os.path.basename(path)} ({info["w"]}x{info["h"]}, {info["dur"]:.0f} s)')
    return path


def cached(url):
    """The MP4 for a link: downloaded once into ~/.reelfx/downloads/<hash>/ and reused after that."""
    if not is_url(url):
        raise SystemExit(f'reelfx: not an http(s) link: {url!r}')
    d = os.path.join(CACHE, hashlib.sha1(url.strip().encode()).hexdigest()[:12])
    sj = os.path.join(d, 'source.json')
    if os.path.exists(sj):
        try:
            name = json.load(open(sj, encoding='utf-8')).get('file')
        except (OSError, ValueError, AttributeError):      # a broken note: download again
            name = None
        f = os.path.join(d, os.path.basename(name or '-'))
        if os.path.isfile(f):
            log(f'fetch: already downloaded {os.path.basename(f)}')
            return f
    for f in glob.glob(os.path.join(d, '*.part')):                 # a download that was stopped half way
        os.remove(f)
    log(f'fetch: {RIGHTS}')
    return download(url, d)


def resolve(x):
    """A file path stays as it is; a link becomes the downloaded file's path."""
    return cached(x) if is_url(x) else x
