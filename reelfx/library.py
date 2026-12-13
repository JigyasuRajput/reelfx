"""Asset library: every SFX / VFX the editor can reach, searchable by meaning.

Sources, merged into one index:
  1. built-in SFX (reelfx/sfx.py): real CC0 recordings from reelfx/sounds, synthesised only as a last resort
  2. your own folders, registered with `reelfx library add DIR` (or REELFX_LIBRARY=dir1:dir2)
     - audio files (.mp3/.wav) and video overlays (.mp4/.webm)
     - descriptions are read from the folder's README.md tables ("| file | use |") and index.json (blend modes)
  3. assets fetched with `reelfx assets fetch` (Freesound for SFX, Pixabay for VFX), stored in ~/.reelfx/library
     with their licence next to them.

Pixabay and non-CC0 Freesound files are never copied into this repo (their terms don't allow redistributing the files);
the only sounds shipped are the CC0 ones in reelfx/sounds, searched after your own folders so yours win."""
import glob, json, os, re, sys

HOME = os.path.expanduser(os.environ.get('REELFX_HOME', '~/.reelfx'))
CONF = os.path.join(HOME, 'library.json')
FETCHED = os.path.join(HOME, 'library')
BUNDLED = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sounds')   # CC0 sounds shipped with reelfx
AUDIO, VIDEO = ('.mp3', '.wav', '.m4a', '.ogg'), ('.mp4', '.webm', '.mov')

BUILTIN = {   # name: description (tags) - synthesised in reelfx/sfx.py
    'whoosh': 'synth whoosh transition swipe air fast', 'pop': 'synth pop soft ui text appear emoji bubble',
    'click': 'synth click soft hero word ui mouse', 'tick': 'synth tick soft word list counter clock',
    'riser': 'synth riser build tension before reveal', 'boom': 'synth boom low impact big reveal hit',
    'punch': 'synth punch hit impact slam', 'shimmer': 'synth shimmer magic sparkle twinkle',
}


def dirs():
    out = []
    if os.environ.get('REELFX_LIBRARY'):
        out += [os.path.expanduser(d) for d in os.environ['REELFX_LIBRARY'].split(':') if d]
    if os.path.exists(CONF):
        out += json.load(open(CONF)).get('dirs', [])
    if os.path.isdir(FETCHED):
        out.append(FETCHED)
    if os.path.isdir(BUNDLED):
        out.append(BUNDLED)                               # last: your own sounds win
    seen, res = set(), []
    for d in out:
        d = os.path.abspath(os.path.expanduser(d))
        if d not in seen and os.path.isdir(d):
            seen.add(d); res.append(d)
    return res


def add_dir(d):
    d = os.path.abspath(os.path.expanduser(d))
    if not os.path.isdir(d):
        sys.exit(f'reelfx: not a folder: {d}')
    os.makedirs(HOME, exist_ok=True)
    c = json.load(open(CONF)) if os.path.exists(CONF) else {'dirs': []}
    if d not in c['dirs']:
        c['dirs'].append(d)
    json.dump(c, open(CONF, 'w'), indent=1)
    return d


def _readme_notes(d):
    """{file stem or name: description} from markdown tables in README.md files under d."""
    notes = {}
    for md in glob.glob(os.path.join(d, '**', 'README.md'), recursive=True):
        for line in open(md, errors='ignore'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells) < 2 or set(cells[0]) <= set('-: ') or cells[0].lower() in ('file', 'files', 'name'):
                continue
            desc = ' '.join(c for c in cells[1:] if c and not re.fullmatch(r'[\d.]+ ?s', c))
            for name in re.split(r',\s*|\s+/\s+', cells[0].replace('`', '')):
                name = name.strip()
                m = re.match(r'([\w.-]+?)(?:\.\.(\d+))?$', name)          # swoosh-1..4 -> swoosh-1 .. swoosh-4
                if m and m.group(2):
                    base = re.sub(r'\d+$', '', m.group(1))
                    for k in range(int(re.search(r'(\d+)$', m.group(1)).group(1)), int(m.group(2)) + 1):
                        notes[f'{base}{k}'] = desc
                elif name:
                    notes[os.path.splitext(name)[0]] = desc
    return notes


def index():
    """-> list of assets: dict(id, kind sfx|vfx, path, desc, blend, license, source)."""
    items = [dict(id=f'builtin:{k}', kind='sfx', path=None, builtin=k, desc=v, blend=None, license='reelfx (synthesised)')
             for k, v in BUILTIN.items()]
    for d in dirs():
        notes = _readme_notes(d)
        meta = {}
        for ij in glob.glob(os.path.join(d, '**', 'index.json'), recursive=True):
            try:
                for rel, m in json.load(open(ij)).items():
                    meta[os.path.normpath(os.path.join(os.path.dirname(ij), rel))] = m
            except Exception:
                pass
        lic_file = os.path.join(d, 'licenses.json')
        lics = json.load(open(lic_file)) if os.path.exists(lic_file) else {}
        for p in sorted(glob.glob(os.path.join(d, '**', '*'), recursive=True)):
            ext = os.path.splitext(p)[1].lower()
            if ext not in AUDIO + VIDEO or '/raw/' in p:
                continue
            stem = os.path.splitext(os.path.basename(p))[0]
            if ext in AUDIO and os.path.exists(os.path.splitext(p)[0] + '.norm.wav') and not p.endswith('.norm.wav'):
                continue                                  # prefer the loudness-normalised copy
            kind = 'sfx' if ext in AUDIO else 'vfx'
            m = meta.get(os.path.normpath(p), {})
            desc = notes.get(stem.replace('.norm', ''), '') or notes.get(os.path.basename(p), '')
            folder = os.path.basename(os.path.dirname(p))
            words = re.sub(r'[-_.]', ' ', stem.replace('.norm', ''))
            items.append(dict(id=os.path.relpath(p, d), kind=kind, path=p, desc=f'{words} {folder} {desc}'.strip(),
                              blend=m.get('blend') or ('alpha' if ext == '.webm' else 'screen' if kind == 'vfx' else None),
                              license=lics.get(os.path.relpath(p, d), {}).get('license') or _guess_license(d), source=d,
                              bundled=d == BUNDLED))
    return items


def key(item):
    """A short stable id for an asset (the app lists and plays assets by key, never by raw path)."""
    import hashlib
    return hashlib.sha1((item.get('path') or item['id']).encode()).hexdigest()[:12]


def by_key(items=None):
    return {key(x): x for x in (items if items is not None else index()) if x.get('path')}


def _guess_license(d):
    txt = ' '.join(open(f, errors='ignore').read(600) for f in glob.glob(os.path.join(d, 'README.md')))
    return 'Pixabay Content License' if 'Pixabay' in txt else 'see ' + d


def search(query, kind=None, n=5, items=None):
    q = [w for w in re.findall(r'[a-z0-9]+', query.lower()) if len(w) > 1]
    out = []
    for a in items if items is not None else index():
        if kind and a['kind'] != kind:
            continue
        text = a['desc'].lower()
        name = a['id'].lower()
        s = sum(3 if w in name else 1.5 if re.search(rf'\b{w}', text) else 0 for w in q)
        if 'dislikes' in text or "don't use" in text:
            s -= 6                                       # the README says not to use it
        if s > 0:
            out.append((s - (0.3 if a.get('builtin') else 0.15 if a.get('bundled') else 0), a))
    out.sort(key=lambda x: -x[0])
    return [a for _, a in out[:n]]


# ------------------------------------------------------------------ fetching (needs free API keys)
def fetch(query, kind='sfx', n=1):
    """Download the best match for `query`: SFX from Freesound (CC0 only), VFX from Pixabay videos.
    Keys: FREESOUND_API_KEY (freesound.org/apiv2/apply), PIXABAY_API_KEY (pixabay.com/api/docs)."""
    import urllib.parse, urllib.request
    os.makedirs(os.path.join(FETCHED, kind), exist_ok=True)
    lic_file = os.path.join(FETCHED, 'licenses.json')
    lics = json.load(open(lic_file)) if os.path.exists(lic_file) else {}
    got = []
    slug = lambda s: re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:40]
    if kind == 'sfx':
        key = os.environ.get('FREESOUND_API_KEY')
        if not key:
            sys.exit('reelfx: set FREESOUND_API_KEY (free: https://freesound.org/apiv2/apply) to fetch sound effects')
        url = 'https://freesound.org/apiv2/search/text/?' + urllib.parse.urlencode(dict(
            query=query, filter='license:"Creative Commons 0" duration:[0.1 TO 8]', sort='score',
            fields='id,name,previews,license,username,duration,url', page_size=n, token=key))
        res = json.load(urllib.request.urlopen(url, timeout=30))['results']
        for r in res[:n]:
            rel = f'sfx/{slug(query)}-{r["id"]}.mp3'
            urllib.request.urlretrieve(r['previews']['preview-hq-mp3'], os.path.join(FETCHED, rel))
            lics[rel] = dict(license='CC0 1.0', source=r['url'], author=r['username'], query=query)
            got.append(rel)
    else:
        key = os.environ.get('PIXABAY_API_KEY')
        if not key:
            sys.exit('reelfx: set PIXABAY_API_KEY (free: https://pixabay.com/api/docs/) to fetch video overlays')
        url = 'https://pixabay.com/api/videos/?' + urllib.parse.urlencode(dict(key=key, q=query, per_page=max(3, n), safesearch='true'))
        res = json.load(urllib.request.urlopen(url, timeout=30))['hits']
        for r in res[:n]:
            v = r['videos'].get('medium') or r['videos'].get('small')
            rel = f'vfx/{slug(query)}-{r["id"]}.mp4'
            urllib.request.urlretrieve(v['url'], os.path.join(FETCHED, rel))
            lics[rel] = dict(license='Pixabay Content License', source=r['pageURL'], author=r.get('user'), query=query)
            got.append(rel)
    json.dump(lics, open(lic_file, 'w'), indent=1)
    if not got:
        sys.exit(f'reelfx: nothing found for {query!r}')
    open(os.path.join(FETCHED, 'README.md'), 'a').close()
    return [os.path.join(FETCHED, g) for g in got]


def cmd(a):
    if a.cmd == 'library':
        if a.action == 'add':
            print(add_dir(a.path)); return
        for d in dirs():
            print(d)
        if not dirs():
            print('no folders yet: reelfx library add ~/path/to/sfx-folder')
        return
    if a.action == 'fetch':
        for p in fetch(a.query, a.kind or 'sfx'):
            print(p)
        return
    items = index()
    if a.action == 'search':
        res = search(a.query, a.kind, n=10, items=items)
    else:
        res = [x for x in items if not a.kind or x['kind'] == a.kind]
    for x in res:
        print(f'{x["kind"]}  {x["id"]:<44} {(x["blend"] or ""):<7} {x["desc"][:90]}')
    if a.action == 'search' and not res:
        print(f'nothing local for {a.query!r}. Fetch one: reelfx assets fetch "{a.query}" --kind {a.kind or "sfx"}')
