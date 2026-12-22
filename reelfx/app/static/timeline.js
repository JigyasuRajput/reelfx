/* The timeline of the new editor (editor.html loads it first and calls TL).
   It is a short list of pieces, { main:[{id, clip, in, out}], over:[{id, clip, in, out, at}], shape }, in seconds of each clip's own time.
   main = "Your video": one after the other, no gaps. over = "B-roll": covers the video from second `at`.
   Every change goes through edit(): it remembers the old list for undo, keeps B-roll on the moment it was put on, and saves. */
const TL = (() => {
  const T = { tl:null, eid:null, t:0, z:40, auto:true, sel:null, undo:[], redo:[], on:false, els:{}, art:{}, drag:null };
  const MIN = 0.2, MOST = 600, PIC = 3, HM = 88, HO = 52, FILM = 58;
  const len = (p) => p.out - p.in, clipOf = (id) => S.edit.clips.find(c => c.id === id), r3 = (v) => Math.round(v * 1000) / 1000;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), newId = () => [...crypto.getRandomValues(new Uint8Array(6))].map(b => b.toString(16).padStart(2, '0')).join('');
  const total = () => T.tl ? T.tl.main.reduce((a, p) => a + len(p), 0) : 0;
  const longest = (p) => { const c = clipOf(p.clip); return c.kind === 'video' ? c.dur : MOST; };
  const usable = (c) => c.kind === 'video' ? !!c.playable : !!c.poster;
  const find = (id) => { for (const row of ['main', 'over']) { const i = T.tl[row].findIndex(p => p.id === id); if (i >= 0) return { row, i, p:T.tl[row][i] }; } return null; };
  const startOf = (i) => T.tl.main.slice(0, i).reduce((a, p) => a + len(p), 0);
  const secs = (t) => `${Math.floor(t / 60)}:${(t % 60 < 9.95 ? '0' : '') + (t % 60).toFixed(1)}`;
  function at(t) {                                             // the piece of your video at second t -> its place and the clip's own second
    let a = 0; const m = T.tl.main;
    for (let i = 0; i < m.length; i++) { const l = len(m[i]); if (t < a + l - 1e-4 || i === m.length - 1) return { i, p:m[i], a, src:clamp(m[i].in + t - a, m[i].in, m[i].out - .03) }; a += l; }
    return null;
  }

  /* ---------- changing it */
  function edit(fn) {
    const before = JSON.stringify(T.tl), hold = {}, n = T.tl.over.length;
    T.tl.over.forEach(o => { const m = at(o.at); if (m) hold[o.id] = { at:o.at, id:m.p.id, clip:m.p.clip, src:m.p.in + o.at - m.a }; });
    fn(T.tl);
    let gone = 0;
    T.tl.over = T.tl.over.filter(o => {                        // B-roll stays on the moment it covers
      const h = hold[o.id]; if (!h || h.at !== o.at) return true;
      const has = (p) => p.clip === h.clip && h.src >= p.in - 1e-3 && h.src < p.out, m = T.tl.main;
      let i = m.findIndex(p => p.id === h.id && has(p)); if (i < 0) i = m.findIndex(has); if (i < 0) i = m.findIndex(p => p.id === h.id);
      if (i < 0) { gone++; return false; }
      o.at = r3(startOf(i) + (has(m[i]) ? h.src - m[i].in : clamp(h.src - m[i].in, 0, Math.max(0, len(m[i]) - MIN)))); return true;
    });
    const end = total(); let free = 0;
    T.tl.over.sort((a, b) => a.at - b.at).forEach(o => { if (o.at < free) o.at = r3(free); free = o.at + len(o); });
    T.tl.over = T.tl.over.filter(o => o.at < end - .05 || (gone++, false));
    const after = JSON.stringify(T.tl); if (after === before) { draw(); return false; }
    T.undo.push(before); if (T.undo.length > 300) T.undo.shift(); T.redo = [];
    changed(); if (gone) toast(`${plural(gone, 'B-roll piece')} had nothing left under it, so it went too.`, 'Undo', undo);
    return true;
  }
  function changed() {
    if (T.sel && !find(T.sel)) T.sel = null;
    T.t = clamp(T.t, 0, total()); if (!T.tl.main.length) { pause(); if (T.mode === 'cut') mode('clip'); }
    if (T.auto) fit(); put(); draw(); frame(); marksUsed();
  }
  function step(from, to) {
    if (!from.length) return; pause(); to.push(JSON.stringify(T.tl)); T.tl = JSON.parse(from.pop());
    for (const row of ['main', 'over']) T.tl[row] = T.tl[row].filter(p => clipOf(p.clip));          // (a clip removed since then)
    changed();
  }
  const undo = () => step(T.undo, T.redo), redo = () => step(T.redo, T.undo);
  async function put() {                                       // one save at a time, always the newest
    T.dirty = true; if (T.saving) return; T.saving = true;
    while (T.dirty) {
      T.dirty = false;
      try { await api('/api/edit/timeline', { id:T.eid, timeline:T.tl }); if (T.bad) toast('Saved again.'); T.bad = false; if (!T.dirty) caps(); }
      catch (e) { if (!T.bad) fail(new Error('Your timeline is not being saved. Is reelfx still running?')); T.bad = T.dirty = true; await new Promise(r => setTimeout(r, 2500)); }
    }
    T.saving = false;
  }
  const piece = (c, a, b) => ({ id:newId(), clip:c.id, in:r3(a || 0), out:r3(b || (c.kind === 'video' ? c.dur : PIC)), ...(c.w / c.h > 1.2 && ratio() < 1 && T.tl.main.length && !c.speech ? { fit:'whole' } : {}) });
  function add(c, a, b) {                                      // to the end of your video
    if (!usable(c)) return toast('That clip is still getting ready.');
    const p = piece(c, a, b), start = total(); edit(tl => tl.main.push(p)); T.sel = p.id; T.t = start; mode('cut'); draw(); frame(); reveal(); toast('Added to the end of your video', 'Undo', undo);
  }
  function addAll() {
    const ok = S.edit.clips.filter(usable); if (!ok.length) return toast('Your clips are still getting ready.');
    edit(tl => ok.forEach(c => tl.main.push(piece(c)))); T.t = 0; mode('cut'); frame();
    if (ok.length < S.edit.clips.length) toast('Some clips are still getting ready. Add them when they are done.');
  }
  function split() {
    const s = T.sel && find(T.sel); let row = 'main', i, cut;
    if (s && s.row === 'over' && T.t > s.p.at && T.t < s.p.at + len(s.p)) { row = 'over'; i = s.i; cut = s.p.in + T.t - s.p.at; }
    else { const m = at(T.t); if (!m) return; i = m.i; cut = m.p.in + T.t - m.a; }
    const p = T.tl[row][i]; if (cut - p.in < MIN || p.out - cut < MIN) return toast('Move the white line to where you want the cut first.');
    const q = { ...p, id:newId(), in:r3(cut) }; if (row === 'over') q.at = r3(p.at + cut - p.in);
    edit(tl => { tl[row][i].out = r3(cut); tl[row].splice(i + 1, 0, q); }); T.sel = q.id; draw(); if (document.activeElement && document.activeElement.classList.contains('pc')) T.els[q.id].focus({ preventScroll:true });
  }
  function del() { const s = T.sel && find(T.sel); if (!s) return; edit(tl => tl[s.row].splice(s.i, 1)); const row = T.tl[s.row], n = row[Math.min(s.i, row.length - 1)]; if (n) { T.sel = n.id; draw(); const el = T.els[n.id]; if (el && document.activeElement === document.body) el.focus({ preventScroll:true }); } }
  function back(i) { edit(tl => { const [a, b] = [tl.main[i], tl.main[i + 1]]; a.out = b.out; tl.main.splice(i + 1, 1); }); }
  function dead(p) {                                           // long pauses and repeats inside a piece -> what stays
    const c = clipOf(p.clip), cut = c.marks.filter(m => m.type !== 'best').map(m => ({ type:m.type, a:m.type === 'pause' ? m.t0 + .15 : m.t0, b:m.type === 'pause' ? m.t1 - .15 : m.t1 }))
      .map(m => ({ ...m, a:Math.max(m.a, p.in), b:Math.min(m.b, p.out) })).filter(m => m.b - m.a > .1).sort((x, y) => x.a - y.a);
    const keep = []; let from = p.in; for (const m of cut) { if (m.a - from >= MIN) keep.push([from, m.a]); from = Math.max(from, m.b); } if (p.out - from >= MIN) keep.push([from, p.out]);
    return { cut, keep };
  }
  function tighten() {
    const s = T.sel && find(T.sel), all = !s || s.row === 'over'; let n = { pause:0, retake:0 }; const was = total();
    edit(tl => { tl.main = tl.main.flatMap(p => { if (!all && p.id !== s.p.id) return [p]; const d = dead(p); if (!d.cut.length || !d.keep.length) return [p]; d.cut.forEach(m => n[m.type]++); return d.keep.map(([a, b], k) => ({ ...p, id:k ? newId() : p.id, in:r3(a), out:r3(b) })); }); });
    const what = [n.pause && plural(n.pause, 'long pause'), n.retake && plural(n.retake, 'repeat')].filter(Boolean).join(' and ');
    toast(what ? `Cut ${what}, ${(was - total()).toFixed(1)} s in all` : all ? 'No long pauses or repeats in your video.' : 'No long pauses or repeats in this piece.', what ? 'Undo' : null, undo);
  }
  function flag(k, v) { const s = find(T.sel); if (s) edit(tl => { const p = tl[s.row][s.i]; if (v === undefined) delete p[k]; else p[k] = v; }); }
  const silent = (s) => s.p.mute === undefined ? s.row === 'over' : s.p.mute;
  function move(dir) {                                         // keyboard: one place left or right, or B-roll by a tenth of a second
    const s = T.sel && find(T.sel); if (!s) return;
    if (s.row === 'over') return edit(tl => { tl.over[s.i].at = r3(Math.max(0, s.p.at + dir * .1)); });
    const j = s.i + dir; if (j >= 0 && j < T.tl.main.length) edit(tl => tl.main.splice(j, 0, tl.main.splice(s.i, 1)[0]));
  }
  function swapRow() {
    const s = T.sel && find(T.sel); if (!s) return;
    if (s.row === 'main') toOver(s.p.id, startOf(s.i)); else toMain(s.p.id, nearest(s.p.at));
  }
  function nearest(t) { let a = 0, k = 0, d = t; T.tl.main.forEach((p, i) => { a += len(p); if (Math.abs(t - a) < d) { d = Math.abs(t - a); k = i + 1; } }); return k; }
  function toOver(id, t) {
    const s = find(id); if (s && s.row === 'main' && T.tl.main.length < 2) return toast('B-roll needs a video under it. Add another clip first.'), draw();
    edit(tl => { const p = tl[s.row].splice(s.i, 1)[0]; if (s.row === 'main') { delete p.mute; if (t > startOf(s.i)) t = Math.max(startOf(s.i), t - len(p)); } tl.over.push({ ...p, at:r3(clamp(t, 0, Math.max(0, total() - MIN))) }); });
  }
  function toMain(id, k) { const s = find(id); edit(tl => { const p = { ...tl.over.splice(s.i, 1)[0] }; delete p.at; delete p.mute; tl.main.splice(k, 0, p); }); }

  /* ---------- the picture: two players per row, so the next piece is ready before this one ends */
  function layer(box) {
    const mk = () => {
      const d = document.createElement('div'); d.className = 'slot'; d.innerHTML = '<video playsinline preload="auto" tabindex="-1"></video><img alt=""><i></i>'; box.append(d);
      const s = { d, v:d.firstChild, img:d.children[1], bg:d.lastChild, src:'', id:null, want:null };
      s.v.onseeked = () => { if (s.want !== null) { const w = s.want; s.want = null; if (Math.abs(s.v.currentTime - w) > .015) s.v.currentTime = w; } };
      s.v.onloadeddata = s.img.onload = () => d.classList.add('ready'); return s;
    };
    const L = { a:mk(), b:mk() };
    L.frame = (s, p) => {                                      // reframed: which part stays in the frame, how close (export.py does the same)
      const whole = p.fit === 'whole', x = p.pos ? p.pos[0] * 100 : 50, y = p.pos ? p.pos[1] * 100 : 50, z = whole ? 1 : p.zoom || 1;
      for (const e of [s.v, s.img]) { e.style.objectPosition = whole ? '' : `${x}% ${y}%`; e.style.transformOrigin = `${x}% ${y}%`; e.style.transform = z > 1 ? `scale(${z})` : ''; }
    };
    const seek = (s, t) => { if (s.pic || Math.abs(s.v.currentTime - t) < .015) return; if (s.v.seeking && s.v.readyState) s.want = t; else { s.want = null; s.v.currentTime = t; } };
    L.load = (s, p, t) => {
      const c = clipOf(p.clip), pic = c.kind !== 'video', src = file(c, pic ? 'poster.jpg' : 'proxy.mp4');
      if (s.src !== src) { s.src = src; s.pic = pic; s.d.classList.remove('ready'); s.d.classList.toggle('pic', pic); s.want = null; s.bg.style.backgroundImage = c.poster ? `url(${file(c, 'poster.jpg')})` : ''; if (pic) s.img.src = src; else s.v.src = src; }
      s.id = p.id; seek(s, t);
    };
    L.show = (p, t, free) => {                                 // free: it is playing, do not pull it back
      box.hidden = false;
      if (L.a.id !== p.id) { if (L.b.id !== p.id) L.load(L.b, p, t); [L.a, L.b] = [L.b, L.a]; L.b.v.pause(); L.a.d.classList.add('on'); L.b.d.classList.remove('on'); free = false; }
      L.a.d.classList.toggle('whole', p.fit === 'whole'); L.frame(L.a, p); if (!free) seek(L.a, t);
    };
    L.next = (p) => { if (p && L.b.id !== p.id && L.a.id !== p.id) L.load(L.b, p, p.in); };
    L.hide = () => { box.hidden = true; L.a.v.pause(); };
    L.stop = () => { L.a.v.pause(); L.b.v.pause(); };
    return L;
  }
  function overAt(t) { return T.tl.over.find(o => t >= o.at - 1e-3 && t < o.at + len(o) - 1e-3); }
  function covering(go) {
    const o = T.t < total() - 1e-3 ? overAt(T.t) : null; if (!o) { T.O.hide(); if (go) T.O.next(T.tl.over.find(x => x.at > T.t && x.at < T.t + 6)); return; }
    const src = clamp(o.in + T.t - o.at, o.in, o.out - .03), s = T.O.a, close = go && s.id === o.id && Math.abs(s.v.currentTime - src) < .25;
    T.O.show(o, src, close); const v = T.O.a.v; v.muted = o.mute !== false; if (go && !T.O.a.pic && v.paused && !v.ended) v.play().catch(() => {});
  }
  function frame() {                                           // paused: show the frame at the white line
    if (!T.M) return; const m = T.tl && at(T.t); $('stage').classList.toggle('none', !m); shape(); if (T.on) return;
    if (m) { T.M.show(m.p, m.src); covering(false); } else { T.M.hide(); T.O.hide(); }
    capAt();
  }
  function play() {
    if (!T.tl.main.length) return toast('Put a clip on the timeline first.');
    const cv = document.getElementById('vid'); if (cv) cv.pause(); mode('cut'); if (T.t >= total() - .06) T.t = 0;
    T.on = true; const m = at(T.t); T.M.show(m.p, m.src); sound(m.p); if (!T.M.a.pic) T.M.a.v.play().catch(() => {}); T.M.next(T.tl.main[m.i + 1]); T.last = performance.now(); face(); requestAnimationFrame(tick);
  }
  function pause() { if (!T.on) return; T.on = false; T.M.stop(); T.O.stop(); face(); frame(); }
  const sound = (p) => { T.M.a.v.muted = !!p.mute; };
  function tick(now) {
    if (!T.on) return; const dt = Math.min(.2, (now - T.last) / 1000); T.last = now;
    const m = at(T.t), s = T.M.a, v = s.v, p = m.p; let t = T.t;
    if (s.id !== p.id) { T.M.show(p, m.src); sound(p); if (!T.M.a.pic) T.M.a.v.play().catch(() => {}); }
    else if (s.pic) t += dt;
    else if (!v.seeking) { t = v.ended ? m.a + len(p) : m.a + clamp(v.currentTime - p.in, 0, len(p)); if (v.paused && !v.ended) v.play().catch(() => {}); }
    if (t >= m.a + len(p) - .012) {                            // this piece is over: the next one is waiting, already at its first frame
      const n = T.tl.main[m.i + 1]; if (!n) { T.t = total(); pause(); head(); return; }
      t = m.a + len(p) + 1e-3;
      if (n.clip === p.clip && Math.abs(n.in - p.out) < .02 && !s.pic) s.id = n.id;          // only split, nothing cut: keep rolling
      else { T.M.show(n, n.in); if (!T.M.a.pic) T.M.a.v.play().catch(() => {}); }
      sound(n); T.M.a.d.classList.toggle('whole', n.fit === 'whole'); T.M.frame(T.M.a, n); T.M.next(T.tl.main[m.i + 2]);
    }
    T.t = t; covering(true); head(true); capAt(); requestAnimationFrame(tick);
  }
  /* ---------- captions: the lines the export draws (export.py), shown on the video at the white line */
  function caps() {
    clearTimeout(T.ct); const id = T.eid;
    T.ct = setTimeout(async () => { try { const l = await api('/api/edit/captions?id=' + id); if (T.eid === id) { T.caps = l; capAt(true); CAPS.draw(); } } catch (e) {} }, 120);
  }
  function capAt(force) {
    const box = $('caps'); if (!box || !T.tl) return; const t = T.t, c = T.tl.captions === false ? null : (T.caps || []).find(x => t >= x.t0 && t < x.t1);
    if (box.querySelector('input')) return;                    // a word is being fixed
    if (c !== T.capOn || force) { T.capOn = c; box.innerHTML = c ? c.words.map(w => `<span class="cw" data-c="${w.c}" data-i="${w.i}" title="Click to fix this word">${esc(w.w)}</span>`).join(' ') : ''; CAPS.now(c); }
    if (c) box.querySelectorAll('.cw').forEach((s, i) => s.classList.toggle('on', t >= c.words[i].t - .02));
  }
  function captionsOn(on) { edit(tl => { if (on) delete tl.captions; else tl.captions = false; }); capAt(true); CAPS.draw(); }
  function seek(t) { pause(); mode('cut'); T.t = clamp(t, 0, total()); head(); frame(); reveal(); }
  const RATIO = { '9:16':9 / 16, '4:5':4 / 5, '1:1':1, '16:9':16 / 9 };
  function auto() { const c = T.tl && T.tl.main[0] && clipOf(T.tl.main[0].clip); if (!c) return '9:16'; const r = Math.log(c.w / c.h); return Object.keys(RATIO).sort((a, b) => Math.abs(Math.log(RATIO[a]) - r) - Math.abs(Math.log(RATIO[b]) - r))[0]; }
  const ratio = () => RATIO[T.tl.shape || auto()];
  function capLow(y) { const tall = (T.tl.shape || auto()) === '9:16', v = y === undefined ? T.tl.cap && T.tl.cap.y : y; return tall ? clamp(v || .765, .2, .765) : clamp(v || .92, .1, .97); }
  function shape() { const st = $('stage'); st.style.setProperty('--r', ratio()); st.dataset.shape = T.tl.shape || auto(); st.style.setProperty('--cy', capLow()); st.style.setProperty('--cs', (T.tl.cap && T.tl.cap.size) || 1); $('shape').value = T.tl.shape || ''; $('shape').options[0].textContent = `Shape: auto (${auto()})`; }

  /* ---------- drawing */
  const wide = () => $('tscroll').clientWidth;
  function fit() { const w = wide() - 60, l = total(); T.z = l ? clamp(w / l, .5, 120) : 40; }
  function zoom(k, x) { const sc = $('tscroll'), px = x === undefined ? clamp(T.t * T.z - sc.scrollLeft, 0, wide()) : x, t = (sc.scrollLeft + px) / T.z; T.auto = false; T.z = clamp(T.z * k, .5, 300); draw(); sc.scrollLeft = t * T.z - px; art(); }
  function reveal() { const sc = $('tscroll'), x = T.t * T.z; if (x < sc.scrollLeft + 20 || x > sc.scrollLeft + wide() - 40) sc.scrollLeft = x - wide() * .3; }
  function head(follow) {
    $('thead').style.transform = `translateX(${T.t * T.z}px)`; $('tclock').textContent = `${secs(T.t)} / ${secs(total())}`; if (follow) { const sc = $('tscroll'), x = T.t * T.z - sc.scrollLeft; if (x > wide() - 60) sc.scrollLeft += x - 80; else if (x < 0) reveal(); }
    const r = $('ruler'); r.setAttribute('aria-valuenow', T.t.toFixed(1)); r.setAttribute('aria-valuemax', total().toFixed(1)); r.setAttribute('aria-valuetext', secs(T.t));
  }
  function face() { const b = $('tplay'); b.innerHTML = T.on ? ICON.pause : ICON.play; b.setAttribute('aria-label', T.on ? 'Pause' : 'Play your video'); }
  function put1(p, row, x, i, n) {
    let el = T.els[p.id]; const c = clipOf(p.clip);
    if (!el) { el = T.els[p.id] = document.createElement('div'); el.className = 'pc'; el.tabIndex = 0; el.setAttribute('role', 'button'); el.innerHTML = '<canvas></canvas><span></span><i class="h l"></i><i class="h r"></i>'; el.onpointerdown = (e) => grab(e, p.id); el.onfocus = () => { if (T.sel !== p.id && !T.drag) { T.sel = p.id; draw(); } }; }
    const box = $(row === 'main' ? 'lmain' : 'lover'); if (el.parentNode !== box) box.append(el);
    el.style.left = x * T.z + 'px'; el.style.width = Math.max(4, len(p) * T.z - 2) + 'px'; el.classList.toggle('sel', p.id === T.sel); el.setAttribute('aria-pressed', p.id === T.sel); el.classList.toggle('thin', len(p) * T.z < 46);
    el.lastChild.hidden = el.children[2].hidden = p.id !== T.sel && len(p) * T.z < 24;
    const tag = T.drag && T.drag.id === p.id && T.drag.edge ? `${len(p).toFixed(1)} s` : (silent({ p, row }) && row === 'main' ? '🔇 ' : '') + (row === 'over' && p.mute === false ? '🔊 ' : '') + c.name; if (el.children[1].textContent !== tag) el.children[1].textContent = tag;
    el.setAttribute('aria-label', `${row === 'main' ? 'Your video' : 'B-roll'}, piece ${i + 1} of ${n}: ${c.name}, ${len(p).toFixed(1)} seconds`); el._p = p; el._row = row; el._x = x;
  }
  function draw() {
    const box = $('tl'); box.hidden = !(S.edit && S.edit.clips.length && T.tl); if (box.hidden) return;
    const m = T.tl.main, live = new Set(), end = total(); let x = 0; const d = T.drag;
    $('tbody').style.width = Math.max(end * T.z + (T.auto ? 58 : 260), wide()) + 'px';
    m.forEach((p, i) => { live.add(p.id); put1(p, 'main', x + (d && d.id === p.id && d.shift || 0), i, m.length); x += len(p); });
    T.tl.over.forEach((p, i) => { live.add(p.id); put1(p, 'over', p.at, i, T.tl.over.length); });
    for (const id in T.els) if (!live.has(id)) { T.els[id].remove(); delete T.els[id]; }
    let a = 0; $('seams').innerHTML = m.map((p, i) => { a += len(p); const n = m[i + 1], g = n && n.clip === p.clip ? n.in - p.out : 0; return g > .02 ? `<button class="seam" data-i="${i}" style="left:${a * T.z - 1}px" title="${g.toFixed(1)} s cut out here. Press to bring it back." aria-label="Bring back ${g.toFixed(1)} seconds cut out after piece ${i + 1}">+</button>` : ''; }).join('');
    $('seams').querySelectorAll('button').forEach(b => b.onclick = () => back(+b.dataset.i));
    $('tempty').hidden = m.length > 0; $('oempty').hidden = !m.length || T.tl.over.length > 0;
    const s = T.sel && find(T.sel); $('tundo').disabled = !T.undo.length; $('tredo').disabled = !T.redo.length; $('tsplit').disabled = $('ttight').disabled = !m.length; $('pcbar').hidden = !s;
    $('ttight').textContent = s && s.row === 'main' ? 'Cut pauses in this piece' : 'Cut pauses and repeats'; $('ttight').hidden = !!s && s.row === 'over';
    if (s) { const c = clipOf(s.p.clip); $('tsound').hidden = !c.audio; $('tsound').textContent = silent(s) ? 'Unmute' : 'Mute'; $('tfit').textContent = s.p.fit === 'whole' ? 'Fill the frame' : 'Show it whole'; $('tfit').hidden = Math.abs(Math.log(c.w / c.h / ratio())) < .02; $('treset').hidden = !(s.p.pos || s.p.zoom) || s.p.fit === 'whole'; $('trow').textContent = s.row === 'main' ? 'Make it B-roll' : 'Move to your video'; }
    head(); art();
  }
  function pics(c) {                                           // film.jpg and wave.json of a clip, once
    const a = T.art[c.id] || (T.art[c.id] = {});
    const get = (k, f) => { if (a[k]) return; const im = a[k] = new Image(); im.onload = art; im.src = file(c, f); };
    if (c.kind === 'picture' || c.film === 0) get('one', 'poster.jpg'); else if (c.film) get('film', 'film.jpg');
    if (c.film && c.audio && !a.wave) { a.wave = []; fetch(file(c, 'wave.json')).then(r => r.json()).then(w => { a.wave = w; art(); }).catch(() => {}); }
    return a;
  }
  let queued = 0; function art() { if (!queued) queued = requestAnimationFrame(() => { queued = 0; paint(); }); }
  function paint() {                                           // only the part you can see
    if ($('tl').hidden) return; const sc = $('tscroll'), L = sc.scrollLeft - 80, R = sc.scrollLeft + wide() + 80, dpr = Math.min(2, devicePixelRatio || 1); ruler(L, R, dpr);
    for (const id in T.els) {
      const el = T.els[id], p = el._p, c = clipOf(p.clip), cv = el.firstChild, X = el._x * T.z, W = Math.max(4, len(p) * T.z - 2), a = Math.max(0, L - X), b = Math.min(W, R - X); if (b <= a) { cv.width = 0; continue; }
      const main = el._row === 'main', H = main ? HM : HO, fh = main && c.audio ? FILM : H; cv.width = (b - a) * dpr; cv.height = H * dpr; cv.style.cssText = `left:${a}px;width:${b - a}px;height:${H}px`;
      const g = cv.getContext('2d'), q = pics(c); g.scale(dpr, dpr); g.translate(-a, 0);
      const im = q.film || q.one; if (im && im.complete && im.naturalWidth) {
        const n = q.film ? c.film : 1, cols = q.film ? 10 : 1, rows = Math.ceil(n / cols), w = im.naturalWidth / cols, h = im.naturalHeight / rows, fw = Math.max(20, fh * w / h), ch = Math.min(h, w * fh / fw);
        for (let x = Math.floor(a / fw) * fw; x < b; x += fw) { const k = q.film ? clamp(Math.floor((p.in + (x + fw / 2) / T.z) / c.dur * n), 0, n - 1) : 0; g.drawImage(im, k % cols * w, Math.floor(k / cols) * h + (h - ch) / 2, w, ch, x, 0, fw, fh); }
      }
      if (main && c.audio) {
        g.fillStyle = '#101a24'; g.fillRect(a, fh, b - a, H - fh); g.fillStyle = p.mute ? '#4b5563' : '#7cc4ff'; const wv = q.wave || [], y = H - 2, hh = H - fh - 4;
        for (let x = Math.floor(a / 3) * 3; x < b; x += 3) { const i = Math.floor((p.in + x / T.z) * 25), j = Math.max(i + 1, Math.floor((p.in + (x + 3) / T.z) * 25)); let v = 0; for (let k = i; k < j; k++) v = Math.max(v, wv[k] || 0); g.fillRect(x, y - Math.max(1, v / 100 * hh), 2, Math.max(1, v / 100 * hh)); }
        for (const m of c.marks) { const x = Math.max(a, (m.t0 - p.in) * T.z), z = Math.min(b, (m.t1 - p.in) * T.z); if (z > x) { g.fillStyle = { best:'#7ee2a8', retake:'#ffb454', pause:'#8a8a8a' }[m.type]; g.fillRect(x, fh - 1, Math.max(2, z - x), 3); } }
      }
    }
  }
  function ruler(L, R, dpr) {
    const cv = $('rcv'), a = Math.max(0, L), w = R - a, g = cv.getContext('2d'); cv.width = w * dpr; cv.height = 24 * dpr; cv.style.cssText = `left:${a}px;width:${w}px;height:24px`; g.scale(dpr, dpr); g.font = '11px -apple-system, "Segoe UI", sans-serif';
    const st = [.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600].find(s => s * T.z >= 64) || 1200;
    for (let t = Math.floor(a / T.z / st) * st; t * T.z < R; t += st) { const x = t * T.z - a; g.fillStyle = '#444'; g.fillRect(x, 15, 1, 9); for (let k = 1; k < 5; k++) g.fillRect(x + k * st * T.z / 5, 20, 1, 4); g.fillStyle = '#9a9a9a'; g.fillText(st < 1 && t % 1 ? t.toFixed(1) + 's' : clock(t), x + 4, 12); }
  }

  /* ---------- the hand */
  const X = (e) => e.clientX - $('tbody').getBoundingClientRect().left;
  function follow(move, done) {                                // until the finger or button is up (Escape or a lost touch: cancelled)
    const end = (ok) => { removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', no); removeEventListener('keydown', key, true); done(ok); };
    const up = () => end(true), no = () => end(false), key = (e) => { if (e.key === 'Escape') { e.stopPropagation(); no(); } };
    addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', no); addEventListener('keydown', key, true);
  }
  function snap(t, free) { const marks = [0, T.t]; let a = 0; T.tl.main.forEach(p => { a += len(p); marks.push(a); }); T.tl.over.forEach(o => { if (o.id !== free) marks.push(o.at, o.at + len(o)); }); const n = marks.sort((x, y) => Math.abs(x - t) - Math.abs(y - t))[0]; return Math.abs(n - t) * T.z < 8 ? n : t; }
  function grab(e, id) {
    if (e.button) return; const was = T.sel; T.sel = id; const s = find(id), edge = e.target.classList.contains('l') ? 'l' : e.target.classList.contains('r') ? 'r' : null;
    pause(); mode('cut'); if (edge) { e.preventDefault(); trim(e, s, edge); return; }
    if (e.pointerType === 'touch' && was !== id) { T.t = clamp(X(e) / T.z, 0, total()); draw(); frame(); return; }       // first touch picks it, so the timeline can still be swiped
    T.t = clamp(X(e) / T.z, 0, total()); draw(); frame(); carry(e, { id, clip:clipOf(s.p.clip), hold:X(e) / T.z - (s.row === 'main' ? startOf(s.i) : s.p.at), l:len(s.p) });
  }
  function trim(e, s, edge) {
    const x0 = e.clientX, sc0 = $('tscroll').scrollLeft, base = JSON.stringify(T.tl), o = { ...s.p }, pic = clipOf(o.clip).kind !== 'video', max = longest(o), z = T.z, a0 = s.row === 'main' ? startOf(s.i) : o.at, head0 = T.t;
    const left = s.row === 'over' ? (s.i ? T.tl.over[s.i - 1].at + len(T.tl.over[s.i - 1]) : 0) : -1e9, right = s.row === 'over' && T.tl.over[s.i + 1] ? T.tl.over[s.i + 1].at : 1e9; let moved = false;
    T.drag = { id:o.id, edge, shift:0 }; draw();
    follow((ev) => {
      let d = (ev.clientX - x0 + $('tscroll').scrollLeft - sc0) / z; if (!moved && Math.abs(ev.clientX - x0) < 3) return; moved = true;
      const p = T.tl[s.row][s.i], line = edge === 'l' ? a0 : a0 + len(o), near = [head0, ...(s.row === 'over' ? T.tl.main.map((_, i) => startOf(i + 1)) : [])].find(v => Math.abs(line + d - v) * z < 7); if (near !== undefined) d = near - line;
      if (edge === 'r') p.out = r3(clamp(o.out + d, o.in + MIN, Math.min(max, o.in + right - a0)));
      else if (pic) { const l = clamp(len(o) - d, MIN, Math.min(MOST, len(o) + a0 - left)); p.out = r3(l); p.in = 0; if (s.row === 'over') p.at = r3(Math.max(0, a0 + len(o) - l)); else T.drag.shift = len(o) - l; }
      else { p.in = r3(clamp(o.in + d, Math.max(0, o.in + left - a0, s.row === 'over' ? o.in - a0 : 0), o.out - MIN)); if (s.row === 'over') p.at = r3(a0 + p.in - o.in); else T.drag.shift = p.in - o.in; }
      draw(); T.M.show(p.at === undefined ? p : at(p.at).p, p.at === undefined ? (edge === 'l' ? p.in : p.out - .04) : at(p.at).src); if (p.at === undefined) T.O.hide(); else T.O.show(p, edge === 'l' ? p.in : p.out - .04);
    }, (ok) => {
      const now = T.tl; T.drag = null; T.tl = JSON.parse(base); if (!ok || !moved) { draw(); frame(); return; }
      const p = now[s.row][s.i]; edit(tl => { tl[s.row][s.i] = p; }); T.t = clamp(edge === 'l' ? (s.row === 'main' ? a0 : p.at) : (s.row === 'main' ? a0 : p.at) + len(p) - .04, 0, total()); draw(); frame();
    });
  }
  function carry(e, it) {                                      // a piece, or a clip from the box: to a place in your video or over it
    const x0 = e.clientX, y0 = e.clientY, g = $('ghost'); let on = false, to = null, last = e, timer = 0;
    const place = () => {
      const ev = last, M = $('lmain').getBoundingClientRect(), O = $('lover').getBoundingClientRect(), box = $('tscroll').getBoundingClientRect();
      g.style.transform = `translate(${ev.clientX + 10}px, ${ev.clientY + 10}px)`; to = null; $('mark').hidden = true; $('lover').classList.remove('to');
      if (ev.clientY < box.top - 30 || ev.clientY > box.bottom + 30 || ev.clientX < box.left - 20) return;
      const t = X(ev) / T.z; if (ev.clientY < (O.bottom + M.top) / 2 && T.tl.main.length) {
        let a = Math.max(0, t - it.hold); const s = snap(a, it.id), z = snap(a + it.l, it.id); a = s !== a ? s : z !== a + it.l ? z - it.l : a; a = clamp(a, 0, Math.max(0, total() - MIN)); to = { row:'over', at:a }; $('lover').classList.add('to'); bar(a, 'lover', it.l);
      } else {
        let a = 0, k = 0, x = 0; T.tl.main.forEach(p => { const l = len(p); if (p.id !== it.id && t > a + l / 2) { k++; x = a + l; } a += l; });
        to = { row:'main', k }; bar(x, 'lmain', 0); }
    };
    const bar = (t, lane, l) => { const b = $('mark'); b.hidden = false; b.className = l ? 'area' : ''; const q = $(lane); b.style.cssText = `left:${t * T.z - (l ? 0 : 2)}px;top:${q.offsetTop}px;height:${q.offsetHeight}px;width:${l ? Math.max(4, l * T.z) : 4}px`; };
    const edgeScroll = () => { const sc = $('tscroll'), r = sc.getBoundingClientRect(), d = last.clientX < r.left + 40 && last.clientX > r.left - 20 ? -12 : last.clientX > r.right - 40 ? 12 : 0; if (d && to) { sc.scrollLeft += d; place(); } };
    follow((ev) => {
      last = ev; if (!on) { if (Math.hypot(ev.clientX - x0, ev.clientY - y0) < 6) return; on = true; T.drag = { id:it.id }; if (it.id) T.els[it.id].classList.add('lift'); document.body.classList.add('carry'); g.hidden = false; g.innerHTML = `${it.clip.poster ? `<img src="${file(it.clip, 'poster.jpg')}" alt="">` : ''}<span>${esc(it.clip.name)}</span>`; timer = setInterval(edgeScroll, 30); }
      place();
    }, (ok) => {
      clearInterval(timer); T.drag = null; if (it.id && T.els[it.id]) T.els[it.id].classList.remove('lift'); document.body.classList.remove('carry'); g.hidden = $('mark').hidden = true; $('lover').classList.remove('to'); if (!on) return; if (it.done) it.done();
      if (!ok || !to) return draw();
      if (it.id) { const s = find(it.id);
        if (to.row === 'main') { if (s.row === 'main') edit(tl => { const p = tl.main.splice(s.i, 1)[0]; tl.main.splice(to.k, 0, p); }); else toMain(it.id, to.k); T.t = startOf(find(it.id).i); }
        else { if (s.row === 'over') edit(tl => { tl.over[s.i].at = r3(to.at); }); else toOver(it.id, to.at); const n = find(it.id); if (n) T.t = n.row === 'over' ? n.p.at : startOf(n.i); }
      } else { const p = piece(it.clip); if (to.row === 'over') { p.at = r3(to.at); edit(tl => tl.over.push(p)); } else edit(tl => tl.main.splice(to.k, 0, p)); T.sel = p.id; const n = find(p.id); T.t = n ? (n.row === 'over' ? n.p.at : startOf(n.i)) : T.t; mode('cut'); }
      draw(); frame();
    });
  }
  function scrub(e) { if (e.button) return; e.preventDefault(); $('ruler').focus({ preventScroll:true }); pause(); mode('cut'); const go = (ev) => { T.t = clamp(X(ev) / T.z, 0, total()); head(); frame(); }; go(e); follow(go, () => {}); }

  /* ---------- the page around it */
  function mode(m) {
    if (T.mode === m) return; T.mode = m; const cut = m === 'cut'; $('view').hidden = cut; $('cut').hidden = !cut; $('tabClip').setAttribute('aria-pressed', !cut); $('tabCut').setAttribute('aria-pressed', cut);
    if (cut) { const v = document.getElementById('vid'); if (v) v.pause(); frame(); } else pause();
  }
  function marksUsed() { const n = {}; T.tl.main.concat(T.tl.over).forEach(p => { n[p.clip] = 1; }); const k = Object.keys(n).sort().join(); if (k !== T.used) { T.used = k; window.draw(); } }
  /* ---------- on the video: drag the picture to reframe it, drag the captions to move them; scroll to zoom or to size them */
  function under() {                                           // the piece you see at the white line: B-roll on top, else your video
    if (!T.tl || !T.tl.main.length) return null; const o = T.t < total() - 1e-3 ? overAt(T.t) : null, m = at(T.t);
    const p = o || (m && m.p); return p ? { p, row:o ? 'over' : 'main' } : null;
  }
  function commit(id, keys, was) {                             // one undo step for a whole drag or zoom
    const s = find(id); if (!s) return; const now = {}; keys.forEach(k => { now[k] = s.p[k]; if (was[k] === undefined) delete s.p[k]; else s.p[k] = was[k]; });
    edit(tl => { const p = tl[s.row][s.i]; keys.forEach(k => { if (now[k] === undefined) delete p[k]; else p[k] = now[k]; }); });
  }
  function commitCap(was) { const now = T.tl.cap; T.tl.cap = was; edit(tl => { if (now) tl.cap = now; else delete tl.cap; }); }
  function grab(e) {
    if (e.button || !T.tl || !T.tl.main.length) return; const st = $('stage'), r = st.getBoundingClientRect(), capEl = e.target.closest('#caps');
    if (e.target.closest('input')) return;
    const g = { x:e.clientX, y:e.clientY, moved:false, cap:!!(capEl && capEl.textContent.trim()), word:e.target.closest('.cw') };
    const u = g.cap ? null : under(), c = u && clipOf(u.p.clip);
    if (u) g.was = { pos:u.p.pos && [...u.p.pos], zoom:u.p.zoom }, g.id = u.p.id;
    if (g.cap) g.capWas = T.tl.cap && { ...T.tl.cap }, g.y0 = capLow();
    const move = (ev) => {
      const dx = ev.clientX - g.x, dy = ev.clientY - g.y;
      if (!g.moved && Math.hypot(dx, dy) < 5) return;
      if (!g.moved) { g.moved = true; pause(); st.classList.add(g.cap ? 'dragcap' : 'dragpic'); if (u) { T.sel = u.p.id; draw(); } }
      if (g.cap) { const y = capLow(g.y0 + dy / r.height); T.tl.cap = { ...(T.tl.cap || {}), y:r3(y) }; shape(); return; }
      if (!u || u.p.fit === 'whole') return;
      const z = u.p.zoom || 1, ar = c.kind === 'video' || c.w ? c.w / c.h : 1, sw = Math.max(r.width, r.height * ar) * z, sh = Math.max(r.height, r.width / ar) * z;
      const x0 = g.was.pos ? g.was.pos[0] : .5, y0 = g.was.pos ? g.was.pos[1] : .5;
      const x = sw - r.width > 1 ? clamp(x0 - dx / (sw - r.width), 0, 1) : x0, y = sh - r.height > 1 ? clamp(y0 - dy / (sh - r.height), 0, 1) : y0;
      u.p.pos = [Math.round(x * 1e4) / 1e4, Math.round(y * 1e4) / 1e4]; frame();
    };
    const up = () => {
      removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', up); st.classList.remove('dragcap', 'dragpic');
      if (!g.moved) { if (g.word) return CAPS.edit(g.word); return T.on ? pause() : play(); }
      if (g.cap) return commitCap(g.capWas);
      if (u && u.p.fit === 'whole') return toast('This one is shown whole. Press “Fill the frame” to choose what stays in the frame.');
      if (u) commit(u.p.id, ['pos'], g.was);
    };
    addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', up);
  }
  function wheel(e) {
    if (!T.tl || !T.tl.main.length) return; e.preventDefault(); pause(); const k = Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .001));
    const capEl = e.target.closest('#caps'); clearTimeout(T.wt);
    if (capEl && capEl.textContent.trim()) {                     // over the captions: their size
      if (!T.wz || T.wz.cap !== true) T.wz = { cap:true, was:T.tl.cap && { ...T.tl.cap } };
      T.tl.cap = { ...(T.tl.cap || {}), size:r3(clamp(((T.tl.cap && T.tl.cap.size) || 1) * k, .6, 1.8)) }; shape();
      T.wt = setTimeout(() => { const w = T.wz; T.wz = null; commitCap(w.was); }, 450); return;
    }
    const u = under(); if (!u) return;
    if (u.p.fit === 'whole') return toast('This one is shown whole. Press “Fill the frame” to zoom into it.');
    if (!T.wz || T.wz.id !== u.p.id) { if (T.wz) { const w = T.wz; T.wz = null; w.cap ? commitCap(w.was) : commit(w.id, ['zoom'], w.was); } T.wz = { id:u.p.id, was:{ zoom:u.p.zoom } }; }
    const z = clamp((u.p.zoom || 1) * k, 1, 4); if (z < 1.001) delete u.p.zoom; else u.p.zoom = r3(z); T.sel = u.p.id; frame(); draw();
    T.wt = setTimeout(() => { const w = T.wz; T.wz = null; if (w) commit(w.id, ['zoom'], w.was); }, 450);
  }
  function setup() {
    T.M = layer($('smain')); T.O = layer($('sover')); face();
    $('tplay').onclick = () => T.on ? pause() : play(); $('stage').onpointerdown = grab; $('stage').addEventListener('wheel', wheel, { passive:false });
    $('tundo').onclick = undo; $('tredo').onclick = redo; $('tsplit').onclick = split; $('ttight').onclick = tighten; $('tdel').onclick = del; $('trow').onclick = swapRow;
    $('tsound').onclick = () => { const s = find(T.sel); flag('mute', !silent(s)); }; $('tfit').onclick = () => { const s = find(T.sel); flag('fit', s.p.fit === 'whole' ? undefined : 'whole'); };
    $('treset').onclick = () => { const s = find(T.sel); if (s) edit(tl => { delete tl[s.row][s.i].pos; delete tl[s.row][s.i].zoom; }); };
    $('tall').onclick = addAll; $('zin').onclick = () => zoom(1.5); $('zout').onclick = () => zoom(1 / 1.5); $('zfit').onclick = () => { T.auto = true; fit(); draw(); $('tscroll').scrollLeft = 0; };
    $('shape').onchange = (e) => { const v = e.target.value; edit(tl => { tl.shape = v || null; }); mode('cut'); }; $('tabClip').onclick = () => mode('clip'); $('tabCut').onclick = () => mode('cut');
    $('ruler').onpointerdown = scrub; $('tscroll').onscroll = art; $('tbody').onpointerdown = (e) => { if (e.target.closest('.pc, button, #ruler')) return; T.sel = null; draw(); if (e.pointerType !== 'touch') scrub(e); };
    $('tscroll').addEventListener('wheel', (e) => { if (!(e.ctrlKey || e.metaKey)) return; e.preventDefault(); zoom(Math.exp(-e.deltaY * .01), e.clientX - $('tscroll').getBoundingClientRect().left); }, { passive:false });
    new ResizeObserver(() => { if (T.tl && T.auto && !T.drag) fit(); if (T.tl) draw(); }).observe($('tscroll'));
    document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); }); addEventListener('beforeunload', (e) => { if (T.saving) e.preventDefault(); });
    addEventListener('keydown', keys);
  }
  function keys(e) {
    if (!T.tl || !S.edit || T.drag || e.target.closest('input[type=text], input:not([type]), select, textarea')) return; const mod = e.metaKey || e.ctrlKey, k = e.key.toLowerCase();
    if (mod && k === 'z') { e.preventDefault(); return e.shiftKey ? redo() : undo(); } if (mod && k === 'y') { e.preventDefault(); return redo(); } if (mod || $('tl').hidden) return;
    const inTl = T.mode === 'cut';
    if (k === 's' && inTl) return split(); if ((k === 'delete' || k === 'backspace') && inTl && T.sel) { e.preventDefault(); return del(); }
    if (k === 'escape' && T.sel) { T.sel = null; return draw(); }
    if ((k === 'arrowleft' || k === 'arrowright') && inTl) { e.preventDefault(); const d = k === 'arrowleft' ? -1 : 1; if (e.altKey) return move(d); pause(); T.t = clamp(T.t + d * (e.shiftKey ? 1 : 1 / 30), 0, total()); head(); frame(); reveal(); }
    if ((k === 'home' || k === 'end') && inTl) { e.preventDefault(); pause(); T.t = k === 'home' ? 0 : total(); head(); frame(); reveal(); }
  }
  function open(e) {                                           // the page got the edit (or news about its clips)
    if (T.eid !== e.id) { T.eid = e.id; T.tl = e.timeline || { main:[], over:[] }; T.undo = []; T.redo = []; T.t = 0; T.sel = null; T.auto = true; T.used = T.tl.main.concat(T.tl.over).map(p => p.clip).filter((c, i, a) => a.indexOf(c) === i).sort().join(); mode(T.tl.main.length ? 'cut' : 'clip'); $('tl').hidden = !e.clips.length; fit(); }
    draw(); frame(); caps();
  }
  function removed(cid) {                                      // a clip left the edit: its pieces go too. -> what undo needs
    const was = JSON.stringify(T.tl), n = T.tl.main.concat(T.tl.over).filter(p => p.clip === cid).length; if (!n) return { n };
    edit(tl => { for (const row of ['main', 'over']) tl[row] = tl[row].filter(p => p.clip !== cid); }); return { n, was };
  }
  function restore(was) { if (was) { const o = JSON.parse(was); edit(tl => Object.assign(tl, o)); } }
  function set(tl) {                                           // a plan from the chat: all of it, as one step
    const o = JSON.parse(JSON.stringify(tl)); for (const row of ['main', 'over']) o[row] = o[row].filter(p => clipOf(p.clip)); if (!o.main.length) return false;
    pause(); T.sel = null; T.t = 0; T.auto = true; edit(t => Object.assign(t, o)); mode('cut'); frame(); $('tscroll').scrollLeft = 0; return true;
  }
  const uses = (cid) => !!T.tl && T.tl.main.concat(T.tl.over).some(p => p.clip === cid);
  return { T, setup, open, set, undo, add, carry, mode, removed, restore, uses, usable, play, pause, piece, PIC, total, captionsOn, seek, refreshCaps:caps, shapeNow:() => T.tl.shape || auto() };
})();
