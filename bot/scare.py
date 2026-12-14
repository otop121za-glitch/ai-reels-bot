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

QUERIES = ["creepy ghost face", "scary face horror", "horror face dark", "ghost face", "creepy woman face",
           "ghost woman", "scary ghost", "horror woman long hair", "ghost girl dark", "haunted woman"]
BAD = ("blood", "zombie", "skull", "corpse", "dead", "wound", "gore", "knife", "weapon", "halloween costume", "pumpkin",
       "cartoon", "clipart", "illustration", "nude", "sexy", "lingerie", "jesus", "cross", "church")
USED = Path(__file__).resolve().parent.parent / "history" / "ghost_used.json"


def _candidates(rnd: random.Random) -> list[dict]:
    if not config.PIXABAY_API_KEY:
        return []
    out, seen = [], set()
    for q in rnd.sample(QUERIES[:5], 3) + rnd.sample(QUERIES[5:], 2):  # เน้นหน้าผีระยะใกล้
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
            "ภาพผีที่น่ากลัวที่สุดและดูสมจริง ใช้ทำฉากผีโผล่ให้คนดูตกใจ เรียงภาพที่น่ากลัวที่สุดไว้ก่อน: "
            "ให้คะแนนสูงกับหน้าผีระยะใกล้ ตาจ้องกล้อง หน้าซีด ผมยาวปรกหน้า ตาดำ/ขาวผิดปกติ ในที่มืด "
            "ให้คะแนนต่ำกับภาพที่ดูเหมือนนางแบบโพสท่า ยิ้ม แต่งตัวสวย หรือดูไม่น่ากลัว "
            "ห้ามภาพเลือด แผล ศพ อาวุธ ความรุนแรง ภาพโป๊/ล่อแหลม ภาพการ์ตูน หรือภาพสว่างสดใส",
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


# ---------- เสียงผี (สังเคราะห์เองทั้งหมด ไม่ใช้ไฟล์ของใคร) ----------
SR = 44100


def _lp(x, a):
    from scipy.signal import lfilter
    return lfilter([1 - a], [1, -a], x)


def _bp(x, lo, hi):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(2, [lo, hi], btype="band", fs=SR, output="sos"), x)


def _verb(x, wet=0.45):
    y = x.copy()
    for d, g in ((0.031, 0.5), (0.047, 0.45), (0.083, 0.4), (0.127, 0.33), (0.21, 0.25), (0.34, 0.18)):
        k = int(d * SR)
        z = np.zeros_like(x)
        z[k:] = x[:-k] * g
        y += _lp(z, 0.5) * wet
    return y


def _whisper(rng, d=1.6):
    n = int(d * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    syl = np.clip(np.sin(2 * np.pi * rng.uniform(4, 6.5) * t + rng.uniform(0, 6)), 0, 1) ** 2  # จังหวะพยางค์
    f = rng.uniform(1800, 2600)
    voice = _bp(noise, f * 0.6, f * 1.6) * 0.7 + _bp(noise, 3500, 6500) * 0.5  # เสียงซ่า "ชู่..." แบบกระซิบ
    env = np.minimum(1, t / 0.2) * np.minimum(1, (d - t) / 0.3)
    return voice * syl * env * 3


def _creak(rng, d=1.4):
    n = int(d * SR)
    out = np.zeros(n)
    pos, f = 0.0, rng.uniform(40, 70)
    while pos < n - 400:  # stick-slip: คลิกถี่ๆ ความถี่เลื่อนขึ้นลง = เสียงประตูไม้เอี๊ยด
        i = int(pos)
        out[i:i + 300] += np.exp(-np.arange(300) / 25) * rng.uniform(0.6, 1)
        prog = pos / n
        f = 55 + 70 * np.sin(np.pi * prog) + rng.normal(0, 4)
        pos += SR / max(20, f)
    return _bp(out, 300, 3000) * 2.2 * np.hanning(n) ** 0.3


def _wail(rng, d=3.2):
    t = np.arange(int(d * SR)) / SR
    f0 = rng.uniform(380, 520)
    glide = f0 * (1 + 0.25 * np.sin(np.pi * t / d)) * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * t))
    ph = 2 * np.pi * np.cumsum(glide) / SR
    v = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)  # เสียงหญิงฮัมโหยหวนไกลๆ
    env = np.sin(np.pi * t / d) ** 1.5
    return _lp(v * env, 0.6) * 0.5


def _heart(rng, d=3.6):
    n = int(d * SR)
    out = np.zeros(n)
    t, gap = 0.0, 0.85
    while t < d - 0.3:  # ตุบ-ตุบ เร็วขึ้นเรื่อยๆ ก่อนผีโผล่
        for off, g in ((0, 1.0), (0.16, 0.7)):
            i = int((t + off) * SR)
            k = np.arange(int(0.16 * SR)) / SR
            beat = np.sin(2 * np.pi * 52 * k) * np.exp(-k * 28) * g
            out[i:i + len(beat)] += beat[: max(0, n - i)]
        t += gap
        gap = max(0.42, gap * 0.9)
    return out * 1.6


def _drone(rng, d):
    t = np.arange(int(d * SR)) / SR
    v = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) for f in (55, 55.7, 82.4, 116.3))  # คอร์ดเพี้ยนต่ำๆ
    v *= 0.6 + 0.4 * np.sin(2 * np.pi * t / 9)
    return _lp(v, 0.8) * 0.12


def _swell(rng, d=1.4):
    t = np.arange(int(d * SR)) / SR
    noise = _bp(rng.standard_normal(len(t)), 400, 5000)
    return noise * (t / d) ** 3 * 1.4  # เสียงดูดขึ้นก่อนตกใจ


def ambience(total: float, g: dict, out: Path, seed: int = 0, sel: dict | None = None) -> Path:
    """รวมเสียงผีทั้งคลิปเป็นไฟล์เดียว: โดรนต่ำ, เสียงหญิงฮัมไกลๆ, ประตูเอี๊ยด, เสียงกระซิบซ้ายขวา,
    หัวใจเต้นเร็วขึ้น + เสียงดูดก่อนผีโผล่"""
    import wave
    rng = np.random.default_rng(seed)
    n = int((total + 1) * SR)
    L, R = np.zeros(n), np.zeros(n)

    def put(sig, t, pan, gain):
        i = int(max(0, t) * SR)
        if i >= n:
            return
        sig = sig[: n - i] * gain
        L[i:i + len(sig)] += sig * (1 - pan)
        R[i:i + len(sig)] += sig * pan

    d = _drone(rng, total + 1)
    L += d
    R += d
    tj, ta = g.get("jump", total * 0.75), g.get("apparition", total * 0.4)
    put(_verb(_wail(rng), 0.8), total * rng.uniform(0.12, 0.22), rng.uniform(0.25, 0.75), 0.22)
    put(_verb(_creak(rng)), max(2.5, ta - rng.uniform(2.5, 4)), rng.choice([0.2, 0.8]), 0.30)
    for k in range(2):
        put(_verb(_whisper(rng), 0.6), ta + k * rng.uniform(1.2, 2.2) - 0.5, 0.1 if k % 2 == 0 else 0.9, 0.28)
    put(_heart(rng), tj - 3.6, 0.5, 0.55)
    put(_swell(rng), tj - 1.4, 0.5, 0.35)
    if total - tj > 6:  # หลังตกใจ: กระซิบอีกครั้งเบาๆ ก่อนจบ
        put(_verb(_whisper(rng), 0.7), total - rng.uniform(4, 5.5), rng.uniform(0.2, 0.8), 0.2)
    if sel:  # เอฟเฟกต์เสียงสุ่มต่อคลิป (horror_fx): เคาะประตู ฝีเท้า หายใจ ระฆัง ฯลฯ
        from . import horror_fx
        for sig, t0, pan, gain in horror_fx.sound_events(sel, total, tj, ta, rng):
            put(_verb(sig, 0.4), t0, pan, gain)
        if "silence_before" in sel.get("a", []):  # เงียบสนิทก่อนผีโผล่ ให้ใจหาย
            i0, i1 = int(max(0, tj - 0.9) * SR), int(max(0, tj - 0.03) * SR)
            L[i0:i1] *= 0.03
            R[i0:i1] *= 0.03
    st = np.stack([L, R], 1)[: int(total * SR)]
    st /= max(1e-6, np.abs(st).max()) / 0.8
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())
    return out
