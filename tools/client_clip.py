"""ทำคลิปให้ลูกค้า -> หน้าส่งงาน docs/shop/order.html?id=...
ไฟล์ตัวอย่าง (ติดลายน้ำ) เปิดดูได้ทันที · ไฟล์เต็มเก็บแบบเข้ารหัส ปลดล็อกด้วย tools/order_unlock.py เมื่อลูกค้าจ่ายครบ"""
import json
import os
import random
import string
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OID = os.getenv("ORDER_ID", "").strip() or ("SS" + datetime.now().strftime("%y%m%d") + "-" +
                                            "".join(random.choices(string.ascii_uppercase + string.digits, k=4)))
os.environ["CLIENT_ORDER"] = OID
os.environ["MEDIA_TAG"] = "orders"
CUSTOMER = os.getenv("CUSTOMER", "ลูกค้า").strip()
os.environ["PAGE_NAME"] = os.getenv("CHANNEL_NAME", "").strip() or CUSTOMER  # ชื่อช่องที่ลูกค้าตั้งเอง (หัวคลิป/ปก)
BRIEF = os.getenv("BRIEF", "").strip()
COUNT = max(1, min(5, int(os.getenv("COUNT", "1") or 1)))
PRICE = float(os.getenv("PRICE", "0") or 0)
DEPOSIT = float(os.getenv("DEPOSIT", "0") or 0)
PAID = os.getenv("PAID") == "1"  # ลูกค้าแพ็กเกจ (จ่ายแล้ว): ส่งไฟล์เต็มทันที
ODIR = os.getenv("ORDERS_DIR", "orders")

from bot import agent, media, notify, youtube  # noqa: E402

FONT = "/usr/share/fonts/opentype/tlwg/Loma-Bold.otf"
SITE = "https://otop121za-glitch.github.io/ai-reels-bot"


def watermark(src: Path, dst: Path):
    t1, t2 = "ตัวอย่าง · PREVIEW", "สมองสะดุ้ง AI Studio"
    k = ROOT / "web/fonts/Kanit-Bold.ttf"  # ฟอนต์ไทยในเครื่องหุ่นยนต์บางรุ่นขึ้นเป็นกล่อง -> ใช้ Kanit ใน repo
    FONT = str(k) if k.exists() else globals()["FONT"]
    vf = (f"scale=540:-2,drawtext=fontfile={FONT}:text='{t1}':fontsize=46:fontcolor=white@0.42:"
          f"borderw=2:bordercolor=black@0.35:x=(w-tw)/2:y=h*0.30,"
          f"drawtext=fontfile={FONT}:text='{t2}':fontsize=30:fontcolor=white@0.42:"
          f"borderw=2:bordercolor=black@0.35:x=(w-tw)/2:y=h*0.30+60,"
          f"drawtext=fontfile={FONT}:text='{t1}':fontsize=46:fontcolor=white@0.35:x=(w-tw)/2:y=h*0.68")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "30", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                    str(dst)], check=True)


def brand_end(src: Path, dst: Path, logo: str, name: str) -> bool:
    """การ์ดท้ายคลิป 3 วินาที: โลโก้ + ชื่อร้าน/ช่องทางติดต่อของลูกค้า (ค่อยๆ ปรากฏ)"""
    if not (logo and Path(logo).exists()) and not name:
        return False
    font = ROOT / "web/fonts/Kanit-Bold.ttf"
    font = str(font) if font.exists() else FONT
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                       capture_output=True, text=True)
    d = float(r.stdout.strip() or 0)
    if d < 6:
        return False
    t0 = d - 3.0
    en = f"enable='gte(t,{t0:.2f})'"
    chain = f"[0:v]drawbox=x=0:y=ih*0.14:w=iw:h=ih*0.40:color=black@0.62:t=fill:{en}[b0]"
    inputs = ["-i", str(src)]
    last = "[b0]"
    if logo and Path(logo).exists():
        inputs += ["-loop", "1", "-t", f"{d:.2f}", "-i", logo]
        chain += (f";[1:v]scale='min(420,iw)':-1,format=rgba,fade=in:st={t0:.2f}:d=0.5:alpha=1[lg]"
                  f";{last}[lg]overlay=(W-w)/2:H*0.29-h/2:shortest=1:{en}[b1]")
        last = "[b1]"
    if name:
        tf = dst.with_suffix(".txt")
        tf.write_text(name[:60], "utf-8")
        y = "h*0.45" if logo else "h*0.32"
        chain += (f";{last}drawtext=fontfile={font}:textfile={tf}:fontsize=58:fontcolor=white:borderw=4:bordercolor=black@0.8:"
                  f"x=(w-text_w)/2:y={y}:alpha='min(1,(t-{t0:.2f})/0.5)':{en}[b2]")
        last = "[b2]"
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain, "-map", last, "-map", "0:a?",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy", "-movflags", "+faststart",
                        str(dst)], check=True, timeout=300)
        return dst.exists() and dst.stat().st_size > 10000
    except Exception as e:
        print(f"⚠️ ใส่โลโก้ท้ายคลิปไม่สำเร็จ: {e}", flush=True)
        return False


def thumb(src: Path, dst: Path):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.5", "-i", str(src), "-frames:v", "1",
                    "-vf", "scale=360:-2", "-q:v", "4", str(dst)], check=True)


f = ROOT / ODIR / f"{OID}.json"
from tools import custstore as CS  # noqa: E402
order = CS.load(f) if f.exists() else {
    "id": OID, "customer": CUSTOMER, "created": time.time(), "price": PRICE, "deposit": DEPOSIT,
    "paid": False, "revisions": 2, "clips": []}
if PRICE:
    order["price"], order["deposit"] = PRICE, DEPOSIT
done = []
for i in range(COUNT):
    topic = BRIEF + (f" (คลิปที่ {len(order['clips']) + 1}: เล่ามุมใหม่ ไม่ซ้ำคลิปก่อน)" if i or order["clips"] else "")
    job = agent.run_agent(f"{OID}-{i}", topic=topic, publish=False)
    res = (job or {}).get("result") or {}
    path = Path(res.get("client_path") or "/nonexistent")
    if not path.is_file():
        print(f"❌ คลิปที่ {i + 1} ทำไม่สำเร็จ", flush=True)
        continue
    n = len(order["clips"]) + 1
    out = ROOT / "output"
    if os.getenv("BRAND_LOGO") or os.getenv("BRAND_NAME"):
        b = out / f"{OID}-{n}-brand.mp4"
        if brand_end(path, b, os.getenv("BRAND_LOGO", ""), os.getenv("BRAND_NAME", "").strip()):
            print("🏷️ ใส่โลโก้/ชื่อร้านท้ายคลิปแล้ว", flush=True)
            path = b
    pv, th, enc = out / f"{OID}-{n}-preview.mp4", out / f"{OID}-{n}.jpg", out / f"{OID}-{n}-full.enc"
    thumb(path, th)
    if PAID:
        full = out / f"{OID}-{n}-{os.urandom(4).hex()}.mp4"
        full.write_bytes(path.read_bytes())
        u = media.upload(full)
        clip = {"n": n, "title": res.get("title") or f"คลิปที่ {n}", "duration": res.get("duration"), "time": time.time(),
                "preview": u, "thumb": media.upload(th), "enc": None, "full": u, "caption": res.get("caption") or ""}
    else:
        watermark(path, pv)
        enc.write_bytes(youtube._fernet().encrypt(path.read_bytes()))
        clip = {"n": n, "title": res.get("title") or f"คลิปที่ {n}", "duration": res.get("duration"), "time": time.time(),
                "preview": media.upload(pv), "thumb": media.upload(th), "enc": media.upload(enc), "full": None}
    order["clips"].append(clip)
    done.append(clip["title"])
    print(f"✅ คลิปที่ {n}: {clip['title']}", flush=True)
f.parent.mkdir(exist_ok=True)
CS.save(f, order) if ODIR == "customers" else f.write_text(json.dumps(order, ensure_ascii=False, indent=1), "utf-8")
url = f"{SITE}/docs/shop/order.html?id={OID}"
print(f"\n🔗 หน้าส่งงาน: {url}", flush=True)
gh = os.getenv("GITHUB_STEP_SUMMARY")
if gh:
    open(gh, "a").write(("## งานลูกค้า\n\n" if ODIR == "customers" else f"## งานของ {CUSTOMER}\n\nหน้าส่งงาน: {url}\n\n") + "\n".join(f"- {t}" for t in done))
if os.getenv("NOTIFY") != "0":
    notify.send(f"✅ คลิปลูกค้าเสร็จ · {CUSTOMER}" if done else f"❌ ทำคลิปลูกค้าไม่สำเร็จ · {CUSTOMER}",
    (f"{len(done)} คลิป: " + ", ".join(done) + "\nแตะเพื่อเปิดหน้าส่งงาน แล้วแชร์ลิงก์ให้ลูกค้า") if done
    else "ลองกดทำใหม่อีกครั้ง หรือส่งรายละเอียดให้ผู้ช่วย AI ดู",
    url=url if done else "", priority=5, tags="white_check_mark" if done else "warning")
sys.exit(0 if done else 1)
