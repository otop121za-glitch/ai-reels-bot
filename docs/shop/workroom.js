/* ห้องทำงานลูกค้า: ร่างอัตโนมัติ · สั่งแบบเดิม · พูดแทนพิมพ์ · ตรวจก่อนส่ง · ความคืบหน้า · ตั้งค่าเพิ่มเติม · แยกคลิป */
(() => {
  const $ = id => document.getElementById(id);
  const F = $('of'); if (!F) return;
  const TB = $('tbox'), KEY = 'ss_draft';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const getC = () => { try { return C } catch (e) { return null } };
  const radio = (n, v) => { const r = F.querySelector(`input[name="${n}"][value="${CSS.escape(v || '')}"]`); if (r) { r.checked = true; return true } if (n === 'm' && v && window.ssPickChar) return ssPickChar(v); return false };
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
    const SELL = ['basket', 'minimal', 'mirror', 'review', 'promo', 'kin', 'reno'], w = $('cfmw');
    if (w) {
      w.hidden = !(SELL.includes($('ssel').value) && !imgs);
      w.innerHTML = '⚠️ <b>ยังไม่ได้แนบรูปสินค้า</b> หุ่นยนต์จะหาภาพใกล้เคียงให้ ซึ่งอาจไม่ตรงสินค้าของคุณ แนบรูปจริง 2–3 รูป ภาพจะตรงกว่ามาก<br><button type="button" id="cfmimg">📷 แนบรูปก่อน</button>';
      const bi = $('cfmimg'); if (bi) bi.onclick = () => { D.close(); const pc = $('pcam'), pg = $('pimg'); (pg || pc).click() };
    }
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

/* ชุดสะดวก: ข้อมูลร้าน + 1 แตะ · เทศกาล · ถ่ายรูป · บันทึก/แชร์ · ค้นหาคลิป · เครดิตใกล้หมดอายุ · ตัวหนังสือใหญ่ */
(() => {
  const $ = id => document.getElementById(id);
  const F = $('of'); if (!F) return;
  const TB = $('tbox'), ls = { get: k => { try { return localStorage.getItem(k) } catch (e) { return null } }, set: (k, v) => { try { localStorage.setItem(k, v) } catch (e) { } } };
  const msg = (t, c) => { const m = $('omsg'); if (m) { m.style.color = c || 'var(--yl)'; m.textContent = t } };
  const setStyle = k => { const s = $('ssel'); if (s && s.querySelector(`option[value="${k}"]`)) { s.value = k; s.dispatchEvent(new Event('change', { bubbles: true })) } };

  /* ตัวหนังสือใหญ่ */
  const bt = $('bigt'), big = on => { document.documentElement.classList.toggle('big', on); if (bt) { bt.setAttribute('aria-pressed', on); bt.textContent = on ? '🔡 ตัวหนังสือปกติ' : '🔠 ตัวหนังสือใหญ่' } ls.set('ss_big', on ? '1' : '') };
  big(ls.get('ss_big') === '1'); if (bt) bt.onclick = () => big(!document.documentElement.classList.contains('big'));

  /* ข้อมูลร้าน + รายการสินค้า + ทำคลิป 1 แตะ (แตะแล้วเลือกสินค้า) */
  const FLD = ['name', 'hl', 'ct'];
  const shop = () => { let S = {}; try { S = JSON.parse(ls.get('ss_shop') || '{}') } catch (e) { }
    if (!Array.isArray(S.items)) S.items = S.prod ? [{ p: S.prod, price: S.price || '' }] : [];  // ข้อมูลรุ่นเก่า (สินค้าเดียว)
    S.items = S.items.filter(x => x && x.p); let ch = false; S.items.forEach(x => { if (!x.id) { x.id = 'i' + Math.random().toString(36).slice(2, 9); ch = true } }); if (ch) ls.set('ss_shop', JSON.stringify(S)); return S };
  const ANG = ['แนะนำ{p} สินค้าขายดีของร้าน บอกจุดเด่นให้ชัดใน 3 วินาทีแรก', '3 เหตุผลที่ลูกค้ากลับมาซื้อ{p}ซ้ำ', 'เบื้องหลังกว่าจะเป็น{p} ใส่ใจทุกขั้นตอน',
    'รีวิวแบบจริงใจ {p} คุ้มไหมกับราคานี้', 'โปรวันนี้ห้ามพลาด {p} สั่งเลยก่อนหมด', 'วิธีใช้หรือกิน{p}ให้ได้ประโยชน์ที่สุด', 'ลูกค้าถามบ่อย 3 ข้อเกี่ยวกับ{p}',
    'ซื้อ{p}เป็นของฝากหรือของขวัญ ทำไมถึงเหมาะ', 'เทียบก่อนและหลังใช้{p}', 'เรื่องเล่าของร้าน ทำไมเราตั้งใจทำ{p}'];
  const doy = () => Math.floor((Date.now() + 7 * 3600e3) / 864e5);
  const escH = t => String(t || '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const newId = () => Math.random().toString(36).slice(2, 10);
  const itemRow = (x = {}) => { const id = x.id || newId(); return `<div class="spi" data-id="${id}"><input class="sp_p" maxlength="60" placeholder="ชื่อสินค้า เช่น ขนมเปี๊ยะไส้ทะลัก" value="${escH(x.p)}" aria-label="ชื่อสินค้า"><input class="sp_r" maxlength="50" placeholder="ราคา / โปร" value="${escH(x.price)}" aria-label="ราคาหรือโปร"><button type="button" class="sp_c" data-n="0" aria-label="แนบรูปสินค้านี้">📷</button><button type="button" class="sp_x" aria-label="ลบสินค้านี้">×</button></div>` };
  /* คลังรูปสินค้า: เก็บรูปของแต่ละสินค้าไว้ในเครื่อง (IndexedDB) แนบครั้งเดียวใช้ได้ทุกครั้ง */
  const DB = (() => { let p; const op = () => p || (p = new Promise((ok, no) => { const r = indexedDB.open('ss_shop', 1); r.onupgradeneeded = () => r.result.createObjectStore('pics'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error) }));
    const tx = async (m, f) => { const db = await op(); return new Promise((ok, no) => { const t = db.transaction('pics', m), st = t.objectStore('pics'), q = f(st); t.oncomplete = () => ok(q && q.result); t.onerror = () => no(t.error) }) };
    return { get: id => tx('readonly', s => s.get(id)).then(x => x || []).catch(() => []), put: (id, v) => tx('readwrite', s => s.put(v, id)).catch(() => {}), del: id => tx('readwrite', s => s.delete(id)).catch(() => {}) } })();
  const shrinkPic = async f => { const im = await createImageBitmap(f), k = Math.min(1, 1280 / Math.max(im.width, im.height)), c = document.createElement('canvas'); c.width = Math.round(im.width * k); c.height = Math.round(im.height * k); c.getContext('2d').drawImage(im, 0, 0, c.width, c.height); return await new Promise(r => c.toBlob(r, 'image/jpeg', .82)) };
  const camLabel = async row => { const b = row.querySelector('.sp_c'), n = (await DB.get(row.dataset.id)).length; b.dataset.n = n; b.textContent = n ? `📷 ${n}` : '📷'; b.setAttribute('aria-label', n ? `รูปสินค้านี้ ${n} รูป แตะเพื่อเปลี่ยน` : 'แนบรูปสินค้านี้') };
  let camRow = null;
  function paint() {
    const S = shop(), ok = S.name && S.items.length, b = $('onetap');
    FLD.forEach(k => { const el = $('sp_' + k); if (el && document.activeElement !== el) el.value = S[k] || '' });
    const box = $('sp_items'); if (box && !box.contains(document.activeElement)) { box.innerHTML = (S.items.length ? S.items : [{}]).map(itemRow).join(''); box.querySelectorAll('.spi').forEach(camLabel) }
    if (b) { b.disabled = !ok; $('onesub').textContent = ok ? `แตะแล้วเลือกสินค้า (${S.items.length} รายการ)` : 'กรอกชื่อร้านและสินค้าก่อน (แตะ ✏️ ข้อมูลร้าน)' }
    $('shopsum').textContent = ok ? `🏪 ${S.name} · สินค้า ${S.items.length} รายการ` : 'กรอกข้อมูลร้านครั้งเดียว ครั้งต่อไปกดปุ่มเดียว หุ่นยนต์คิดมุมใหม่ให้ทุกวัน';
    if (!ok && $('shopf').hidden && !ls.get('ss_shop_seen')) { $('shopf').hidden = false; $('shopedit').setAttribute('aria-expanded', 'true') }
  }
  $('spadd').onclick = () => { const box = $('sp_items'); if (box.children.length >= 20) return; box.insertAdjacentHTML('beforeend', itemRow()); box.lastElementChild.querySelector('input').focus() };
  $('sp_items').addEventListener('click', e => { const c = e.target.closest('.sp_c'); if (!c) return; camRow = c.closest('.spi'); $('sp_file').click() });
  $('sp_file').addEventListener('change', async e => { const fs = [...e.target.files].slice(0, 10); e.target.value = ''; if (!fs.length || !camRow) return; const b = camRow.querySelector('.sp_c'); b.textContent = '⏳';
    const bl = (await Promise.all(fs.map(f => shrinkPic(f).catch(() => null)))).filter(Boolean); await DB.put(camRow.dataset.id, bl); camLabel(camRow);
    $('shopsum').textContent = `📷 เก็บรูป ${bl.length} รูปไว้กับ "${camRow.querySelector('.sp_p').value || 'สินค้านี้'}" แล้ว · อย่าลืมกดบันทึกข้อมูลร้าน` });
  $('sp_items').addEventListener('click', e => { const x = e.target.closest('.sp_x'); if (!x) return; const box = $('sp_items'); DB.del(x.parentElement.dataset.id); x.parentElement.remove(); if (!box.children.length) box.insertAdjacentHTML('beforeend', itemRow()) });
  $('shopedit').onclick = () => { const f = $('shopf'), o = f.hidden; f.hidden = !o; $('shopedit').setAttribute('aria-expanded', o); $('onelist').hidden = true; if (o) $('sp_name').focus() };
  $('spsave').onclick = () => {
    const S = {}; FLD.forEach(k => { S[k] = ($('sp_' + k).value || '').trim() });
    S.items = [...document.querySelectorAll('#sp_items .spi')].map(r => ({ id: r.dataset.id, p: r.querySelector('.sp_p').value.trim(), price: r.querySelector('.sp_r').value.trim() })).filter(x => x.p).slice(0, 20);
    ls.set('ss_shop', JSON.stringify(S)); ls.set('ss_shop_seen', '1');
    const bn = $('bname'); if (bn && !bn.value.trim() && S.name) { bn.value = (S.name + (S.ct ? ' · ' + S.ct : '')).slice(0, 60); bn.dispatchEvent(new Event('input', { bubbles: true })) }
    if (!S.name || !S.items.length) { $('shopsum').textContent = '⚠️ ใส่อย่างน้อย ชื่อร้าน และสินค้า 1 รายการ'; return }
    $('shopf').hidden = true; $('shopedit').setAttribute('aria-expanded', 'false'); paint(); $('onetap').focus();
  };
  function make(S, it) {
    const all = !it, p = all ? S.items.map(x => x.p).join(', ') : it.p, ang = all ? `แนะนำร้าน${S.name} และสินค้าขายดี ${p}` : ANG[(doy() + S.items.indexOf(it)) % ANG.length].replace('{p}', it.p);
    TB.value = `ร้าน${S.name}: ${ang}\nสินค้า: ${all ? S.items.map(x => x.p + (x.price ? ` (${x.price})` : '')).join(', ') : it.p}`
      + (!all && it.price ? `\nราคา/โปร: ${it.price}` : '') + (S.hl ? `\nจุดเด่น: ${S.hl}` : '') + (S.ct ? `\nสั่งซื้อ/ที่ตั้ง: ${S.ct}` : '');
    let st = 'promo'; try { const k = ls.get('ss_biz'), I = window.SS_IDEAS || []; const x = I.find(y => y.k === k); if (x && x.s) st = x.s } catch (e) { }
    setStyle(st); TB.dispatchEvent(new Event('input', { bubbles: true })); $('onelist').hidden = true;
    F.scrollIntoView({ behavior: 'smooth', block: 'start' });
    (async () => {  // ใส่รูปจากคลังรูปสินค้าให้เอง
      try { if (window.PIMG) { const ids = (all ? S.items : [it]).map(x => x.id).filter(Boolean), per = all ? Math.max(1, Math.floor(10 / Math.max(1, ids.length))) : 10;
        const pics = (await Promise.all(ids.map(id => DB.get(id)))).flatMap(a => a.slice(0, per)).slice(0, 10);
        if (pics.length) { PIMG.clear(); PIMG.add(pics) } } } catch (e) { }
      if (F.requestSubmit) F.requestSubmit(); // เปิดหน้าต่างตรวจก่อนส่ง
    })();
  }
  $('onetap').onclick = () => {
    const S = shop(); if (!S.name || !S.items.length) return; const L = $('onelist');
    if (!L.hidden) { L.hidden = true; return }
    $('oneitems').innerHTML = S.items.map((x, i) => `<button type="button" data-i="${i}">🛍️ ${escH(x.p)}<small>${x.price ? escH(x.price) + ' · ' : ''}<span data-pc="${escH(x.id || '')}"></span></small></button>`).join('')
      + (S.items.length > 1 ? '<button type="button" class="all" data-i="all">🏪 แนะนำทั้งร้าน (รวมทุกสินค้า)</button>' : '');
    L.hidden = false; L.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    L.querySelectorAll('[data-pc]').forEach(async el => { const n = el.dataset.pc ? (await DB.get(el.dataset.pc)).length : 0; el.textContent = n ? `📷 ${n} รูป` : '📷 ยังไม่มีรูป' });
  };
  $('oneitems').onclick = e => { const b = e.target.closest('[data-i]'); if (!b) return; const S = shop(); make(S, b.dataset.i === 'all' ? null : S.items[+b.dataset.i]) };
  paint();

  /* เทศกาล: โชว์ที่กำลังจะมาใน 70 วัน */
  const FE = [['newyear', '🎆 ปีใหม่', 1, 1, 'โปรต้อนรับปีใหม่ ส่งท้ายปีเก่า ของขวัญปีใหม่จากร้าน{n} {p}'], ['xmas', '🎄 คริสต์มาส', 12, 25, 'คริสต์มาสนี้ให้{p}จากร้าน{n}เป็นของขวัญ โปรพิเศษ'],
    ['dad', '💛 วันพ่อ', 12, 5, 'วันพ่อนี้ ตอบแทนพ่อด้วย{p}จากร้าน{n}'], ['d1212', '🛒 12.12', 12, 12, 'ลดแรง 12.12 ร้าน{n} {p} เฉพาะวันนี้'],
    ['cny', '🧧 ตรุษจีน', 2, 6, 'ตรุษจีนเฮงๆ ร้าน{n} {p} ของไหว้ ของฝาก เสริมมงคล'], ['val', '💘 วาเลนไทน์', 2, 14, 'วาเลนไทน์นี้มอบ{p}จากร้าน{n}ให้คนพิเศษ'],
    ['d33', '🛒 3.3', 3, 3, 'โปร 3.3 ร้าน{n} {p}'], ['songkran', '💦 สงกรานต์', 4, 13, 'สงกรานต์คลายร้อน ร้าน{n} {p} โปรหยุดยาว'], ['school', '🎒 เปิดเทอม', 5, 10, 'เปิดเทอมนี้ ร้าน{n} {p} ช่วยประหยัด'],
    ['mom', '💙 วันแม่', 8, 12, 'วันแม่นี้ ให้{p}จากร้าน{n}แทนคำขอบคุณ'], ['d99', '🛒 9.9', 9, 9, 'โปร 9.9 ร้าน{n} {p}'], ['d1010', '🛒 10.10', 10, 10, 'โปร 10.10 ร้าน{n} {p}'],
    ['loy', '🏮 ลอยกระทง', 11, 14, 'คืนลอยกระทง ร้าน{n} {p}'], ['d1111', '🛒 11.11', 11, 11, 'ลดจัดหนัก 11.11 ร้าน{n} {p}']];
  (() => {
    const row = $('festrow'), box = $('fest'); if (!row) return;
    const now = new Date(Date.now() + 7 * 3600e3), today = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
    const up = FE.map(f => { let y = now.getUTCFullYear(), t = Date.UTC(y, f[2] - 1, f[3]); if (t < today) t = Date.UTC(y + 1, f[2] - 1, f[3]); return [...f, Math.round((t - today) / 864e5)] })
      .filter(f => f[5] <= 70).sort((a, b) => a[5] - b[5]).slice(0, 5);
    if (!up.length) return; box.hidden = false;
    row.innerHTML = up.map(f => `<button type="button" data-fe="${f[0]}">${f[1]} <small>${f[5] ? 'อีก ' + f[5] + ' วัน' : 'วันนี้!'}</small></button>`).join('');
    row.onclick = e => {
      const b = e.target.closest('[data-fe]'); if (!b) return; const f = FE.find(x => x[0] === b.dataset.fe), S = shop();
      const it = S.items[0] || {}; TB.value = f[4].replace('{n}', S.name || '[ชื่อร้าน]').replace('{p}', it.p || '[สินค้า]') + (it.price ? `\nราคา/โปร: ${it.price}` : '\nราคา/โปร: [ราคา]') + (S.ct ? `\nสั่งซื้อ: ${S.ct}` : '');
      setStyle('promo'); TB.dispatchEvent(new Event('input', { bubbles: true })); TB.focus();
      msg(S.name ? `${f[1]} ใส่ข้อมูลร้านให้แล้ว ตรวจแล้วกดส่งได้เลย` : `${f[1]} แก้คำในวงเล็บ [ ] เป็นของร้านคุณ แล้วกดส่ง`);
    };
  })();

  /* ถ่ายรูปจากกล้อง -> ส่งต่อให้ช่องรูปสินค้าเดิม */
  const cam = $('pcam'), pim = $('pimg');
  if (cam && pim) cam.addEventListener('change', () => {
    if (!cam.files.length) return;
    try { const dt = new DataTransfer(); [...cam.files].forEach(f => dt.items.add(f)); pim.files = dt.files; pim.dispatchEvent(new Event('change', { bubbles: true })) } catch (e) { }
    cam.value = '';
  });

  /* บันทึก / แชร์คลิป */
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-save]'); if (!b) return;
    let C0 = null; try { C0 = C } catch (x) { }
    const c = ((C0 && C0.clips) || []).find(x => x.n === +b.dataset.save); if (!c || !c.full) return;
    const name = ((c.title || 'clip').replace(/[\\/:*?"<>|]+/g, '').slice(0, 40) || 'clip') + '.mp4', old = b.textContent;
    b.disabled = true; b.textContent = '⏳ กำลังเตรียมคลิป…';
    try {
      const r = await fetch(c.full); if (!r.ok) throw 0; const blob = await r.blob();
      const file = new File([blob], name, { type: 'video/mp4' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) { await navigator.share({ files: [file], title: c.title || '' }) }
      else { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove() }, 4000) }
    } catch (err) {
      if (!(err && err.name === 'AbortError')) { const a = document.createElement('a'); a.href = c.full; a.download = name; a.rel = 'noopener'; document.body.appendChild(a); a.click(); a.remove() }
    } finally { b.disabled = false; b.textContent = old }
  });

  /* ค้นหาคลิป */
  const cs = $('csearch');
  const srch = () => {
    if (!cs) return; const q = cs.value.trim().toLowerCase();
    document.querySelectorAll('#clips .clip').forEach(el => {
      const h = (el.querySelector('h3') || {}).textContent || '';
      if (q) el.hidden = !h.toLowerCase().includes(q); else if (el.dataset.qh) el.hidden = false;
      el.dataset.qh = q ? '1' : '';
    });
  };
  if (cs) cs.addEventListener('input', () => { if (!cs.value.trim()) { const f = document.querySelector('#cfilt [aria-pressed=true]'); if (f) f.click(); else srch() } else srch() });

  /* หลัง render: เครดิตใกล้หมดอายุ · ช่องค้นหา */
  const after = () => {
    let C0 = null; try { C0 = C } catch (x) { } if (!C0) return;
    const w = $('expw'), d = Math.ceil(((C0.expires || 0) * 1000 - Date.now()) / 864e5), cr = C0.credits || 0;
    if (w) { w.hidden = !(cr > 0 && d > 0 && d <= 7); if (!w.hidden) w.textContent = `⏰ เครดิต ${cr} เครดิต จะหมดอายุในอีก ${d} วัน ใช้ให้คุ้มก่อนหมดนะครับ` }
    if (cs) { cs.hidden = (C0.clips || []).length < 4; if (cs.value.trim()) srch() }
  };
  try { const _r = render; render = function () { _r.apply(this, arguments); try { after() } catch (e) { } } } catch (e) { }
})();
