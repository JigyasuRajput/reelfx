"""Updates: is there a newer reelfx on GitHub, and one click (or `reelfx update`) to get it.
reelfx is installed as a git clone, so an update is a fast-forward of `main`. The new code then finishes the job itself
(`python -m reelfx.update --finish`: packages, skills, does it start?). If that fails, the old version is put back."""
import os, subprocess, sys, threading, time
from .util import ROOT

PACKAGES = ['numpy', 'anthropic', 'mcp']                   # what install.sh / install.ps1 put in the .venv
EVERY = 6 * 3600                                           # seconds between looks at GitHub while the app is open
LOCK = threading.RLock()
STATE = dict(step='idle', available=False, news=[], more=0, error=None)      # step: idle | updating | restarting | error
LOOK = dict(at=0, busy=False)
BOOT = time.time()                                         # a new number after a restart: the page waits for it to change


class Problem(Exception):
    """Something to tell the person, in plain words."""


def _run(cmd, timeout=60, **kw):
    if os.name == 'nt':
        kw['creationflags'] = subprocess.CREATE_NO_WINDOW
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', PYTHONPATH=os.pathsep.join(x for x in (ROOT, os.environ.get('PYTHONPATH')) if x))
    return subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL,
                          timeout=timeout, **kw)


def git(*args, timeout=60):
    try:
        r = _run(['git', *args], timeout)
    except FileNotFoundError:
        raise Problem('Git is missing on this computer. Run the install command from the website again.')
    except subprocess.TimeoutExpired:
        raise Problem('GitHub took too long to answer. Check your internet connection and try again.')
    if r.returncode:
        raise Problem((r.stderr or r.stdout).strip()[-300:] or f'git {args[0]} failed')
    return r.stdout.strip()


def managed():
    """Only a normal install is updated: a clone on `main`. Not someone's own branch, worktree or a copied folder."""
    try:
        return os.path.exists(os.path.join(ROOT, '.git')) and git('rev-parse', '--abbrev-ref', 'HEAD') == 'main' and bool(git('remote', 'get-url', 'origin'))
    except Problem:
        return False


def version():
    try:
        return git('rev-parse', '--short', 'HEAD')
    except Problem:
        return ''


def whats_new():
    """[title] of everything on GitHub that isn't here yet, newest first. Pull requests show their title."""
    try:
        git('merge-base', '--is-ancestor', 'HEAD', 'FETCH_HEAD')
    except Problem:
        return []                                          # this copy has commits of its own: leave it alone
    out = []
    for c in git('log', '--first-parent', '--format=%s%x1f%b%x1e', 'HEAD..FETCH_HEAD').split('\x1e'):
        subject, _, text = c.strip().partition('\x1f')
        if subject:
            out.append(text.strip().split('\n')[0] if subject.startswith('Merge pull request') and text.strip() else subject)
    return out


def check(timeout=120):
    if not managed():
        return []
    try:
        git('fetch', '-q', 'origin', 'main', timeout=timeout)
    except Problem as e:
        raise Problem('Could not reach GitHub. Check your internet connection and try again.') if 'fatal:' in str(e) else e
    return whats_new()


def _look():
    try:
        new = check()
        with LOCK:
            if STATE['step'] in ('idle', 'error'):
                STATE.update(available=bool(new), news=new[:6], more=max(0, len(new) - 6))
    except Problem:
        pass                                               # offline: say nothing, look again later
    finally:
        LOOK.update(at=time.time(), busy=False)


def state():
    """For the app. Looks at GitHub in the background, so opening the app never waits for it."""
    with LOCK:
        if not LOOK['busy'] and STATE['step'] in ('idle', 'error') and time.time() - LOOK['at'] > EVERY and not os.environ.get('REELFX_NO_UPDATE_CHECK'):
            LOOK['busy'] = True
            threading.Thread(target=_look, daemon=True).start()
        return dict(STATE, checking=LOOK['busy'], boot=BOOT)


def busy():
    return STATE['step'] in ('updating', 'restarting')


def install():
    """Get the new version. -> [title] of what came with it. Raises Problem, with the old version still in place."""
    if not managed():
        raise Problem('This copy of reelfx is not a normal install (or is on its own branch), so update it with git.')
    new = check(timeout=900)
    if not new:
        return []
    old = git('rev-parse', 'HEAD')
    try:
        git('merge', '-q', '--ff-only', 'FETCH_HEAD', timeout=300)
    except Problem as e:
        if 'overwritten' in str(e):
            raise Problem("Some of reelfx's own files were changed on this computer, and the update would replace them. Nothing was updated.")
        raise
    try:
        r = _run([sys.executable, '-m', 'reelfx.update', '--finish'], timeout=900)
        why = (r.stderr or r.stdout).strip().split('\n')[-1][-300:] if r.returncode else ''
    except subprocess.TimeoutExpired:
        why = 'It took too long.'
    if why:
        git('reset', '-q', '--keep', old)
        raise Problem(f'The new version did not start, so the old one was put back. {why}')
    return new


def start(restart, running):
    """The app's button: update in the background, then restart()."""
    with LOCK:
        if busy():
            return state()
        if running():
            raise ValueError('Something is still being made. Wait until it is done, then update.')
        STATE.update(step='updating', error=None)

    def work():
        try:
            install()
            STATE.update(step='restarting')
            time.sleep(1.5)                                # the page hears "restarting" first
            restart()
        except Exception as e:
            STATE.update(step='error', error=str(e))
    threading.Thread(target=work, daemon=True).start()
    return state()


def link_skills():
    """New skills for Claude Code, like the installer does. Anything the person put there themselves stays."""
    src, dst = os.path.join(ROOT, 'skills'), os.path.expanduser('~/.claude/skills')
    if not os.path.isdir(dst):
        return
    for n in sorted(os.listdir(src)):
        a, b = os.path.join(src, n), os.path.join(dst, n)
        if not os.path.isdir(a) or os.path.lexists(b):
            continue
        try:
            if os.name == 'nt':
                _run(['cmd', '/c', 'mklink', '/J', b, a])
            else:
                os.symlink(a, b)
        except OSError:
            pass


def finish():
    """Runs in the new code, right after it arrived."""
    if os.path.realpath(sys.prefix) == os.path.realpath(os.path.join(ROOT, '.venv')):
        r = _run([sys.executable, '-m', 'pip', 'install', '-q', '--disable-pip-version-check', *PACKAGES], timeout=800)
        if r.returncode:
            sys.exit('Could not install its packages. Check your internet connection and try again.')
    link_skills()
    from . import cli                                      # noqa: F401  does it start?
    from .app import server                                # noqa: F401


def main(only_check=False):
    try:
        if not managed():
            raise Problem('This copy of reelfx is not a normal install (or is on its own branch), so update it with git.')
        new = check() if only_check else install()
    except Problem as e:
        sys.exit(f'reelfx update: {e}')
    if not new:
        print(f'reelfx is up to date ({version()}).'); return
    print('New in reelfx:' if only_check else f'reelfx is updated ({version()}). New:')
    print('\n'.join(f'  - {t}' for t in new))
    print('Get it with:  reelfx update' if only_check else 'If the reelfx app is open, close it and start it again.')


if __name__ == '__main__' and '--finish' in sys.argv:
    finish()
