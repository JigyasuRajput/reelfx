/* Fixing the captions (editor.html loads it after timeline.js). Whisper mishears names and numbers, so every caption word can be corrected:
   click it on the video, or read them all in the Captions tab and click one there. A fix belongs to the clip (footage.fix_word), so
   every piece cut from that clip shows it, the export draws it and the AI reads it. Empty takes a word out of the captions. */
const CAPS = (() => {
  const K = { on:false, now:null, key:'' };
  const at = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;

  /* ---------- the Captions tab: every line, with its time */
  function draw() {
    const box = $('caplist'); if (!K.on || !S.edit) return; const l = TL.T.tl && TL.T.tl.captions === false ? null : TL.T.caps;
    const key = JSON.stringify([l, TL.T.tl && TL.T.tl.captions]); if (key === K.key) return now(K.now, true); K.key = key;
    if (!TL.T.tl || !TL.T.tl.main.length) { box.innerHTML = '<p class="cnote">Put clips on the timeline: what is said in them shows here.</p>'; return; }
    if (!l) { box.innerHTML = '<p class="cnote">Captions are off. Turn them on in Export, or press Undo.</p>'; return; }
    if (!l.length) { box.innerHTML = '<p class="cnote">Nothing is said in the pieces you hear, so there are no captions. Clips are still being listened to? They show here when that is done.</p>'; return; }
    box.innerHTML = `<p class="cnote">Click a word to fix it. Leave it empty to take it out of the captions. A fix goes everywhere that clip is used.</p>` +
      l.map((c, k) => `<div class="cline" data-k="${k}"><button class="ctime" data-t="${c.t0}" title="Go there">${at(c.t0)}</button><span>${c.words.map(w => word(w)).join(' ')}</span></div>`).join('');
    now(K.now, true);
  }
  const word = (w) => `<button class="cw" data-c="${w.c}" data-i="${w.i}">${esc(w.w)}</button>`;
  function now(c, quiet) {                                     // the line on the video now (timeline.js calls this as it plays)
    K.now = c; if (!K.on) return; const l = TL.T.caps || [], k = c ? l.indexOf(c) : -1;
    document.querySelectorAll('#caplist .cline.on').forEach(e => e.classList.remove('on'));
    const el = k >= 0 && document.querySelector(`#caplist .cline[data-k="${k}"]`);
    if (el) { el.classList.add('on'); if (!quiet && TL.T.on) el.scrollIntoView({ block:'nearest' }); }
  }
  function open(on) {
    K.on = on; $('caplist').hidden = !on; $('tabCaps').setAttribute('aria-pressed', on); $('main').querySelector('.bin').classList.toggle('caps', on);
    if (on) { $('grid').hidden = true; $('chat').hidden = true; $('tabClips').setAttribute('aria-pressed', false); $('tabTalk').setAttribute('aria-pressed', false); K.key = ''; draw(); }
  }

  /* ---------- fixing a word: an input in its place, Enter keeps it, Escape leaves it */
  function edit(el) {
    if (el.querySelector('input')) return; TL.pause();
    const was = el.textContent, cid = el.dataset.c, i = +el.dataset.i, f = document.createElement('input');
    f.value = was; f.maxLength = 60; f.setAttribute('aria-label', 'Fix this word'); f.size = Math.max(3, was.length + 1);
    el.textContent = ''; el.appendChild(f); el.classList.add('editing'); f.focus(); f.select();
    let done = false;
    const end = async (keep) => {
      if (done) return; done = true; const v = f.value.trim(); el.classList.remove('editing'); el.textContent = keep && v ? v : was;
      if (!keep || v === was) return;
      try { const r = await api('/api/edit/word', { id:S.edit.id, clip:cid, i, text:v }); TL.refreshCaps();
        toast(v ? `“${r.old}” is now “${v}”.` : `“${r.old}” is out of the captions.`, 'Undo', async () => { try { await api('/api/edit/word', { id:S.edit.id, clip:cid, i, text:r.old }); TL.refreshCaps(); } catch (e) { fail(e); } }); }
      catch (e) { el.textContent = was; fail(e); }
    };
    f.oninput = () => { f.size = Math.max(3, f.value.length + 1); };
    f.onkeydown = (e) => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); end(true); } if (e.key === 'Escape') { e.preventDefault(); end(false); } };
    f.onblur = () => end(true); f.onclick = (e) => e.stopPropagation();
  }
  function setup() {
    $('tabCaps').onclick = () => open(true); $('tabClips').addEventListener('click', () => open(false)); $('tabTalk').addEventListener('click', () => open(false));
    $('caplist').onclick = (e) => {
      const w = e.target.closest('.cw'); if (w) return edit(w);
      const t = e.target.closest('.ctime'); if (t) TL.seek(+t.dataset.t + 0.01);
    };
    $('caps').addEventListener('click', (e) => { const w = e.target.closest('.cw'); if (!w) return; e.stopPropagation(); edit(w); });   // (the video plays on any other click)
  }
  return { setup, draw, now, open, K };
})();
