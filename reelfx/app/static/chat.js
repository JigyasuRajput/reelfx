/* The chat of the new editor (editor.html loads it and calls CHAT).
   You type what you want; the server answers with a message, and often a plan. A plan holds a whole timeline that is ready to use:
   "Make it" puts it on the timeline as one step you can undo. A small change to what is there goes on by itself, also as one step. */
const CHAT = (() => {
  const C = { eid:null, ms:[], busy:null, on:false, ai:null, name:'', wait:null, cc:null, seq:0 };
  const IDEAS = ['Make a 30 second reel with a strong hook', 'Cut the boring parts, keep my order', 'Put my silent clips over the lines they fit'];
  const clipOf = (id) => S.edit.clips.find(c => c.id === id), k = (n) => n < 1000 ? n : (n / 1000).toFixed(1) + 'k';

  /* ---------- talking to the server */
  function took(c) { C.ms = c.messages; C.busy = c.busy; draw(); if (c.busy) later(); }
  function later() { clearTimeout(C.pt); C.pt = setTimeout(look, 700); }
  async function look() {
    const eid = C.eid; let c; try { c = await api('/api/edit/chat?id=' + eid); } catch (e) { if (C.busy) later(); return; }
    if (eid !== C.eid) return; const was = C.busy; if (was && !c.busy) { try { const e = await api('/api/edit?id=' + eid); if (eid === C.eid) show(e); } catch (e) {} }        // (clips may have new names)
    if (eid !== C.eid) return; took(c); if (was && !c.busy) { landed(); const l = $('chat'), m = l.lastElementChild; if (m && m.querySelector('.prows')) l.scrollTop += m.getBoundingClientRect().top - l.getBoundingClientRect().top - 8; }
  }
  function landed() {                                          // an answer to what was asked on this page
    const m = C.ms[C.ms.length - 1], w = C.wait; C.wait = null; if (m && m.bad) settings(); if (!m || !m.plan || !m.small || m.state !== 'open' || w === null) return;
    if (w === JSON.stringify(TL.T.tl)) make(m); else toast('You changed the timeline while it was working. Press “Make this change” to use its version.');
  }
  async function send(text) {
    text = text.trim(); if (!text || C.busy || !S.edit) return; if (S.up.length) return toast('Your clips are still being added.');
    const was = C.ms; TL.pause(); C.wait = JSON.stringify(TL.T.tl); C.ms = [...C.ms, { id:'new', who:'you', text }]; C.busy = { step:'Reading your clips', secs:0 }; $('say').value = ''; grow(); open(true); draw(true);
    try { took(await api('/api/edit/ask', { id:C.eid, text, timeline:TL.T.tl })); }
    catch (e) { C.ms = was; C.busy = null; C.wait = null; $('say').value = text; grow(); draw(); fail(e); settings(); }
  }
  async function stop() { C.wait = null; try { took(await api('/api/edit/stop', { id:C.eid })); } catch (e) { fail(e); } }
  async function rough() { open(true); try { took(await api('/api/edit/rough', { id:C.eid })); draw(true); } catch (e) { fail(e); } }
  async function state(m, s) { m.state = s; draw(); try { await api('/api/edit/plan', { id:C.eid, message:m.id, state:s }); } catch (e) { fail(e); } }
  function make(m) {
    if (!TL.set(m.plan.timeline)) return toast('The clips of this plan are not in the edit any more.'); state(m, 'made');
    toast(m.small ? 'Changed. Your video is ' + m.plan.secs + ' s now' : 'On your timeline', 'Undo', () => { TL.undo(); state(m, m.small ? 'no' : 'open'); });
  }

  /* ---------- drawing it */
  function thumb(cid, t) {
    const c = clipOf(cid); if (!c) return '<i class="th"></i>'; const r = c.w / c.h, n = c.film; if (!n) return `<i class="th"><b style="inset:0;background:url(${file(c, 'poster.jpg')}) center/cover"></b></i>`;
    const i = Math.min(n - 1, Math.floor(t / c.dur * n)), rows = Math.ceil(n / 10), size = r < 1 ? `width:100%;aspect-ratio:${r}` : `height:100%;aspect-ratio:${r}`;
    return `<i class="th"><b style="${size};background:url(${file(c, 'film.jpg')}) ${i % 10 / 9 * 100}% ${rows > 1 ? Math.floor(i / 10) / (rows - 1) * 100 : 0}%/1000% ${rows * 100}%"></b></i>`;
  }
  function plan(m) {
    const p = m.plan, go = m.state === 'open', old = m.state === 'old' || m.state === 'no';
    const end = m.state === 'made' ? '<span class="done">✓ On your timeline</span><button class="btn quiet" data-do="make">Use it again</button>'
      : go ? `<button class="btn main" data-do="make">${m.small ? 'Make this change' : 'Make it'}</button><button class="btn quiet" data-do="no">No thanks</button>` : `<button class="btn quiet" data-do="make">Use this one</button>`;
    if (m.small) return `<div class="plan small"><div class="pend"><span class="len">${p.was} s → ${p.secs} s</span>${m.state === 'no' ? '<span class="done off">Not used</span>' : ''}${end}</div></div>`;
    const over = (i) => p.over.filter(o => o.row === i).map(o => `<button class="prow ov" data-see="${o.clip}|${o.t}|${o.secs}">${thumb(o.clip, o.t)}<span><small>Over it · ${o.secs} s</small>${esc(o.text)}</span></button>`).join('');
    return `<div class="plan${old ? ' old' : ''}"><div class="phead"><b>${esc(p.title)}</b><span class="len">${p.secs} s${p.shape ? ' · ' + p.shape : ''}</span></div>
      ${old ? '' : `<div class="prows">${p.rows.map((r, i) => `<button class="prow" data-see="${r.clip}|${r.t}|${r.secs}">${thumb(r.clip, r.t)}<span><small>${r.name ? `<em>${esc(r.name)}</em> · ` : ''}${r.secs} s</small>${r.said ? '“' + esc(r.text) + '”' : esc(r.text)}</span></button>${over(i)}`).join('')}</div>${p.left ? `<p class="left"><b>Left out:</b> ${esc(p.left)}</p>` : ''}`}
      <div class="pend">${end}</div></div>`;
  }
  function draw(down) {
    if (!S.edit) return; const l = $('chat'), low = down || l.scrollHeight - l.scrollTop - l.clientHeight < 60, off = !C.ai;
    const key = JSON.stringify([C.ms, C.busy && C.busy.step, C.busy && C.busy.steps, off, C.cc, S.edit.clips.map(c => [c.id, c.film, !!c.poster])]);
    if (key !== C.key) { C.key = key;
      const first = C.ms.length ? '' : `<div class="hello"><h3>${off ? 'Tell an AI what to make' : 'What should we make?'}</h3><p>${off ? 'Connect your Claude and type what you want. It reads what is said in your clips, shows you a plan, and makes the edit on your timeline.' : 'You see a plan before anything changes. Every edit can be undone.'}</p>
        ${off ? '' : `<div class="ideas">${IDEAS.map(t => `<button class="btn" data-idea="${esc(t)}">${esc(t)}</button>`).join('')}</div>`}<button class="btn quiet" data-rough>First cut without AI</button></div>`;
      l.innerHTML = first + C.ms.map((m, i) => `<div class="msg ${m.who}${m.bad ? ' bad' : ''}" data-i="${i}"><p>${esc(m.text)}</p>${m.steps ? `<details class="steps"><summary>How I made it · ${m.steps.length} steps</summary>${steps(m.steps)}</details>` : ''}${m.plan ? plan(m) : ''}${m.tokens ? `<small class="tok" title="What this answer used of your AI plan">${k(m.tokens)} tokens</small>` : ''}</div>`).join('')
        + (C.busy ? `<div class="msg ai work">${C.busy.steps && C.busy.steps.length ? steps(C.busy.steps) : ''}<p>${esc(C.busy.step)}…</p><div class="busy any"><i></i></div></div>` : '');
      l.querySelectorAll('[data-idea]').forEach(b => b.onclick = () => { $('say').value = b.dataset.idea; grow(); $('say').focus(); });
      l.querySelectorAll('[data-rough]').forEach(b => b.onclick = rough);
      l.querySelectorAll('[data-do]').forEach(b => b.onclick = () => { const m = C.ms[b.closest('.msg').dataset.i]; b.dataset.do === 'make' ? make(m) : state(m, 'no'); });
      l.querySelectorAll('[data-see]').forEach(b => b.onclick = () => see(...b.dataset.see.split('|')));
      if (low) l.scrollTop = 1e7;
    }
    $('talk').hidden = off; $('join').hidden = !off; if (off) joinBox(); $('go').textContent = C.busy ? 'Stop' : 'Send'; $('go').classList.toggle('main', !C.busy);
    $('tabTalk').innerHTML = 'Chat' + (!C.on && C.busy ? ' <i class="dot"></i>' : '');
  }
  const steps = (l) => `<ol class="steps">${l.map(t => `<li>${esc(t)}</li>`).join('')}</ol>`;      // what it did, in order: it shows its work
  function see(cid, t, secs) {                                 // play that moment in the clip, before anything is made
    const c = clipOf(cid); if (!c) return toast('That clip is not in the edit any more.'); S.sel = cid; TL.mode('clip'); window.draw(); const v = document.getElementById('vid'); if (!v) return;
    v.currentTime = +t; S.stop = +t + +secs; v.play().catch(() => {});
  }
  function grow() { const t = $('say'); t.style.height = 'auto'; t.style.height = Math.min(150, t.scrollHeight + 2) + 'px'; }
  function open(on) { C.on = on; $('grid').hidden = on; $('chat').hidden = !on; $('tabClips').setAttribute('aria-pressed', !on); $('tabTalk').setAttribute('aria-pressed', on); draw(on); if (on) $('chat').scrollTop = 1e7; }

  /* ---------- connecting an AI */
  async function settings() {
    try { const s = await api('/api/settings'), p = s.providers.find(x => x.id === s.provider); C.ai = p ? p.id : null; C.name = p ? (/^Claude/.test(p.name) ? 'Claude' : p.name) : ''; } catch (e) { return; }
    $('say').placeholder = `Tell ${C.name || 'the AI'} what to make`; draw();
  }
  async function join(action) { try { C.cc = await api('/api/claude-connect', { action, code:$('jcode') ? $('jcode').value : undefined }); draw(); if (action === 'cancel') C.cc = null; else follow(); } catch (e) { fail(e); } draw(); }
  async function follow() {
    clearTimeout(C.ct); try { C.cc = await api('/api/claude-connect'); } catch (e) {} const s = C.cc && C.cc.step;
    if (s === 'done') { C.cc = null; await settings(); open(true); $('say').focus(); return; } draw(); if (s === 'installing' || s === 'login') C.ct = setTimeout(follow, 1200);
  }
  function joinBox() {
    const c = C.cc || {}, key = [c.step, c.url, c.error].join('|'); if (key === C.jkey) return; C.jkey = key;
    $('join').innerHTML = c.step === 'installing' ? '<p>Installing Claude Code. This takes a minute…</p><button class="btn quiet" data-j="cancel">Stop</button>'
      : c.step === 'login' ? `<p>Log in on the page that opened in your browser.${c.url ? ` No page? <a href="${esc(c.url)}" target="_blank" rel="noopener">Open it here</a>. If it shows a code, paste it:` : ''}</p>${c.url ? '<input type="text" id="jcode" aria-label="Code from the login page" autocomplete="off"><button class="btn" data-j="code">Send code</button>' : ''}<button class="btn quiet" data-j="cancel">Stop</button>`
      : `${c.error ? `<p class="bad">${esc(c.error)}</p>` : ''}<button class="btn main" data-j="start">Connect Claude</button><a class="btn quiet" href="/">Another AI</a>`;
    $('join').querySelectorAll('[data-j]').forEach(b => b.onclick = () => join(b.dataset.j));
  }

  function setup() {
    $('tabClips').onclick = () => open(false); $('tabTalk').onclick = () => open(true); $('say').oninput = grow;
    $('say').onkeydown = (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!C.busy) send($('say').value); } };
    $('talk').onsubmit = (e) => { e.preventDefault(); C.busy ? stop() : send($('say').value); };
    settings(); addEventListener('focus', () => { if (!C.ai) settings(); });
  }
  function load(e) { if (C.eid === e.id) return draw(); C.eid = e.id; C.ms = []; C.busy = null; C.wait = null; C.key = ''; draw(); api('/api/edit/chat?id=' + e.id).then(c => { if (C.eid === e.id && !C.busy) { took(c); if (c.messages.length || c.busy) open(true); } }).catch(fail); }
  return { C, setup, load, open, send };
})();
