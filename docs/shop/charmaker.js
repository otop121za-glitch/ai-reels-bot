/* สร้างตัวละครหุ่นยนต์จากข้อความ: ลูกค้าพิมพ์ลักษณะ -> ได้สี/เครื่องประดับ/เพศเสียง -> พรีวิวขยับได้
   รหัสตัวละคร (spec) = "c:<สีหลัก>:<สีรอง>:<เครื่องประดับ+...>:<m|f>"  เช่น c:9b5cff:ffd400:crown+glasses:f
   ใช้ร่วมกับ bot/editor.py (_mascot_src) ซึ่งย้อมสีแบบเดียวกันตอนทำคลิปจริง */
window.CharMaker = (() => {
  const BASE = '../../assets/cast/';
  const COLORS = [
    [/ม่วง|purple|violet|ลาเวนเดอร์/i, '9b5cff', 'ม่วง'], [/ชมพู|pink|โอรส/i, 'ff6fb5', 'ชมพู'], [/แดง|red|เลือดหมู/i, 'ff3b3b', 'แดง'],
    [/ส้ม|orange/i, 'ff8a1f', 'ส้ม'], [/เหลือง|yellow/i, 'ffd400', 'เหลือง'], [/มิ้น|mint|เทอร์ค/i, '2fe0b5', 'มิ้นต์'],
    [/เขียว|green|ใบไม้|ใบเตย/i, '2fc95a', 'เขียว'], [/น้ำเงิน|กรมท่า|navy|blue/i, '3b5bff', 'น้ำเงิน'], [/ฟ้า|sky|cyan/i, '3fc3ff', 'ฟ้า'],
    [/น้ำตาล|brown|ช็อก|กาแฟ|โกโก้/i, 'a0673a', 'น้ำตาล'], [/ครีม|cream|เบจ|นม/i, 'e8c99a', 'ครีม'], [/ทอง|gold/i, 'gold', 'ทอง'],
    [/ดำ|black|มืด/i, 'dark', 'ดำ'], [/ขาว|white|เงิน|silver/i, 'white', 'ขาว']];
  const ACCS = [
    ['chef', /เชฟ|พ่อครัว|แม่ครัว|chef|ทำอาหาร|ทำขนม/i, 'หมวกเชฟ'], ['crown', /มงกุ|ราชา|ราชินี|เจ้าหญิง|เจ้าชาย|king|queen|crown|คิง/i, 'มงกุฎ'],
    ['tophat', /ทรงสูง|มายากล|สุภาพบุรุษ|top ?hat|ผู้ดี|นักมายา/i, 'หมวกทรงสูง'], ['explorer', /นักสำรวจ|คาวบอย|ปีกกว้าง|ซาฟารี|explorer|ชาวสวน|ชาวนา|นักเดินทาง/i, 'หมวกนักสำรวจ'],
    ['helmet', /ทหาร|กันน็อค|นักรบ|helmet|วิศวกร|ช่าง/i, 'หมวกเหล็ก'], ['cap', /แก๊ป|แคป|cap|เบสบอล|สปอร์ต|นักกีฬา/i, 'หมวกแก๊ป'],
    ['bow', /โบว์|bow|ริบบิ้น/i, 'โบว์'], ['glasses', /แว่น|glasses|นักวิทย|ครู|ด็อกเตอร์|ดร\.|หมอ|นักวิชาการ/i, 'แว่นตา']];
  const HATS = ['chef', 'crown', 'tophat', 'explorer', 'helmet', 'cap'];
  const FEM = /ผู้หญิง|หญิง|สาว|เจ้าหญิง|ราชินี|แม่|คุณนาย|ค่ะ|นางฟ้า|girl|female|woman|queen|princess/i;
  const MALE = /ผู้ชาย|หนุ่ม|เจ้าชาย|ราชา|พ่อ|ลุง|ปู่|ตา |boy|male|man|king|prince/i;
  const EX = ['หุ่นยนต์สีม่วง ใส่มงกุฎ ผู้หญิง ชื่อม่วงมณี', 'เชฟหุ่นยนต์สีส้ม ตาสีเหลือง ผู้ชาย', 'สีฟ้า ใส่แว่น เป็นครูใจดี ผู้หญิง',
    'สีดำ ตาแดง หมวกทรงสูง นักมายากล', 'สีมิ้นต์ ใส่หมวกแก๊ป หนุ่มสายสปอร์ต', 'สีชมพู ติดโบว์ ใส่แว่น สาวน่ารัก'];
  const hexRgb = h => [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];

  function parse(txt) {
    const t = String(txt || ''), found = [];
    for (const [re, hex, nm] of COLORS) { const m = t.match(re); if (m && !found.some(f => f.hex === hex)) found.push({ i: m.index, hex, nm }) }
    found.sort((a, b) => a.i - b.i);
    const eye = t.match(/ตา(?:สี)?\s*(\S+)/), eyeC = eye && COLORS.find(([re]) => re.test(eye[1]));
    let main = found[0] ? found[0].hex : 'white', acc2 = eyeC ? eyeC[1] : (found[1] ? found[1].hex : '');
    if (eyeC && found[0] && found[0].hex === eyeC[1] && found[1]) main = found[1].hex;
    const accs = []; let hat = '';
    for (const [k, re] of ACCS) if (re.test(t)) { if (HATS.includes(k)) { if (!hat) { hat = k; accs.push(k) } } else accs.push(k) }
    const g = FEM.test(t) && !/ผู้ชาย/.test(t) ? 'f' : MALE.test(t) ? 'm' : (accs.includes('bow') ? 'f' : 'm');
    const nmM = t.match(/ชื่อ\s*["“'(]?\s*([^\s,"”')]{1,14})/);
    const cn = (COLORS.find(c => c[1] === main) || [, , ''])[2];
    const name = nmM ? nmM[1] : (g === 'f' ? 'น้อง' : 'พี่') + (cn || 'โรบอท');
    if (['gold', 'dark', 'white'].includes(acc2)) acc2 = '';
    return { spec: `c:${main}:${acc2 || (['gold', 'dark', 'white'].includes(main) ? '' : main)}:${accs.join('+') || 'none'}:${g}`, name, main, acc2, accs, g, colorName: cn };
  }
  function decode(spec) {
    const [, main = 'white', acc2 = '', accs = 'none', g = 'm'] = String(spec).split(':');
    return { main, acc2, accs: accs === 'none' ? [] : accs.split('+'), g };
  }

  /* ---- วาด ---- */
  const cache = {};
  const img = n => cache[n] || (cache[n] = new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = BASE + n + '.png' }));
  function rgb2hsv(r, g, b) { r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn; let h = 0;
    if (d) h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; return [(h * 60 + 360) % 360, mx ? d / mx : 0, mx] }
  function hsv2rgb(h, s, v) { const c = v * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = v - c; const [r, g, b] = h < 60 ? [c, x, 0] : h < 120 ? [x, c, 0] : h < 180 ? [0, c, x] : h < 240 ? [0, x, c] : h < 300 ? [x, 0, c] : [c, 0, x];
    return [(r + m) * 255, (g + m) * 255, (b + m) * 255] }
  /* ย้อมสี: ส่วนสีสด (หู เสาอากาศ ตา ข้อต่อ) -> สีรอง · ส่วนขาว/เทา (ตัว หัว) -> สีหลักแบบอ่อน คงแสงเงาเดิม */
  function tint(im, main, acc2) {
    const cv = document.createElement('canvas'); cv.width = im.width; cv.height = im.height; const x = cv.getContext('2d'); x.drawImage(im, 0, 0);
    if (!main || main.length !== 6) { if (!acc2) return cv }
    const d = x.getImageData(0, 0, cv.width, cv.height), p = d.data;
    const M = main && main.length === 6 ? hexRgb(main) : null, A = acc2 ? rgb2hsv(...hexRgb(acc2)) : M ? rgb2hsv(...M) : null;
    const L = M ? M.map(c => c + (255 - c) * 0.22) : null;
    for (let i = 0; i < p.length; i += 4) { if (!p[i + 3]) continue; const [h, s, v] = rgb2hsv(p[i], p[i + 1], p[i + 2]);
      if (s > 0.35 && v > 0.3) { if (A) { const o = hsv2rgb(A[0], Math.max(.55, Math.min(1, A[1] * .95)), v); p[i] = o[0]; p[i + 1] = o[1]; p[i + 2] = o[2] } }
      else if (L) { for (let k = 0; k < 3; k++) p[i + k] = p[i + k] * 0.12 + (p[i + k] * L[k] / 255) * 0.88 } }
    x.putImageData(d, 0, 0); return cv
  }
  async function parts(spec) {
    const c = decode(spec), pal = ['gold', 'dark'].includes(c.main) ? c.main : 'white', mh = pal === 'white' ? c.main : '', ac = c.acc2;
    const tn = n => img(pal + '_' + n).then(i => tint(i, mh === 'white' ? '' : mh, ac || (pal === 'white' && mh && mh !== 'white' ? mh : '')));
    const heads = await Promise.all(['o0', 'o1', 'o2', 'c0'].map(k => tn('head_' + k)));
    const accImgs = await Promise.all(c.accs.map(a => img('acc_' + a).catch(() => null)));
    return { heads, body: await tn('body'), arm: await tn('arm'), accs: accImgs.filter(Boolean) };
  }
  const ez = v => { v = Math.max(0, Math.min(1, v)); return 1 - Math.pow(1 - v, 3) };
  const bounce = v => { v = Math.max(0, Math.min(1, v)); return v < 1 ? 1 - Math.abs(Math.cos(v * Math.PI * 2.5)) * (1 - v) : 1 };
  /* b = ความคืบหน้าการประกอบร่าง 0..1 (1 = ประกอบเสร็จ) */
  function frame(x, P, S, t, talking, b = 1) {
    const sc = S / 512 * 0.86, L = 512 * sc, ox = (S - L) / 2, oy = S - L, bob = b < 1 ? 0 : Math.sin(t * 3.4) * 3;
    const lv = talking ? (Math.sin(t * 17) + Math.sin(t * 7.3)) * .5 : -1, m = lv < -.2 ? 0 : lv < .4 ? 1 : 2;
    const blink = (t % 3.6) < .12, head = blink ? P.heads[3] : P.heads[m];
    x.clearRect(0, 0, S, S);
    const pb = ez(b / .35), ph = bounce((b - .25) / .4), pa = ez((b - .55) / .25), pc = bounce((b - .7) / .3);
    const yb = (1 - pb) * S * .7, yh = (1 - ph) * -S * 1.1, yc = (1 - pc) * -S * 1.2;
    const ar = b < 1 ? 14 + (1 - pa) * 150 : talking ? 40 + Math.sin(t * 2.3) * 35 : 14, al = b < 1 ? -14 - (1 - pa) * 150 : talking ? -40 - Math.sin(t * 1.9 + 1) * 35 : -14;
    x.globalAlpha = pb;
    if (pa > 0 || b >= 1) { x.globalAlpha = b >= 1 ? 1 : pa;
      for (const [ang, sx] of [[ar, 346], [al, 166]]) { x.save(); x.translate(ox + sx * sc, oy + 428 * sc + bob + yb); x.rotate(ang * Math.PI / 180); x.drawImage(P.arm, -256 * sc, -256 * sc, L, L); x.restore() } }
    x.globalAlpha = Math.max(pb, b >= 1 ? 1 : 0); x.drawImage(P.body, ox, oy + bob + yb, L, L); x.globalAlpha = 1;
    const nod = talking ? -Math.abs(Math.sin(t * 9)) * 3 : 0;
    if (b >= 1 || b > .25) x.drawImage(head, ox, oy + bob + nod + yh, L, L);
    if (b >= 1 || b > .7) for (const a of P.accs) x.drawImage(a, ox, oy + bob + nod + yh + yc, L, L);
    if (b < 1 && b > .85 || (b >= 1 && P.flash && t - P.flash < .6)) {  // ประกายตอนประกอบเสร็จ
      const k = b < 1 ? (b - .85) / .15 : 1 - (t - P.flash) / .6; x.save(); x.globalAlpha = Math.max(0, k) * .9; x.strokeStyle = '#ffd400'; x.lineWidth = 3;
      for (let i = 0; i < 10; i++) { const an = i / 10 * 6.283 + t, r1 = S * .3, r2 = S * (.36 + .1 * (1 - k)); x.beginPath(); x.moveTo(S / 2 + Math.cos(an) * r1, S * .45 + Math.sin(an) * r1); x.lineTo(S / 2 + Math.cos(an) * r2, S * .45 + Math.sin(an) * r2); x.stroke() }
      x.restore() }
  }
  /* แสดงตัวละครบน canvas แบบขยับ (พูด/หยุดพูดสลับกัน) */
  function live(canvas, spec) {
    const S = canvas.width, x = canvas.getContext('2d'); let P = null, alive = true, cur = spec, t0 = performance.now(), bs = 0, onBuilt = null, hidden = false;
    const load = s => parts(s).then(p => { if (s === cur) { P = p; if (bs === -1) bs = performance.now() } }).catch(() => {});
    load(spec);
    (function loop(ts) { if (!alive) return;
      if (canvas.isConnected) { const t = (ts - t0) / 1000;
        if (hidden) { x.clearRect(0, 0, S, S); x.save(); x.globalAlpha = .35 + .15 * Math.sin(t * 3); x.fillStyle = '#ffd400'; x.font = `800 ${S * .42}px Prompt,sans-serif`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText('?', S / 2, S * .52); x.restore() }
        else if (P) { let b = 1; if (bs > 0) { b = (ts - bs) / 1600; if (b >= 1) { bs = 0; b = 1; P.flash = t; if (onBuilt) { const f = onBuilt; onBuilt = null; f() } } } else if (bs === -1) b = 0;
          frame(x, P, S, t, b >= 1 && (t % 5) < 3.4 && !P.quiet, b) } }
      requestAnimationFrame(loop) })(t0);
    return { set(s) { if (s !== cur) { cur = s; load(s) } },
      build(s, done) { hidden = false; onBuilt = done || null; bs = -1; if (s !== cur || !P) { cur = s; P = null; load(s) } else bs = performance.now() },
      blank() { hidden = true }, stop() { alive = false } };
  }
  const CSS = `.cmk{display:grid;grid-template-columns:auto minmax(0,1fr);gap:16px;align-items:start}
.cmk-pv{text-align:center;background:radial-gradient(circle at 50% 60%,rgba(255,212,0,.18),transparent 65%),#0d0f14;border:2px solid #2a3142;border-radius:20px;padding:10px 10px 12px;width:200px}
.cmk-pv canvas{width:180px;height:180px;display:block;margin:0 auto}
.cmk-pv{cursor:pointer;position:relative}.cmk-pv::after{content:'🔊 แตะฟังเสียง';display:block;font:600 11px Prompt,sans-serif;color:#8a90a0;margin-top:4px}.cmk-pv.talk{border-color:#ffd400;box-shadow:0 0 0 4px rgba(255,212,0,.15)}
.cmk-n{display:block;font:800 18px Prompt,sans-serif;color:#fff;margin-top:2px}
.cmk-tags{display:flex;flex-wrap:wrap;gap:4px;justify-content:center;margin-top:6px}.cmk-tags span{font:600 11.5px Prompt,sans-serif;background:#1d2232;color:#dfe3ec;border-radius:999px;padding:2px 8px}
.cmk-in label{display:grid;gap:6px;font:600 15px Prompt,sans-serif;color:#fff;margin:0}
.cmk-in textarea{font:16px "IBM Plex Sans Thai",sans-serif;padding:12px 14px;border:1.5px solid #343c50;border-radius:12px;background:#0d0f14;color:#fff;width:100%;resize:vertical}
.cmk-in textarea:focus{outline:3px solid rgba(255,212,0,.5);border-color:#ffd400}
.cmk-ex{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}.cmk-ex button,.cmk-rand{all:unset;cursor:pointer;font:500 13px Prompt,sans-serif;color:#dfe3ec;background:#1b2030;border:1px solid #2a3142;border-radius:999px;padding:4px 11px}
.cmk-ex button:hover,.cmk-rand:hover{border-color:#ffd400}.cmk-rand{color:#0d0f14;background:#ffd400;font-weight:700;border-color:#ffd400}
.cmk-ex button:focus-visible,.cmk-rand:focus-visible{outline:3px solid #ffd400;outline-offset:2px}
.cmk-ok{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;justify-content:center;width:100%;min-height:48px;margin-top:10px;border-radius:999px;background:#ffd400;color:#0d0f14;font:800 16px Prompt,sans-serif;box-shadow:0 5px 0 #b38f00}
.cmk-ok:active{transform:translateY(3px);box-shadow:0 2px 0 #b38f00}.cmk-ok:focus-visible{outline:3px solid #fff;outline-offset:2px}.cmk-ok[disabled]{opacity:.75;cursor:default}
.cmk-ok.pulse{animation:cmkp 1.4s ease-in-out infinite}@keyframes cmkp{50%{box-shadow:0 5px 0 #b38f00,0 0 0 8px rgba(255,212,0,.25)}}
.cmk-st{min-height:1.4em;margin-top:8px;font:600 13.5px Prompt,sans-serif;color:#c9cdd8}
.cmk-pv.building{border-color:#ffd400}
.cmk-hint{color:#8a90a0;font-size:12.5px;line-height:1.5;margin:10px 0 0}
@media(max-width:620px){.cmk{grid-template-columns:minmax(0,1fr)}.cmk-pv{margin:0 auto}}`;
  function style() { if (!document.getElementById('cmk-css')) { const s = document.createElement('style'); s.id = 'cmk-css'; s.textContent = CSS; document.head.appendChild(s) } }
  /* เสียงตัวละครแนะนำตัว (voice/chars.json) · ส่ง event ss-voice ให้เสียงอื่นในหน้าหยุดรอ */
  let VO = null, cur = null;
  async function say(key) {
    try { VO = VO || await (await fetch('voice/chars.json', { cache: 'no-store' })).json() } catch (e) { return false }
    const v = VO[key]; if (!v) return false;
    if (cur) { cur.pause(); cur.onended = null; dispatchEvent(new Event('ss-voice-end')) }
    const a = new Audio(v.f); cur = a; dispatchEvent(new Event('ss-voice-start'));
    const end = () => { if (cur === a) { cur = null; dispatchEvent(new Event('ss-voice-end')) } };
    a.onended = end; a.onerror = end;
    try { await a.play() } catch (e) { end(); return false }
    return new Promise(r => { const o = a.onended; a.onended = () => { o(); r(true) } });
  }
  /* กล่องสร้างตัวละคร: el = ที่วาง, onChange({spec,name,...}) */
  function mount(el, opt = {}) {
    style(); el.classList.add('cmk');
    el.innerHTML = `<div class="cmk-pv" role="button" tabindex="0" title="แตะเพื่อฟังเสียง"><canvas width="220" height="220" aria-label="ตัวละครของคุณ แตะเพื่อฟังเสียง"></canvas><b class="cmk-n"></b><div class="cmk-tags"></div></div>
     <div class="cmk-in"><label>พิมพ์ลักษณะตัวละครที่อยากได้<textarea rows="3" maxlength="160" placeholder="เช่น หุ่นยนต์สีม่วง ใส่มงกุฎ ผู้หญิง ชื่อม่วงมณี"></textarea></label>
     <button type="button" class="cmk-ok">✨ ตกลง สร้างตัวละคร</button><div class="cmk-st" role="status" aria-live="polite"></div>
     <div class="cmk-ex"></div><button type="button" class="cmk-rand">🎲 สุ่มให้หน่อย</button>
     <p class="cmk-hint">บอกได้: สี (แดง ส้ม เหลือง เขียว มิ้นต์ ฟ้า น้ำเงิน ม่วง ชมพู น้ำตาล ครีม ทอง ดำ ขาว) · สีตา · หมวก (เชฟ มงกุฎ ทรงสูง นักสำรวจ แก๊ป หมวกเหล็ก) · โบว์ · แว่น · ผู้ชาย/ผู้หญิง · ชื่อ</p></div>`;
    const ta = el.querySelector('textarea'), cv = el.querySelector('canvas'), L = live(cv, 'c:white::none:m');
    const tagsEl = el.querySelector('.cmk-tags'), nEl = el.querySelector('.cmk-n'), ok = el.querySelector('.cmk-ok'), st = el.querySelector('.cmk-st'), pv = el.querySelector('.cmk-pv');
    const AN = Object.fromEntries(ACCS.map(a => [a[0], a[2]]));
    let done = null, busy = false;
    function show(r) { nEl.textContent = r.name;
      const tg = [r.colorName ? '🎨 ' + r.colorName : '🎨 ขาว', ...r.accs.map(a => '✨ ' + AN[a]), r.g === 'f' ? '🎙️ เสียงผู้หญิง' : '🎙️ เสียงผู้ชาย'];
      tagsEl.innerHTML = tg.map(s => `<span>${s}</span>`).join('') }
    function dirty() { const changed = !done || ta.value.trim() !== done.text.trim(); ok.classList.toggle('pulse', changed && !!ta.value.trim());
      st.textContent = !ta.value.trim() ? 'พิมพ์ลักษณะ แล้วกด "ตกลง"' : changed ? (done ? '✏️ แก้ข้อความแล้ว กด "ตกลง" เพื่อสร้างใหม่' : '👆 กด "ตกลง" เพื่อสร้างตัวละคร') : '✅ ตัวละครนี้พร้อมใช้ในคลิปแล้ว' }
    function build(speak = true) { if (busy) return; const text = ta.value.trim(); if (!text) { ta.focus(); dirty(); return }
      const r = parse(text); busy = true; ok.disabled = true; ok.textContent = '🔧 กำลังประกอบร่าง…'; nEl.textContent = ''; tagsEl.innerHTML = ''; pv.classList.add('building');
      L.build(r.spec, () => { busy = false; ok.disabled = false; ok.textContent = '✨ ตกลง สร้างตัวละคร'; pv.classList.remove('building'); done = { ...r, text };
        show(r); dirty(); if (opt.onChange) opt.onChange({ ...r, text });
        if (speak) { pv.classList.add('talk'); say(r.g === 'f' ? 'cm_f' : 'cm_m').then(() => pv.classList.remove('talk')) } }) }
    ok.onclick = () => build(true);
    ta.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); build(true) } });
    ta.addEventListener('input', dirty);
    el.querySelector('.cmk-ex').innerHTML = EX.slice(0, opt.examples || 3).map(e => `<button type="button">${e}</button>`).join('');
    el.querySelector('.cmk-ex').onclick = e => { const b = e.target.closest('button'); if (b) { ta.value = b.textContent; build(true) } };
    el.querySelector('.cmk-rand').onclick = () => { const c = COLORS[Math.floor(Math.random() * 11)], c2 = COLORS[Math.floor(Math.random() * 11)];
      const h = ACCS[Math.floor(Math.random() * ACCS.length)], g = Math.random() < .5 ? 'ผู้หญิง' : 'ผู้ชาย';
      ta.value = `สี${c[2]} ตาสี${c2[2]} ${h[2]} ${g}`; build(true) };
    const hear = () => { if (!done || busy) return; pv.classList.add('talk'); say(done.g === 'f' ? 'cm_f' : 'cm_m').then(() => pv.classList.remove('talk')) };
    pv.onclick = hear; pv.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); hear() } };
    if (opt.value) { ta.value = opt.value; build(false) } else { L.blank(); dirty() }
    return { get: () => done || parse(ta.value), set(v) { ta.value = v; build(false) } };
  }
  return { parse, decode, live, mount, say };
})();
