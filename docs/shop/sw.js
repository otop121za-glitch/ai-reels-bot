/* ติดตั้งเป็นแอป: เก็บหน้าหลักไว้เปิดเร็ว · ข้อมูลลูกค้า/สถานะงาน/บริการภายนอก ดึงสดจากเน็ตเสมอ (ไม่แคช) */
const V = 'ss-v3', SHELL = ['./', 'app.html', 'pay.html', 'bgfx.js', 'custcrypt.js', 'charmaker.js', 'qr.js', 'workroom.js', 'icons/icon-192.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).catch(() => {})); self.skipWaiting() });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== V).map(x => caches.delete(x))))); self.clients.claim() });
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || /\/customers\/|history\.json|\.json$/.test(u.pathname)) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const c = r.clone(); caches.open(V).then(x => x.put(e.request, c)) } return r })
    .catch(() => caches.match(e.request)));
});
