"""The AI editor behind the app's AI mode: the user types what they want ("make it hype, AI and MONEY behind my head,
confetti at the end"), the AI reads the transcript, the editor brain's plan and the catalogs, and answers with an edit
plan: template, hero words, format, grade, trim, template text, caption style and effects with times. The app fills the
editor with it, so the user sees every choice, can change any of it, and exports.

Use whatever AI you have:
  claude_code  your Claude subscription, through the Claude Code CLI on this computer (`claude -p`); no key
  anthropic    a Claude API key (or `ant auth login`, or ANTHROPIC_API_KEY)
  openai       an OpenAI API key
  gemini       a Google Gemini API key
  openrouter   an OpenRouter key (any model it serves)

Keys are stored only on this computer in ~/.reelfx/config.json (mode 600) and sent only to the provider you picked.
Everything else in reelfx works without AI."""
import json, os, re, shutil, subprocess, textwrap, time, urllib.request, urllib.error

from .over import TOP

MODEL = 'claude-opus-5-5'
FALLBACK = ('claude-fable-5-2', 'claude-fable-5-1', 'claude-opus-5-6', 'claude-opus-5-5', 'claude-opus-5', 'claude-sonnet-5-6', 'claude-sonnet-5-5')   # models that take fallbacks='default'
CONFIG = os.path.expanduser('~/.reelfx/config.json')
PROVIDERS = {   # id -> (name, default model, needs a key)
    'claude_code': ('Claude (your subscription)', '', False),
    'anthropic': ('Claude API key', MODEL, True),
    'openai': ('OpenAI', 'gpt-5', True),
    'gemini': ('Google Gemini', 'gemini-2.5-flash', True),
    'openrouter': ('OpenRouter', 'openrouter/auto', True),
}
TEXT_STYLES = ['bold', 'cinema', 'creator', 'studio', 'signature', 'story', 'boxed', 'highlight', 'pop', 'bounce']
OVERLAYS = ['light leak', 'speed lines']
EFFECTS = ['text', 'title', 'glitch', 'flash', 'confetti', 'overlay', 'zoom', 'shake', 'bw', 'focus', 'bgcolor', 'outline', 'halftone', 'thermal', 'silver', 'paper', 'galaxy']

SHADER_COLORS = {'outline': ['lime', 'white', 'orange', 'violet', 'sky'], 'halftone': ['mix', 'blue', 'orange', 'yellow', 'green', 'pink'],
                 'thermal': ['heat', 'ice', 'acid'], 'silver': ['silver', 'gold', 'rose', 'steel'],
                 'paper': ['cream', 'kraft', 'blue', 'red', 'green'], 'galaxy': ['cosmic', 'blue', 'ember', 'aurora']}                      # the same names as COLORS in shaders.py (which needs numpy)
ICON_NAMES = ['people', 'person', 'money', 'chart', 'clock', 'video', 'camera', 'plane', 'phone', 'laptop', 'code', 'spark', 'bulb', 'heart', 'star',
              'fire', 'globe', 'calendar', 'check', 'lock', 'chat', 'book', 'music', 'tool']      # the same names as ICONS in looks/room.py

SCHEMA = {
    'type': 'object',
    'properties': {
        'message': {'type': 'string', 'description': 'one or two short sentences to the user: what you did'},
        'template': {'type': 'string', 'description': 'one template id from the catalog'},
        'format': {'type': 'string', 'enum': ['9:16', '4:5', '16:9']},
        'grade': {'type': 'string', 'enum': ['auto', 'cinematic', 'clean', 'warm', 'moody', 'film', 'none']},
        'words': {'type': 'array', 'items': {'type': 'string'}, 'description': '0-4 hero words, exactly as spoken'},
        'start': {'type': ['number', 'null'], 'description': 'clip start in source seconds, or null for the whole video'},
        'end': {'type': ['number', 'null']},
        'hook': {'type': ['string', 'null'], 'description': 'hook title (creator template), else null'},
        'card': {'type': ['string', 'null'], 'description': 'story-sticker question (studio, grid), else null'},
        'cards': {'type': 'array', 'description': 'room template only: the 3D tiles, in the order they are said; else []', 'items': {
            'type': 'object',
            'properties': {
                'word': {'type': 'string', 'description': 'one word exactly as in the transcript: the tile lights up when it is said'},
                'icon': {'type': ['string', 'null'], 'description': ' | '.join(ICON_NAMES) + ' (null to show text instead)'},
                'text': {'type': ['string', 'null'], 'description': 'shown instead of an icon: a number or at most 6 characters ("3", "15+", "₹0")'},
                'label': {'type': 'string', 'description': 'at most 12 characters, under the tile'},
            },
            'required': ['word', 'icon', 'text', 'label'], 'additionalProperties': False}},
        'captions': {'type': 'boolean'},
        'captions_style': {'type': 'string', 'description': 'custom template caption style: ' + ' | '.join(TEXT_STYLES + ['none'])},
        'smart': {'type': 'boolean', 'description': 'add sound effects and overlays by meaning'},
        'cut': {'type': 'boolean', 'description': 'cut silences (custom template)'},
        'effects': {'type': 'array', 'description': 'effects on parts of the video; templates other than custom take only title, glitch, flash, confetti, overlay, zoom, shake and bw', 'items': {
            'type': 'object',
            'properties': {
                'type': {'type': 'string', 'enum': EFFECTS},
                't0': {'type': 'number', 'description': 'source seconds'},
                't1': {'type': 'number'},
                'style': {'type': ['string', 'null'], 'description': 'for type text: ' + ' | '.join(TEXT_STYLES) + '. For type title: glitch (the letters tear in red and cyan) or null. For type glitch: soft (less strong) or null (strong)'},
                'query': {'type': ['string', 'null'], 'description': 'for type overlay: ' + ' | '.join(OVERLAYS)},
                'text': {'type': ['string', 'null'], 'description': 'for type title: the title text, 2-6 words'},
                'on': {'type': ['string', 'null'], 'description': 'for halftone, thermal, paper and galaxy: person | background | all (the whole picture); for silver: person | all; else null'},
                'color': {'type': ['string', 'null'], 'description': 'for a shader, or null for its default. ' + '; '.join(f'{k}: {" | ".join(v)}' for k, v in SHADER_COLORS.items())},
            },
            'required': ['type', 't0', 't1', 'style', 'query', 'text', 'on', 'color'], 'additionalProperties': False}},
        'reasons': {'type': 'array', 'items': {'type': 'string'}, 'description': '2-6 short reasons, one per decision'},
    },
    'required': ['message', 'template', 'format', 'grade', 'words', 'start', 'end', 'hook', 'card', 'cards', 'captions', 'captions_style',
                 'smart', 'cut', 'effects', 'reasons'],
    'additionalProperties': False,
}

SYSTEM = """You are the editor inside reelfx, a video-editing app for creators. You decide how to edit one talking-head clip.

If the user wrote a request, do what it asks; otherwise make the best edit yourself. When a current edit is given, keep
everything the request doesn't change (a follow-up like "remove the confetti" changes only that).

- Pick exactly one template from the catalog. Match it to the delivery and the content (the catalog says what each is for).
- Hero words: 0-4 words copied exactly from the transcript that carry the idea (nouns, contrasts, numbers), never filler.
- Effects: title, glitch, flash, confetti, overlay, zoom, shake and bw (black-and-white) go on top of any template. Other templates have their own effects
  already, so add these there only when the user asks, and keep the ones in the current edit. Text styles on a part, focus blur,
  colour room and shaders only render with the "custom" template (Captions & Effects): pick it if the user asks for those.
  Effect times are source seconds inside the video; 1.5-3 s each.
- "glitch" tears the whole picture into sideways slices with red and blue split apart, and has its own sound: 0.6-1.8 s, on the first
  second or on one strong word. "flash" is one white flash (give it 0.5 s). "confetti" shoots from both bottom corners (3 s).
- A hook, on any template: a title of 2-6 strong words from t0 0 to about 2.5 s. A "glitch hook" is that title with style "glitch" plus a
  glitch from 0 to about 1.5 s; for "crazy" or "strong" add a shake over the same time and a flash where the glitch ends. The hook field
  is only for the creator template. If the template shows its own big words in those seconds, still do what the user asked.
- Say in the message only what is really in your plan.
- Shaders are effects too: "outline" (striped lines spread out from the body over the background), "halftone" (black ink dots like a
  pop-art print, on a flat colour), "thermal" (heat-camera colours), "silver" (the person turns to
  polished metal), "paper" (the person becomes a torn paper cutout in their own room, stop motion), "galaxy" (the person is filled with
  nebula clouds and stars). They are loud: 1.5-3.5 s each, at most one every 6 seconds, on
  the hook or on a word they fit (thermal on hot, fire, heat; halftone on pop, bold, famous; outline on energy, focus, big;
  silver on strong, rich, premium, future, AI, in gold for money and winning; paper on story, idea, handmade, news, memory;
  galaxy on universe, dream, mind, infinite, future).
- "room" shows 3D tiles: give it 2-3 cards for each idea worth showing (a list of ways, steps or reasons, numbers, concrete things),
  grouped within about 4 seconds of each other, with at least 6 seconds between groups. For every other template cards must be [].
- "gallery" shows the user's own pictures behind them. Pick it when they ask to show pictures, examples or screenshots, or when
  user_pictures is above 0 and the talk is about things to look at; with no pictures it uses moments from their video.
- For videos longer than about 75 seconds with no trim asked for, choose a 20-60 second window that is one complete thought.
- grade "auto" keeps the template's default. Keep reasons to one short sentence a creator understands."""


# ---------------------------------------------------------------- settings

def _cfg():
    try:
        return json.load(open(CONFIG))
    except Exception:
        return {}


def _save(c):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, 'w') as f:
        json.dump(c, f)
    os.chmod(CONFIG, 0o600)


def load_key(provider='anthropic'):
    return _cfg().get(f'{provider}_api_key') or None


def save_key(key, provider='anthropic'):
    c = _cfg(); c[f'{provider}_api_key'] = (key or '').strip() or None; _save(c)


def save(provider=None, key=None, model=None):
    c = _cfg()
    if provider:
        if provider not in PROVIDERS:
            raise ValueError(f'unknown provider {provider}')
        c['provider'] = provider
    p = provider or c.get('provider')
    if key is not None and p:
        c[f'{p}_api_key'] = key.strip() or None
        _MODELS.pop(p, None)                              # another key may have other models
    if model is not None and p:
        c.setdefault('models', {})[p] = model.strip() or None
    _save(c)


def claude_cli():
    """The Claude Code CLI, if it's installed (it runs on the user's own Claude login: no API key).
    Not the copy inside the Claude desktop app: that one only works while the app runs it, with the app's login."""
    import glob
    home = os.path.expanduser('~')
    cands = [shutil.which('claude'), f'{home}/.claude/local/claude', f'{home}/.local/bin/claude', '/opt/homebrew/bin/claude',
             '/usr/local/bin/claude', f'{home}/.npm-global/bin/claude', f'{home}/.bun/bin/claude',
             *sorted(glob.glob(f'{home}/.nvm/versions/node/*/bin/claude'), reverse=True)]
    if os.name == 'nt':
        cands += [shutil.which('claude.cmd'), shutil.which('claude.exe'), os.path.join(os.environ.get('APPDATA', ''), 'npm', 'claude.cmd'),
                  f'{home}\\.local\\bin\\claude.exe']
    if os.environ.get('REELFX_CLAUDE_CLI'):
        return os.path.expanduser(os.environ['REELFX_CLAUDE_CLI'])
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK) and 'Application Support/Claude/claude-code' not in c:
            return c
    return None


_LOGIN = {}


def claude_login():
    """-> True / False / None (unknown: an older CLI without `auth status`). Cached for a minute."""
    cli = claude_cli()
    if not cli:
        return False
    if cli in _LOGIN and time.time() - _LOGIN[cli][1] < (5 if _LOGIN[cli][0] is False else 60):   # logged out: look again soon
        return _LOGIN[cli][0]
    try:
        r = subprocess.run([cli, 'auth', 'status'], capture_output=True, text=True, timeout=20)
        ok = bool(json.loads(r.stdout).get('loggedIn')) if r.stdout.strip().startswith('{') else None   # exits 1 when logged out
    except Exception:
        ok = None
    _LOGIN[cli] = (ok, time.time())
    return ok


def forget_login():
    _LOGIN.clear()


def ready(p):
    if p == 'claude_code':
        return bool(claude_cli()) and claude_login() is not False
    if p == 'anthropic':
        return bool(load_key('anthropic') or os.environ.get('ANTHROPIC_API_KEY') or os.environ.get('ANTHROPIC_AUTH_TOKEN')
                    or os.path.isdir(os.path.expanduser('~/.config/anthropic')))
    env = {'openai': 'OPENAI_API_KEY', 'gemini': 'GEMINI_API_KEY', 'openrouter': 'OPENROUTER_API_KEY'}[p]
    return bool(load_key(p) or os.environ.get(env))


def provider():
    """The provider to use: the one picked in the app if it's ready, else the first one that is."""
    c = _cfg().get('provider')
    if c in PROVIDERS and ready(c):
        return c
    return next((p for p in PROVIDERS if ready(p)), None)


def status():
    c = _cfg()
    return {'provider': provider(), 'chosen': c.get('provider'),
            'providers': [dict(id=p, name=n, ready=ready(p), needs_key=k, has_key=bool(load_key(p)),
                               model=(c.get('models') or {}).get(p) or m) for p, (n, m, k) in PROVIDERS.items()],
            'claude_cli': bool(claude_cli()), 'claude_login': claude_login() if claude_cli() else False}


def available():
    return provider() is not None


def chosen(p):
    """The model picked for a provider ('' = your Claude Code's own default)."""
    return ((_cfg().get('models') or {}).get(p)) or PROVIDERS[p][1]


# These names always mean the newest one of their kind, so the list does not go out of date.
CLAUDE_MODELS = [dict(id='', name='Default'), dict(id='fable', name='Fable', note='strongest, uses most of your plan'), dict(id='opus', name='Opus', note='strong'),
                 dict(id='sonnet', name='Sonnet', note='balanced'), dict(id='haiku', name='Haiku', note='fastest, uses least')]
_MODELS = {}


def model_name(p, m):
    if p == 'claude_code':
        return next((x['name'] for x in CLAUDE_MODELS if x['id'] == m and m), '' if not m else m)
    return next((x['name'] for x in (_MODELS.get(p) or (0, []))[1] if x['id'] == m), m)


def _get(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=15) as r:
        return json.load(r)


def _list(p):
    """The models your key can use for this, newest first, asked from the provider itself."""
    if p == 'anthropic':
        import anthropic
        key = load_key('anthropic')
        client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        out = []
        for m in client.with_options(timeout=15, max_retries=1).models.list(limit=100):
            c = getattr(m, 'capabilities', None)               # the chat needs both; an older SDK does not say, so it is let through
            if c and not (c.structured_outputs.supported and c.effort.supported):
                continue
            out.append(dict(id=m.id, name=m.display_name))
        return out
    if p == 'openai':
        rows = _get('https://api.openai.com/v1/models', {'Authorization': f'Bearer {load_key(p) or os.environ.get("OPENAI_API_KEY")}'})['data']
        ok = [r for r in rows if re.match(r'(gpt-[4-9]|gpt-\d\d|o\d|chatgpt)', r['id'])
              and not re.search(r'audio|realtime|image|tts|transcribe|search|instruct|codex|-pro|deep-research|\d{4}-\d\d-\d\d', r['id'])]
        return [dict(id=r['id'], name=r['id']) for r in sorted(ok, key=lambda r: -(r.get('created') or 0))]
    if p == 'gemini':
        rows = _get('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200', {'x-goog-api-key': load_key(p) or os.environ.get('GEMINI_API_KEY') or ''}).get('models') or []
        return [dict(id=r['name'].split('/')[-1], name=r.get('displayName') or r['name'].split('/')[-1]) for r in rows
                if 'generateContent' in (r.get('supportedGenerationMethods') or []) and 'gemini' in r['name']
                and not re.search(r'image|tts|audio|live|embedding|robotics|computer', r['name'])]
    if p == 'openrouter':
        rows = _get('https://openrouter.ai/api/v1/models')['data']
        ok = [r for r in rows if 'response_format' in (r.get('supported_parameters') or []) and 'text' in ((r.get('architecture') or {}).get('output_modalities') or ['text'])]
        return sorted((dict(id=r['id'], name=r.get('name') or r['id']) for r in ok), key=lambda r: r['name'].lower())
    return []


def models(p=None):
    """-> what the model menu shows for a provider: {provider, model, models: [{id, name, note?}], error?}. Asked at most once an hour."""
    p = p or provider()
    if p not in PROVIDERS:
        return dict(provider=None, model='', models=[])
    now, err = chosen(p), None
    if p == 'claude_code':
        rows = list(CLAUDE_MODELS)
    else:
        if ready(p) and not (p in _MODELS and time.time() - _MODELS[p][0] < 3600):
            try:
                _MODELS[p] = (time.time(), _list(p))
            except Exception as e:                             # offline, or a wrong key: the menu still has the one in use
                print('models:', type(e).__name__, e, flush=True)
                err = 'Could not get the list of models.'
        rows = list((_MODELS.get(p) or (0, []))[1])
        if not any(r['id'] == PROVIDERS[p][1] for r in rows):
            rows.insert(0, dict(id=PROVIDERS[p][1], name=PROVIDERS[p][1]))
    if now and not any(r['id'] == now for r in rows):          # a name typed by hand
        rows.insert(0, dict(id=now, name=now))
    return dict(provider=p, model=now, models=rows, **({'error': err} if err else {}))


# ---------------------------------------------------------------- calling the AI

def _json(text):
    """The JSON object in a reply (models sometimes wrap it in prose or a code fence)."""
    text = (text or '').strip()
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r'\{.*\}', text, re.S)
        if not m:
            raise RuntimeError('the AI did not return an edit plan')
        return json.loads(m.group(0))


def _post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **headers})
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors='replace')[:300]
        raise RuntimeError(f'{e.code} {detail}')


def _call(p, system, user):
    model = chosen(p)
    schema_note = '\n\nReply with only one JSON object matching this JSON Schema, no prose:\n' + json.dumps(SCHEMA)
    if p == 'anthropic':
        import anthropic
        key = load_key('anthropic')
        client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        kw = dict(betas=['server-side-fallback-2026-07-01'], fallbacks='default') if model in FALLBACK else {}
        r = client.beta.messages.create(model=model, max_tokens=16000, system=system,
                                        output_config={'effort': 'medium', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
                                        messages=[{'role': 'user', 'content': user}], **kw)
        if r.stop_reason == 'refusal':
            raise RuntimeError('Claude declined to suggest an edit for this clip.')
        if r.stop_reason == 'schema_enforcement_failed':
            raise RuntimeError('Claude sent an answer reelfx could not read. Try again.')
        return _json(next((b.text for b in r.content if b.type == 'text'), ''))
    if p == 'claude_code':                       # the user's own Claude login, headless; no tools needed
        cli = claude_cli()
        if not cli:
            raise RuntimeError('Claude Code is not installed on this computer.')
        # the prompt goes in on stdin: a transcript can be longer than a Windows command line allows
        args = [cli, '-p', '--output-format', 'json'] + (['--model', model] if model else [])
        os.makedirs(os.path.expanduser('~/.reelfx'), exist_ok=True)
        r = subprocess.run(args, input=system + schema_note + '\n\n' + user, capture_output=True, text=True, timeout=300,
                           cwd=os.path.expanduser('~/.reelfx'), encoding='utf-8')
        try:
            out = json.loads(r.stdout)
        except Exception:
            out = {'is_error': True, 'result': (r.stderr or r.stdout or 'claude failed').strip()}
        if r.returncode != 0 or out.get('is_error'):
            msg = str(out.get('result') or r.stderr or 'claude failed')
            if 'login' in msg.lower() or 'logged in' in msg.lower():
                _LOGIN.pop(cli, None)
                raise RuntimeError('Claude Code is installed but not logged in. Open a terminal, run: claude  and log in with your Claude account (once), then try again.')
            raise RuntimeError(msg[:300])
        return _json(out.get('result', ''))
    if p in ('openai', 'openrouter'):
        key = load_key(p) or os.environ.get('OPENAI_API_KEY' if p == 'openai' else 'OPENROUTER_API_KEY')
        url = 'https://api.openai.com/v1/chat/completions' if p == 'openai' else 'https://openrouter.ai/api/v1/chat/completions'
        r = _post(url, {'model': model, 'response_format': {'type': 'json_object'},
                        'messages': [{'role': 'system', 'content': system + schema_note}, {'role': 'user', 'content': user}]},
                  {'Authorization': f'Bearer {key}'})
        return _json(r['choices'][0]['message']['content'])
    if p == 'gemini':
        key = load_key('gemini') or os.environ.get('GEMINI_API_KEY')
        r = _post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                  {'systemInstruction': {'parts': [{'text': system + schema_note}]}, 'contents': [{'role': 'user', 'parts': [{'text': user}]}],
                   'generationConfig': {'responseMimeType': 'application/json'}}, {'x-goog-api-key': key})
        return _json(r['candidates'][0]['content']['parts'][0]['text'])
    raise RuntimeError(f'unknown provider {p}')


def _claude_code(system, user, images, model, started):
    """One question to the user's own Claude, with nothing around it: no tools, no settings, no saved session. That keeps it to the
    tokens of the question itself (plain `claude -p` adds tens of thousands). images: JPEG files."""
    cli = claude_cli()
    if not cli:
        raise RuntimeError('Claude Code is not installed on this computer.')
    args = [cli, '-p', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--system-prompt', system, '--tools', '',
            '--strict-mcp-config', '--setting-sources', '', '--disable-slash-commands', '--no-session-persistence'] + (['--model', model] if model else [])
    if os.name == 'nt' and cli.lower().endswith(('.cmd', '.bat')):     # cmd.exe loses line breaks and quotes: the rules go in with the question
        args[args.index('--system-prompt') + 1] = 'Follow the rules in the message.'; user = system + '\n\n' + user
    content = [{'type': 'text', 'text': user}] + [x for name, f in images for x in (
        {'type': 'text', 'text': name}, {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': _b64(f)}})]
    os.makedirs(os.path.expanduser('~/.reelfx'), exist_ok=True)
    kw = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace',
                         cwd=os.path.expanduser('~/.reelfx'), **kw)
    if started:
        started(p)
    try:
        out, err = p.communicate(json.dumps({'type': 'user', 'message': {'role': 'user', 'content': content}}) + '\n', timeout=300)
    except subprocess.TimeoutExpired:
        p.kill(); p.communicate()
        raise RuntimeError('Claude took too long to answer. Try again.')
    res = {}
    for line in out.splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if isinstance(o, dict) and o.get('type') == 'result':
            res = o
    if p.returncode != 0 or not res or res.get('is_error'):
        msg = str(res.get('result') or err or 'Claude did not answer.').strip()
        if 'login' in msg.lower() or 'logged in' in msg.lower():
            forget_login()
            raise RuntimeError('Claude is not logged in any more. Connect it again.')
        if 'unknown option' in msg:
            raise RuntimeError('Your Claude Code is too old for this. Run "claude update" in a terminal, then try again.')
        raise RuntimeError(msg[:300])
    u = res.get('usage') or {}
    return res.get('result', ''), sum(int(u.get(k) or 0) for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens'))


def _b64(f):
    import base64
    with open(f, 'rb') as fh:
        return base64.b64encode(fh.read()).decode()


def ask(system, user, images=(), started=None):
    """One question, with pictures if you like -> (the JSON it answered, tokens used). images: [(name, jpeg file)].
    started(process) is called when there is a process that can be stopped."""
    p = provider()
    if not p:
        raise RuntimeError('Connect an AI first.')
    model = chosen(p)
    if p == 'claude_code':
        text, n = _claude_code(system, user, images, model, started)
    elif p == 'anthropic':
        import anthropic
        key = load_key('anthropic')
        client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        kw = dict(betas=['server-side-fallback-2026-07-01'], fallbacks='default') if model in FALLBACK else {}
        content = [{'type': 'text', 'text': user}] + [x for name, f in images for x in (
            {'type': 'text', 'text': name}, {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': _b64(f)}})]
        r = client.beta.messages.create(model=model, max_tokens=16000, system=system, messages=[{'role': 'user', 'content': content}], **kw)
        if r.stop_reason == 'refusal':
            raise RuntimeError('Claude declined to do that.')
        text, n = next((b.text for b in r.content if b.type == 'text'), ''), r.usage.input_tokens + r.usage.output_tokens
    elif p in ('openai', 'openrouter'):
        key = load_key(p) or os.environ.get('OPENAI_API_KEY' if p == 'openai' else 'OPENROUTER_API_KEY')
        url = 'https://api.openai.com/v1/chat/completions' if p == 'openai' else 'https://openrouter.ai/api/v1/chat/completions'
        content = [{'type': 'text', 'text': user}] + [x for name, f in images for x in (
            {'type': 'text', 'text': name}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + _b64(f)}})]
        r = _post(url, {'model': model, 'response_format': {'type': 'json_object'},
                        'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': content}]}, {'Authorization': f'Bearer {key}'})
        text, n = r['choices'][0]['message']['content'], (r.get('usage') or {}).get('total_tokens') or 0
    else:
        key = load_key('gemini') or os.environ.get('GEMINI_API_KEY')
        parts = [{'text': user}] + [x for name, f in images for x in ({'text': name}, {'inline_data': {'mime_type': 'image/jpeg', 'data': _b64(f)}})]
        r = _post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                  {'systemInstruction': {'parts': [{'text': system}]}, 'contents': [{'role': 'user', 'parts': parts}],
                   'generationConfig': {'responseMimeType': 'application/json'}}, {'x-goog-api-key': key})
        text, n = r['candidates'][0]['content']['parts'][0]['text'], (r.get('usageMetadata') or {}).get('totalTokenCount') or 0
    try:
        out = _json(text)
    except (ValueError, RuntimeError):
        out = None
    if not isinstance(out, dict):
        raise RuntimeError('The AI sent an answer reelfx could not read. Try again.')
    return out, n


def _clean(out, catalog, edl, duration):
    """Keep the app consistent whatever the model sends: known ids, valid styles, effects inside the video."""
    ids = {c['id'] for c in catalog}
    if out.get('template') not in ids:
        out['template'] = edl.get('look', {}).get('name') if edl.get('look', {}).get('name') in ids else catalog[0]['id']
    out['format'] = out.get('format') if out.get('format') in ('9:16', '4:5', '16:9') else '9:16'
    out['grade'] = out.get('grade') if out.get('grade') in ('auto', 'cinematic', 'clean', 'warm', 'moody', 'film', 'none') else 'auto'
    out['words'] = [str(w) for w in (out.get('words') or [])][:4]
    out['captions_style'] = out.get('captions_style') if out.get('captions_style') in TEXT_STYLES + ['none'] else 'bold'
    fx = []
    for e in out.get('effects') or []:
        t = e.get('type')
        if t not in EFFECTS:
            continue
        a, b = max(0.0, float(e.get('t0') or 0)), min(duration, float(e.get('t1') or 0))
        if b - a < 0.3:
            continue
        g = dict(type=t, t0=round(a, 2), t1=round(b, 2))
        if t == 'text':
            if e.get('style') not in TEXT_STYLES:
                continue
            g['style'] = e['style']
        if (t, e.get('style')) in (('title', 'glitch'), ('glitch', 'soft')):
            g['style'] = e['style']
        if t == 'overlay' and e.get('query') in ('confetti', 'glitch'):      # their old name, from an edit made before they were effects of their own
            t = g['type'] = e['query']
        if t == 'overlay':
            if e.get('query') not in OVERLAYS:
                continue
            g['query'] = e['query']
        if t == 'title':
            if not (e.get('text') or '').strip():
                continue
            g['text'] = textwrap.shorten(e['text'], 40, placeholder='') or e['text'].strip()[:40]
        if t in SHADER_COLORS:
            g['on'] = e.get('on') if t != 'outline' and e.get('on') in ('person', 'background', 'all') else None
            g['color'] = e.get('color') if e.get('color') in SHADER_COLORS[t] else None
        fx.append(g)
    out['effects'] = fx if out['template'] == 'custom' else [g for g in fx if g['type'] in TOP]
    cards = []
    for c in (out.get('cards') or []) if out['template'] == 'room' else []:
        if isinstance(c, dict) and str(c.get('word') or '').strip():
            cards.append(dict(word=str(c['word']).strip()[:30], icon=c.get('icon') if c.get('icon') in ICON_NAMES else None,
                              text=str(c.get('text') or '')[:6] or None, label=str(c.get('label') or c['word']).strip()[:12]))
    out['cards'] = cards[:18]
    for k in ('message', 'hook', 'card'):
        out[k] = out.get(k) or (None if k != 'message' else '')
    for k in ('captions', 'smart', 'cut'):
        out[k] = bool(out.get(k, k == 'captions'))
    out['reasons'] = [str(r) for r in (out.get('reasons') or [])][:6]
    return out


def suggest(catalog, words_src, edl, duration, clips=None, prompt=None, current=None, history=None, pictures=0):
    """-> dict matching SCHEMA. catalog: [{id, name, description}]; words_src: source-time words."""
    p = provider()
    if not p:
        raise RuntimeError('Connect an AI first.')
    transcript = ' '.join(f'[{w["t0"]:.1f}] {w["w"].strip()}' if i % 12 == 0 else w['w'].strip() for i, w in enumerate(words_src))
    brief = {
        'duration_seconds': round(duration, 1),
        'catalog': catalog,
        'text_styles': TEXT_STYLES, 'overlays': OVERLAYS,
        'editor_brain': {k: edl.get(k) for k in ('hook', 'heroes', 'look', 'words_per_sec')},
        'moments': [{'t': m['t'], 'type': m['type'], 'trigger': m['trigger']} for m in edl.get('moments', [])][:40],
        'best_clips': clips or [], 'user_pictures': pictures,
    }
    user = f'<brief>\n{json.dumps(brief)}\n</brief>\n<transcript>\n{transcript}\n</transcript>'
    if current:
        user += f'\n<current_edit>\n{json.dumps(current)}\n</current_edit>'
    if history:
        user += '\n<earlier_requests>\n' + '\n'.join(f'- {h}' for h in history[-6:]) + '\n</earlier_requests>'
    user += f'\n<request>\n{prompt.strip() if prompt and prompt.strip() else "(no request: make the best edit)"}\n</request>'
    out = _clean(_call(p, SYSTEM, user), catalog, edl, duration)
    out['provider'] = PROVIDERS[p][0]
    out['model'] = model_name(p, chosen(p))
    return out
