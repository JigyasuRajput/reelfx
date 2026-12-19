"""Connect Claude from the app, with no terminal: install Claude Code (Anthropic's own installer) if it is missing, then run its
login. The login opens in the browser on this computer; Claude Code keeps it, reelfx never sees the account or a password."""
import os, re, subprocess, threading, time
from . import ai_editor

LOCK = threading.RLock()
STATE = dict(step='idle', url=None, error=None)          # step: idle | installing | login | done | error
PROC = {}
LOGIN_MINUTES = 10


def state():
    with LOCK:
        return dict(STATE)


def _set(**kw):
    with LOCK:
        STATE.update(kw)


def _installer():
    if os.name == 'nt':
        return ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', '$ErrorActionPreference="Stop"; irm https://claude.ai/install.ps1 | iex']
    return ['bash', '-c', 'set -o pipefail; curl -fsSL https://claude.ai/install.sh | bash']


def _open(args):
    kw = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=os.path.expanduser('~'), **kw)
    with LOCK:
        PROC['p'] = p
    return p


def _plain(text):
    return re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', text).replace('\r', '\n')


def _last(text, fallback):
    lines = [re.sub(r'^Paste code here[^>]*>', '', x.strip()).strip() for x in _plain(text).split('\n')]
    lines = [x for x in lines if x]
    lines = [x for x in lines if not x.startswith(('http', 'Opening browser', 'If the browser'))]
    return lines[-1][:300] if lines else fallback


def _work(run):
    mine = lambda: PROC.get('run') is run                  # cancelled or started again: this one has nothing more to say
    try:
        if not ai_editor.claude_cli():
            _set(step='installing')
            p = _open(_installer())
            out = p.communicate(timeout=600)[0].decode(errors='replace')
            if not mine():
                return
            if p.returncode != 0 or not ai_editor.claude_cli():
                raise RuntimeError('Could not install Claude Code. ' + _last(out, 'Check your internet connection and try again.'))
        cli = ai_editor.claude_cli()
        ai_editor.forget_login()
        if ai_editor.claude_login() is not True:
            p = _open([cli, 'auth', 'login'])
            if not mine():
                return p.kill()
            _set(step='login')
            stop = threading.Timer(LOGIN_MINUTES * 60, p.kill); stop.daemon = True; stop.start()
            out = ''
            while True:
                b = os.read(p.stdout.fileno(), 4096)
                if not b:
                    break
                out += b.decode(errors='replace')
                m = re.search(r'https://(?:claude\.ai|claude\.com|platform\.claude\.com|console\.anthropic\.com)/\S+(?=\s)', _plain(out))
                if m and mine():
                    _set(url=m.group(0))
            p.wait(); late = not stop.is_alive(); stop.cancel()
            if not mine():
                return
            ai_editor.forget_login()
            if ai_editor.claude_login() is not True:
                raise RuntimeError('The login took too long. Try again.' if late else _last(out, 'The login did not finish. Try again.'))
        ai_editor.save('claude_code')
        _set(step='done', url=None)
    except subprocess.TimeoutExpired:
        PROC['p'].kill()
        if mine():
            _set(step='error', url=None, error='The install took too long. Check your internet connection and try again.')
    except Exception as e:
        if mine():
            _set(step='error', url=None, error=str(e))


def start():
    with LOCK:
        if STATE['step'] not in ('installing', 'login'):
            run = PROC['run'] = object()
            STATE.update(step='login' if ai_editor.claude_cli() else 'installing', url=None, error=None)
            threading.Thread(target=_work, args=(run,), daemon=True).start()
    return state()


def code(text):
    """The code the login page shows when the browser could not come back by itself."""
    text = re.sub(r'\s+', '', str(text or ''))
    p = PROC.get('p')
    if not text or len(text) > 500:
        raise ValueError('Paste the code from the login page.')
    if state()['step'] != 'login' or not p or p.poll() is not None:
        raise ValueError('That login is over. Press Connect Claude again.')
    p.stdin.write(text.encode() + b'\n'); p.stdin.flush()
    return state()


def cancel():
    with LOCK:
        PROC['run'] = None
        p = PROC.get('p')
        if p and p.poll() is None:
            p.kill()
        STATE.update(step='idle', url=None, error=None)
    return state()
