/* แชทบอทติดต่อสอบถาม "น้องสมอง"
   - ตอบทันทีจากคลังคำตอบของร้าน (ไม่ใช้ AI ไม่กินโควตา ไม่มีค่าใช้จ่าย)
   - ตอบไม่ได้ / อยากคุยกับคน -> ส่งข้อความถึงเจ้าของร้าน (เข้ารหัส) แจ้งเตือนเข้ามือถือร้าน
   - ลูกค้าที่ล็อกอินแล้ว เห็นคำตอบจากร้านในแชทนี้ (ร้านตอบจากหน้าหลังร้าน) */
(function () {
  const REQ = 'req-7f3c91b2e4d05a68';
  const KICK = 'https://script.google.com/macros/s/AKfycbzkREawr0K7KiIhd1RQdULKvnI5tohyfq3Xxx2QsP0HP_q5zK_pssD1nCkordqeKkVq2A/exec';
  const here = document.currentScript ? new URL('.', document.currentScript.src).href : '';
  const ls = { get: k => { try { return localStorage.getItem(k) || '' } catch (e) { return '' } }, set: (k, v) => { try { localStorage.setItem(k, v) } catch (e) { } } };
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let P = null; fetch(here + 'promo.json', { cache: 'no-store' }).then(r => r.json()).then(j => P = j).catch(() => { });
  const promoOn = () => P && Date.now() / 1000 < P.until;

  /* ---------- คลังคำตอบ: คำค้น (มีคำไหนก็นับ) -> คำตอบ ---------- */
  const A = [
    { id: 'chatorder', k: ['ทำให้', 'ไม่สะดวก', 'ทำไม่เป็น', 'ยาก', 'หลายขั้นตอน', 'ส่งรูปให้', 'ช่วยทำ'], a: () => `ได้เลยครับ ไม่ต้องทำเอง 😊<br>ทักแชทเพจ แล้วส่ง <b>รูปสินค้า + ราคา + จุดเด่น</b> มา ร้านทำคลิปให้ แล้วส่งกลับในแชทเลย<br><a href="https://www.facebook.com/share/1KWUKcJwtB/" target="_blank" rel="noopener">💬 ทักแชทเพจ →</a><br>หรือสั่งเองแบบง่าย 3 ขั้น: <a href="${here}pay.html?plan=t1">ใส่สินค้า → สแกนจ่าย → แนบสลิป</a>` },
    { id: 'coupon', k: ['โค้ด', 'คูปอง', 'ส่วนลด', 'coupon', 'code'], a: () => { const c = P && P.coupons ? Object.entries(P.coupons).filter(([, x]) => Date.now() / 1000 < x.until) : []; return c.length ? c.map(([k, x]) => `🎟️ โค้ด <b>${esc(k)}</b>: ${esc(x.text || ('+' + x.bonus + ' เครดิต'))}`).join('<br>') + '<br>ใส่โค้ดในหน้าจ่ายเงิน ช่อง "โค้ดโปร" ครับ' : 'ตอนนี้ยังไม่มีโค้ดโปรครับ แต่มีโปรแถมเครดิตตามแพ็กอยู่ <a href="' + here + 'index.html#plans">ดูแพ็ก →</a>' } },
    { id: 'tools', k: ['แคปชัน', 'แคปชั่น', 'คิดราคา', 'qr ร้าน', 'เครื่องมือ', 'วันขายดี'], a: () => `มีเครื่องมือฟรีให้ใช้ครับ ไม่ต้องสมัคร:<br>✍️ เขียนแคปชันขายของ · 🧮 คิดราคาโปร · 📱 QR พร้อมเพย์ร้าน · 📅 ปฏิทินวันขายดี<br><a href="${here}tools.html">ใช้ฟรีเลย →</a>` },
    { id: 'price', k: ['ราคา', 'กี่บาท', 'แพ็ก', 'แพค', 'แพ็ค', 'ค่าบริการ', 'เท่าไหร่', 'เท่าไร', 'โปร', 'ถูก', 'คุ้ม'], a: () => {
      const b = promoOn() ? P.bonus : {}; const L = (P ? P.packs : []).map(x => `• <b>${x.p} บาท</b> = ${x.c} เครดิต${b[x.k] ? ` <b>+${b[x.k]} ฟรี</b>` : ''}${x.k === 't1' ? ' (ทดลอง คนละครั้ง)' : ''}${x.days ? ` (ใช้ภายใน ${x.days} วัน)` : ''}`).join('<br>');
      return `1 เครดิต = 1 คลิปครับ<br>${L || '• เริ่มต้น 19 บาท'}<br>${promoOn() ? `🎉 ${esc(P.name)} ถึง ${esc(P.until_text)}<br>` : ''}<a href="${here}index.html#plans">ดูแพ็กทั้งหมด →</a>` }, q: ['จ่ายเงินยังไง', 'ทดลอง 19 บาทได้อะไร'] },
    { id: 'real', k: ['วิดีโอจริง', 'วีดีโอจริง', 'เหมือนจริง', 'ภาพจริง', 'คนจริง', 'การ์ตูน', 'ขยับ'], a: () => 'ตอนสั่งคลิป เลือก <b>"ภาพในคลิป"</b> ได้ 2 แบบ ราคาเท่ากัน 1 เครดิต<br>🎥 <b>วิดีโอจริง</b> ภาพถ่ายจริงขยับได้ เหมาะกับขายของ<br>🤖 <b>การ์ตูน</b> หุ่นยนต์คุยกัน เหมาะกับเล่าเรื่อง<br>อยากให้ตรงร้านที่สุด แนบรูปสินค้าจริงมาด้วยนะครับ' },
    { id: 'chname', k: ['ชื่อช่อง', 'ชื่อเพจ', 'ชื่อร้านในคลิป', 'เปลี่ยนชื่อ'], a: () => 'ตั้งได้เลยครับ ตอนสั่งคลิปมีช่อง <b>"📺 ชื่อช่อง / ชื่อเพจ บนหัวคลิป"</b> พิมพ์ชื่อร้านคุณ จะขึ้นบนหัวคลิปและปกคลิป เว็บจำไว้ให้ครั้งต่อไป' },
    { id: 'trial', k: ['ทดลอง', '19', 'ลองก่อน', 'ลองใช้', 'ฟรี'], a: () => 'แพ็กทดลอง <b>19 บาท ได้ 1 คลิป</b> ครับ ซื้อได้คนละ 1 ครั้ง ได้คลิปเต็มไม่มีลายน้ำ ดาวน์โหลดไปใช้ขายของได้เลย ถ้าชอบค่อยซื้อแพ็กใหญ่ที่ถูกลงต่อคลิป', q: ['ราคาแพ็กอื่น', 'ทำนานไหม'] },
    { id: 'pay', k: ['จ่าย', 'โอน', 'พร้อมเพย์', 'promptpay', 'qr', 'คิวอาร์', 'ชำระ', 'สแกน', 'บัตรเครดิต', 'วอลเล็ท', 'truemoney'], a: () => `จ่ายผ่าน <b>QR พร้อมเพย์</b> ครับ (แอปธนาคารไหนก็ได้)<br>1) กด "เพิ่มเครดิต" เลือกแพ็ก<br>2) สแกน QR หรือกดบันทึกรูป QR ไปสแกนในแอปธนาคาร<br>3) แนบสลิป → ได้รหัสเข้าใช้ทันที<br><a href="${here}pay.html">ไปหน้าจ่ายเงิน →</a><br><small>ตอนนี้ยังไม่รับบัตรเครดิต/วอลเล็ท</small>`, q: ['จ่ายแล้วเครดิตไม่ขึ้น', 'ราคา'] },
    { id: 'nocredit', k: ['ไม่ขึ้น', 'ไม่เข้า', 'ยังไม่ได้', 'จ่ายแล้ว', 'โอนแล้ว', 'เครดิตหาย', 'ไม่ได้รหัส', 'ค้าง'], a: () => 'ไม่ต้องห่วงครับ ลองตามนี้ก่อน:<br>1) รอ 1–2 นาที แล้วกดรีเฟรชหน้าห้องทำงาน<br>2) ใช้มือถือ/เบราว์เซอร์<b>เครื่องเดิม</b>ที่จ่ายเงิน (ระบบจำรหัสไว้ในเครื่องนั้น)<br>3) ถ้ายังไม่ขึ้น กด "ส่งถึงเจ้าของร้าน" ด้านล่าง แนบเลขออเดอร์หรือเวลาที่โอน ร้านจะตรวจแล้วเติมให้', q: ['ส่งถึงเจ้าของร้าน', 'ลืมรหัส'], h: 1 },
    { id: 'code', k: ['ลืมรหัส', 'รหัสหาย', 'เข้าไม่ได้', 'ล็อกอิน', 'login', 'เข้าสู่ระบบ', 'รหัสผิด', 'รหัส'], a: () => `รหัสหน้าตาแบบ <b>SS-XXXX-XXXX</b> ครับ<br>• ถ้าเคยเข้าจากเครื่องนี้ ระบบจำไว้ เปิด <a href="${here}app.html">ห้องทำงาน</a> ได้เลย<br>• ถ้าลืมจริงๆ ส่งถึงเจ้าของร้าน บอกชื่อที่ใช้สมัคร + วันที่ซื้อ ร้านจะออกรหัสใหม่ให้ (เครดิตอยู่ครบ)`, q: ['ส่งถึงเจ้าของร้าน'], h: 1 },
    { id: 'time', k: ['นาน', 'กี่นาที', 'เมื่อไหร่', 'เมื่อไร', 'รอ', 'ช้า', 'เร็ว', 'เสร็จ'], a: () => 'หุ่นยนต์เริ่มงานภายใน 1–2 นาทีหลังสั่ง และทำเสร็จประมาณ <b>10–15 นาที</b>ต่อคลิปครับ ปิดหน้าไปทำอย่างอื่นได้ เปิดแจ้งเตือนในห้องทำงานไว้ คลิปเสร็จจะเด้งบอก (ช่วงคนสั่งเยอะอาจนานขึ้นนิดหน่อย)', q: ['คลิปยาวกี่วินาที', 'แก้คลิปได้ไหม'] },
    { id: 'fix', k: ['แก้', 'ไม่ชอบ', 'ไม่ถูกใจ', 'ผิด', 'เปลี่ยน', 'ทำใหม่'], a: () => 'ได้ครับ ใต้คลิปมีปุ่ม <b>"✏️ ขอแก้คลิปนี้ฟรี 1 ครั้ง"</b> (ภายใน 48 ชม.) พิมพ์ว่าอยากให้แก้ตรงไหน หุ่นยนต์ทำฉบับใหม่ให้โดยไม่เสียเครดิต ถ้าหุ่นยนต์ทำไม่สำเร็จ ระบบคืนเครดิตให้อัตโนมัติ', q: ['ขอคืนเงินได้ไหม'] },
    { id: 'refund', k: ['คืนเงิน', 'refund', 'ยกเลิก', 'โอนเกิน', 'โอนซ้ำ', 'โอนผิด'], a: () => `• หุ่นยนต์ทำไม่สำเร็จ = คืนเครดิตอัตโนมัติ<br>• โอนซ้ำ/โอนเกิน แจ้งร้านพร้อมสลิปภายใน 7 วัน ร้านตรวจแล้วคืนเงินหรือเติมเครดิตตามจริง<br>• เครดิตที่ใช้ไปแล้วคืนเป็นเงินไม่ได้<br><a href="${here}terms.html">อ่านข้อกำหนดเต็ม</a>`, q: ['ส่งถึงเจ้าของร้าน'] },
    { id: 'expire', k: ['หมดอายุ', 'กี่วัน', 'ใช้ได้นาน', 'ทับ', 'สะสม'], a: () => 'เครดิตใช้ได้ <b>90 วัน</b> นับจากซื้อครั้งล่าสุดครับ ซื้อเพิ่มเมื่อไหร่ เครดิตที่เหลือยืดอายุไปด้วย (แพ็กรายเดือนใช้ภายใน 30 วัน)', q: ['ราคา'] },
    { id: 'photo', k: ['รูป', 'ภาพสินค้า', 'โลโก้', 'logo', 'แบรนด์', 'ชื่อร้าน'], a: () => 'ใส่ได้ครับ ตอนสั่งคลิป:<br>• <b>📷 รูปสินค้า</b> สูงสุด 10 รูป หุ่นยนต์ใส่ภาพจริงในคลิป<br>• <b>🏷️ โลโก้ + ชื่อร้าน/ช่องทางติดต่อ</b> ใส่ท้ายคลิปให้อัตโนมัติ (ระบบจำไว้ใช้ครั้งต่อไป)<br>รูปใช้ทำคลิปแล้วลบทิ้ง ไม่เก็บไว้', q: ['ข้อมูลปลอดภัยไหม'] },
    { id: 'style', k: ['สไตล์', 'แบบไหน', 'ตัวละคร', 'การ์ตูน', 'หุ่นยนต์', 'เสียง', 'ผู้หญิง', 'ผู้ชาย', 'พากย์'], a: () => 'เลือกได้เยอะครับ:<br>• <b>26 สไตล์</b> เช่น รีวิวสินค้า โปรโมชั่น สอนทำ Top 5 อาหาร ท่องเที่ยว<br>• <b>558 ตัวละคร</b> (หุ่นยนต์ สัตว์ แต่งเครื่องประดับได้) หรือพิมพ์สร้างเอง<br>• <b>เสียงพากย์ไทย</b> เลือกชายหรือหญิง<br>• ชุด 3 คลิป เล่า 3 มุมในเรื่องเดียว', q: ['คลิปยาวกี่วินาที', 'ไม่รู้จะทำเรื่องอะไร'] },
    { id: 'newfx', k: ['แอนิเมชัน', 'อนิเมชั่น', 'เอฟเฟกต์', 'เอฟเฟค', 'ขยับ', 'เคลื่อนไหว', 'สติกเกอร์', '4:5', 'ฟีด', '3 มิติ', '3d', 'มีอะไรใหม่'], a: () => 'คลิปขายของใส่ให้อัตโนมัติครับ:<br>• <b>รูปขยับได้</b> ซูม แพน เอียง 3 มิติ เต็มจอ<br>• <b>ภาพตรงคำพูด</b> AI ดูรูปแล้วจับคู่กับบท<br>• <b>สติกเกอร์คำเด็ดเด้ง</b> อีโมจิลอย การ์ดเมนูพร้อมราคา<br>• <b>ตัวการ์ตูนพรีเซนเตอร์</b> (ถ้าเลือกตัวละคร)<br>• ได้ไฟล์ <b>9:16</b> และ <b>4:5</b> ลงฟีด FB/IG<br>ส่งรูปสินค้าจริงมาด้วย คลิปจะตรงสินค้า 100%', q: ['ใส่รูปสินค้าได้ไหม', 'ราคาเท่าไหร่'] },
    { id: 'spec', k: ['ยาว', 'กี่วินาที', 'ขนาด', 'แนวตั้ง', 'tiktok', 'reels', 'shorts', 'ซับ', 'ความละเอียด', 'hd'], a: () => 'คลิปแนวตั้ง <b>9:16</b> ยาวประมาณ <b>45–75 วินาที</b> พากย์ไทย ซับตัวใหญ่ พร้อมลง TikTok · Reels · Shorts ได้เลย ไม่มีลายน้ำ และมีแคปชัน+แฮชแท็กให้คัดลอกไปโพสต์', q: ['โพสต์ให้ไหม'] },
    { id: 'post', k: ['โพสต์ให้', 'ลงให้', 'อัปโหลด', 'อัพโหลด', 'ยิงแอด', 'ลงเพจ'], a: () => 'ตอนนี้ร้านยังไม่โพสต์ลงเพจให้ครับ กดดาวน์โหลดคลิป แล้วกด "คัดลอกแคปชัน" ไปโพสต์เองได้ในไม่กี่วินาที (คลิปใช้ยิงแอดได้)', q: ['ใช้เชิงพาณิชย์ได้ไหม'] },
    { id: 'license', k: ['ลิขสิทธิ์', 'เชิงพาณิชย์', 'ขายของ', 'ใช้ได้ไหม', 'โดนบล็อก', 'เพลง'], a: () => 'ใช้เชิงพาณิชย์ได้ครับ ภาพ เพลง และเสียงที่ใช้เป็นแบบอนุญาตให้ใช้เชิงพาณิชย์ หรือสร้างใหม่ด้วยระบบ (กรุณาตรวจข้อมูล ราคา โปรในคลิปก่อนโพสต์ เพราะบทเขียนโดย AI)', q: ['สิ่งที่ห้ามสั่ง'] },
    { id: 'ban', k: ['ห้าม', 'สั่งได้ไหม', 'เนื้อหาแบบไหน', 'อาหารเสริม', 'ยา', 'รักษา', 'การพนัน'], a: () => `ห้ามสั่งเนื้อหาผิดกฎหมาย หลอกลวง โฆษณาเกินจริง (เช่น อ้างรักษาโรค) แอบอ้างแบรนด์อื่น ลามก รุนแรง พนัน หรือยาเสพติดครับ <a href="${here}terms.html">ดูข้อกำหนด</a>`, q: [] },
    { id: 'privacy', k: ['ปลอดภัย', 'ข้อมูล', 'pdpa', 'ความเป็นส่วนตัว', 'เข้ารหัส'], a: () => `ข้อมูลของคุณ (ชื่อ ช่องทางติดต่อ รายละเอียดงาน แคปชัน) ถูก<b>เข้ารหัส</b>ด้วยกุญแจเฉพาะบัญชี เปิดอ่านได้แค่คุณกับเจ้าของร้าน รูปที่แนบใช้แล้วลบ <a href="${here}privacy.html">อ่านนโยบายความเป็นส่วนตัว</a>`, q: [] },
    { id: 'idea', k: ['ไอเดีย', 'ไม่รู้จะทำ', 'เรื่องอะไร', 'หัวข้อ', 'ตัวอย่าง', 'พิมพ์อะไร'], a: () => `ในห้องทำงานมีปุ่ม <b>เลือกประเภทร้าน</b> (ร้านอาหาร คาเฟ่ เสื้อผ้า ความงาม ฯลฯ) กดแล้วได้ตัวอย่างข้อความ + ปุ่ม <b>💡 ขอไอเดียคลิป</b> ครับ <a href="${here}app.html">ไปห้องทำงาน →</a>`, q: [] },
    { id: 'ref', k: ['ชวนเพื่อน', 'แนะนำเพื่อน', 'ส่วนลด', 'โค้ด'], a: () => 'ตอนนี้ยังไม่มีโปรชวนเพื่อนครับ แต่มี <b>โปรเปิดร้าน</b> ซื้อแพ็ก 10 เครดิตขึ้นไปแถมเครดิตฟรีถึง 31 ธ.ค. ดูได้ที่ <a href="./#plans">ตารางราคา</a>' },
    { id: 'month', k: ['รายเดือน', 'subscription', 'ทุกเดือน', 'ทุกวัน'], a: () => '<b>แพ็กรายเดือน 349 บาท = 30 เครดิต</b> ใช้ภายใน 30 วัน เหมาะกับร้านที่ลงคลิปทุกวันครับ (ไม่ตัดเงินอัตโนมัติ หมดเดือนกดซื้อใหม่เองได้)', q: ['ราคาแพ็กอื่น'] },
    { id: 'series', k: ['ชุด', 'หลายคลิป', 'ทีเดียว', 'พร้อมกัน', 'ต่อวัน', 'วันละ'], a: () => 'สั่งได้วันละสูงสุด 3 คลิปครับ เลือก <b>"ชุด 3 คลิป"</b> ได้ = เรื่องเดียวกัน เล่า 3 มุม ไว้โพสต์ต่อเนื่อง 3 วัน (ใช้ 3 เครดิต ถ้าทำได้ไม่ครบระบบคืนเครดิตส่วนที่ขาด)', q: [] },
    { id: 'how', k: ['ใช้ยังไง', 'เริ่มยังไง', 'ทำยังไง', 'ขั้นตอน', 'สั่งยังไง', 'วิธี'], a: () => `ง่ายมาก 3 ขั้นครับ<br>1) <a href="${here}pay.html">เพิ่มเครดิต</a> สแกนจ่าย แนบสลิป → ได้รหัส<br>2) เข้าห้องทำงาน พิมพ์เรื่องที่อยากได้ เลือกสไตล์/ตัวละคร<br>3) รอ 10–15 นาที กดดาวน์โหลดไปโพสต์`, q: ['ราคา', 'ทดลอง 19 บาทได้อะไร'] },
    { id: 'human', k: ['คุยกับคน', 'แอดมิน', 'เจ้าของ', 'ติดต่อ', 'เบอร์', 'line', 'ไลน์', 'ร้องเรียน', 'ปัญหา', 'ช่วยด้วย'], a: () => 'ได้เลยครับ กด <b>"ส่งถึงเจ้าของร้าน"</b> ด้านล่าง พิมพ์เรื่องที่ต้องการ ร้านได้รับแจ้งเตือนทันทีในมือถือ', q: ['ส่งถึงเจ้าของร้าน'], h: 1 },
    { id: 'hi', k: ['สวัสดี', 'หวัดดี', 'hello', 'hi', 'ดีครับ', 'ดีค่ะ', 'อยู่ไหม'], a: () => 'สวัสดีครับ 🤖 ผมน้องสมอง ผู้ช่วยร้าน ถามเรื่องราคา การจ่ายเงิน การสั่งคลิป หรือปัญหาการใช้งานได้เลยครับ', q: ['ราคา', 'ใช้ยังไง', 'จ่ายเงินยังไง'] },
    { id: 'thx', k: ['ขอบคุณ', 'ขอบใจ', 'โอเค', 'ok', 'เข้าใจแล้ว'], a: () => 'ยินดีครับ 😊 มีอะไรถามได้ตลอดนะครับ', q: [] },
  ];
  const norm = s => String(s).toLowerCase().replace(/\s+/g, '');
  function answer(text) {
    const t = norm(text); let best = null, sc = 0;
    for (const x of A) { let s = 0; for (const k of x.k) if (t.includes(norm(k))) s += k.length; if (s > sc) { sc = s; best = x } }
    return best;
  }

  /* ---------- หน้าตา ---------- */
  const css = `
.cbfab{position:fixed;right:14px;bottom:14px;z-index:45;display:flex;align-items:center;gap:8px;border:0;border-radius:999px;background:#ffd400;color:#0d0f14;font:800 15px Prompt,sans-serif;padding:12px 16px;box-shadow:0 10px 30px rgba(0,0,0,.4);cursor:pointer}
body:has(#guide:not([hidden])) .cbfab{bottom:100px}
.cbfab b{position:absolute;top:-4px;right:-4px;min-width:20px;height:20px;border-radius:10px;background:#ff5d5d;color:#fff;font-size:12px;display:grid;place-items:center}
.cbfab:focus-visible,.cbw button:focus-visible{outline:3px solid #3fd3ff;outline-offset:2px}
.cbw{position:fixed;right:12px;bottom:12px;z-index:60;width:min(380px,calc(100vw - 24px));height:min(600px,calc(100dvh - 24px));display:flex;flex-direction:column;background:#11141c;border:1px solid #2a3142;border-radius:20px;box-shadow:0 20px 60px rgba(0,0,0,.6);overflow:hidden;font:15px/1.55 "IBM Plex Sans Thai",system-ui,sans-serif;color:#e9ebf0}
.cbh{display:flex;align-items:center;gap:10px;padding:12px 14px;background:#0d0f14;border-bottom:1px solid #2a3142}.cbh img{width:36px;height:36px;border-radius:50%;background:#ffd400}
.cbh div{flex:1;line-height:1.2}.cbh small{color:#9aa3b5;font-size:12px}.cbh button{all:unset;cursor:pointer;font-size:22px;padding:4px 8px;color:#9aa3b5}
.cbl{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:8px}
.cbm{max-width:86%;padding:9px 12px;border-radius:16px;word-wrap:break-word}.cbm a{color:#ffd400}
.cbm.b{align-self:flex-start;background:#1c2130;border-bottom-left-radius:4px}.cbm.u{align-self:flex-end;background:#ffd400;color:#0d0f14;border-bottom-right-radius:4px}
.cbm.o{align-self:flex-start;background:#123b2a;border:1px solid #2fd27a;border-bottom-left-radius:4px}.cbm.o i{display:block;font-style:normal;font-size:12px;color:#7ee2ad}
.cbq{display:flex;flex-wrap:wrap;gap:6px;padding:0 12px 8px}.cbq button{border:1px solid #3a4356;background:none;color:#e9ebf0;border-radius:999px;padding:6px 12px;font:600 13px "IBM Plex Sans Thai",sans-serif;cursor:pointer}
.cbq button.h{border-color:#ffd400;color:#ffd400}
.cbf{display:flex;gap:8px;padding:10px;border-top:1px solid #2a3142;background:#0d0f14}.cbf input{flex:1;min-width:0;background:#171b26;border:1px solid #2a3142;border-radius:999px;color:#fff;padding:10px 14px;font:15px "IBM Plex Sans Thai",sans-serif}
.cbf button{border:0;border-radius:999px;background:#ffd400;color:#0d0f14;font:800 15px Prompt,sans-serif;padding:0 16px;cursor:pointer}
.cbho{margin:0 12px 10px;padding:10px;border:1px dashed #ffd400;border-radius:14px;display:grid;gap:6px}.cbho textarea,.cbho input{background:#171b26;border:1px solid #2a3142;border-radius:10px;color:#fff;padding:8px 10px;font:14px "IBM Plex Sans Thai",sans-serif;resize:vertical}
.cbho button{border:0;border-radius:999px;background:#ffd400;color:#0d0f14;font:800 14px Prompt,sans-serif;padding:9px;cursor:pointer}
@media (prefers-reduced-motion:no-preference){.cbm{animation:cbin .18s ease-out}@keyframes cbin{from{opacity:0;transform:translateY(6px)}}}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const fab = document.createElement('button'); fab.className = 'cbfab'; fab.type = 'button'; fab.setAttribute('aria-label', 'เปิดแชทติดต่อสอบถาม'); fab.innerHTML = '💬 สอบถาม';
  const w = document.createElement('section'); w.className = 'cbw'; w.hidden = true; w.setAttribute('role', 'dialog'); w.setAttribute('aria-label', 'แชทติดต่อสอบถาม');
  w.innerHTML = `<div class="cbh"><img src="${here}../brand/sara.png" alt=""><div><b>น้องสมอง · ผู้ช่วยร้าน</b><br><small>ตอบทันที 24 ชม. · ส่งถึงเจ้าของร้านได้</small></div><button type="button" aria-label="ปิดแชท">✕</button></div>
<div class="cbl" aria-live="polite"></div><div class="cbq"></div><div class="cbho" hidden></div>
<form class="cbf"><input maxlength="300" placeholder="พิมพ์คำถาม เช่น ราคาเท่าไหร่" aria-label="พิมพ์คำถาม"><button>ส่ง</button></form>`;
  document.body.append(fab, w);
  const L = w.querySelector('.cbl'), Q = w.querySelector('.cbq'), H = w.querySelector('.cbho'), F = w.querySelector('.cbf'), I = F.querySelector('input');
  const say = (html, who = 'b') => { const d = document.createElement('div'); d.className = 'cbm ' + who; d.innerHTML = html; L.appendChild(d); L.scrollTop = L.scrollHeight };
  const chips = (list, human) => { Q.innerHTML = list.map(q => `<button type="button">${esc(q)}</button>`).join('') + (human ? '<button type="button" class="h">📨 ส่งถึงเจ้าของร้าน</button>' : '') };
  function reply(text) {
    say(esc(text), 'u'); const x = answer(text);
    setTimeout(() => {
      if (x) { say(x.a()); chips(x.q || [], true); if (x.h && /ส่งถึงเจ้าของร้าน|คุยกับคน|แอดมิน/.test(text)) handoff() }
      else { say('ขอโทษครับ คำถามนี้ผมยังตอบไม่ได้ 🙏 ส่งถึงเจ้าของร้านได้เลย ร้านได้รับแจ้งเตือนทันที'); chips(['ราคา', 'ใช้ยังไง'], true); handoff(text) }
    }, 250);
  }
  Q.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if (b.classList.contains('h') || b.textContent === 'ส่งถึงเจ้าของร้าน') { say('📨 ส่งถึงเจ้าของร้าน', 'u'); handoff(); return } reply(b.textContent) });
  F.addEventListener('submit', e => { e.preventDefault(); const t = I.value.trim(); if (!t) return; I.value = ''; reply(t) });

  /* ---------- ส่งถึงเจ้าของร้าน (เข้ารหัส) ---------- */
  let PUB = null;
  async function enc(obj) {
    PUB = PUB || await crypto.subtle.importKey('jwk', await (await fetch(here + 'req_pub.json', { cache: 'no-store' })).json(), { name: 'RSA-OAEP', hash: 'SHA-256' }, false, ['encrypt']);
    const key = crypto.getRandomValues(new Uint8Array(32)), iv = crypto.getRandomValues(new Uint8Array(12));
    const ak = await crypto.subtle.importKey('raw', key, 'AES-GCM', false, ['encrypt']);
    const d = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, ak, new TextEncoder().encode(JSON.stringify(obj)));
    const k = await crypto.subtle.encrypt({ name: 'RSA-OAEP' }, PUB, key);
    const b = x => { const u = new Uint8Array(x); let o = ''; for (let i = 0; i < u.length; i += 8192) o += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(o) };
    return btoa(JSON.stringify({ k: b(k), iv: b(iv), d: b(d) }));
  }
  function handoff(pre = '') {
    const code = ls.get('ss_code');
    H.hidden = false;
    H.innerHTML = `<b>📨 ส่งข้อความถึงเจ้าของร้าน</b><textarea rows="3" maxlength="500" placeholder="เล่าเรื่องที่ต้องการ เช่น โอนแล้วเครดิตไม่ขึ้น เลขออเดอร์ SS...">${esc(pre)}</textarea>
${code ? '<small>✅ ส่งจากบัญชีของคุณ ร้านจะตอบกลับในแชทนี้ และในห้องทำงาน</small>' : '<input maxlength="80" placeholder="ช่องทางให้ร้านติดต่อกลับ (LINE / เบอร์โทร / เฟซบุ๊ก)" aria-label="ช่องทางติดต่อกลับ">'}
<button type="button">ส่งถึงร้าน</button><small style="color:#9aa3b5">ข้อความเข้ารหัสก่อนส่ง</small>`;
    const btn = H.querySelector('button'), ta = H.querySelector('textarea'), ct = H.querySelector('input');
    ta.focus();
    btn.onclick = async () => {
      const msg = ta.value.trim(), contact = ct ? ct.value.trim() : '';
      if (msg.length < 3) { ta.focus(); return }
      if (!code && contact.length < 4) { ct.focus(); ct.placeholder = 'ใส่ช่องทางติดต่อกลับก่อนนะครับ'; return }
      btn.disabled = true; btn.textContent = 'กำลังส่ง…';
      try {
        const body = await enc({ type: 'ask', c: code || '', m: msg, ct: contact, pg: location.pathname.split('/').pop() || 'index', ts: Date.now() });
        const r = await fetch('https://ntfy.sh', { method: 'POST', body: JSON.stringify({ topic: REQ, priority: 1, message: body }) });
        if (!r.ok) throw 0; fetch(KICK, { method: 'POST', mode: 'no-cors', body: 'go' }).catch(() => { });
        H.hidden = true; say(esc(msg), 'u');
        say(code ? '✅ ส่งถึงร้านแล้วครับ ร้านจะตอบกลับในแชทนี้และในห้องทำงาน (ปกติไม่เกินไม่กี่ชั่วโมง)' : '✅ ส่งถึงร้านแล้วครับ ร้านจะติดต่อกลับทางช่องทางที่ให้ไว้');
        ls.set('ss_cb_sent', String(Date.now()));
      } catch (e) { btn.disabled = false; btn.textContent = 'ส่งไม่สำเร็จ ลองอีกครั้ง' }
    };
  }

  /* ---------- คำตอบจากร้าน (ลูกค้าที่ล็อกอิน) ---------- */
  let seen = +ls.get('ss_cb_seen') || 0;
  function ownerMsgs() { const C = window.SS_CUSTOMER; return C && Array.isArray(C.msgs) ? C.msgs.filter(m => m.f === 'o') : [] }
  function badge() { const n = ownerMsgs().filter(m => m.ts * 1000 > seen).length; fab.innerHTML = '💬 สอบถาม' + (n ? `<b>${n}</b>` : ''); }
  window.ssChatRefresh = badge;
  let opened = false;
  function open() {
    w.hidden = false; fab.hidden = true;
    if (!opened) {
      opened = true;
      const C = window.SS_CUSTOMER; const hist = C && Array.isArray(C.msgs) ? C.msgs.slice(-10) : [];
      if (hist.length) { say('<small>ข้อความล่าสุดกับร้าน</small>'); hist.forEach(m => say(m.f === 'o' ? `<i>💬 จากร้าน</i>${esc(m.t)}` : esc(m.t), m.f === 'o' ? 'o' : 'u')) }
      say('สวัสดีครับ 🤖 ผมน้องสมอง ผู้ช่วยร้าน ถามได้เลย หรือแตะคำถามด้านล่างครับ');
      chips(['ราคาเท่าไหร่', 'ใช้ยังไง', 'จ่ายเงินยังไง', 'ทำนานไหม', 'จ่ายแล้วเครดิตไม่ขึ้น'], true);
    }
    seen = Date.now(); ls.set('ss_cb_seen', String(seen)); badge(); setTimeout(() => I.focus(), 50);
    const g = document.getElementById('guide'); if (g) g.hidden = true;
  }
  fab.onclick = open;
  w.querySelector('.cbh button').onclick = () => { w.hidden = true; fab.hidden = false; fab.focus() };
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !w.hidden) { w.hidden = true; fab.hidden = false } });
  if (/[?&]chat=1/.test(location.search)) open();
  badge(); setInterval(badge, 5000);
})();
