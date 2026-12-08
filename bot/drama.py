"""ละครหุ่นยนต์: นักแสดง 2-3 ตัว ชุดตามบทบาท เสียงต่างกัน ตัวที่พูดขยับปาก/แขน ตัวอื่นฟัง"""
import math
import random
import subprocess
import wave
from pathlib import Path
from . import config

PALETTES = ["white", "gold", "cream", "blue", "pink", "green", "dark"]
ACCS = ["none", "explorer", "chef", "crown", "helmet", "cap", "bow", "glasses", "tophat"]
BASE = config.BASE_DIR / "assets" / "cast"
ANIMALS = sorted({f.name.split("_")[0] for f in (config.BASE_DIR / "assets" / "animals").glob("*_body.png")})
CANVAS_H = 640
BOTTOM = 110  # เว้นขอบล่างให้ UI ของ Reels


def normalize_cast(cast) -> list[dict]:
    out, used = [], set()
    for i, c in enumerate((cast or [])[:3]):
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "abc"[i]).strip().lower()[:8] or "abc"[i]
        pal = c.get("palette") if c.get("palette") in PALETTES else PALETTES[(i + 3) % len(PALETTES)]
        if pal in used:
            pal = next(p for p in PALETTES if p not in used)
        used.add(pal)
        acc = c.get("accessory") if c.get("accessory") in ACCS else "none"
        g = "female" if str(c.get("gender", "")).lower().startswith(("f", "ห")) else "male"
        item = {"id": cid, "name": str(c.get("name") or f"ตัวละคร{i + 1}")[:14], "gender": g,
                "palette": pal, "accessory": acc}
        an = str(c.get("animal") or "").strip().lower()
        if an in ANIMALS:  # นักแสดงเป็นสัตว์ (เครื่องประดับใส่บนหัวสัตว์)
            item["src_key"] = f"a:{an}" + (f":{acc}" if acc != "none" else "")
            item["accessory"] = "none"
        out.append(item)
    if len(out) < 2:
        out = [{"id": "a", "name": "บอตบอต", "gender": "male", "palette": "white", "accessory": "none"},
               {"id": "b", "name": "หนูนิด", "gender": "female", "palette": "pink", "accessory": "bow"}]
    if config.horror():  # เรื่องผี: บังคับนักแสดงเป็นผีน้อย/นกฮูก/แมวดำ/จิ้งจอก (AI มักลืมทำตาม)
        spooky = [a for a in ("ghost", "owl", "blackcat", "fox") if a in ANIMALS]
        have = [str(c.get("src_key", "")).split(":")[1] for c in out if str(c.get("src_key", "")).count(":")]
        free = [a for a in spooky if a not in have] or spooky
        for c in out:
            if str(c.get("src_key", "")).split(":")[1:2] and c["src_key"].split(":")[1] in spooky:
                continue
            c["src_key"], c["accessory"] = f"a:{free.pop(0) if free else spooky[0]}", "none"
    # ชื่อตัวละครที่ลูกค้าตั้งเอง (CAST_NAMES="ป้าแดง,น้องมะลิ") แทนชื่อที่ AI ตั้ง
    import os
    for c, nm in zip(out, [x.strip()[:14] for x in os.getenv("CAST_NAMES", "").split(",") if x.strip()]):
        c["name"] = nm
    ch = os.getenv("CHARACTER", "").strip()
    if ch:  # นักแสดงนำ = ตัวละครที่ลูกค้าเลือก · เพศตามเสียงที่เลือก
        out[0]["src_key"], out[0]["accessory"] = ch, "none"
        tv = os.getenv("TTS_VOICE", "")
        if tv:
            out[0]["gender"] = "female" if ("Premwadee" in tv or "Achara" in tv) else "male"
    # เสียง: เพศเดียวกันคนละโทน
    cnt = {"male": 0, "female": 0}
    for c in out:
        k = cnt[c["gender"]]
        cnt[c["gender"]] += 1
        if c["gender"] == "male":
            c["voice"], c["pitch"] = "th-TH-NiwatNeural", ["+0Hz", "-14Hz", "+16Hz"][k % 3]
        else:
            c["voice"], c["pitch"] = "th-TH-PremwadeeNeural", ["+0Hz", "+14Hz", "-10Hz"][k % 3]
    return out


def voice_for(cast: list[dict], speaker: str) -> tuple[str, str, str]:
    c = next((x for x in cast if x["id"] == str(speaker).lower()), None)
    if not c:  # narrator
        return "th-TH-NiwatNeural", "-6Hz", "-4%"
    return c["voice"], c["pitch"], "+0%"


def centers(n: int, W: int) -> list[int]:
    return [int(W * 0.28), int(W * 0.72)] if n == 2 else [int(W * 0.18), int(W * 0.5), int(W * 0.82)]


def layout(cast: list[dict], W: int, H: int, scale: float = 0.95) -> dict:
    """ตำแหน่งป้ายชื่อเหนือหัวแต่ละตัว (พิกัดบนวิดีโอ) + บรรทัดล่างสุดที่ซับต้องอยู่เหนือ"""
    L = int(512 * scale)
    y0 = H - CANVAS_H - BOTTOM
    oy = CANVAS_H - L + 20
    head_top = y0 + oy + int(40 * scale)
    return {"tags": {c["id"]: (x, head_top - 8) for c, x in zip(cast, centers(len(cast), W))},
            "sub_bottom": head_top - 90, "y0": y0}


def cast_track(narration_wav: Path, total: float, cast: list[dict], spans: list[tuple], out: Path, W: int) -> Path:
    """spans = [(start, end, speaker_id)] -> วิดีโอโปร่งใสกว้างเต็มจอ สูง CANVAS_H"""
    import numpy as np
    from PIL import Image, ImageEnhance
    with wave.open(str(narration_wav)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    fps = config.FPS
    n = int(total * fps) + 1
    hop = sr / fps
    rms = np.array([np.sqrt(np.mean(a[int(i * hop):int((i + 1) * hop)] ** 2)) if int(i * hop) < len(a) else 0.0
                    for i in range(n)])
    ref = np.percentile(rms[rms > 0], 90) if (rms > 0).any() else 1.0
    lvl = rms / max(ref, 1e-6)
    talk = np.convolve(lvl, np.ones(12) / 12, mode="same") > 0.22
    who = [""] * n
    for s, e, sp in spans:
        for i in range(int(s * fps), min(n, int(e * fps) + 1)):
            who[i] = str(sp).lower()

    def parts(c, sc, dim):
        src = None
        if c.get("src_key"):  # ตัวละครที่ลูกค้าเลือก/สร้าง/จากรูปหน้า เป็นนักแสดงนำ
            from . import editor
            src = editor._mascot_src(c["src_key"])

        def ld(name):
            if src:
                im = src(name.replace(f"{c['palette']}_", "", 1).removesuffix(".png"))
            else:
                im = Image.open(BASE / name).convert("RGBA")
            im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
            if dim:
                r, g, b, al = im.split()
                rgb = ImageEnhance.Brightness(Image.merge("RGB", (r, g, b))).enhance(0.78)
                im = Image.merge("RGBA", (*rgb.split(), al))
            return im
        p = c["palette"]
        d = {"head": {f"{e}{m}": ld(f"{p}_head_{e}{m}.png") for e in "oc" for m in "012"},
             "body": ld(f"{p}_body.png"), "arm": ld(f"{p}_arm.png")}
        d["acc"] = ld(f"acc_{c['accessory']}.png") if c["accessory"] != "none" and not src else None
        return d
    big, small = 0.95, 0.82
    P = {c["id"]: {"on": parts(c, big, False), "off": parts(c, small, True)} for c in cast}
    xs = dict(zip([c["id"] for c in cast], centers(len(cast), W)))
    rnd = random.Random(5)
    st = {c["id"]: {"cur": [10, -10], "tgt": [10, -10], "next": 0, "blink": set(), "mouth": 0, "hold": 0}
          for c in cast}
    for c in cast:  # กะพริบตาคนละจังหวะ
        t = rnd.uniform(1, 3)
        while t * fps < n:
            st[c["id"]]["blink"].update(range(int(t * fps), int(t * fps) + 4))
            t += rnd.uniform(2.5, 5.5)
    poses = [(80, -14), (55, -55), (140, -12), (16, -78), (100, -35), (30, -110)]
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{CANVAS_H}",
                             "-r", str(fps), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", str(out)],
                            stdin=subprocess.PIPE)
    for i in range(n):
        tt = i / fps
        fr = Image.new("RGBA", (W, CANVAS_H), (0, 0, 0, 0))
        order = sorted(cast, key=lambda c: c["id"] == who[i])  # คนพูดวาดทีหลัง (อยู่หน้า)
        for c in order:
            cid, s = c["id"], st[c["id"]]
            speaking = cid == who[i]
            k = P[cid]["on" if speaking else "off"]
            sc = big if speaking else small
            if speaking and talk[i]:
                if i >= s["next"]:
                    s["tgt"] = list(rnd.choice(poses))
                    s["next"] = i + int(rnd.uniform(0.7, 1.5) * fps)
                m = 0 if lvl[i] < 0.15 else (1 if lvl[i] < 0.55 else 2)
            else:
                s["tgt"] = [10, -10] if not speaking else [18, -18]
                m = 0
            if m != s["mouth"] and s["hold"] < 2:
                m, s["hold"] = s["mouth"], s["hold"] + 1
            else:
                s["hold"] = 0
            s["mouth"] = m
            for j in (0, 1):
                s["cur"][j] += (s["tgt"][j] - s["cur"][j]) * 0.16
            wig = 6 * math.sin(tt * 7.5) if speaking and talk[i] else 0
            ar = s["cur"][0] + (wig if s["cur"][0] > 30 else 0)
            al = s["cur"][1] - (wig if s["cur"][1] < -30 else 0)
            L = k["head"]["o0"].width
            ox = xs[cid] - L // 2
            oy = CANVAS_H - L + (20 if speaking else 34)
            bob = int(3 * math.sin(tt * 2 * math.pi / 1.8 + hash(cid) % 7))
            nod = int(-4 * abs(math.sin(tt * 9))) if speaking and talk[i] else 0
            piv = k["arm"].width // 2
            for ang, (sx, sy) in ((ar, (346, 428)), (al, (166, 428))):
                fr.alpha_composite(k["arm"].rotate(ang, resample=Image.BICUBIC),
                                   (ox + int(sx * sc) - piv, oy + int(sy * sc) - piv + bob))
            fr.alpha_composite(k["body"], (ox, oy + bob))
            hk = ("c" if i in s["blink"] else "o") + str(m)
            fr.alpha_composite(k["head"][hk], (ox, oy + bob + nod))
            if k["acc"] is not None:
                fr.alpha_composite(k["acc"], (ox, oy + bob + nod))
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ทำวิดีโอนักแสดงไม่สำเร็จ")
    return out


def pose_image(cast: list[dict], out: Path, W: int = 1000, Hh: int = 560) -> Path:
    """ภาพนักแสดงทุกตัวยกมือตกใจ (ภาพปก)"""
    from PIL import Image
    fr = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
    sc = 0.85
    for c, x in zip(cast, centers(len(cast), W)):
        src = None
        if c.get("src_key"):
            from . import editor
            src = editor._mascot_src(c["src_key"])

        def ld(name, src=src, c=c):
            if src and not name.startswith("acc_"):
                im = src(name.replace(f"{c['palette']}_", "", 1).removesuffix(".png"))
            else:
                im = Image.open(BASE / name).convert("RGBA")
            return im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
        head, body, arm = ld(f"{c['palette']}_head_o2.png"), ld(f"{c['palette']}_body.png"), ld(f"{c['palette']}_arm.png")
        L = head.width
        ox, oy = x - L // 2, Hh - L
        piv = arm.width // 2
        for ang, (sx, sy) in ((158, (346, 428)), (-158, (166, 428))):
            fr.alpha_composite(arm.rotate(ang, resample=Image.BICUBIC), (ox + int(sx * sc) - piv, oy + int(sy * sc) - piv))
        fr.alpha_composite(body, (ox, oy))
        fr.alpha_composite(head, (ox, oy))
        if c["accessory"] != "none":
            fr.alpha_composite(ld(f"acc_{c['accessory']}.png"), (ox, oy))
    fr.save(out)
    return out
