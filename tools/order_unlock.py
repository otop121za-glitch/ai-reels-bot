"""ลูกค้าจ่ายครบ -> ปลดล็อกไฟล์เต็ม (ไม่มีลายน้ำ) ในหน้าส่งงาน"""
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["MEDIA_TAG"] = "orders"
from bot import media, notify, youtube  # noqa: E402

OID = os.environ["ORDER_ID"].strip()
f = ROOT / "orders" / f"{OID}.json"
if not f.exists():
    sys.exit(f"❌ ไม่พบออเดอร์ {OID}")
order = json.loads(f.read_text("utf-8"))
out = ROOT / "output"
out.mkdir(exist_ok=True)
for c in order["clips"]:
    if c.get("full") or not c.get("enc"):
        continue
    data = youtube._fernet().decrypt(requests.get(c["enc"], timeout=300).content)
    p = out / f"{OID}-{c['n']}-{os.urandom(4).hex()}.mp4"
    p.write_bytes(data)
    c["full"] = media.upload(p)
    print(f"🔓 คลิปที่ {c['n']}: {c['full']}", flush=True)
order["paid"] = True
f.write_text(json.dumps(order, ensure_ascii=False, indent=1), "utf-8")
url = f"https://otop121za-glitch.github.io/ai-reels-bot/docs/shop/order.html?id={OID}"
notify.send(f"🔓 ปลดล็อกไฟล์เต็มแล้ว · {order.get('customer')}", "ลูกค้าดาวน์โหลดไฟล์เต็มได้แล้ว แตะเพื่อเปิดหน้าส่งงาน",
            url=url, priority=4, tags="unlock")
print("✅ ปลดล็อกแล้ว", url)
