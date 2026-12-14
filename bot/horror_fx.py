"""คลังเอฟเฟกต์คลิปผี: สุ่ม 6-8 อย่างต่อคลิป (ไม่ซ้ำกัน ไม่รก) — ภาพ, แสง, ตัวหนังสือ, เสียง, การตัดต่อ
ทุกอย่างทำด้วย ffmpeg/numpy ฟรี ไม่ใช้ภาพ/เสียงของใคร
กฎความปลอดภัย: ไม่มีแสงกะพริบเร็วเกิน 3 ครั้ง/วินาที, ไม่มีเลือด, เสียงตกใจไม่ดังจนแตก"""
from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np

# กลุ่ม -> เอฟเฟกต์ (สุ่มไม่เกิน 1-2 อย่างต่อกลุ่ม เพื่อไม่ให้ทับกันจนรก)
VIDEO = {
    "camera": ["shake", "slowzoom", "tilt"],
    "filter": ["vhs", "oldfilm", "nightvision", "bw_flashback", "rgbsplit_jump", "invert_jump", "breathe"],
    "light": ["lightning", "candle", "powercut", "redglow"],
    "text": ["headphones", "timestamp", "legend", "subliminal", "nextep"],
}
AUDIO = ["breath", "knock", "footsteps", "drip", "howl", "bell", "chime", "clock", "radio", "slam", "silence_before",
         "voice_echo"]
TIMES = ["ตี 2:47", "ตี 3:13", "เที่ยงคืน 00:04", "ตี 1:59", "ตี 4:00"]
SUBLIM = ["เธออยู่ข้างหลังคุณ", "อย่าหันไป", "ได้ยินไหม", "เธอยังอยู่ตรงนั้น"]


def choose(seed: int | None = None) -> dict:
    if os.getenv("HORROR_FX", "1") == "0":
        return {"v": [], "a": [], "seed": 0}
    rnd = random.Random(seed)
    v = [rnd.choice(VIDEO["camera"])]
    v += rnd.sample(VIDEO["filter"], 2)
    v += [rnd.choice(VIDEO["light"])]
    v += rnd.sample(VIDEO["text"], 2)
    if "vhs" in v and "oldfilm" in v:
        v.remove("oldfilm")
    a = rnd.sample(AUDIO, 4)
    if rnd.random() < 0.6 and "silence_before" not in a:
        a.append("silence_before")  # เงียบก่อนผีโผล่ ได้ผลมากที่สุด ใช้บ่อย
    return {"v": v, "a": a, "seed": rnd.randint(1, 10 ** 6), "time": rnd.choice(TIMES), "sub": rnd.choice(SUBLIM)}


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def video_filters(sel: dict, W: int, H: int, total: float, tj: float, ta: float, starts: list[float], font: str) -> list[str]:
    """ตัวกรองภาพต่อท้ายกันเป็นสายเดียว (ใส่ก่อนซับ)"""
    rnd = random.Random(sel.get("seed", 1))
    v, f = sel.get("v", []), []
    win = lambda a, b: f"enable='between(t,{a:.2f},{b:.2f})'"  # noqa: E731
    if "shake" in v or "slowzoom" in v or "tilt" in v:
        z = "1.06" if "shake" in v else f"(1.02+0.07*t/{total:.2f})"
        sx = "6*sin(t*2.1)+3*sin(t*5.3)" if "shake" in v else "0"
        sy = "5*cos(t*1.7)+3*sin(t*4.1)" if "shake" in v else "0"
        f.append(f"scale=w='trunc(iw*{z}/2)*2':h=-2:eval=frame,crop={W}:{H}:x='(iw-{W})/2+{sx}':y='(ih-{H})/2+{sy}'")
        if "tilt" in v:
            f.append(f"rotate=a='0.012*sin(t*0.6)':fillcolor=black,scale=iw*1.03:-2,crop={W}:{H}")
    if "vhs" in v:  # เทปเก่า: เส้นสแกน + เม็ด + สีเหลื่อมนิดๆ
        f += ["rgbashift=rh=3:bh=-3", "noise=alls=8:allf=t", f"drawgrid=w=iw:h=4:t=1:c=black@0.22"]
    if "oldfilm" in v:  # ฟิล์มเก่า: ซีดอมเหลือง เม็ดหยาบ ขอบมืด
        f += ["colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131", "eq=saturation=0.6",
              "noise=alls=14:allf=t", "vignette=PI/3"]
    if "nightvision" in v and len(starts) > 3:  # กล้องอินฟราเรด 1 ฉากกลางเรื่อง
        a = starts[len(starts) // 3]
        b = starts[len(starts) // 3 + 1]
        f.append(f"colorchannelmixer=.2:.5:.1:0:.3:.9:.2:0:.1:.3:.05:{win(a, b)}")
        f.append(f"drawtext=fontfile='{font}':text='REC ●':x=40:y=200:fontsize=40:fontcolor=red@0.85:{win(a, b)}")
    if "bw_flashback" in v and len(starts) > 4:  # ขาวดำตอนเล่าอดีต
        a, b = starts[1], starts[2]
        f.append(f"hue=s=0:{win(a, b)}")
    if "rgbsplit_jump" in v:
        f.append(f"rgbashift=rh=14:bh=-14:{win(tj, tj + 0.5)}")
    if "invert_jump" in v:
        f.append(f"negate=enable='between(t,{tj + 0.5:.2f},{tj + 0.6:.2f})'")
    if "breathe" in v:  # ขอบจอมืดหายใจเข้าออก
        f.append("vignette=angle='PI/4+0.12*sin(t*1.3)':eval=frame")
    if "lightning" in v:  # ฟ้าแลบ 2 ครั้ง (ห่างกันพอ ไม่กะพริบถี่)
        for t0 in sorted(rnd.sample([x for x in starts if 3 < x < tj - 2] or [total * 0.3], 1)):
            f.append(f"eq=brightness=0.45:{win(t0, t0 + 0.08)}")
            f.append(f"eq=brightness=0.25:{win(t0 + 0.45, t0 + 0.55)}")
    if "candle" in v:  # แสงเทียนวูบไหวเบาๆ (ช้า ไม่ใช่กะพริบ)
        f.append("eq=brightness='0.03*sin(t*2.3)*sin(t*0.9)':eval=frame")
    if "powercut" in v:  # ไฟดับ 0.6 วิ ก่อนเฉลย
        t0 = max(3.5, tj - rnd.uniform(5, 8))
        f.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:{win(t0, t0 + 0.6)}")
    if "redglow" in v:
        f.append(f"colorbalance=rs=0.12:rm=0.06:{win(tj - 2.5, tj + 1.5)}")
    if font:
        if "headphones" in v:
            f.append(f"drawtext=fontfile='{font}':text='ใส่หูฟังดู':x=(w-tw)/2:y=h*0.80:fontsize=46:fontcolor=white@0.9:"
                     f"box=1:boxcolor=black@0.5:boxborderw=14:alpha='if(lt(t,2.4),1,max(0,1-(t-2.4)/0.4))':enable='lt(t,2.8)'")
        if "timestamp" in v:  # วันเวลาแบบบันทึกเหตุการณ์ ค่อยๆ พิมพ์
            txt = sel.get("time", "ตี 2:47")
            f.append(f"drawtext=fontfile='{font}':text='{_esc(txt)}':x=48:y=h*0.17:fontsize=40:fontcolor=white@0.85:"
                     f"alpha='min(1,max(0,(t-3.4)/0.6))*max(0,min(1,(9-t)/0.6))':enable='between(t,3.4,9)'")
        if "legend" in v:
            f.append(f"drawtext=fontfile='{font}':text='ตำนาน · ความเชื่อพื้นบ้าน':x=(w-tw)/2:y=h*0.17:fontsize=36:"
                     f"fontcolor=0xd8c9a0@0.9:alpha='min(1,max(0,(t-3.3)/0.5))*max(0,min(1,(7.5-t)/0.5))':enable='between(t,3.3,7.5)'")
        if "subliminal" in v:  # ข้อความแวบ 0.13 วิ ครั้งเดียว
            t0 = max(4, min(ta + 3, total - 6))
            f.append(f"drawtext=fontfile='{font}':text='{_esc(sel.get('sub', 'อย่าหันไป'))}':x=(w-tw)/2:y=h*0.45:"
                     f"fontsize=70:fontcolor=0xd01818:borderw=4:bordercolor=black:{win(t0, t0 + 0.13)}")
        if "nextep" in v:
            f.append(f"drawtext=fontfile='{font}':text='ตอนต่อไป…':x=(w-tw)/2:y=h*0.30:fontsize=60:fontcolor=white@0.9:"
                     f"borderw=4:bordercolor=black:alpha='min(1,max(0,(t-{total - 2.2:.2f})/0.5))':enable='gte(t,{total - 2.2:.2f})'")
    return f


# ---------------- เสียง ----------------
SR = 44100


def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(r, 1e-4))


def _breath(rng):
    n = int(2.6 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    from scipy.signal import butter, sosfilt
    x = sosfilt(butter(2, [300, 2500], btype="band", fs=SR, output="sos"), noise)
    env = np.clip(np.sin(2 * np.pi * t / 1.3), 0, 1) ** 1.5  # หายใจเข้า-ออก 2 ครั้ง
    return x * env * 2.2


def _knock(rng):
    out = np.zeros(int(1.6 * SR))
    for k in range(3):
        i = int(k * rng.uniform(0.32, 0.4) * SR)
        m = int(0.12 * SR)
        tt = np.arange(m) / SR
        hit = (np.sin(2 * np.pi * 180 * tt) * 0.8 + rng.standard_normal(m) * 0.4) * np.exp(-tt * 40)
        out[i:i + m] += hit
    return out * 1.4


def _steps(rng):
    out = np.zeros(int(3.2 * SR))
    t, gap, g = 0.0, 0.62, 0.4
    while t < 2.9:  # ฝีเท้าค่อยๆ ดังขึ้น = เดินเข้ามาใกล้
        i = int(t * SR)
        m = int(0.1 * SR)
        tt = np.arange(m) / SR
        out[i:i + m] += (np.sin(2 * np.pi * 95 * tt) + rng.standard_normal(m) * 0.5) * np.exp(-tt * 35) * g
        t += gap
        g = min(1.2, g * 1.25)
    return out


def _drip(rng):
    out = np.zeros(int(4 * SR))
    for k in range(5):
        i = int((k * 0.8 + rng.uniform(0, 0.2)) * SR)
        m = int(0.08 * SR)
        tt = np.arange(m) / SR
        f = 900 + 1400 * np.exp(-tt * 60)
        out[i:i + m] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 45) * 0.6
    return out


def _howl(rng):
    d = 3.0
    t = np.arange(int(d * SR)) / SR
    f = 380 + 240 * np.sin(np.pi * t / d) ** 2
    v = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.01 * np.sin(2 * np.pi * 6 * t))) / SR)
    return v * np.sin(np.pi * t / d) ** 2 * 0.4


def _bell(rng):
    d = 4.5
    t = np.arange(int(d * SR)) / SR
    f0 = rng.uniform(180, 240)
    v = sum(np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * dcy) * g for r, dcy, g in
            ((1, 0.6, 1), (2.76, 1.2, 0.5), (5.4, 2, 0.3), (8.9, 3, 0.15)))  # ระฆังวัดไกลๆ
    return v * 0.35


def _chime(rng):
    out = np.zeros(int(3 * SR))
    for k in range(6):
        i = int(rng.uniform(0, 1.8) * SR)
        m = int(1.2 * SR)
        tt = np.arange(m) / SR
        out[i:i + m] += np.sin(2 * np.pi * rng.uniform(1800, 3200) * tt) * np.exp(-tt * 3) * 0.2
    return out


def _clock(rng):
    out = np.zeros(int(4 * SR))
    for k in range(8):
        i = int(k * 0.5 * SR)
        m = int(0.02 * SR)
        out[i:i + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / 80) * (0.5 if k % 2 else 0.35)
    return out


def _radio(rng):
    n = int(1.8 * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n) * 0.35 * (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t))
    x += np.sin(2 * np.pi * (600 + 900 * t) * t) * 0.15  # เสียงจูนคลื่น
    return x * np.hanning(n)


def _slam(rng):
    m = int(1.2 * SR)
    tt = np.arange(m) / SR
    from scipy.signal import lfilter
    low = lfilter([0.04], [1, -0.96], rng.standard_normal(m))
    return (low * 6 + np.sin(2 * np.pi * 70 * tt)) * np.exp(-tt * 6) * 0.9


GEN = {"breath": _breath, "knock": _knock, "footsteps": _steps, "drip": _drip, "howl": _howl, "bell": _bell,
       "chime": _chime, "clock": _clock, "radio": _radio, "slam": _slam}


def sound_events(sel: dict, total: float, tj: float, ta: float, rng) -> list[tuple]:
    """[(สัญญาณ, เวลาเริ่ม, pan, gain)] วางในช่วงที่ไม่ชนกับผีแวบ/ผีโผล่"""
    out = []
    free = [x for x in np.arange(3.5, total - 3, 0.5) if abs(x - tj) > 3.5 and abs(x - ta) > 1.5]
    rng.shuffle(free)
    for k in sel.get("a", []):
        if k not in GEN:
            continue
        t0 = float(free.pop()) if free else total * 0.3
        if k == "footsteps":
            t0 = max(3.5, tj - 6.5)  # ฝีเท้าเดินเข้ามาก่อนเฉลย
        if k == "breath":
            t0 = max(3.5, tj - 4.5) if rng.random() < 0.5 else t0
        out.append((GEN[k](rng), t0, float(rng.uniform(0.15, 0.85)), {"slam": 0.5, "bell": 0.35}.get(k, 0.4)))
    return out
