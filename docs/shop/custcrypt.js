/* ข้อมูลลูกค้าเข้ารหัส (PDPA) — รูปแบบเดียวกับ tools/custstore.py
   enc = ส่วนลับ (ชื่อ/ติดต่อ/รายละเอียดงาน) AES-256-GCM ด้วยกุญแจลูกค้า DK
   ko  = DK ห่อด้วยกุญแจร้าน (หลังร้าน)   kc = DK ห่อด้วย SHA-256("ss-cust:"+รหัสลูกค้า) (ตัวลูกค้า) */
(function () {
  const S = crypto.subtle, te = new TextEncoder(), td = new TextDecoder();
  const b64d = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const b64e = b => { const u = new Uint8Array(b); let o = ''; for (let i = 0; i < u.length; i += 8192) o += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(o) };
  const aes = (raw, use) => S.importKey('raw', raw, 'AES-GCM', false, [use]);
  async function unwrap(raw, w) { return new Uint8Array(await S.decrypt({ name: 'AES-GCM', iv: b64d(w.iv) }, await aes(raw, 'decrypt'), b64d(w.d))) }
  async function wrap(raw, data) { const iv = crypto.getRandomValues(new Uint8Array(12)); return { iv: b64e(iv), d: b64e(await S.encrypt({ name: 'AES-GCM', iv }, await aes(raw, 'encrypt'), data)) } }
  const norm = c => String(c || '').trim().toUpperCase().replace(/\s/g, '');
  async function codeKey(code) { return new Uint8Array(await S.digest('SHA-256', te.encode('ss-cust:' + norm(code)))) }

  /* เปิดอ่าน: {mk} = หลังร้าน, {code} = ลูกค้า · ไฟล์ที่ยังไม่เข้ารหัสคืนค่าเดิม */
  async function open(c, { mk, code } = {}) {
    if (!c || !c.enc) return c;
    let dk;
    if (mk) dk = await unwrap(mk, c.ko);
    else if (code && c.kc) dk = await unwrap(await codeKey(code), c.kc);
    else { const e = new Error('nokey'); e.nokey = true; throw e }
    const p = JSON.parse(td.decode(await unwrap(dk, c.enc))), o = { ...c };
    delete o.enc; delete o.ko; delete o.kc;
    o._dk = dk; o._kc = c.kc || null; o._ko = c.ko;
    o.customer = p.customer || ''; if (p.contact) o.contact = p.contact;
    const qt = p.qt || {}; o.queue = (c.queue || []).map(q => ({ ...q, topic: qt[q.rid] ?? q.topic ?? '' }));
    o.referrals = (c.referrals || []).map((r, i) => ({ ...r, name: (p.rn || [])[i] ?? r.name }));
    if (p.msgs) o.msgs = p.msgs; if (p.nt) o.nt = p.nt; if (p.ser) o.ser = p.ser; if (p.code) o.code = p.code;
    const cap = p.cap || {}; o.clips = (c.clips || []).map(x => cap[String(x.n)] != null ? { ...x, caption: cap[String(x.n)] } : x);
    return o;
  }

  /* ปิดผนึกก่อนบันทึก (หลังร้านใช้ตอนแก้ข้อมูล) · code = ใส่เมื่อรู้รหัส (เช่น ออกรหัสใหม่) */
  async function seal(c, mk, code) {
    const o = JSON.parse(JSON.stringify({ ...c, _dk: undefined, _kc: undefined, _ko: undefined }));
    const dk = c._dk || crypto.getRandomValues(new Uint8Array(32));
    const p = { customer: o.customer || '', qt: {}, rn: [] };
    if (o.contact) { p.contact = o.contact; delete o.contact }
    o.customer = '🔒';
    (o.queue || []).forEach(q => { if (q.topic) { p.qt[q.rid || ''] = q.topic; delete q.topic } });
    (o.referrals || []).forEach(r => { p.rn.push(r.name || ''); delete r.name });
    p.cap = {}; (o.clips || []).forEach(x => { if (x.caption) { p.cap[String(x.n)] = x.caption; delete x.caption } });
    if (o.msgs && o.msgs.length) { p.msgs = o.msgs.slice(-60); o.msgw = p.msgs[p.msgs.length - 1].f === 'c' } delete o.msgs;
    if (o.nt) { p.nt = o.nt; delete o.nt } if (o.ser) { p.ser = o.ser; delete o.ser }
    { const cc = code ? norm(code) : o.code; delete o.code; if (cc) p.code = cc }
    o.enc = await wrap(dk, te.encode(JSON.stringify(p)));
    o.ko = await wrap(mk, dk);
    const kc = code ? await wrap(await codeKey(code), dk) : (c._kc || null);
    if (kc) o.kc = kc;
    return o;
  }
  window.CustCrypt = { open, seal, codeKey, b64d, b64e, wrap, unwrap };
})();
