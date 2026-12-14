"""ผีโผล่ในคลิปเรื่องผี: ภาพถ่ายผีสมจริงจาก Pixabay (ฟรี ใช้เชิงพาณิชย์ได้) + เสียงตกใจที่สังเคราะห์เอง
- แวบ (apparition): เงาผีจางๆ ซ้อนในฉากมืด กะพริบไม่ถึง 1 วิ "เมื่อกี้เห็นอะไร?"
- ตุ้งแช่ (jump scare): หน้าผีเต็มจอ ซูมพุ่ง กะพริบ + เสียงกรีดแหลม ตรงจังหวะเฉลยของเรื่อง
ห้ามเลือด/แผล/ศพ/ความรุนแรง (AI ตรวจภาพก่อนใช้)"""
from __future__ import annotations

import json
import os
import random
from pathlib import Path

import numpy as np
import requests

from . import config

QUERIES = ["ghost woman", "scary ghost", "horror woman long hair", "creepy ghost face", "ghost girl dark",
           "horror face dark", "spooky woman white dress", "haunted woman"]
BAD = ("blood", "zombie", "skull", "corpse", "dead", "wound", "gore", "knife", "weapon", "halloween costume", "pumpkin",
       "cartoon", "clipart", "illustration", "nude", "sexy", "lingerie", "jesus", "cross", "church")
USED = Path(__file__).resolve().parent.parent / "history" / "ghost_used.json"


def _candidates(rnd: random.Random) -> list[dict]:
    if not config.PIXABAY_API_KEY:
        return []
    out, seen = [], set()
    for q in rnd.sample(QUERIES, 4):
        try:
            r = requests.get("https://pixabay.com/api/", timeout=30, params={
                "key": config.PIXABAY_API_KEY, "q": q, "image_type": "photo", "per_page": 40,
                "safesearch": "true", "order": rnd.choice(["popular", "latest"]), "page": rnd.randint(1, 2)})
            r.raise_for_status()
        except Exception:
            continue
        for h in r.json().get("hits", []):
            tags = h.get("tags", "").lower()
            if h["id"] in seen or any(b in tags for b in BAD) or min(h.get("imageWidth", 0), h.get("imageHeight", 0)) < 900:
                continue
            seen.add(h["id"])
            out.append({"id": h["id"], "url": h.get("largeImageURL") or h["webformatURL"],
                        "thumb": h["webformatURL"].replace("_640.", "_340."), "tags": tags})
    return out


def pick(work: Path, seed: int | None = None) -> dict:
    """คืน {"face": path, "body": path} (อาจว่าง) เลือกด้วย AI ให้น่ากลัวแต่ไม่สยอง และไม่ซ้ำคลิปก่อนๆ"""
    from . import llm_gemini
    rnd = random.Random(seed)
    try:
        used = set(json.load(open(USED)))
    except Exception:
        used = set()
    cands = [c for c in _candidates(rnd) if c["id"] not in used]
    rnd.shuffle(cands)
    cands = cands[:12]
    if not cands:
        return {}
    order = None
    try:
        order = llm_gemini.pick_image(
            "ภาพผีที่น่ากลัวและดูสมจริง (หญิงผมยาว ชุดขาว หน้าซีด ในที่มืด) ใช้ทำฉากผีโผล่ให้คนดูตกใจ "
            "ห้ามภาพเลือด แผล ศพ อาวุธ ความรุนแรง ภาพโป๊ ภาพการ์ตูน หรือภาพสว่างสดใส",
            "ghost horror dark", [c["thumb"] for c in cands])
    except Exception:
        order = None
    if order == []:
        return {}
    ranked = [cands[i] for i in order] if order else cands
    res = {}
    for role, c in zip(("face", "body"), ranked[:2]):
        p = work / f"ghost_{role}.jpg"
        try:
            r = requests.get(c["url"], timeout=60)
            r.raise_for_status()
            p.write_bytes(r.content)
            res[role] = p
            used.add(c["id"])
        except Exception:
            pass
    try:
        USED.parent.mkdir(exist_ok=True)
        json.dump(sorted(used)[-400:], open(USED, "w"))
    except Exception:
        pass
    return res


def stinger(out: Path, seed: int = 0) -> Path:
    """เสียงตกใจ: กรีดแหลมเพี้ยนๆ + ตูมทุ้ม 1.3 วิ (สังเคราะห์เอง ไม่มีลิขสิทธิ์)"""
    import wave
    sr = 44100
    rng = np.random.default_rng(seed)
    t = np.arange(int(1.3 * sr)) / sr
    scr = sum(np.sin(2 * np.pi * (f + 60 * np.sin(2 * np.pi * rng.uniform(7, 13) * t)) * t)
              for f in rng.uniform(900, 2300, 5)) / 5
    scr *= np.minimum(1, t / 0.015) * np.exp(-t * 2.4)
    noise = rng.standard_normal(len(t)) * np.exp(-t * 9) * 0.6
    boom = np.sin(2 * np.pi * 48 * t) * np.exp(-t * 4) * 1.2
    sig = scr * 0.8 + noise + boom
    sig = np.tanh(sig * 1.6)
    st = np.stack([sig, np.roll(sig, 180)], 1)
    st /= np.abs(st).max() / 0.95
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((st * 32767).astype("<i2").tobytes())
    return out


def plan(starts: list[float], durs: list[float], total: float, seed: int | None = None) -> dict:
    """เวลา: แวบ ~35-50% ของคลิป, ตุ้งแช่ที่ต้นฉากช่วง 68-82% (ช่วงเฉลย) ไม่ทับ 3 วิแรกและ 4 วิสุดท้าย"""
    rnd = random.Random(seed)
    cand = [s for s in starts if 0.68 * total <= s <= min(0.82 * total, total - 4.5)]
    tj = (rnd.choice(cand) if cand else max(3.5, min(total * 0.75, total - 4.5))) + 0.35
    ta = rnd.uniform(0.35, 0.5) * total
    if abs(ta - tj) < 4:
        ta = max(3.5, tj - 6)
    return {"apparition": round(ta, 2), "jump": round(tj, 2)}


def enabled() -> bool:
    return config.horror() and os.getenv("JUMP_SCARE", "1") != "0"
