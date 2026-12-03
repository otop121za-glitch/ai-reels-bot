/* หน้าร้าน: คำวิ่งแบบพิมพ์ดีด + แถบสั่งซื้อติดล่างจอ + ราคาเรืองแสง */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* 1) คำวิ่ง "ให้ ร้านอาหาร / คาเฟ่ / ..." */
  const el = document.getElementById('rotw');
  const W = ['ร้านอาหาร', 'คาเฟ่', 'ร้านเสื้อผ้า', 'ร้านขนม', 'แม่ค้าออนไลน์', 'ร้านเสริมสวย', 'ช่อง TikTok', 'นายหน้าบ้าน', 'คลินิก', 'ร้านของคุณ'];
  if (el && !reduce) {
    let i = 0, j = W[0].length, del = true, wait = 1400;
    const tick = () => {
      const w = W[i];
      if (wait > 0) { wait -= 60; return setTimeout(tick, 60) }
      if (del) { j--; el.textContent = w.slice(0, j); if (j <= 0) { del = false; i = (i + 1) % W.length } return setTimeout(tick, 45) }
      const n = W[i]; j++; el.textContent = n.slice(0, j);
      if (j >= n.length) { del = true; wait = i === W.length - 1 ? 2600 : 1400 }
      setTimeout(tick, 85);
    };
    setTimeout(tick, 1200);
  } else if (el) el.textContent = 'ร้านของคุณ';

  /* 2) แถบสั่งซื้อติดล่างจอ: โผล่เมื่อเลื่อนผ่านปุ่มบนสุด และหลบเมื่อเห็นตารางราคาอยู่แล้ว */
  const stk = document.getElementById('stk'), cta = document.querySelector('.hero .cta'), plans = document.getElementById('plans'), fin = document.querySelector('.final');
  if (stk && cta && 'IntersectionObserver' in window) {
    stk.hidden = false;
    let pastHero = false, seePlans = false, seeFinal = false;
    const upd = () => { const on = pastHero && !seePlans && !seeFinal; stk.classList.toggle('on', on); document.body.classList.toggle('stkon', on); stk.setAttribute('aria-hidden', String(!on)); stk.querySelector('a').tabIndex = on ? 0 : -1 };
    new IntersectionObserver(([e]) => { pastHero = !e.isIntersecting && e.boundingClientRect.top < 0; upd() }).observe(cta);
    if (plans) new IntersectionObserver(([e]) => { seePlans = e.isIntersecting; upd() }, { rootMargin: '0px 0px -40% 0px' }).observe(plans.querySelector('.packs') || plans);
    if (fin) new IntersectionObserver(([e]) => { seeFinal = e.isIntersecting; upd() }).observe(fin);
    upd();
  }

  /* 3) ราคาเรืองแสง + การ์ดแพ็กเด้งเข้า */
  document.querySelectorAll('.pack .price, .pack b').forEach(x => { if (/\d/.test(x.textContent)) x.classList.add('pricefx') });
})();
