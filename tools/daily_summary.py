"""สรุปยอดเมื่อวานส่งเข้ามือถือเจ้าของร้าน วันละครั้ง (หลัง 08:00 น. เวลาไทย)

นับจากข้อมูลสาธารณะในไฟล์ลูกค้า (ยอดเติม ราคา จำนวนคลิป) + จำนวนคนเข้าเว็บ ไม่มีข้อมูลส่วนตัวในข้อความ
ใช้แค่ไลบรารีมาตรฐาน
"""
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARK = ROOT / "customers" / "_summary.json"
TOPIC = os.getenv("NTFY_TOPIC", "")


def day(t: float) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t + 7 * 3600))


def build(yday: str) -> tuple[str, str]:
    sales = n_pay = new_c = clips = 0
    rates = []
    for g in (ROOT / "customers").glob("*.json"):
        if g.name.startswith("_"):
            continue
        try:
            c = json.loads(g.read_text("utf-8"))
        except Exception:
            continue
        if c.get("test"):
            continue
        if day(c.get("created") or 0) == yday:
            new_c += 1
        for t in c.get("topups", []):
            if not t.get("test") and t.get("credits") and t.get("plan") != "gift" and day(t.get("time") or 0) == yday:
                sales += int(t.get("amt") or 0)
                n_pay += 1
        for x in c.get("clips", []):
            if day(x.get("time") or 0) == yday:
                clips += 1
                if x.get("rate"):
                    rates.append(int(x["rate"]))
    try:
        v = json.loads((ROOT / "docs/shop/stats.json").read_text()).get("visits", {}).get(yday, {})
    except Exception:
        v = {}
    th = time.strftime("%d/%m", time.strptime(yday, "%Y-%m-%d"))
    title = f"📊 สรุปร้านเมื่อวาน ({th}) · ฿{sales:,}"
    msg = (f"💰 ยอดขาย ฿{sales:,} ({n_pay} รายการ)\n"
           f"🆕 ลูกค้าใหม่ {new_c} คน\n"
           f"🎬 คลิปที่ทำ {clips} คลิป" + (f" · ดาวเฉลี่ย {sum(rates) / len(rates):.1f}" if rates else "") + "\n"
           f"👀 คนเข้าหน้าร้าน {v.get('index', 0)} · หน้าจ่ายเงิน {v.get('pay', 0)} · ห้องลูกค้า {v.get('app', 0)}")
    return title, msg


def main():
    now = time.time()
    if int(time.strftime("%H", time.gmtime(now + 7 * 3600))) < 8:
        return
    today = day(now)
    try:
        if json.loads(MARK.read_text()).get("d") == today:
            return
    except Exception:
        pass
    title, msg = build(day(now - 86400))
    print(title, msg, sep="\n")
    if TOPIC:
        body = json.dumps({"topic": TOPIC, "title": title, "message": msg, "priority": 3, "tags": ["bar_chart"],
                           "click": "https://otop121za-glitch.github.io/ai-reels-bot/docs/owner.html"}).encode()
        try:
            urllib.request.urlopen(urllib.request.Request("https://ntfy.sh", data=body, method="POST"), timeout=20)
        except Exception as e:
            print("⚠️ ส่งสรุปไม่ได้:", e)
            return
    MARK.write_text(json.dumps({"d": today}))


if __name__ == "__main__":
    main()
