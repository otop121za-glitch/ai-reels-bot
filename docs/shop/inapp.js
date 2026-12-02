/* เปิดเว็บจากในแอป Facebook / Instagram / LINE / TikTok -> แถบ "เปิดใน Chrome"
   เบราว์เซอร์ในแอปเก็บรหัสลูกค้าแยกจาก Chrome: ปุ่มนี้พารหัส (ถ้ามี) ไปด้วยทาง ?_c= แล้วหน้าเว็บลบออกจากแถบที่อยู่ทันที */
(function () {
  const ua = navigator.userAgent || '';
  const app = /FBAN|FBAV|FB_IAB|FBIOS|Instagram/i.test(ua) ? 'Facebook' : /\bLine\//i.test(ua) ? 'LINE'
    : /TikTok|musical_ly|BytedanceWebview|trill/i.test(ua) ? 'TikTok' : '';
  /* รับรหัสที่พามาจากในแอป */
  try {
    const q = new URLSearchParams(location.search), m = (q.get('_c') || '').match(/^SS-[A-Z0-9]{4}-[A-Z0-9]{4}$/i);
    if (m) { localStorage.setItem('ss_code', m[0].toUpperCase()); q.delete('_c'); history.replaceState(null, '', location.pathname + (q.toString() ? '?' + q : '') + location.hash) }
  } catch (e) { }
  if (!app) return;
  try { if (sessionStorage.getItem('ss_inapp_x')) return } catch (e) { }
  const android = /Android/i.test(ua);
  let code = ''; try { code = localStorage.getItem('ss_code') || '' } catch (e) { }
  const q2 = new URLSearchParams(location.search); if (code) q2.set('_c', code);
  const target = location.host + location.pathname + (q2.toString() ? '?' + q2 : '');
  const url = 'https://' + target;
  const css = `.iab{position:fixed;left:0;right:0;top:0;z-index:70;background:#ffd400;color:#0d0f14;padding:10px 12px;display:flex;gap:10px;align-items:center;font:600 14px/1.4 "IBM Plex Sans Thai",system-ui,sans-serif;box-shadow:0 6px 20px rgba(0,0,0,.35)}
.iab b{font-weight:800}.iab .t{flex:1}.iab a,.iab button{flex:none;border:0;border-radius:999px;padding:9px 14px;font:800 14px Prompt,sans-serif;cursor:pointer;text-decoration:none}
.iab a{background:#0d0f14;color:#ffd400}.iab .x{background:none;padding:6px;font-size:18px;color:#0d0f14}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const bar = document.createElement('div'); bar.className = 'iab'; bar.setAttribute('role', 'region'); bar.setAttribute('aria-label', 'เปิดในเบราว์เซอร์');
  if (android) {
    bar.innerHTML = `<span class="t">กำลังเปิดในแอป ${app} · <b>เปิดใน Chrome</b> จะจ่ายเงินและเข้าบัญชีได้ลื่นกว่า</span>
<a href="intent://${target}#Intent;scheme=https;package=com.android.chrome;S.browser_fallback_url=${encodeURIComponent(url)};end">เปิด Chrome</a><button class="x" type="button" aria-label="ปิด">✕</button>`;
  } else {
    bar.innerHTML = `<span class="t">กำลังเปิดในแอป ${app} · แตะ <b>⋯</b> มุมขวา แล้วเลือก <b>"เปิดในเบราว์เซอร์"</b> จะใช้งานลื่นกว่า</span>
<button type="button" class="cp" style="background:#0d0f14;color:#ffd400">คัดลอกลิงก์</button><button class="x" type="button" aria-label="ปิด">✕</button>`;
  }
  const add = () => { document.body.appendChild(bar); document.body.style.paddingTop = bar.offsetHeight + 'px' };
  document.body ? add() : document.addEventListener('DOMContentLoaded', add);
  bar.addEventListener('click', async e => {
    if (e.target.closest('.x')) { bar.remove(); document.body.style.paddingTop = ''; try { sessionStorage.setItem('ss_inapp_x', '1') } catch (x) { } }
    const cp = e.target.closest('.cp');
    if (cp) { try { await navigator.clipboard.writeText(url); cp.textContent = 'คัดลอกแล้ว ✓' } catch (x) { cp.textContent = url } }
  });
})();

/* นับผู้เข้าชมแบบไม่ระบุตัวตน: ส่งแค่ชื่อหน้า 1 ครั้งต่อเครื่องต่อวัน (ไม่มีรหัส ไม่มีชื่อ ไม่มีข้อมูลเครื่อง) */
(function () {
  try {
    const pg = /pay\.html/.test(location.pathname) ? 'pay' : /app\.html/.test(location.pathname) ? 'app' : 'index';
    if (/^(localhost|127\.)/.test(location.hostname)) return;
    const d = new Date(Date.now() + 7 * 36e5).toISOString().slice(0, 10), k = 'ss_v_' + pg;
    if (localStorage.getItem(k) === d) return;
    localStorage.setItem(k, d);
    fetch('https://ntfy.sh/ssv-f8839dc10ebe867f', { method: 'POST', body: 'v:' + pg, headers: { 'Priority': '1' }, keepalive: true }).catch(() => { });
  } catch (e) { }
})();
