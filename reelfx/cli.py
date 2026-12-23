"""reelfx command line.

  reelfx clean     IN.mp4 -o out.mp4 [--theme yellow] [--format 9:16|16:9|source]
  reelfx worldswap IN.mp4 -o out.mp4 --prompt "a neon city rooftop at night" [--at 4.2]
  reelfx prep      IN.mp4 [--format ...]        # transcribe + cut + cutout only (cached)
  reelfx edit      IN.mp4 --style cinematic     # a saved editing style (reelfx styles to list)
  reelfx shorts    URL --template float         # a link or long video -> its best clips, each edited as a short
  reelfx fetch     URL                          # download a link (yt-dlp); every command also takes a link as IN
  reelfx doctor    [--fix]                      # check dependencies (--fix downloads a Whisper model)

Only use your own videos or videos you have permission to clip.
"""
import argparse, os, sys
from .util import log


def make_edl(r):
    """Run the editor brain on a prepared clip and save build/edl.json (kept if it already exists and is newer)."""
    import json
    from . import brain, prep
    f = f'{r["build"]}/edl.json'
    tl = f'{r["build"]}/timeline.json'
    if os.path.exists(f) and os.path.getmtime(f) >= os.path.getmtime(tl):
        return json.load(open(f))
    shots = []
    try:
        if r['src_words'] and r['src_words'][-1]['t1'] < 240:
            shots = [prep.to_cut(t, r['segs'], r['dur']) for t in prep.shot_cuts(r['src'])]
    except Exception:
        pass
    edl = brain.resolve(brain.analyze(r['words'], r['dur'], shots))
    json.dump(edl, open(f, 'w'), indent=1, ensure_ascii=False)
    return edl


DEFAULT_GRADE = {'creator': 'clean', 'keynote': 'cinematic', 'hype': 'cinematic'}


def smart_cues(r, a, work):
    """Finishing passes on a built composition: the editor brain's cues (--smart), then the colour grade."""
    if getattr(a, 'smart', False):
        from . import cues
        cues.inject(work, r['W'], r['H'], r['dur'], make_edl(r))
    look = getattr(a, 'grade', None) or DEFAULT_GRADE.get(a.cmd)
    if look and look != 'none':
        from . import grade
        grade.apply(work, look)


def shorts(a, src_url=None):
    """Transcribe once, pick the best clips (reelfx/clips.py), then edit each with the template as its own short."""
    import json, subprocess
    from . import clips as picker, prep, project
    from .app.server import BY_ID
    from .util import SELF, probe
    if a.template != 'auto' and a.template not in BY_ID:
        sys.exit(f'reelfx shorts: unknown template {a.template!r}. Pick one of: auto, {", ".join(BY_ID)}')
    src = os.path.abspath(a.input)
    base = os.path.splitext(src)[0]
    dur = probe(src)['dur']
    prep.LANG['want'] = a.lang
    prep.prepare(src, f'{base}.reelfx/plan', '9:16', cut_person=False, light=True)     # the transcript (cached)
    ws = json.load(open(f'{base}.reelfx/plan/build/words_src.json'))
    if not ws:
        sys.exit('reelfx shorts: no speech found in the video')
    clips = picker.find(ws, src, f'{base}.reelfx/plan/build/src.wav', n=a.count) if dur > 75 else []
    if not clips and dur > 75:
        sys.exit('reelfx shorts: no good clip found in this video. Choose one yourself: reelfx float VIDEO --start 62 --end 104')
    if not clips:                                # short already: the whole video is the short
        clips = [dict(start=0.0, end=round(dur, 2), opens_with=' '.join(w['w'].strip() for w in ws[:14]), why=['short already'], template='float')]
    print('BEST CLIPS')
    for k, c in enumerate(clips, 1):
        print(f'  {k}. {c["start"]:7.1f}-{c["end"]:.1f} s ({c["end"] - c["start"]:.0f} s)  "{c["opens_with"]}"  [{", ".join(c["why"])}; suits {c["template"]}]')
    if a.list:
        return
    outdir = os.path.abspath(a.output_dir or ('.' if src_url else os.path.dirname(src)))
    os.makedirs(outdir, exist_ok=True)
    done = []
    for k, c in enumerate(clips, 1):
        t = BY_ID[c['template'] if a.template == 'auto' else a.template]
        out = os.path.join(outdir, f'{os.path.basename(base)}.short{k}.{t["id"]}.mp4')
        log(f'short {k}/{len(clips)}: {c["start"]:.1f}-{c["end"]:.1f} s with {t["name"]}')
        cmd = SELF + t['cmd'] + [src, '--start', str(c['start']), '--end', str(c['end']), '--format', a.format, '--lang', a.lang,
                                 '--work', f'{base}.reelfx/short{k}_{t["id"]}', '-o', out] + (['--draft'] if a.draft else [])
        project.made_from(f'{base}.reelfx/short{k}_{t["id"]}', [src, os.path.getmtime(src), c['start'], c['end'], a.format])
        if subprocess.run(cmd).returncode != 0:
            sys.exit(f'reelfx shorts: short {k} failed (see above)')
        done.append(out)
    print('\n'.join(done))


def main(argv=None):
    if os.name == 'nt' and not sys.flags.utf8_mode:      # Windows: files and the console default to a legacy code page
        import subprocess as _sp
        sys.exit(_sp.call([sys.executable, '-X', 'utf8', '-m', 'reelfx.cli', *(sys.argv[1:] if argv is None else argv)],
                          env=dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.environ.get('PYTHONPATH')])))))
    ap = argparse.ArgumentParser(prog='reelfx', description='Free, local, one-command reel effects (HyperFrames + Whisper).')
    sub = ap.add_subparsers(dest='cmd', required=True)

    def common(p):
        p.add_argument('input', help='video file, or an http(s) link (downloaded with yt-dlp)')
        p.add_argument('-o', '--output', help='output MP4 (default: <input>.<look>.mp4 next to the input)')
        p.add_argument('--format', default='9:16', choices=['9:16', '16:9', '4:5', 'source'],
                       help='9:16 (default; a 16:9 source is reframed around the speaker), 16:9, or keep the source shape')
        p.add_argument('--start', type=float, help='use the source from this second')
        p.add_argument('--end', type=float, help='use the source up to this second')
        p.add_argument('--no-cut', action='store_true', help='keep silences / dead air')
        p.add_argument('--drop', help='parts to cut out, in source seconds: "3.2-4.5,10-12"')
        p.add_argument('--lang', default='auto', choices=['auto', 'en', 'hinglish', 'hi'],
                       help='language of the captions: auto (default: Hindi is written as Hinglish, English as English), en (Hindi is translated), hinglish, hi (Hindi letters)')
        p.add_argument('--keep', help='parts to keep even when they are silent, in source seconds: "6-7.5"')
        p.add_argument('--work', help='project folder (default: <input>.reelfx/<look>)')
        p.add_argument('--no-render', action='store_true', help='build the HyperFrames project + snapshots only')
        p.add_argument('--draft', action='store_true', help='fast draft-quality render')
        p.add_argument('--replan', action='store_true', help='regenerate the editable plan_*.json')
        p.add_argument('--grade', help='colour grade: cinematic | clean | warm | moody | film | none, or a HyperFrames preset (default: per look)')
        p.add_argument('--smart', action='store_true', help='editor brain: cut fillers/retakes and add SFX + overlay VFX cues by meaning (build/edl.json)')

    c = sub.add_parser('clean', help='giant word behind the head + karaoke captions + punch-ins + SFX'); common(c)
    from .themes import THEMES
    c.add_argument('--theme', default='yellow', choices=list(THEMES))
    c.add_argument('--no-captions', action='store_true')

    w = sub.add_parser('worldswap', help='portal reveal into an AI-generated world behind you'); common(w)
    w.add_argument('--prompt', help='what the new world looks like (generated locally with FLUX)')
    w.add_argument('--bg', help='use this image instead of generating one')
    w.add_argument('--at', type=float, help='reveal time in OUTPUT seconds (default: auto, on a strong word ~35%% in)')
    w.add_argument('--seed', type=int, default=7)
    w.add_argument('--no-captions', action='store_true')

    f = sub.add_parser('fx', help='3D effects: split | timeline | coil | warp | helix | xray | invisible  (experimental: orbit | holo | comic | impact)'); f.add_argument('effect', choices=['split', 'timeline', 'coil', 'helix', 'xray', 'invisible', 'orbit', 'warp', 'holo', 'comic', 'impact'])
    common(f)
    f.add_argument('--no-captions', action='store_true')
    f.add_argument('--words', help='comma-separated words for impact/orbit (default: picked from the transcript)')

    g = sub.add_parser('signature', help='the author\'s style: picture band, Anton captions, red words, full-screen red title cards'); common(g)
    g.add_argument('--words', help='hero words for the red title cards, comma-separated (default: picked from the transcript)')
    g.add_argument('--no-captions', action='store_true')

    cr = sub.add_parser('creator', help='the author\'s energetic style: outlined Montserrat captions, white-box hero words, yellow keywords, emoji, hook title'); common(cr)
    cr.add_argument('--words', help='hero words (white box + flash + punch-in), comma-separated (default: picked from the transcript)')
    cr.add_argument('--hook', help='hook title typed at the top (default: the opening line)')
    cr.add_argument('--no-captions', action='store_true')

    kn = sub.add_parser('keynote', help='cinematic product-film edit: graded full-frame shots with letterbox, grain and flares, the speaker cut out over live motion graphics (grid floor, hologram rings, waves, light, particles), giant words scrolling behind, serif titles, name lower third, counting stats, light-leak transitions'); common(kn)
    kn.add_argument('--words', help='hero words, comma-separated (default: picked by the editor brain)')
    kn.add_argument('--palette', choices=['ion', 'ember', 'mono'], help='motion-graphics colour (default ion)')
    kn.add_argument('--name', help='lower third: the speaker name')
    kn.add_argument('--title', help='lower third: their title')
    kn.add_argument('--no-captions', action='store_true')

    hy = sub.add_parser('hype', help='high-energy creator edit: on the strongest lines words slam onto the chest in bold colour, the hero word lands in chrome behind the head, a neon light ribbon swoops behind the speaker, the room turns into a neon light tunnel, glitch cuts, punch-ins'); common(hy)
    hy.add_argument('--words', help='hero words (chrome headline), comma-separated (default: picked by the editor brain)')
    hy.add_argument('--palette', choices=['red', 'violet', 'acid'], help='accent colour (default red)')
    hy.add_argument('--no-captions', action='store_true')

    dd = sub.add_parser('doodle', help='full-screen clip with a moving camera (push-ins, punch zooms, whips, shakes) and white marker doodles drawn around the speaker: body outline, crowns, sparkles, arrows, handwritten words'); common(dd)
    dd.add_argument('--words', help='hero words (handwritten), comma-separated (default: picked by the editor brain)')
    dd.add_argument('--no-captions', action='store_true')

    gl = sub.add_parser('glass', help='premium frosted glass: clip in a floating glass pane over its blurred self, speaker in front of a glass slab, glass words behind the head, glass caption pills, stat cards that count up, glass icon tiles, shatter transitions'); common(gl)
    gl.add_argument('--words', help='hero words (glass letters), comma-separated (default: picked by the editor brain)')
    gl.add_argument('--palette', choices=['aurora', 'clear', 'gold'], help='light colours (default aurora)')
    gl.add_argument('--no-captions', action='store_true')

    pc = sub.add_parser('papercut', help='paper-craft collage: torn paper card, white-border sticker cutout, scissors cut transitions, cut-out ransom letters, paper-strip captions, hand-drawn marks'); common(pc)
    pc.add_argument('--words', help='hero words for the cut-out letters, comma-separated (default: picked by the editor brain)')
    pc.add_argument('--palette', choices=['kraft', 'newsprint', 'pastel'], help='paper colours (default kraft)')
    pc.add_argument('--no-captions', action='store_true')

    stu = sub.add_parser('studio', help='premium tech-creator edit: wide type, clean subtitles, words behind the head, red-bar lower thirds, question headings, story-sticker card'); common(stu)
    stu.add_argument('--words', help='hero words (behind-the-head titles / callouts), comma-separated (default: picked by the editor brain)')
    stu.add_argument('--card', help='text for an "Ask me a question" story sticker')
    stu.add_argument('--no-captions', action='store_true')

    gr = sub.add_parser('grid', help='grid sets: every other sentence the room swaps to an animated grid (dark grid wall / perspective grid floor) behind the speaker, big words behind the head, clean subtitles, lower thirds'); common(gr)
    gr.add_argument('--words', help='hero words (behind-the-head titles / callouts), comma-separated (default: picked by the editor brain)')
    gr.add_argument('--card', help='text for an "Ask me a question" story sticker')
    gr.add_argument('--no-captions', action='store_true')

    sc = sub.add_parser('scenes', help='cinematic set changes behind the speaker with a sweeping ribbon, paper-silhouette scene, face HUD, arc text'); common(sc)
    sc.add_argument('--words', help='hero words: the set changes on each (default: picked by the editor brain)')
    sc.add_argument('--bg', help='your own set images, comma-separated (default: the two rooms that ship with reelfx)')
    sc.add_argument('--prompt', help='generate the sets locally with FLUX instead, prompts separated by | (needs mflux; downloads the model on first use)')
    sc.add_argument('--no-captions', action='store_true')

    so = sub.add_parser('story', help='storytime format: your clip in a floating card on a colour background, receipts that slap on, typed captions'); common(so)
    so.add_argument('--proof', action='append', help='screenshot to slap on: file.png@seconds (repeatable)')
    so.add_argument('--palette', choices=['royal', 'sunset', 'mint', 'mono'], help='background colours (default: picked to contrast the footage)')
    so.add_argument('--no-captions', action='store_true')

    fl = sub.add_parser('float', help='your clip in a glass frame that floats and moves in 3D over a living colour gradient, 3D glass words (fast, no cutout)'); common(fl)
    fl.add_argument('--words', help='hero words for the 3D glass titles, comma-separated (default: picked by the editor brain)')
    fl.add_argument('--no-captions', action='store_true')

    hl = sub.add_parser('halo', help='no subtitles: every word becomes part of the shot, huge behind you, curved round your head, swept across your chest, flying past the camera'); common(hl)
    hl.add_argument('--words', help='key words to stand behind you, comma-separated (default: picked from the talk)')
    hl.add_argument('--accent', choices=['ember', 'volt', 'ice', 'rose'], help='the one colour next to white (default ember)')
    hl.add_argument('--no-captions', action='store_true', help='does nothing here (Halo has no subtitles); taken so the app and agents can send it to every template')

    sp = sub.add_parser('spiral', help='your own room stays; you flicker in like a hologram, 3D words land behind your head with a flash, glowing 3D spiral lines wind round them (in front of and behind you)'); common(sp)
    sp.add_argument('--words', help='hero words for the 3D titles, comma-separated (default: picked by the editor brain)')
    sp.add_argument('--palette', choices=['ice', 'neon', 'gold', 'lime'], help='spiral and glow colours (default: ice)')
    sp.add_argument('--no-captions', action='store_true')

    ga = sub.add_parser('gallery', help='your own pictures, screenshots or clips stand up in 3D behind you and turn past as you talk; on wide clips the camera first pulls back to make room'); common(ga)
    ga.add_argument('--images', action='append', help='a picture, a clip or a folder of them (repeatable; default: moments from your own video)')
    ga.add_argument('--words', help='words the wall comes up on, comma-separated (default: picked by the editor brain)')
    ga.add_argument('--no-captions', action='store_true')

    rm = sub.add_parser('room', help='on the key lines the camera pulls out of your video into a dark 3D room: the line types itself in glowing letters, 3D tiles (icons, numbers or your pictures) light up as you say them, then it dives back in (fast, no cutout)'); common(rm)
    rm.add_argument('--words', help='words that get a tile, comma-separated (default: numbers and things with an icon)')
    rm.add_argument('--images', action='append', help='your own pictures on the tiles: a picture, a clip or a folder of them (repeatable)')
    rm.add_argument('--cards', help='tiles as JSON: [{"word":"friends","icon":"people","label":"friends"}] (see ICONS in reelfx/looks/room.py)')
    rm.add_argument('--palette', choices=['white', 'ice', 'lime', 'amber'], help='glow colour (default: white)')
    rm.add_argument('--no-captions', action='store_true')

    ph = sub.add_parser('phonk', help='hard fan-edit style: crushed, sharp picture, small glowing caps typed letter by letter, red flash on shouts, a vertical blur that snaps into a slow-motion reaction with the punchline and a skull on the beat drop (fast, no cutout)'); common(ph)
    ph.add_argument('--words', help='key words that glow in their own colour, comma-separated (default: picked by the editor brain)')
    ph.add_argument('--hook', help='narrator line typed at the top at the start, e.g. "who is the goat?"')
    ph.add_argument('--punch', help='punchline at the end, e.g. "Dhoni won?" (default: the strongest word)')
    ph.add_argument('--music', help='a music file or one of your tracks (its drop is lined up with the ending), beat (plain built-in beat) or none; default: what `reelfx music` says')
    ph.add_argument('--handle', help='your name, typed small near the bottom')
    ph.add_argument('--no-captions', action='store_true')

    cl = sub.add_parser('clone', help='you, two or three times in the same shot: clones cut out of your other takes appear with a white glow flash, each voice on its own line, captions per speaker, an end card'); common(cl)
    cl.add_argument('--plan', help='clone plan JSON: the main take pieces, where each clone comes from and when it appears, the lines (see reelfx/looks/clone.py)')
    cl.add_argument('--no-captions', action='store_true')

    cu = sub.add_parser('custom', help='your full video + caption style + effects on the whole video or on time ranges (edits.json)'); common(cu)
    cu.add_argument('--edits', help='edits JSON file (see reelfx/looks/compose.py); default: captions only')
    cu.add_argument('--captions-style', default='bold', help='caption style when no --edits: ' + ' | '.join(['bold', 'cinema', 'creator', 'studio', 'signature', 'story', 'neon', 'pop', 'none']))
    cu.add_argument('--cut-silence', action='store_true', help='also cut silences (default: keep the full video)')

    p = sub.add_parser('prep', help='shared pipeline only'); common(p)

    e = sub.add_parser('edit', help='edit with a saved style preset (reelfx styles)'); common(e)
    e.add_argument('--style', required=True, help='style name: built-in or ~/.config/reelfx/styles/NAME.json')
    e.add_argument('--words', help='hero words, comma-separated (fx styles)')
    e.add_argument('--captions', dest='no_captions', action='store_false', default=None, help='force captions on')
    e.add_argument('--no-captions', dest='no_captions', action='store_true', help='force captions off')
    e.add_argument('--theme', help='colour theme (clean styles)')
    e.add_argument('--sfx', type=float, help='SFX volume 0..1 (overrides the style)')
    e.set_defaults(format=None)

    s = sub.add_parser('styles', help='list / show / create style presets')
    s.add_argument('action', nargs='?', choices=['list', 'show', 'new'], default='list')
    s.add_argument('name', nargs='?')
    s.add_argument('--from', dest='base', help='style to copy for `new` (default: cinematic)')

    pl = sub.add_parser('plan', help='editor brain: where to cut, hook, hero words, SFX/VFX cues, best look, best clips'); common(pl)

    li = sub.add_parser('library', help='asset folders the editor can use (your SFX / VFX)')
    li.add_argument('action', nargs='?', choices=['list', 'add'], default='list'); li.add_argument('path', nargs='?')
    asp = sub.add_parser('assets', help='list / search your SFX + VFX, or fetch new ones (Freesound / Pixabay)')
    asp.add_argument('action', nargs='?', choices=['list', 'search', 'fetch'], default='list'); asp.add_argument('query', nargs='?')
    asp.add_argument('--kind', choices=['sfx', 'vfx'])

    gr = sub.add_parser('grade', help='compare colour grades on a frame of a clip (original + every look in one image)')
    gr.add_argument('input'); gr.add_argument('-o', '--output', help='comparison PNG (default: <input>.grades.png)')
    gr.add_argument('--at', type=float, help='frame time in seconds (default: 40%% in)')

    mg = sub.add_parser('merge', help='join several clips into one video (one size, frame rate and sound), then edit it with any template')
    mg.add_argument('inputs', nargs='+', help='the clips, in order')
    mg.add_argument('-o', '--output', help='output file (default: <first clip>.merged.mp4)')
    mg.add_argument('--crossfade', type=float, default=0.0, help='seconds of crossfade between clips (default 0: straight cuts)')
    mg.add_argument('--format', choices=['9:16', '16:9', '4:5', '1:1'], help='frame size (default: the first clip\'s shape)')
    mg.add_argument('--cuts', help='the part of each clip to use, in seconds: "0-5.2,1.5-9" (default: all of it)')
    pv = sub.add_parser('previews', help='render preview clips of every effect from your own footage (for the app)'); pv.add_argument('input')
    sub.add_parser('mcp', help='run the reelfx MCP server (stdio) so AI agents (Claude, Cursor...) can edit with reelfx')
    ap_ = sub.add_parser('app', help='open the reelfx editor in your browser (drop a video, pick a template, export)')
    ap_.add_argument('--port', type=int, default=8765); ap_.add_argument('--no-browser', action='store_true')

    fe = sub.add_parser('fetch', help='download a link (YouTube, a podcast, a talk: anything yt-dlp supports) as an MP4 up to 1080p; prints its path')
    fe.add_argument('url'); fe.add_argument('-o', '--output-dir', help='folder to download into (default: ~/.reelfx/downloads/<link>/, reused next time)')
    sh = sub.add_parser('shorts', help='a link or long video -> its best clips (hook, complete thought), each edited with a template as its own short')
    sh.add_argument('input', help='video file or http(s) link')
    sh.add_argument('--template', default='auto', help='template for every short, or auto (default): a fast one that suits each clip')
    sh.add_argument('--count', type=int, help='how many shorts (default: by length, 5 for 10 minutes, 12 for an hour)')
    sh.add_argument('--format', default='9:16', choices=['9:16', '16:9', '4:5'], help='9:16 (default; a 16:9 source follows the speaker)')
    sh.add_argument('--lang', default='auto', choices=['auto', 'en', 'hinglish', 'hi'], help='language of the captions (auto: Hindi is written as Hinglish)')
    sh.add_argument('--draft', action='store_true', help='fast draft-quality renders')
    sh.add_argument('--list', action='store_true', help='only list the best clips, render nothing')
    sh.add_argument('-o', '--output-dir', help='where the shorts go (default: next to the video; for a link, this folder)')

    mu = sub.add_parser('music', help='your music for templates with a beat: list, add FILE, use NAME (or beat / none)')
    mu.add_argument('action', nargs='?', choices=['list', 'add', 'use'], default='list'); mu.add_argument('name', nargs='?')

    d = sub.add_parser('doctor', help='check ffmpeg, node, whisper, model, HyperFrames')
    d.add_argument('--fix', action='store_true', help='download a Whisper model if none is found')

    ex = sub.add_parser('export', help='export an edit from the new editor (its timeline, with captions) as an MP4')
    ex.add_argument('edit', nargs='?', default='latest', help='the edit\'s id or name (default: the newest edit)')
    ex.add_argument('--shape', choices=['9:16', '4:5', '1:1', '16:9'], help='frame shape (default: the one picked in the editor)')
    ex.add_argument('--no-captions', action='store_true'); ex.add_argument('--draft', action='store_true', help='half size, fast')
    ex.add_argument('-o', '--output', help='where the MP4 goes (default: ~/.reelfx/edits/<id>/exports/)')

    up = sub.add_parser('update', help='get the newest reelfx from GitHub')
    up.add_argument('--check', action='store_true', help='only say what is new')

    a = ap.parse_args(argv)
    if a.cmd == 'export':
        from . import export, footage
        es = footage.edits()
        e = es[0] if a.edit == 'latest' and es else next((x for x in es if a.edit in (x['id'], x['name'])), None)
        if not e:
            sys.exit(f'reelfx: no edit called "{a.edit}" (open the editor with: reelfx app)')
        last = [-1]

        def said(pct, what):
            if int(pct) // 10 != last[0]:
                last[0] = int(pct) // 10; print(f'export: {int(pct)}% {what}', flush=True)
        try:
            print(export.run(e['id'], a.shape, False if a.no_captions else None, a.draft, a.output and os.path.abspath(a.output), said_=said))
        except ValueError as x:
            sys.exit(f'reelfx: {x}')
        return
    if a.cmd == 'update':
        from . import update
        return update.main(a.check)
    from . import fetch
    if a.cmd == 'fetch':
        print(fetch.download(a.url, os.path.abspath(a.output_dir)) if a.output_dir else fetch.cached(a.url)); return
    src_url = getattr(a, 'input', None) if fetch.is_url(getattr(a, 'input', None)) else None
    if src_url:                                  # a link instead of a file: download it once, then edit the file
        a.input = fetch.cached(src_url)
    if getattr(a, 'inputs', None):
        a.inputs = [fetch.resolve(x) for x in a.inputs]
    if a.cmd == 'shorts':
        return shorts(a, src_url)
    if a.cmd in ('library', 'assets'):
        from . import library
        if a.cmd == 'library' and a.action == 'add' and not a.path:
            sys.exit('reelfx library add DIR')
        if a.cmd == 'assets' and a.action in ('search', 'fetch') and not a.query:
            sys.exit(f'reelfx assets {a.action} "QUERY"')
        library.cmd(a); return
    if a.cmd == 'music':
        from . import music
        if a.action != 'list' and not a.name:
            sys.exit(f'reelfx music {a.action} {"FILE" if a.action == "add" else "NAME"}')
        try:
            if a.action != 'list':
                (music.add if a.action == 'add' else music.use)(a.name)
        except ValueError as e:
            sys.exit(f'reelfx music: {e}')
        print('\n'.join(f'{"*" if t == music.default() else " "} {t}' for t in ['beat', 'none'] + music.tracks())); return
    if a.cmd == 'merge':
        from . import merge
        out = os.path.abspath(a.output or os.path.splitext(a.inputs[0])[0] + '.merged.mp4')
        print(merge.merge([os.path.abspath(x) for x in a.inputs], out, a.crossfade, a.format,
                          [tuple(float(x) for x in c.split('-')) for c in a.cuts.split(',')] if a.cuts else None))
        return
    if a.cmd == 'previews':
        from .app import previews
        previews.build(os.path.abspath(a.input)); return
    if a.cmd == 'mcp':
        from . import mcp_server
        mcp_server.main(); return
    if a.cmd == 'app':
        from .app import server
        server.main(a.port, not a.no_browser); return
    if a.cmd == 'grade':
        from . import grade
        out = os.path.abspath(a.output or os.path.splitext(a.input)[0] + '.grades.png')
        print(grade.compare(os.path.abspath(a.input), out, a.at)); return
    if a.cmd == 'doctor':
        from . import doctor
        sys.exit(doctor.main(fix=a.fix))
    if a.cmd == 'styles':
        from . import styles
        if a.action == 'show' and not a.name:
            sys.exit('reelfx styles show NAME')
        if a.action == 'list':
            a.name = None
        styles.cmd(a); return
    if a.cmd == 'edit':
        from . import styles
        st = styles.load(a.style)
        log(f'style {a.style}:', st.get('description', ''))
        a.format = a.format or st.get('format', '9:16')
        if a.no_captions is None:
            a.no_captions = not st.get('captions', True)
        if a.sfx is not None or 'sfx' in st:
            os.environ['REELFX_SFX'] = str(a.sfx if a.sfx is not None else st['sfx'])
        a.words = a.words or (','.join(st['words']) if st.get('words') else None)
        a.grade = a.grade or st.get('grade')
        look = st.get('look', 'fx')
        if look == 'fx':
            a.cmd, a.effect = 'fx', st['effect']
        elif look in ('signature', 'creator', 'studio'):
            a.cmd = look
            a.hook = None; a.card = None
        else:
            a.cmd = look
            a.theme = a.theme or st.get('theme', 'yellow')
    look = a.cmd if a.cmd != 'fx' else a.effect
    base = os.path.splitext(os.path.abspath(a.input))[0]
    work = os.path.abspath(a.work or f'{base}.reelfx/{look}')
    out = os.path.abspath(a.output or (f'{os.path.basename(base)}.{look}.mp4' if src_url else f'{base}.{look}.mp4'))   # a link: here
    if look == 'worldswap' and not (a.prompt or a.bg):
        sys.exit('reelfx worldswap: give --prompt "..." or --bg image.png')

    from . import prep, project
    prep.LANG['want'] = getattr(a, 'lang', None) or 'auto'
    try:
        prep.MINE.update({k: [tuple(map(float, s.split('-'))) for s in (getattr(a, k, None) or '').split(',') if s.strip()] for k in ('drop', 'keep')})
        assert all(len(s) == 2 and s[0] < s[1] for k in prep.MINE for s in prep.MINE[k])
    except (ValueError, AssertionError):
        sys.exit('reelfx: write --drop and --keep as from-to in seconds, like "3.2-4.5,10-12"')
    if look == 'plan':
        import json
        a.smart = True
        from .util import probe
        span = (a.end or probe(a.input)['dur']) - (a.start or 0)
        r = prep.prepare(a.input, work, a.format if a.format != 'source' else '9:16', cut=not a.no_cut, cut_person=False,
                         start=a.start, end=a.end, smart=True, light=span > 75)      # long (shorts get trimmed): transcript only, no face scan
        edl = make_edl(r)
        from . import brain, clips as picker
        ws = json.load(open(f'{work}/build/words_src.json')) if r['src_words'] else []
        clips = None
        if ws and ws[-1]['t1'] > 75:                 # (times in the whole video, also when --start was given)
            off = a.start or 0
            clips = [dict(c, start=round(c['start'] + off, 2), end=round(c['end'] + off, 2))
                     for c in picker.find(ws, None if off else a.input, f'{work}/build/src.wav')]
        print(brain.report(edl, r['cuts'], clips))
        print(f'\nplan -> {work}/build/edl.json  (edit it, then: reelfx edit IN.mp4 --style {edl["look"]["name"]} --smart)')
        return
    if look == 'signature':                     # keep a widescreen picture whole (shown in a band); no cutout needed
        from .util import probe
        info = probe(a.input)
        fmt = a.format if a.format != 'source' else ('9:16' if info['h'] >= info['w'] else '16:9')
        wide = info['w'] > info['h'] * 1.2
        r = prep.prepare(a.input, work, '16:9' if wide else fmt, cut=not a.no_cut, cut_person=False, start=a.start, end=a.end, smart=a.smart)
        r['W'], r['H'] = prep.FORMATS[fmt]
        from .looks import signature
        times = signature.build(r, replan=a.replan, captions=not a.no_captions, src_wide=wide,
                                words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'creator':                       # full-frame reframe, no cutout needed
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, cut_person=False, start=a.start, end=a.end, smart=a.smart)
        from .looks import creator
        times = creator.build(r, replan=a.replan, captions=not a.no_captions, hook=a.hook,
                              words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'custom':                        # full video by default; effects on ranges; no cutout needed
        import json as _j
        from .looks import compose
        edits = _j.load(open(a.edits)) if a.edits else {'captions': a.captions_style, 'segments': []}
        r = prep.prepare(a.input, work, a.format, cut=a.cut_silence, cut_person=compose.needs_cutout(edits), start=a.start, end=a.end,
                         smart=a.smart and a.cut_silence)
        times = compose.build(r, edits, captions=True)
        look_grade = getattr(a, 'grade', None)
        if look_grade and look_grade != 'none':
            from . import grade
            grade.apply(work, look_grade)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'float':                         # the clip sits in a glass frame; no cutout needed
        r = prep.prepare(a.input, work, 'source', cut=not a.no_cut, cut_person=False, start=a.start, end=a.end, smart=a.smart)
        r['W'], r['H'] = prep.FORMATS[a.format if a.format != 'source' else '9:16']
        from .looks import floatcard
        times = floatcard.build(r, replan=a.replan, captions=not a.no_captions,
                                words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'story':                         # the clip keeps its own shape inside the card; no cutout needed
        r = prep.prepare(a.input, work, 'source', cut=not a.no_cut, cut_person=False, start=a.start, end=a.end, smart=a.smart)
        r['W'], r['H'] = prep.FORMATS[a.format if a.format != 'source' else '9:16']
        from .looks import story
        times = story.build(r, replan=a.replan, captions=not a.no_captions, proofs=a.proof, palette=a.palette)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'scenes':
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import scenes
        times = scenes.build(r, replan=a.replan, captions=not a.no_captions,
                             words=[w.strip() for w in a.words.split(',')] if a.words else None,
                             bgs=[x.strip() for x in a.bg.split(',')] if a.bg else None,
                             prompts=[x.strip() for x in a.prompt.split('|')] if a.prompt else None)
        if getattr(a, 'smart', False):
            from . import cues
            cues.inject(work, r['W'], r['H'], r['dur'], make_edl(r))
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'keynote':
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import keynote
        times = keynote.build(r, replan=a.replan, captions=not a.no_captions, palette=a.palette, name=a.name, title=a.title,
                              words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'hype':
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import hype
        times = hype.build(r, replan=a.replan, captions=not a.no_captions, palette=a.palette,
                           words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'doodle':
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import doodle
        times = doodle.build(r, replan=a.replan, captions=not a.no_captions,
                             words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'glass':
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import glass
        times = glass.build(r, replan=a.replan, captions=not a.no_captions, palette=a.palette,
                            words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'papercut':
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import papercut
        times = papercut.build(r, replan=a.replan, captions=not a.no_captions, palette=a.palette,
                               words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'clone':                         # takes from one fixed camera: no prep needed, the plan says which part is which
        from . import prep as _prep
        from .looks import clone
        W, H = _prep.FORMATS[a.format if a.format != 'source' else '9:16']
        os.makedirs(work, exist_ok=True)
        r = dict(src=os.path.abspath(a.input), W=W, H=H, work=work)
        times = clone.build(r, plan_file=a.plan, captions=not a.no_captions)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'halo':                          # the words are the edit; the cutout lets them go behind you
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import halo
        times = halo.build(r, replan=a.replan, accent=a.accent, words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'spiral':                        # your own footage + the cutout (words and far strands go behind you)
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import spiral
        times = spiral.build(r, replan=a.replan, captions=not a.no_captions, palette=a.palette,
                             words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'gallery':                       # the cutout (the cards stand behind you), and the wide shot when there is one
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import gallery
        from .util import probe
        info, wide = probe(r['src']), None
        if r['H'] > r['W'] and info['w'] / info['h'] > 1.3:
            wide = prep.prepare(a.input, f'{work}/wide', '16:9', cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        times = gallery.build(r, wide, replan=a.replan, captions=not a.no_captions, images=a.images,
                              words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'room':                          # full-frame reframe, no cutout needed
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, cut_person=False, start=a.start, end=a.end, smart=a.smart)
        from .looks import room
        times = room.build(r, replan=a.replan, captions=not a.no_captions, palette=a.palette, images=a.images, cards=a.cards,
                           words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look == 'phonk':                         # full-frame reframe, no cutout needed
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, cut_person=False, start=a.start, end=a.end, smart=a.smart)
        from .looks import phonk
        times = phonk.build(r, replan=a.replan, captions=not a.no_captions, hook=a.hook, punch=a.punch, music=a.music, handle=a.handle,
                            words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    if look in ('studio', 'grid'):
        r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart)
        from .looks import studio
        times = studio.build(r, replan=a.replan, captions=not a.no_captions, card=a.card, grid=look == 'grid',
                             words=[w.strip() for w in a.words.split(',')] if a.words else None)
        smart_cues(r, a, work)
        project.check(work)
        log('snapshots ->', project.snapshot(work, times))
        if not a.no_render:
            project.render(work, out, 'draft' if a.draft else 'looks'); print(out)
        else:
            print(work)
        return
    r = prep.prepare(a.input, work, a.format, cut=not a.no_cut, start=a.start, end=a.end, smart=a.smart,
                     lock=a.cmd == 'fx' and a.effect == 'invisible')
    if look == 'prep':
        print(work); return
    if a.cmd == 'fx':
        from .looks import fx3d
        times = fx3d.build(r, effect=a.effect, replan=a.replan, captions=not a.no_captions,
                           words=[w.strip() for w in a.words.split(',')] if a.words else None)
    elif look == 'clean':
        from .looks import clean
        times = clean.build(r, theme=a.theme, replan=a.replan, captions=not a.no_captions)
    else:
        from .looks import worldswap
        times = worldswap.build(r, prompt=a.prompt, bg=a.bg, at=a.at, seed=a.seed, replan=a.replan, captions=not a.no_captions)
    smart_cues(r, a, work)
    project.check(work)
    snaps = project.snapshot(work, times)
    log('snapshots ->', snaps)
    if not a.no_render:
        project.render(work, out, 'draft' if a.draft else 'looks')
        print(out)
    else:
        print(work)


if __name__ == '__main__':
    main()
