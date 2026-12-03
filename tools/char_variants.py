"""ตัวละคร 500+ ตัว: หุ่นยนต์ 7 สี × เครื่องประดับ 14 แบบ + สัตว์ 30 ตัว × เครื่องประดับ
- ทำเครื่องประดับสีใหม่จากของเดิม (assets/cast/acc_*.png)
- เขียน docs/shop/characters.json (คงของเดิมไว้ด้านหน้า) + ภาพย่อ docs/shop/chars/v/*.webp
รัน: python3 tools/char_variants.py
"""
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import editor  # noqa: E402

CAST = ROOT / "assets" / "cast"


def hue(src, dst, shift=None, gray=False, dark=False):
    im = Image.open(CAST / f"acc_{src}.png").convert("RGBA")
    a = im.getchannel("A")
    h, s, v = im.convert("RGB").convert("HSV").split()
    if gray:
        s = s.point(lambda x: x // 6)
        v = v.point(lambda x: min(255, int(x * 1.08 + 18)))
    if shift is not None:
        h = h.point(lambda x: (x + shift) % 256)
    if dark:
        s = s.point(lambda x: x // 4)
        v = v.point(lambda x: int(x * .32))
    out = Image.merge("HSV", (h, s, v)).convert("RGB").convert("RGBA")
    out.putalpha(a)
    out.save(CAST / f"acc_{dst}.png")


# เครื่องประดับสีใหม่ (สร้างครั้งเดียว)
for src, dst, kw in [("crown", "crown_silver", {"gray": True}), ("glasses", "glasses_red", {"shift": 215}),
                     ("glasses", "glasses_blue", {"shift": 100}), ("cap", "cap_blue", {"shift": 150}),
                     ("cap", "cap_black", {"dark": True}), ("bow", "bow_blue", {"shift": 171})]:
    if not (CAST / f"acc_{dst}.png").exists():
        hue(src, dst, **kw)

ACC = [("crown", "มงกุฎทอง"), ("crown_silver", "มงกุฎเงิน"), ("glasses", "แว่นเหลือง"), ("glasses_red", "แว่นแดง"),
       ("glasses_blue", "แว่นฟ้า"), ("cap", "แก๊ปแดง"), ("cap_blue", "แก๊ปฟ้า"), ("cap_black", "แก๊ปดำ"),
       ("bow", "โบว์ชมพู"), ("bow_blue", "โบว์ฟ้า"), ("chef", "หมวกเชฟ"), ("tophat", "หมวกทรงสูง"),
       ("explorer", "หมวกนักสำรวจ"), ("helmet", "หมวกทหาร")]
PAL = [("blue", "ฟ้า"), ("pink", "ชมพู"), ("gold", "ทอง"), ("green", "เขียว"), ("white", "ขาว"), ("cream", "ครีม"), ("dark", "ดำ")]
GRP = {"pet": ["cat", "blackcat", "siamese", "shiba", "pug", "dalmatian", "hamster", "rabbit", "mouse"],
       "wild": ["lion", "tiger", "bear", "elephant", "monkey", "fox", "koala", "panda", "polar"],
       "farm": ["chick", "duck", "owl", "penguin", "cow", "pig", "sheep", "frog"],
       "fantasy": ["unicorn", "dino", "ghost", "alien"]}
G_OF = {a: g for g, xs in GRP.items() for a in xs}

old = json.loads((ROOT / "docs/shop/characters.json").read_text("utf-8"))
base = [x for x in old if not x.get("var")]  # ของเดิม 42 ตัว
have = {x["k"] for x in base}
for x in base:
    if x["k"].startswith("a:"):
        x["g"] = G_OF.get(x["k"][2:], "pet")
    elif ":" in x["k"] or x["k"] in ("sara", "adeet", "kin"):
        x["g"] = "robot"
        if ":" in x["k"]:
            x["acc"] = x["k"].split(":")[1]
out = list(base)
vdir = ROOT / "docs/shop/chars/v"
vdir.mkdir(parents=True, exist_ok=True)


def thumb(key):
    f = vdir / (key.replace(":", "-") + ".webp")
    if not f.exists():
        tmp = vdir / "_t.png"
        editor.mascot_pose(key, tmp, arms=(30, -30), mouth=0, size=200)
        Image.open(tmp).save(f, "WEBP", quality=80, method=6)
        tmp.unlink()
    return "chars/v/" + f.name


for pal, pth in PAL:  # หุ่นยนต์
    for acc, ath in [("none", "")] + ACC:
        k = f"{pal}:{acc}"
        if k in have:
            continue
        out.append({"k": k, "img": thumb(k), "name": f"หุ่น{pth}" + (f" · {ath}" if ath else ""),
                    "desc": f"หุ่นยนต์สี{pth}" + (f" ใส่{ath}" if ath else ""),
                    "voice": "th-TH-PremwadeeNeural" if pal in ("pink", "cream") else "th-TH-NiwatNeural",
                    "g": "robot", "acc": acc, "var": 1})
for a in [x for x in base if x["k"].startswith("a:")]:  # สัตว์ × เครื่องประดับ
    for acc, ath in ACC:
        k = f"{a['k']}:{acc}"
        out.append({"k": k, "img": thumb(k), "name": f"{a['name']} · {ath}", "desc": f"{a['desc']} ใส่{ath}",
                    "voice": a["voice"], "grp": "animal", "g": a["g"], "acc": acc, "var": 1})
(ROOT / "docs/shop/characters.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), "utf-8")
print("ตัวละครทั้งหมด", len(out))
