/* ห้องทำงานลูกค้า: ร่างอัตโนมัติ · สั่งแบบเดิม · พูดแทนพิมพ์ · ตรวจก่อนส่ง · ความคืบหน้า · ตั้งค่าเพิ่มเติม · แยกคลิป */
(() => {
  const $ = id => document.getElementById(id);
  const F = $('of'); if (!F) return;
  const TB = $('tbox'), KEY = 'ss_draft';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const getC = () => { try { return C } catch (e) { return null } };
  const radio = (n, v) => { const r = F.querySelector(`input[name="${n}"][value="${CSS.escape(v || '')}"]`); if (r) { r.checked = true; return true } return false };
  const val = n => (F.querySelector(`input[name="${n}"]:checked`) || {}).value || '';
  const fire = el => el && el.dispatchEvent(new Event('change', { bubbles: true }));

  /* ---------- 1) ร่างอัตโนมัติ + จำตั้งค่าล่าสุด ---------- */
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY) || '{}') } catch (e) { return {} } };
  const save = () => {
    try {
      localStorage.setItem(KEY, JSON.stringify({ t: TB.value, s: $('ssel').value, sr: ($('srname') || {}).value || '', vs: val('vs'), n: val('n'), v: val('v'), m: val('m'), cn: ($('cnames') || {}).value || '', ts: Date.now() }));
      $('drafted').hidden = !TB.value.trim();
    } catch (e) { }
  };
  let tmr; const later = () => { clearTimeout(tmr); tmr = setTimeout(save, 400) };
  F.addEventListener('input', later); F.addEventListener('change', later);
  const apply = (d, withText) => {
    if (d.s && $('ssel').querySelector(`option[value="${CSS.escape(d.s)}"]`)) { $('ssel').value = d.s; fire($('ssel')) }
    if (d.m != null) radio('m', d.m);
    if (d.v != null) radio('v', d.v);
    if (d.n) radio('n', d.n);
    if (d.vs != null) radio('vs', d.vs);
    if ($('srname') && d.sr != null) { $('srname').value = d.sr; $('srname').dispatchEvent(new Event('input', { bubbles: true })) }
    if ($('cnames') && d.cn != null) $('cnames').value = d.cn;
    if (withText && d.t != null) TB.value = d.t;
    sumMore();
  };
  const d0 = load();
  if (d0.ts && Date.now() - d0.ts < 30 * 864e5) { apply(d0, !TB.value.trim()); $('drafted').hidden = !TB.value.trim() }
  // หลังส่งสำเร็จ ฟอร์มถูกล้าง -> เก็บตั้งค่าเดิมไว้ ล้างแค่ข้อความ
  F.addEventListener('reset', () => { const d = load(); d.t = ''; setTimeout(() => { apply(d, false); TB.value = ''; save() }, 0) });

  /* ---------- 6) ตั้งค่าเพิ่มเติม: สรุปสิ่งที่เลือกไว้ ---------- */
  function lab(name) { const r = F.querySelector(`input[name="${name}"]:checked`); if (!r) return ''; const sp = r.closest('label'); const b = sp && sp.querySelector('b'); return (b ? b.textContent : (sp ? sp.textContent : '')).replace(/\s+/g, ' ').trim() }
  function sumMore() {
    const el = $('moresum'); if (!el) return;
    const vo = { '': 'ตามตัวละคร', m: 'ผู้ชาย', f: 'ผู้หญิง' }[val('v')] || '';
    const lg = (() => { try { return localStorage.getItem('ss_blogo') ? ' · มีโลโก้' : '' } catch (e) { return '' } })();
    el.textContent = `ตัวละคร: ${lab('m') || 'อัตโนมัติ'} · เสียง: ${vo} · ${val('n') === '3' ? 'ชุด 3 คลิป' : '1 คลิป'}${lg}`;
  }
  F.addEventListener('change', sumMore); sumMore();

  /* ---------- 3) พูดแทนพิมพ์ ---------- */
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition, mic = $('mic');
  if (SR && mic) {
    mic.hidden = false; let rec = null, base = '';
    const stop = () => { if (rec) try { rec.stop() } catch (e) { } };
    mic.onclick = () => {
      if (rec) return stop();
      rec = new SR(); rec.lang = 'th-TH'; rec.interimResults = true; rec.continuous = true;
      base = TB.value ? TB.value.replace(/\s*$/, ' ') : '';
      rec.onresult = e => { let t = ''; for (let i = 0; i < e.results.length; i++) t += e.results[i][0].transcript; TB.value = (base + t).slice(0, 600); later() };
      rec.onend = () => { rec = null; mic.setAttribute('aria-pressed', 'false'); mic.textContent = '🎤 พูดแทนพิมพ์' };
      rec.onerror = ev => { if (ev.error === 'not-allowed') { const m = $('omsg'); m.style.color = 'var(--yl)'; m.textContent = '🎤 กรุณาอนุญาตให้ใช้ไมโครโฟนก่อน (แตะรูปกุญแจข้างชื่อเว็บ)' } };
      try { rec.start(); mic.setAttribute('aria-pressed', 'true'); mic.textContent = '⏹️ กำลังฟัง… แตะเพื่อหยุด' } catch (e) { rec = null }
    };
  }

  /* ---------- 4) ตรวจก่อนส่ง ---------- */
  const D = $('cfm'); let ok = false;
  document.addEventListener('submit', e => {
    if (e.target !== F) return;
    if (ok) { ok = false; return }
    const t = TB.value.trim(); if (!t || $('ob').disabled) return;
    e.preventDefault(); e.stopImmediatePropagation();
    const st = $('ssel').selectedOptions[0], sr = ($('srname') || {}).value || '', ep = (($('sreps') || {}).textContent || '').match(/EP\.\d+/);
    const imgs = document.querySelectorAll('#pthumbs img, #pthumbs canvas').length, n = val('n') === '3' ? 3 : 1;
    const rows = [['เรื่อง', t.length > 90 ? t.slice(0, 90) + '…' : t], ['สไตล์', st ? st.textContent : ''],
      ...($('ssel').value === 'series' ? [['ซีรีส์', (sr || '(ยังไม่ได้ตั้งชื่อ)') + (ep ? ' · ' + ep[0] : '')]] : []),
      ['ภาพ', val('vs') === 'footage' ? '🎥 วิดีโอจริง' : '🤖 การ์ตูนหุ่นยนต์'], ['ตัวละคร', lab('m') || 'อัตโนมัติ'],
      ['เสียง', { '': 'ตามตัวละคร', m: 'ผู้ชาย', f: 'ผู้หญิง' }[val('v')]], ['รูปสินค้า', imgs ? imgs + ' รูป' : 'ไม่มี'],
      ['ใช้เครดิต', n + ' เครดิต · เสร็จใน 10–15 นาที']];
    $('cfml').innerHTML = rows.map(([a, b]) => `<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join('');
    if (D.showModal) D.showModal(); else { ok = true; F.requestSubmit() }
  }, true);
  if (D) {
    $('cfmok').onclick = () => { D.close(); ok = true; F.requestSubmit ? F.requestSubmit() : F.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true })) };
    $('cfmno').onclick = () => { D.close(); TB.focus() };
  }

  /* ---------- 5) ความคืบหน้าของงานที่กำลังทำ ---------- */
  const STEP = ['หาไอเดีย', 'ค้นข้อมูล', 'เขียนบท', 'ตรวจภาษา', 'พากย์เสียง', 'หาภาพ/วิดีโอ', 'ตัดต่อ', 'ส่งงาน'];
  window.ssProg = function (x) {
    const L = window.LIVE || {}, me = L.me, k = me ? Math.max(0, Math.min(7, L.stage | 0)) : -1;
    const t0 = (me && L.started) || x.time || Date.now() / 1000, el = Math.max(0, (Date.now() / 1000 - t0) / 60);
    const left = Math.max(1, Math.round(13 - el));
    const bar = STEP.map((_, i) => `<li class="${i < k ? 'd' : i === k ? 'n' : ''}"></li>`).join('');
    return `<ol aria-hidden="true">${bar}</ol><small>${k >= 0 ? `ขั้นที่ ${k + 1}/8 · <b>${STEP[k]}</b>` : '<b>กำลังเริ่มงาน</b>'} · เหลืออีกประมาณ ${left} นาที</small>`;
  };

  /* ---------- 2) สั่งแบบเดิมอีกครั้ง ---------- */
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-again]'); if (!b) return;
    const c = getC(); if (!c) return;
    const n = +b.dataset.again, cl = (c.clips || []).find(x => x.n === n) || {};
    const q = (c.queue || []).find(x => x.clip === n || (cl.fixof && x.clip === cl.fixof)) || {};
    const ser = Object.entries(c.ser || {}).find(([, s]) => (s.eps || []).some(x => x.clip === n || x.clip === cl.fixof));
    apply({ s: q.style || '', m: q.char || '', v: q.voice || '', vs: q.vs || '', sr: ser ? ser[0] : '' }, false);
    TB.value = ser ? '' : (q.topic || '').replace(/\n\n\[ลูกค้าขอแก้ไขคลิปเดิม[\s\S]*$/, '');
    save();
    const m = $('omsg'); m.style.color = 'var(--yl)';
    m.textContent = ser ? `🔁 ตั้งค่าซีรีส์ "${ser[0]}" ให้แล้ว พิมพ์เรื่องของตอนต่อไปแล้วกดส่งได้เลย` : '🔁 ตั้งค่าเหมือนคลิปเดิมให้แล้ว แก้หัวข้อนิดหน่อยแล้วกดส่งได้เลย';
    F.scrollIntoView({ behavior: 'smooth', block: 'start' }); setTimeout(() => TB.focus({ preventScroll: true }), 500);
  });

  /* ---------- 7) แยกคลิปตามซีรีส์ / เดือน ---------- */
  let CF = 'all';
  const MON = mo => { const [y, m] = mo.split('-'); return new Date(+y, +m - 1, 15).toLocaleDateString('th-TH', { month: 'short', year: '2-digit' }) };
  function filt() {
    const c = getC(), box = $('cfilt'); if (!c || !box) return;
    const clips = c.clips || [], ser = c.ser || {}, sn = {};
    Object.entries(ser).forEach(([k, s]) => (s.eps || []).forEach(x => { sn[x.clip] = k }));
    const mons = [...new Set(clips.map(x => new Date((x.time || 0) * 1000).toISOString().slice(0, 7)))].sort().reverse();
    const groups = [['all', `ทั้งหมด (${clips.length})`], ...Object.keys(ser).map(k => ['s:' + k, '📺 ' + k]), ...(mons.length > 1 ? mons.map(m => ['m:' + m, '📅 ' + MON(m)]) : [])];
    box.hidden = clips.length < 4 || groups.length < 3;
    if (!groups.some(g => g[0] === CF)) CF = 'all';
    box.innerHTML = groups.map(([k, l]) => `<button type="button" data-cf="${esc(k)}" aria-pressed="${k === CF}">${esc(l)}</button>`).join('');
    document.querySelectorAll('#clips .clip').forEach(el => {
      const n = +el.dataset.n, show = CF === 'all' || (CF.startsWith('s:') && sn[n] === CF.slice(2)) || (CF.startsWith('m:') && el.dataset.mo === CF.slice(2));
      el.hidden = !show;
    });
  }
  $('cfilt') && $('cfilt').addEventListener('click', e => { const b = e.target.closest('[data-cf]'); if (b) { CF = b.dataset.cf; filt() } });

  // ต่อท้าย render เดิม
  try { const _r = render; render = function () { _r.apply(this, arguments); try { filt(); sumMore() } catch (e) { } } } catch (e) { }
})();
