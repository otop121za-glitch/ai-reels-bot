"""สถิติสาธารณะของร้าน -> docs/shop/stats.json (ไม่มีข้อมูลส่วนตัวใดๆ)

- ดาวจริงที่ลูกค้าให้คลิป (นับจาก customers/*.json ฟิลด์ rate)
- จำนวนผู้เข้าชม: หน้าเว็บส่ง "v:<หน้า>" 1 ครั้งต่อเครื่องต่อวันเข้า ntfy หัวข้อ VIS
  ไม่มี IP ไม่มีรหัสเครื่อง เก็บแค่ตัวเลขรายวัน 60 วันล่าสุด
ใช้แค่ไลบรารีมาตรฐาน (รันได้บน runner ทันที ไม่ต้องติดตั้งอะไร)
"""
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQ = os.getenv("REQ_TOPIC", "req-7f3c91b2e4d05a68")
VIS = os.getenv("VIS_TOPIC", "ssv-" + hashlib.sha256(REQ.encode()).hexdigest()[:16])
PAGES = ("index", "pay", "app")


def main():
    out = ROOT / "docs" / "shop" / "stats.json"
    old = json.loads(out.read_text()) if out.exists() else {}
    d = [0] * 5
    for g in (ROOT / "customers").glob("*.json"):
        try:
            for x in json.loads(g.read_text()).get("clips", []):
                r = int(x.get("rate") or 0)
                if 1 <= r <= 5:
                    d[r - 1] += 1
        except Exception:
            pass
    n = sum(d)
    vis = old.get("visits", {})
    vsince = old.get("vsince") or str(int(time.time()) - 43200)
    try:
        with urllib.request.urlopen(f"https://ntfy.sh/{VIS}/json?poll=1&since={vsince}", timeout=20) as r:
            lines = r.read().decode().splitlines()
        for line in lines:
            m = json.loads(line) if line.strip() else {}
            msg = m.get("message") or ""
            if m.get("event") != "message":
                continue
            vsince = m["id"]
            if not msg.startswith("v:") or msg[2:] not in PAGES:
                continue
            day = time.strftime("%Y-%m-%d", time.gmtime(m["time"] + 7 * 3600))
            vis.setdefault(day, {}).setdefault(msg[2:], 0)
            vis[day][msg[2:]] += 1
    except Exception as e:
        print("⚠️ นับผู้เข้าชมไม่ได้:", e)
    vis = dict(sorted(vis.items())[-60:])
    new = {"n": n, "avg": round(sum((i + 1) * k for i, k in enumerate(d)) / n, 2) if n else 0, "d": d,
           "visits": vis, "vsince": vsince}
    if new != old:
        out.write_text(json.dumps(new, ensure_ascii=False, separators=(",", ":")))
        print("📊 อัปเดตสถิติ", {"ratings": n, "today": vis.get(time.strftime("%Y-%m-%d", time.gmtime(time.time() + 7 * 3600)))})


if __name__ == "__main__":
    main()
