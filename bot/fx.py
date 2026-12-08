"""แอนิเมชันประกอบคลิปขายของ (ฟรี ไม่ใช้ AI เสียเงิน)
ทำเป็นวิดีโอโปร่งใสหนึ่งเส้น แล้ว editor.assemble ซ้อนทับก่อนใส่ซับ:
- สติกเกอร์คำเด็ด เด้ง+ส่าย ตามคำที่พูด (เผ็ด! เย็นฉ่ำ! อร่อย! คุ้ม! สั่งเลย!)
- อีโมจิลอยขึ้นแบบไลฟ์ (🔥😋❤️)
- ไอเย็น/เกล็ดน้ำแข็งโปรย, ไอร้อนลอย, ประกายระยิบ
- การ์ดเมนูสไลด์เข้า รายการเด้งทีละบรรทัด + ป้ายราคา
- ลูกศรชี้ตอนชวนสั่ง
ทุกอย่างอ่านจากบทพูด + BRIEF ที่ลูกค้าพิมพ์ ไม่แต่งข้อมูลใหม่"""
from __future__ import annotations

import math
import os
import random
import re
import subprocess
from pathlib import Path

from . import config

LAST_EVENTS: list = []
STRONG = ("หม่าล่า", "เผ็ด", "แซ่บ", "จัดจ้าน", "ปัง", "เด็ด", "คุ้ม", "อร่อย")
S = 2  # เรนเดอร์ครึ่งความละเอียด แล้วขยายตอนซ้อน (เร็วขึ้น 4 เท่า)
W, H = config.WIDTH // S, config.HEIGHT // S

RULES = [  # (คำ, อีโมจิสติกเกอร์, สีป้าย, เอฟเฟกต์, อีโมจิลอย)
    (("หม่าล่า", "เผ็ด", "แซ่บ", "จัดจ้าน", "พริก"), "🔥", (230, 40, 30), "burst", "🔥🌶️🔥😋"),
    (("น้ำแข็ง", "เย็น", "ฉ่ำ", "ชื่นใจ"), "🧊", (40, 150, 235), "snow", "🧊❄️"),
    (("อร่อย", "ฟิน", "นัว", "เด็ด", "ถึงใจ", "ปัง"), "😋", (255, 200, 0), "burst", "😋🤤❤️👍"),
    (("หอม", "กรุ่น", "ร้อน", "อบใหม่", "ทอด"), "♨️", (245, 120, 20), "steam", ""),
    (("สดใหม่", "สด", "ใหม่"), "✨", (30, 180, 90), "sparkle", ""),
    (("คุ้ม", "ถูก", "ประหยัด", "ลดราคา", "โปร"), "💰", (255, 200, 0), "burst", "💰✨"),
    (("ยกซด", "ซด"), "🤤", (255, 120, 40), "burst", "🤤😋"),
    (("สั่งเลย", "สั่ง", "ทักเพจ", "ทัก", "โทร", "ไลน์", "LINE", "แชท"), "👉", (255, 212, 0), "arrow", ""),
]


def _font(size: int):
    from PIL import ImageFont
    for name in ("Kanit:bold", "Kanit-ExtraBold", "Loma:bold", "Sarabun:bold", "sans:bold"):
        try:
            p = subprocess.run(["fc-match", "-f", "%{file}", name], capture_output=True, text=True).stdout
            if p and Path(p).exists() and ("Kanit" in p or "Loma" in p or "Sarabun" in p or name == "sans:bold"):
                return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()


_EMO = {}


def emoji(ch: str, size: int):
    """อีโมจิสีจากฟอนต์ Noto Color Emoji (ไม่มีฟอนต์ -> วาดวงกลมแทน)"""
    from PIL import Image, ImageDraw, ImageFont
    ch = ch.replace("\ufe0f", "")
    key = (ch, size)
    if key in _EMO:
        return _EMO[key]
    im = None
    p = subprocess.run(["fc-match", "-f", "%{file}", "Noto Color Emoji"], capture_output=True, text=True).stdout
    if p and "Emoji" in p and Path(p).exists():
        try:
            f = ImageFont.truetype(p, 109)
            c = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
            ImageDraw.Draw(c).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
            bb = c.getbbox()
            if bb:
                im = c.crop(bb).resize((size, size), Image.LANCZOS)
        except Exception:
            im = None
    if im is None:
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((2, 2, size - 2, size - 2), fill=(255, 210, 0, 255))
    _EMO[key] = im
    return im


def _badge(word: str, emo: str, col):
    """ป้ายสติกเกอร์ขอบขาว เอียงนิดๆ แบบสติกเกอร์ TikTok"""
    from PIL import Image, ImageDraw
    f = _font(46)
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw = int(d0.textlength(word, font=f))
    e = emoji(emo, 56)
    w, h = tw + 56 + 70, 92
    im = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 12, w + 8, h + 12), 30, fill=(0, 0, 0, 110))  # เงา
    d.rounded_rectangle((4, 4, w + 4, h + 4), 30, fill=(255, 255, 255, 255))
    d.rounded_rectangle((11, 11, w - 3, h - 3), 24, fill=(*col, 255))
    im.alpha_composite(e, (24, (h + 8 - 56) // 2))
    dark = sum(col) > 520
    d.text((24 + 56 + 14, (h + 8) // 2), word, font=f, anchor="lm",
           fill=(20, 20, 20, 255) if dark else (255, 255, 255, 255),
           stroke_width=0 if dark else 3, stroke_fill=(0, 0, 0, 200))
    return im


def _blob(size: int, alpha: int = 90):
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((size // 2, size // 2, size * 3 // 2, size * 3 // 2), fill=(255, 255, 255, alpha))
    return im.filter(ImageFilter.GaussianBlur(size / 3))


def _star(size: int):
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, r, k = size / 2, size / 2, size / 9
    d.polygon([(c, 0), (c + k, c - k), (size, c), (c + k, c + k), (c, size), (c - k, c + k), (0, c), (c - k, c - k)],
              fill=(255, 250, 220, 255))
    glow = im.filter(ImageFilter.GaussianBlur(size / 8))
    glow.alpha_composite(im)
    return glow


def _flake(size: int):
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size / 2
    for a in range(0, 180, 60):
        dx, dy = math.cos(math.radians(a)) * c * 0.9, math.sin(math.radians(a)) * c * 0.9
        d.line((c - dx, c - dy, c + dx, c + dy), fill=(235, 248, 255, 230), width=max(2, size // 10))
    return im


def _menu_items(brief: str) -> tuple[list[str], str]:
    """รายการเมนูจาก BRIEF: ในวงเล็บหลัง สินค้า/เมนู หรือคั่นด้วย , / และ  ·  ราคาจากช่อง ราคา"""
    def field(*keys):
        for k in keys:
            m = re.search(k + r"\s*[:：]\s*([^\n·]{1,160})", brief)
            if m:
                return m.group(1).strip()
        return ""
    prod = field("สินค้า", "เมนู")
    items = []
    m = re.search(r"\(([^)]{3,120})\)", prod)
    src = m.group(1) if m else prod
    for x in re.split(r"[,/、]|\s+และ\s+|\s{1,}", src):
        x = x.strip(" .-")
        if 2 <= len(x) <= 18 and not re.search(r"\d", x):
            items.append(x)
    price = field("ราคา/โปร", "ราคา", "โปร")
    return list(dict.fromkeys(items))[:6], price[:28]


def _ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def _pop(x: float) -> float:
    """สเกลเด้ง 0 -> 1.15 -> 1"""
    if x <= 0:
        return 0.0
    if x < 0.55:
        return 1.15 * _ease(x / 0.55)
    return 1.15 - 0.15 * _ease((x - 0.55) / 0.45)


def plan(timeline: list[dict], total: float, brief: str = "") -> list[dict]:
    """หาว่าแต่ละช่วงเวลาควรมีแอนิเมชันอะไร (ไม่ให้แน่นเกิน ไม่ทับชื่อเรื่องตอนต้นและการ์ดปิดท้าย)"""
    from .editor import _chunks
    ev, last_badge, used = [], -9.0, {}
    lo, hi = 3.3, total - 3.0
    items, price = _menu_items(brief)
    best = (0, None)
    for s in timeline:
        parts = _chunks(s["text"])
        tc = sum(len(p) for p in parts) or 1
        t = s["start"]
        hits = sum(1 for it in items if it[:4] in s["text"])
        if hits > best[0] and lo <= s["start"] <= hi - 3:
            best = (hits, s["start"] + 0.2)
        for p in parts:
            d = s["dur"] * len(p) / tc
            for kws, emo, col, kind, floats in RULES:
                kw = next((k for k in kws if k in p), None)
                if not kw or not (lo <= t <= hi) or t - last_badge < 2.4 or used.get(kind, 0) >= (2 if kind != "burst" else 3):
                    continue
                word = (kw if len(kw) <= 8 else kws[0]) + ("!" if kind != "arrow" else "เลย!" if kw in ("สั่ง", "ทัก") else "!")
                ev.append({"type": "badge", "t": t, "dur": 1.7, "word": word, "emo": emo, "col": col})
                if floats:
                    ev.append({"type": "float", "t": t + 0.1, "dur": 2.4, "emos": floats})
                if kind in ("snow", "steam", "sparkle"):
                    ev.append({"type": kind, "t": max(t - 0.3, 0), "dur": min(max(s["start"] + s["dur"] - t + 0.6, 2.2), 4.0)})
                if kind == "arrow":
                    ev.append({"type": "arrow", "t": t, "dur": 2.0})
                last_badge, used[kind] = t, used.get(kind, 0) + 1
                break
            t += d
    if len(items) >= 2:
        mt = best[1] if best[1] else min(max(total * 0.45, lo), max(hi - 3.4, lo))
        # ไม่ให้ทับป้ายสติกเกอร์: เลื่อนป้ายที่ชนออก
        ev = [e for e in ev if not (e["type"] == "badge" and mt - 0.5 < e["t"] < mt + 3.4)]
        ev.append({"type": "menu", "t": mt, "dur": 3.4, "items": items, "price": price})
    m = re.search(r"(?:ที่ตั้ง|ที่อยู่ร้าน|พิกัด|สาขา|ร้านอยู่)\s*[:：]\s*([^\n·]{3,60})", brief)
    if m and hi - lo > 6:
        loc = m.group(1).strip()
        pt = next((s["start"] + 0.2 for s in timeline if any(k in s["text"] for k in ("อยู่", "ที่ตั้ง", "แวะ", "มาที่", "ตลาด", "สาขา"))
                   and lo <= s["start"] <= hi - 2.6), max(hi - 3.0, lo))
        busy = [e for e in ev if e["type"] == "menu" and e["t"] - 2.8 < pt < e["t"] + e["dur"]]
        if not busy:
            ev = [e for e in ev if not (e["type"] == "badge" and pt - 0.5 < e["t"] < pt + 2.8)]
            ev.append({"type": "pin", "t": pt, "dur": 2.8, "loc": loc})
    return sorted(ev, key=lambda e: e["t"])


def render(events: list[dict], total: float, out: Path) -> Path | None:
    from PIL import Image, ImageDraw
    if not events:
        return None
    fps = config.FPS
    n = int(total * fps) + 1
    rnd = random.Random(7)
    # เตรียมสไปรต์ล่วงหน้า
    for e in events:
        if e["type"] == "badge":
            e["img"] = _badge(e["word"], e["emo"], e["col"])
        elif e["type"] == "float":
            _el = [c for c in e["emos"] if c != "\ufe0f"] or ["❤"]
            e["ps"] = [{"emo": emoji(_el[i % len(_el)], rnd.randint(44, 70)),
                        "x": rnd.uniform(0.05, 0.32) * W, "delay": i * 0.17, "sway": rnd.uniform(10, 26),
                        "ph": rnd.uniform(0, 6.28), "speed": rnd.uniform(0.85, 1.2)}
                       for i in range(7)]
        elif e["type"] == "snow":
            e["ps"] = [{"img": _flake(rnd.randint(14, 30)), "x": rnd.uniform(0, W), "y": rnd.uniform(-H * 0.3, H * 0.4),
                        "v": rnd.uniform(70, 150), "ph": rnd.uniform(0, 6.28)} for _ in range(28)]
        elif e["type"] == "steam":
            e["ps"] = [{"img": _blob(rnd.randint(40, 80), rnd.randint(50, 90)), "x": rnd.uniform(0.15, 0.85) * W,
                        "y0": rnd.uniform(0.55, 0.72) * H, "delay": rnd.uniform(0, 1.5), "v": rnd.uniform(60, 110)}
                       for _ in range(14)]
        elif e["type"] == "sparkle":
            e["ps"] = [{"img": _star(rnd.randint(22, 46)), "x": rnd.uniform(0.1, 0.9) * W, "y": rnd.uniform(0.25, 0.65) * H,
                        "delay": rnd.uniform(0, 1.4), "life": rnd.uniform(0.6, 1.0)} for _ in range(12)]
        elif e["type"] == "arrow":
            e["img"] = emoji("👇", 84)
        elif e["type"] == "pin":
            f = _font(38)
            words, lines, cur = e["loc"].split(" "), [], ""
            for w_ in words:
                if len(cur + " " + w_) > 18 and cur:
                    lines.append(cur)
                    cur = w_
                else:
                    cur = (cur + " " + w_).strip()
            lines = (lines + [cur])[:2]
            pw, ph = int(W * 0.8), 70 + 50 * len(lines) + 20
            card = Image.new("RGBA", (pw + 12, ph + 12), (0, 0, 0, 0))
            d = ImageDraw.Draw(card)
            d.rounded_rectangle((10, 12, pw + 10, ph + 10), 26, fill=(0, 0, 0, 110))
            d.rounded_rectangle((0, 0, pw, ph), 26, fill=(255, 255, 255, 245), outline=(230, 40, 30, 255), width=5)
            d.text((pw // 2, 40), "มาที่ร้านได้เลย", font=_font(32), anchor="mm", fill=(230, 40, 30, 255))
            for j, ln in enumerate(lines):
                d.text((pw // 2, 92 + j * 50), ln, font=f, anchor="mm", fill=(20, 20, 20, 255))
            e["card"], e["pinimg"], e["ph"] = card, emoji("📍", 96), ph
        elif e["type"] == "menu":
            f1, f2, f3 = _font(40), _font(34), _font(38)
            pw = int(W * 0.78)
            rows = e["items"]
            ph = 110 + 58 * len(rows) + (90 if e["price"] else 20)
            panel = Image.new("RGBA", (pw + 12, ph + 12), (0, 0, 0, 0))
            d = ImageDraw.Draw(panel)
            d.rounded_rectangle((10, 12, pw + 10, ph + 10), 28, fill=(0, 0, 0, 120))
            d.rounded_rectangle((0, 0, pw, ph), 28, fill=(18, 18, 18, 235), outline=(255, 212, 0, 255), width=5)
            d.rounded_rectangle((pw // 2 - 110, -1, pw // 2 + 110, 66), 20, fill=(255, 212, 0, 255))
            d.text((pw // 2, 32), "เมนูเด็ด", font=f1, anchor="mm", fill=(20, 20, 20, 255))
            e["panel"] = panel
            e["rows"] = []
            for it in rows:
                r = Image.new("RGBA", (pw - 40, 54), (0, 0, 0, 0))
                rd = ImageDraw.Draw(r)
                rd.ellipse((4, 9, 40, 45), fill=(255, 212, 0, 255))
                rd.line((13, 28, 20, 36, 32, 18), fill=(20, 20, 20, 255), width=5, joint="curve")
                rd.text((58, 27), it, font=f2, anchor="lm", fill=(255, 255, 255, 255))
                e["rows"].append(r)
            if e["price"]:
                pr = Image.new("RGBA", (pw - 60, 70), (0, 0, 0, 0))
                prd = ImageDraw.Draw(pr)
                prd.rounded_rectangle((0, 0, pw - 60, 68), 34, fill=(230, 40, 30, 255))
                prd.text(((pw - 60) // 2, 34), e["price"], font=f3, anchor="mm", fill=(255, 255, 255, 255))
                e["priceimg"] = pr
            e["ph"] = ph

    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                             "-r", str(fps), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", str(out)],
                            stdin=subprocess.PIPE)
    blank = Image.new("RGBA", (W, H), (0, 0, 0, 0)).tobytes()

    def put(fr, im, x, y, a=1.0, sc=1.0, rot=0.0):
        if sc <= 0.02 or a <= 0.02:
            return
        if sc != 1.0:
            im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
        if rot:
            im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        if a < 1.0:
            al = im.getchannel("A").point(lambda v: int(v * a))
            im = im.copy()
            im.putalpha(al)
        fr.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

    for i in range(n):
        t = i / fps
        live = [e for e in events if e["t"] <= t < e["t"] + e["dur"]]
        if not live:
            proc.stdin.write(blank)
            continue
        fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for e in live:
            k = t - e["t"]
            fade = min(1.0, (e["dur"] - k) / 0.3)
            ty = e["type"]
            if ty == "badge":
                sc = _pop(k / 0.35)
                rot = -7 + 4 * math.sin(k * 9) * math.exp(-k * 1.5)
                put(fr, e["img"], W * 0.70, H * 0.40, fade, sc, rot)
            elif ty == "float":
                for p in e["ps"]:
                    kk = k - p["delay"]
                    if kk <= 0:
                        continue
                    y = H * 0.86 - kk * H * 0.22 * p["speed"]
                    x = p["x"] + p["sway"] * math.sin(kk * 3 + p["ph"])
                    a = min(1.0, kk / 0.2) * max(0.0, 1 - kk / 1.9)
                    put(fr, p["emo"], x, y, a, 0.7 + 0.3 * min(1, kk / 0.3))
            elif ty == "snow":
                for p in e["ps"]:
                    y = (p["y"] + k * p["v"]) % (H * 1.05)
                    x = p["x"] + 18 * math.sin(k * 1.6 + p["ph"])
                    put(fr, p["img"], x, y, fade * min(1.0, k / 0.4) * 0.85)
            elif ty == "steam":
                for p in e["ps"]:
                    kk = k - p["delay"]
                    if kk <= 0:
                        continue
                    put(fr, p["img"], p["x"] + 14 * math.sin(kk * 2), p["y0"] - kk * p["v"],
                        fade * min(1.0, kk / 0.4) * max(0.0, 1 - kk / 2.4), 0.8 + kk * 0.35)
            elif ty == "sparkle":
                for p in e["ps"]:
                    kk = (k - p["delay"]) / p["life"]
                    if 0 < kk < 1:
                        put(fr, p["img"], p["x"], p["y"], fade, math.sin(kk * math.pi), kk * 90)
            elif ty == "arrow":
                put(fr, e["img"], W * 0.5, H * 0.585 + 16 * abs(math.sin(k * 6)), fade)
            elif ty == "pin":
                cy = H * 0.30
                put(fr, e["card"], W / 2, cy, fade, _pop(k / 0.35))
                drop = _ease(min(1.0, max(0.0, (k - 0.15) / 0.35)))
                bounce = abs(math.sin(min(k, 1.6) * 7)) * 18 * max(0.0, 1 - k / 1.6) if k > 0.5 else 0
                put(fr, e["pinimg"], W / 2, cy - e["ph"] / 2 - 30 - (1 - drop) * 300 - bounce, fade * min(1.0, k / 0.15))
            elif ty == "menu":
                slide = _ease(k / 0.4)
                x = -W * 0.5 + (W * 0.5 + W * 0.5) * slide
                y = H * 0.115 + e["ph"] / 2
                put(fr, e["panel"], x, y, fade)
                top = y - e["ph"] / 2 + 100
                for j, r in enumerate(e["rows"]):
                    kj = k - 0.45 - j * 0.28
                    if kj > 0:
                        put(fr, r, x + 10 * (1 - _ease(kj / 0.25)), top + j * 58 + 27, fade * min(1.0, kj / 0.15),
                            _pop(kj / 0.3) if kj < 0.3 else 1.0)
                if e.get("priceimg"):
                    kp = k - 0.5 - len(e["rows"]) * 0.28
                    if kp > 0:
                        put(fr, e["priceimg"], x, top + len(e["rows"]) * 58 + 40, fade, _pop(kp / 0.35))
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ทำแอนิเมชันประกอบไม่สำเร็จ")
    return out


def track(timeline: list[dict], total: float, work: Path) -> Path | None:
    if not os.getenv("CLIENT_ORDER") or os.getenv("CLIENT_LONG") or config.horror() or os.getenv("FX_ANIM", "1") == "0":
        return None
    ev = plan(timeline, total, os.getenv("BRIEF", ""))
    global LAST_EVENTS
    LAST_EVENTS = ev
    print(f"[fx] แอนิเมชันประกอบ: " + ", ".join(f"{e['type']}@{e['t']:.1f}" for e in ev), flush=True)
    return render(ev, total, work / "fx.mov")
