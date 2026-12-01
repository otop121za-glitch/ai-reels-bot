"""เชื่อมช่อง YouTube กับบอท (ทำบนมือถือได้): ขอรหัส -> เจ้าของช่องเปิด google.com/device ใส่รหัส -> ได้สิทธิ์อัปโหลด
เก็บสิทธิ์แบบเข้ารหัสไว้ที่ youtube/<page>.enc (ไม่พิมพ์ token ออกมาใน log)"""
import os
import sys
import time
from pathlib import Path

import requests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import youtube  # noqa: E402

page = (os.getenv("PAGE") or "all").strip()
if not (youtube.CID and youtube.CSEC):
    sys.exit("❌ ยังไม่ได้ใส่ YT_CLIENT_ID / YT_CLIENT_SECRET ใน GitHub Secrets")
if not youtube.CSEC.startswith("GOCSPX-"):
    sys.exit(f"❌ YT_CLIENT_SECRET ไม่ถูกรูปแบบ (ต้องขึ้นต้นด้วย GOCSPX- · ตอนนี้ยาว {len(youtube.CSEC)} ตัว"
             f"{' และดูเหมือนเป็น Client ID' if 'googleusercontent' in youtube.CSEC else ''}) — คัดลอกรหัสลับมาใส่ใหม่")
r = requests.post("https://oauth2.googleapis.com/device/code", timeout=30,
                  data={"client_id": youtube.CID, "scope": "https://www.googleapis.com/auth/youtube"})
if r.status_code != 200:
    sys.exit(f"❌ ขอรหัสไม่ได้ ({r.status_code}): {r.text[:300]}\n"
             "เช็กว่า OAuth client เป็นชนิด 'TVs and Limited Input devices' และเปิด YouTube Data API v3 แล้ว")
d = r.json()
bar = "=" * 46
print(f"\n{bar}\n📱 เปิดลิงก์นี้ในมือถือ:  {d['verification_url']}\n\n🔑 ใส่รหัส:  {d['user_code']}\n\n"
      f"แล้วเลือกบัญชี/ช่อง YouTube ของเพจ '{page}' กดอนุญาต\n(มีเวลา {d['expires_in'] // 60} นาที)\n{bar}\n", flush=True)
REPO, GT = os.getenv("GITHUB_REPOSITORY"), os.getenv("GITHUB_TOKEN")
issue = None
if REPO and GT:  # ส่งรหัสไปที่ Issue ด้วย (log ของ Actions ดูสดบนมือถือยาก) — รหัสใช้ได้ครั้งเดียว/หมดอายุ 30 นาที
    try:
        issue = requests.post(f"https://api.github.com/repos/{REPO}/issues", timeout=30,
                              headers={"Authorization": f"Bearer {GT}"},
                              json={"title": f"🔑 รหัสเชื่อม YouTube: {d['user_code']}",
                                    "body": f"เปิด {d['verification_url']} แล้วใส่รหัส **{d['user_code']}** (หมดอายุใน 30 นาที)"}).json().get("number")
    except Exception:
        pass


def close_issue():
    if issue:
        requests.patch(f"https://api.github.com/repos/{REPO}/issues/{issue}", timeout=30,
                       headers={"Authorization": f"Bearer {GT}"}, json={"state": "closed", "title": "🔑 รหัสเชื่อม YouTube (ใช้แล้ว/หมดอายุ)"})


import atexit  # noqa: E402
atexit.register(close_issue)
end = time.time() + d["expires_in"]
wait = d.get("interval", 5)
while time.time() < end:
    time.sleep(wait)
    t = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": youtube.CID, "client_secret": youtube.CSEC, "device_code": d["device_code"],
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}).json()
    err = t.get("error")
    if err == "authorization_pending":
        continue
    if err == "slow_down":
        wait += 5
        continue
    if err:
        sys.exit(f"❌ {err}: {t.get('error_description', '')}")
    rt = t.get("refresh_token")
    if not rt:
        sys.exit("❌ ไม่ได้ refresh token (ลองเชื่อมใหม่อีกครั้ง)")
    ch = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=30, params={"part": "snippet", "mine": "true"},
                      headers={"Authorization": f"Bearer {t['access_token']}"}).json()
    name = (ch.get("items") or [{}])[0].get("snippet", {}).get("title")
    if not name:
        sys.exit("❌ บัญชีนี้ยังไม่มีช่อง YouTube — สร้างช่องในแอป YouTube ก่อน แล้วเชื่อมใหม่")
    youtube.DIR.mkdir(exist_ok=True)
    (youtube.DIR / f"{page}.enc").write_bytes(youtube.seal(rt))
    print(f"✅ เชื่อมช่อง '{name}' กับเพจ '{page}' เรียบร้อย", flush=True)
    sys.exit(0)
sys.exit("⌛ หมดเวลา ยังไม่ได้กดอนุญาต — กดรันใหม่ได้เลย")
