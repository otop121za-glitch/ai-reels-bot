/* ปุ่มสตาร์ทหุ่นยนต์ทันที (Google Apps Script · ฟรี)
   หน้าเว็บลูกค้ากดส่งงาน -> สคริปต์นี้สั่ง GitHub ให้เริ่มงาน "รับคำสั่งจากหน้าลูกค้า" ทันที ไม่ต้องรอรอบ 10 นาที
   โทเคน GitHub เก็บใน Script Properties ชื่อ GH_TOKEN (ไม่อยู่ในโค้ด ไม่มีใครเห็น) */
const REPO = 'otop121za-glitch/ai-reels-bot', WF = 'portal-poll.yml';

function doPost(e) { return kick_(); }
function doGet(e) { return kick_(); }

function kick_() {
  const cache = CacheService.getScriptCache();
  if (cache.get('busy')) return out_('wait');          // กันกดรัว: สั่งได้ 1 ครั้ง / 20 วินาที
  cache.put('busy', '1', 20);
  const t = PropertiesService.getScriptProperties().getProperty('GH_TOKEN');
  if (!t) return out_('no-token');
  const r = UrlFetchApp.fetch('https://api.github.com/repos/' + REPO + '/actions/workflows/' + WF + '/dispatches', {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: { Authorization: 'Bearer ' + t, Accept: 'application/vnd.github+json' },
    payload: JSON.stringify({ ref: 'main' })
  });
  return out_(r.getResponseCode() === 204 ? 'ok' : 'error ' + r.getResponseCode());
}

function out_(s) { return ContentService.createTextOutput(s); }

/* กด ▶ Run ที่ฟังก์ชันนี้ 1 ครั้งเพื่อทดสอบ: ดูผลใน Execution log ต้องขึ้น ok */
function test() { CacheService.getScriptCache().remove('busy'); Logger.log(kick_().getContent()); }
