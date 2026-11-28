"""แต่งเพลงประกอบ + สร้างเสียงเอฟเฟกต์เองด้วยโค้ด (ไม่ติดลิขสิทธิ์ 100%)
เพลงสุ่มคีย์/คอร์ด/จังหวะใหม่ทุกคลิป ตามอารมณ์: chill, upbeat, epic, mystery
"""
import random
import wave
from pathlib import Path
import numpy as np

SR = 44100

MOODS = {
    #           bpm range    scale(minor?)  progressions (scale degrees)
    "chill":   ((78, 90),   False, [[1, 6, 4, 5], [1, 5, 6, 4], [6, 4, 1, 5]]),
    "upbeat":  ((112, 124), False, [[1, 5, 6, 4], [4, 1, 5, 6], [1, 4, 6, 5]]),
    "epic":    ((92, 104),  True,  [[1, 6, 3, 7], [1, 7, 6, 7], [6, 4, 1, 5]]),
    "mystery": ((84, 96),   True,  [[1, 6, 1, 7], [1, 4, 6, 5], [1, 7, 6, 5]]),
}
MAJOR = [0, 2, 4, 5, 7, 9, 11]
MINOR = [0, 2, 3, 5, 7, 8, 10]


def _hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def _env(n: int, a: float, r: float) -> np.ndarray:
    e = np.ones(n)
    ai, ri = max(int(a * SR), 1), max(int(r * SR), 1)
    e[:ai] = np.linspace(0, 1, ai)[:n]
    if ri < n:
        e[-ri:] *= np.linspace(1, 0, ri)
    return e


def _tone(freq: float, dur: float, kind="sine", a=0.01, r=0.1, detune=0.0) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    ph = 2 * np.pi * freq * t
    if kind == "sine":
        w = np.sin(ph)
    elif kind == "tri":
        w = 2 / np.pi * np.arcsin(np.sin(ph))
    else:  # soft saw (ฮาร์มอนิกไม่กี่ตัว ให้เสียงนุ่ม)
        w = sum(np.sin(ph * k) / k for k in range(1, 6)) * 0.6
    if detune:
        w = 0.5 * w + 0.5 * np.sin(2 * np.pi * freq * (1 + detune) * t)
    return w * _env(len(t), a, r)


def _lowpass(x: np.ndarray, cutoff: float, taps: int = 129) -> np.ndarray:
    """FIR windowed-sinc low-pass (เร็ว ใช้ numpy ล้วน)"""
    fc = cutoff / SR
    k = np.arange(taps) - (taps - 1) / 2
    h = np.sinc(2 * fc * k) * np.hamming(taps)
    h /= h.sum()
    return np.convolve(x, h, mode="same")


def _place(buf: np.ndarray, sig: np.ndarray, at: float, gain=1.0):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[:j - i] * gain


def _reverb(x: np.ndarray) -> np.ndarray:
    y = x.copy()
    for d, g in ((0.031, 0.35), (0.047, 0.28), (0.071, 0.22), (0.113, 0.16), (0.167, 0.11)):
        k = int(d * SR)
        y[k:] += x[:-k] * g
    return y


def _write(path: Path, x: np.ndarray):
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.89
    st = np.stack([x, x], axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def compose(duration: float, out: Path, mood: str = "chill", seed: int | None = None) -> dict:
    """แต่งเพลงความยาว duration วินาที: pad คอร์ด + เบส + อาร์เปจโจ + กลอง (intro/outro นุ่มๆ)"""
    rng = random.Random(seed)
    mood = mood if mood in MOODS else "chill"
    (lo, hi), minor, progs = MOODS[mood]
    bpm = rng.randint(lo, hi)
    beat = 60 / bpm
    bar = beat * 4
    root = 57 + rng.choice([-5, -3, -2, 0, 2, 3])  # รอบๆ A3
    scale = MINOR if minor else MAJOR
    prog = rng.choice(progs)
    n = int((duration + 1) * SR)
    pad, bass, arp, drums = (np.zeros(n) for _ in range(4))

    def chord(deg: int) -> list[int]:
        i = deg - 1
        return [root + scale[(i + k) % 7] + 12 * ((i + k) // 7) for k in (0, 2, 4)]

    t, b = 0.0, 0
    while t < duration + bar:
        notes = chord(prog[b % len(prog)])
        for m in notes + [notes[0] + 12]:
            _place(pad, _tone(_hz(m), bar + 0.4, "saw", a=0.4, r=0.6, detune=0.004), t, 0.16)
        for k in range(4 if mood in ("upbeat", "epic") else 2):
            _place(bass, _tone(_hz(notes[0] - 24), beat * (1 if k % 2 else 0.9) * (4 / (4 if mood in ("upbeat", "epic") else 2)),
                               "tri", a=0.01, r=0.15), t + k * bar / (4 if mood in ("upbeat", "epic") else 2), 0.5)
        steps = 8 if mood != "chill" else 4
        pattern = rng.sample([0, 1, 2, 3, 2, 1], 4) if b % 2 == 0 else [0, 1, 2, 1]
        for s in range(steps):
            m = notes[pattern[s % 4] % 3] + 12 * (1 + (pattern[s % 4] // 3))
            _place(arp, _tone(_hz(m), beat * 0.45, "sine", a=0.005, r=0.2), t + s * bar / steps, 0.22)
        for q in range(4):  # กลอง
            bt = t + q * beat
            if mood != "mystery" or q % 2 == 0:
                if q in (0, 2) or mood == "upbeat":
                    _place(drums, _kick(), bt, 0.7)
            if q in (1, 3) and mood in ("upbeat", "chill", "epic"):
                _place(drums, _snare(rng), bt, 0.35 if mood == "chill" else 0.45)
            for h in (0, 0.5):
                _place(drums, _hat(rng), bt + h * beat, 0.06 if h else 0.04)
        t += bar
        b += 1

    pad = _lowpass(pad, 1800 if mood != "mystery" else 1100)
    mix = _reverb(pad + arp) * 0.9 + bass * 0.8 + drums
    # intro เบาๆ 1 ห้องแรก (ไม่มีกลอง) + fade out
    intro = int(min(bar, 2.5) * SR)
    mix[:intro] = (_reverb(pad + arp)[:intro] * 0.9) * np.linspace(0.3, 1, intro)
    mix = mix[: int(duration * SR)]
    fo = int(min(2.5, duration / 4) * SR)
    mix[-fo:] *= np.linspace(1, 0, fo)
    _write(out, mix)
    return {"mood": mood, "bpm": bpm, "key": root, "progression": prog}


# ------------------------------------------------------------ drum hits
def _kick() -> np.ndarray:
    d = 0.35
    t = np.arange(int(d * SR)) / SR
    f = 50 + 90 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def _snare(rng) -> np.ndarray:
    d = 0.2
    t = np.arange(int(d * SR)) / SR
    noise = np.random.default_rng(rng.randint(0, 9999)).uniform(-1, 1, len(t))
    return (noise * 0.7 + np.sin(2 * np.pi * 190 * t) * 0.3) * np.exp(-t * 22)


def _hat(rng) -> np.ndarray:
    d = 0.05
    t = np.arange(int(d * SR)) / SR
    noise = np.random.default_rng(rng.randint(0, 9999)).uniform(-1, 1, len(t))
    noise = np.diff(noise, prepend=0)  # high-pass แบบง่าย
    return noise * np.exp(-t * 80)


# ------------------------------------------------------------ เสียงเอฟเฟกต์
def sfx_impact(out: Path):
    """ตูม! เปิดคลิป"""
    d = 1.6
    t = np.arange(int(d * SR)) / SR
    f = 38 + 120 * np.exp(-t * 12)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    rng = np.random.default_rng(1)
    noise = _lowpass(rng.uniform(-1, 1, len(t)), 900) * np.exp(-t * 14) * 2.5
    _write(out, _reverb(boom + noise))


def sfx_ding(out: Path):
    """ติ๊ง! ตอนคำสำคัญขึ้น"""
    d = 0.9
    x = (_tone(1567.98, d, "sine", a=0.002, r=0.85) + 0.5 * _tone(2349.3, d, "sine", a=0.002, r=0.8)
         + 0.2 * _tone(3135.96, d, "sine", a=0.002, r=0.85))
    t = np.arange(len(x)) / SR
    _write(out, _reverb(x * np.exp(-t * 4)))


def sfx_pop(out: Path):
    """ป๊อป! การ์ดกดติดตาม"""
    d = 0.18
    t = np.arange(int(d * SR)) / SR
    f = 300 + 900 * np.exp(-t * 40)
    _write(out, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 28))


def sfx_riser(out: Path, d: float = 1.2):
    """ซู่ขึ้น ก่อนเข้าช่วงสำคัญ"""
    t = np.arange(int(d * SR)) / SR
    rng = np.random.default_rng(2)
    noise = rng.uniform(-1, 1, len(t))
    sweep = np.sin(2 * np.pi * np.cumsum(200 + 1800 * (t / d) ** 2) / SR)
    _write(out, (noise * 0.4 + sweep * 0.3) * (t / d) ** 2)
