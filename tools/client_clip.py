"""ทำคลิปให้ลูกค้า -> หน้าส่งงาน docs/shop/order.html?id=...
ไฟล์ตัวอย่าง (ติดลายน้ำ) เปิดดูได้ทันที · ไฟล์เต็มเก็บแบบเข้ารหัส ปลดล็อกด้วย tools/order_unlock.py เมื่อลูกค้าจ่ายครบ"""
import json
import os
import random
import string
import subprocess
import re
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


def _qr_url(text: str) -> str:
    """หาช่องทางที่สแกนได้จากชื่อร้าน/ช่องทางติดต่อ: LINE @id -> ลิงก์เพิ่มเพื่อน, หรือเว็บไซต์"""
    t = text or ""
    m = re.search(r"https?://[^\s·,]+", t)
    if m:
        return m.group(0)
    m = re.search(r"(?:LINE|Line|line|ไลน์)\s*(?:ID|id)?\s*[:：]?\s*(@?[A-Za-z0-9._\-]{3,30})", t)
    if m:
        lid = m.group(1)
        return f"https://line.me/R/ti/p/{lid}" if lid.startswith("@") else f"https://line.me/ti/p/~{lid}"
    m = re.search(r"\b([a-z0-9-]+\.(?:com|co\.th|in\.th|net|shop|store|dev))\b", t, re.I)
    return f"https://{m.group(1)}" if m else ""


def _qr_matrix(url: str):
    try:
        r = subprocess.run(["node", str(ROOT / "tools/qrmatrix.js"), url], capture_output=True, text=True, timeout=20)
        m = json.loads(r.stdout)
        return m if m and all(len(x) == len(m) for x in m) else None
    except Exception as e:
        print(f"⚠️ ทำ QR ไม่ได้: {e}", flush=True)
        return None


def _end_card(w: int, h: int, logo: str, name: str, out: Path) -> bool:
    """การ์ดปิดท้ายแบบเต็มจอ พื้นสะอาด: โลโก้ลูกค้ากลางจอ + ชื่อร้าน/ช่องทางติดต่อ"""
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
        bold = ROOT / "web/fonts/Kanit-Bold.ttf"
        C = Image.new("RGBA", (w, h), (13, 15, 20, 255))
        g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((w * .5 - w * .55, h * .36 - w * .55, w * .5 + w * .55, h * .36 + w * .55), fill=(255, 212, 0, 70))
        C.alpha_composite(g.filter(ImageFilter.GaussianBlur(int(w * .2))))
        d = ImageDraw.Draw(C)
        cy = h * .40
        if logo and Path(logo).exists():
            lg = Image.open(logo).convert("RGBA")
            s = int(w * .46)
            k = s / max(lg.width, lg.height)  # ขยาย/ย่อให้พอดีกรอบ (โลโก้เล็กก็ไม่จิ๋ว)
            lg = lg.resize((max(1, int(lg.width * k)), max(1, int(lg.height * k))), Image.LANCZOS)
            pad = int(w * .05)
            bw, bh = lg.width + pad * 2, lg.height + pad * 2
            x0, y0 = int((w - bw) / 2), int(cy - bh / 2)
            d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), int(w * .05), fill=(255, 255, 255, 255))
            C.alpha_composite(lg, (x0 + pad, y0 + pad))
            ty = y0 + bh + int(h * .06)
        else:
            ty = int(h * .45)
        if name:
            f = ImageFont.truetype(str(bold) if bold.exists() else FONT, int(w * .062))
            words, lines, cur = name.replace(" · ", " ·\u00a0").split(" "), [], ""
            for wd in words:  # ตัดบรรทัดตามช่องว่าง ไม่เกินความกว้างจอ
                t = (cur + " " + wd).strip()
                if cur and d.textlength(t, font=f) > w * .86:
                    lines.append(cur)
                    cur = wd
                else:
                    cur = t
            lines.append(cur)
            for i, ln in enumerate(lines[:3]):
                ln = ln.replace("\u00a0", " ").strip(" ·")
                d.text((w / 2, ty + i * int(w * .085)), ln, font=f, fill=(255, 255, 255) if i == 0 else (255, 212, 0), anchor="mm")
            ty += len(lines[:3]) * int(w * .085)
        url = _qr_url(name)
        mat = _qr_matrix(url) if url else None
        if mat:  # QR ร้าน: ลูกค้าสแกนแล้วไปแชท LINE / หน้าร้านได้เลย
            n = len(mat)
            qs = int(w * .27)
            cell = max(1, qs // (n + 4))
            qs = cell * (n + 4)
            qy = max(int(ty + h * .01), int(h * .70) - qs // 2)
            qy = min(qy, int(h * .93) - qs - int(w * .06))
            qx = int((w - qs) / 2)
            d.rounded_rectangle((qx - 8, qy - 8, qx + qs + 8, qy + qs + 8), int(w * .02), fill=(255, 255, 255, 255))
            for r, row in enumerate(mat):
                for c, v in enumerate(row):
                    if v == "1":
                        d.rectangle((qx + (c + 2) * cell, qy + (r + 2) * cell, qx + (c + 3) * cell - 1, qy + (r + 3) * cell - 1), fill=(0, 0, 0, 255))
            fs = ImageFont.truetype(str(bold) if bold.exists() else FONT, int(w * .036))
            d.text((w / 2, qy + qs + int(w * .05)), "สแกนเพื่อสั่งซื้อ", font=fs, fill=(255, 212, 0), anchor="mm")
        C.convert("RGB").save(out)
        return True
    except Exception as e:
        print(f"⚠️ ทำการ์ดท้ายคลิปไม่ได้: {e}", flush=True)
        return False


def feed45(src: Path, dst: Path) -> bool:
    """9:16 -> 4:5 (1080x1350): คลิปเต็มความสูงตรงกลาง + พื้นหลังเบลอจากคลิปเดียวกัน (ไม่ตัดซับ/ราคา)"""
    try:
        fc = ("[0:v]split[a][b];[a]scale=1080:1350:force_original_aspect_ratio=increase,crop=1080:1350,gblur=sigma=28,"
              "eq=brightness=-0.08[bg];[b]scale=-2:1350[fg];[bg][fg]overlay=(W-w)/2:0,setsar=1,format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", fc, "-map", "[v]", "-map", "0:a?",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "copy", "-movflags", "+faststart", str(dst)],
                       check=True, timeout=600)
        return dst.exists() and dst.stat().st_size > 10000
    except Exception as e:
        print(f"⚠️ ทำไฟล์ 4:5 ไม่สำเร็จ: {e}", flush=True)
        return False


def brand_end(src: Path, dst: Path, logo: str, name: str) -> bool:
    """การ์ดท้ายคลิป 4.5 วินาที: พื้นเต็มจอสะอาด (ไม่ทับภาพเดิม) + โลโก้ + ชื่อร้าน/ช่องทางติดต่อของลูกค้า"""
    if not (logo and Path(logo).exists()) and not name:
        return False
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height", "-select_streams", "v:0",
                        "-of", "default=nw=1", str(src)], capture_output=True, text=True)
    info = dict(x.split("=", 1) for x in r.stdout.split() if "=" in x)
    d, w, h = float(info.get("duration") or 0), int(info.get("width") or 1080), int(info.get("height") or 1920)
    if d < 8:
        return False
    t0 = d - 4.5  # ฉากท้ายค้าง 4.5 วิ ให้สแกน QR ทัน
    card = dst.with_suffix(".end.png")
    if not _end_card(w, h, logo, name[:60], card):
        return False
    # การ์ดเด้งเข้า: 0.82 -> 1.06 -> 1.0 (ดูมีชีวิต ไม่ใช่ภาพนิ่งโผล่มาเฉยๆ)
    k = f"(t-{t0:.2f})"
    sc = f"if(lt({k},0),0.82,if(lt({k},0.28),0.82+0.24*{k}/0.28,max(1,1.06-({k}-0.28)/0.16*0.06)))"
    chain = (f"[1:v]scale={w}:{h},format=rgba,scale=w='trunc({w}*{sc}/2)*2':h=-2:eval=frame,"
             f"fade=in:st={t0:.2f}:d=0.25:alpha=1[c];"
             f"[0:v][c]overlay=x=(W-w)/2:y=(H-h)/2:shortest=1:enable='gte(t,{t0:.2f})'[v]")
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-loop", "1", "-t", f"{d:.2f}", "-i", str(card),
                        "-filter_complex", chain, "-map", "[v]", "-map", "0:a?",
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
        if not os.getenv("CLIENT_LONG"):  # คลิปขายของ: ทำไฟล์ 4:5 ไว้ลงโพสต์ฟีด/แอด Facebook-IG ด้วย
            fd = out / f"{OID}-{n}-{os.urandom(4).hex()}-4x5.mp4"
            if feed45(path, fd):
                clip["feed"] = media.upload(fd)
                print("🟦 ทำไฟล์ 4:5 สำหรับโพสต์ฟีดแล้ว", flush=True)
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
    url=url if done else "", priority=4, tags="white_check_mark" if done else "warning")
sys.exit(0 if done else 1)
