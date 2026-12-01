"""เพิ่มลูกค้า (หลังเช็กว่าเงินเข้าแล้ว) -> สร้างรหัสเข้าใช้ ส่งเข้ามือถือเจ้าของร้าน (ไม่พิมพ์รหัสใน log)"""
import hashlib
import json
import os
import secrets
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import notify  # noqa: E402

ALPH = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def cid(code: str) -> str:
    return hashlib.sha256(code.strip().upper().replace(" ", "").encode()).hexdigest()[:16]


if __name__ == "__main__":
    name = os.environ["CUSTOMER"].strip()
    credits = int(os.getenv("CREDITS", "3") or 3)
    days = int(os.getenv("DAYS", "30") or 30)
    code = "SS-" + "".join(secrets.choice(ALPH) for _ in range(4)) + "-" + "".join(secrets.choice(ALPH) for _ in range(4))
    i = cid(code)
    f = ROOT / "customers" / f"{i}.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps({"id": i, "customer": name, "credits": credits, "expires": time.time() + days * 86400,
                             "created": time.time(), "paid": True, "clips": [], "queue": []}, ensure_ascii=False, indent=1), "utf-8")
    url = "https://otop121za-glitch.github.io/ai-reels-bot/docs/shop/app.html"
    ok = notify.send(f"🔑 รหัสลูกค้าใหม่ · {name}",
                     f"รหัสเข้าใช้: {code}\n{credits} คลิป · ใช้ได้ {days} วัน\n\nส่งให้ลูกค้า:\nเข้าใช้ที่ {url}\nรหัส {code}",
                     url=url, priority=5, tags="key")
    print("✅ สร้างลูกค้าแล้ว · ส่งรหัสเข้ามือถือ" + ("แล้ว" if ok else " ไม่สำเร็จ (ตั้ง NTFY_TOPIC ก่อน)"))
    if not ok:
        sys.exit(1)
