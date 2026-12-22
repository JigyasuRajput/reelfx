/* Export (editor.html loads it after timeline.js and chat.js): the timeline -> one MP4 with captions, made on this computer (export.py).
   The Export button opens a small panel: shape, captions, quality, then progress, then Download and Show in folder. */
const EXPORT = (() => {
  const X = { open:false, st:{ status:'idle' }, fast:false, shape:'', eid:null };
  const SHAPES = { '9:16':'9:16 phone', '4:5':'4:5 post', '1:1':'1:1 square', '16:9':'16:9 wide' };
  const tl = () => TL.T.tl, ready = () => !!(S.edit && tl() && tl().main.length);
  const secs = (t) => t < 60 ? `${Math.round(t)} s` : `${Math.floor(t / 60)} min ${String(Math.round(t % 60)).padStart(2, '0')} s`;

  function draw() {
    const box = $('exp'); if (!X.open) { box.hidden = true; $('exportBtn').setAttribute('aria-expanded', 'false'); return; }
    box.hidden = false; $('exportBtn').setAttribute('aria-expanded', 'true');
    const s = X.st, on = tl() && tl().captions !== false, shape = X.shape || TL.shapeNow();
    if (s.status === 'running') {
      box.innerHTML = `<h3>Exporting your video</h3><div class="bar"><i style="width:${s.progress}%"></i></div><div class="row"><span>${esc(s.stage)}…</span><b>${Math.floor(s.progress)}%</b></div>
        <p>You can keep editing. Changes from now on are not in this export.</p><div class="acts"><button class="btn" data-x="halt">Stop</button></div>`;
    } else if (s.status === 'done') {
      box.innerHTML = `<h3 class="done">Your video is ready</h3><p>${esc(s.file)}<br>Made in ${secs(s.took || 0)}${s.fast ? ' · quick draft, half size' : ''}.</p>
        <div class="acts"><a class="btn main" href="${esc(s.url)}" download="${esc(s.file)}">Download</a><button class="btn" data-x="reveal">Show in folder</button></div>
        <button class="btn quiet" data-x="again">Export again</button>`;
    } else {
      box.innerHTML = `<h3>Export your video</h3>
        <div class="row"><span>Shape</span><select id="xshape">${Object.entries(SHAPES).map(([k, v]) => `<option value="${k}"${k === shape ? ' selected' : ''}>${v}</option>`).join('')}</select></div>
        <div class="row"><span>Captions</span><label><input type="checkbox" id="xcaps"${on ? ' checked' : ''}> White, word by word</label></div>
        <div class="row"><span>Quality</span><div class="seg"><button data-q="full" aria-pressed="${!X.fast}">Full</button><button data-q="fast" aria-pressed="${X.fast}">Quick draft</button></div></div>
        <p>${secs(TL.total())} long${X.fast ? ', half size, made fast to check it' : ', 1080p'}. It is made on this computer, from your original files.</p>
        ${s.status === 'error' ? `<p class="bad">${esc(s.error)}</p>` : s.status === 'stopped' ? '<p>Stopped.</p>' : ''}
        <div class="acts"><button class="btn main" data-x="go">Export</button></div>`;
    }
  }
  async function go() {
    if (!ready()) return toast('Put a clip on the timeline first.');
    try { X.st = await api('/api/edit/export', { id:S.edit.id, shape:X.shape || TL.shapeNow(), captions:tl().captions !== false, fast:X.fast }); draw(); watch(); }
    catch (e) { X.st = { status:'error', error:e.message }; draw(); }
  }
  function watch() {
    clearTimeout(X.wt); if (X.st.status !== 'running') return; const id = S.edit.id;
    X.wt = setTimeout(async () => {
      try { const st = await api('/api/edit/export?id=' + id); if (!S.edit || S.edit.id !== id) return; const was = X.st.status; X.st = st; draw(); btn();
        if (was === 'running' && st.status === 'done' && !X.open) toast('Your video is ready.', 'Download', () => { const a = document.createElement('a'); a.href = st.url; a.download = st.file; a.click(); });
        if (was === 'running' && st.status === 'error' && !X.open) toast(st.error, null, null, true); }
      catch (e) {} watch();
    }, 700);
  }
  function btn() {
    const b = $('exportBtn'), r = ready(); b.hidden = !r; if (!r && X.open) { X.open = false; draw(); }
    b.textContent = X.st.status === 'running' ? `Exporting ${Math.floor(X.st.progress)}%` : 'Export';
  }
  async function load() {                                      // another edit opened: its own export (one may still be running)
    if (!S.edit || S.edit.id === X.eid) return; X.eid = S.edit.id; X.shape = ''; X.open = false;
    try { X.st = await api('/api/edit/export?id=' + X.eid); } catch (e) { X.st = { status:'idle' }; }
    draw(); btn(); watch();
  }
  function setup() {
    $('exportBtn').onclick = (e) => { e.stopPropagation(); X.open = !X.open; if (X.open && X.st.status !== 'running' && X.st.status !== 'done') X.shape = ''; draw(); };
    $('exp').onclick = async (e) => {
      e.stopPropagation(); const t = e.target.closest('[data-x], [data-q]'); if (!t) return;
      if (t.dataset.q) { X.fast = t.dataset.q === 'fast'; return draw(); }
      const x = t.dataset.x;
      if (x === 'go') return go();
      if (x === 'again') { X.st = { status:'idle' }; X.shape = ''; return draw(); }
      if (x === 'halt') { try { X.st = await api('/api/edit/halt', { id:S.edit.id }); } catch (er) { fail(er); } return draw(); }
      if (x === 'reveal') { try { await api('/api/edit/reveal', { id:S.edit.id, file:X.st.file }); } catch (er) { fail(er); } }
    };
    $('exp').onchange = (e) => {
      if (e.target.id === 'xshape') X.shape = e.target.value;
      if (e.target.id === 'xcaps') TL.captionsOn(e.target.checked);       // the video above shows it too, and Undo brings it back
    };
    document.addEventListener('click', (e) => { if (X.open && !e.target.closest('#exp, #exportBtn')) { X.open = false; draw(); } });
    addEventListener('keydown', (e) => { if (e.key === 'Escape' && X.open) { X.open = false; draw(); $('exportBtn').focus(); } });
    setInterval(() => { load(); btn(); }, 500);
  }
  return { setup, X };
})();
