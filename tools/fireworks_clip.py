"""คลิปดอกไม้ไฟ 9:16 สร้างเองทั้งหมด (ภาพจาก tools/fireworks.c + เสียงสังเคราะห์) ไม่ใช้ภาพ/เสียงของใคร
ใช้: python tools/fireworks_clip.py out.mp4 [--sec 32] [--seed N] [--theme 0-3] [--title "..."] [--greet "..."]
ธีม: 0 หลากสี · 1 ทองแดง · 2 ฟ้าม่วงชมพู · 3 แดงเขียวทอง"""
from __future__ import annotations

import argparse
import os
import random
import subprocess
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SR = 44100


def build() -> Path:
    exe = ROOT / ".fireworks"
    src = ROOT / "fireworks.c"
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-o", str(exe), str(src), "-lm"], check=True)
    return exe


def _lp(x: np.ndarray, a: float) -> np.ndarray:
    from scipy.signal import lfilter
    return lfilter([1 - a], [1, -a], x)


def synth(events: list[tuple], sec: float, seed: int) -> np.ndarray:
    """เสียงพลุ: หวีดตอนยิง, ตูมทุ้มตอนแตก (มาช้ากว่าแสงนิดหน่อย), เปรี๊ยะๆ ตอนประกายระยิบ + เสียงก้องเมือง"""
    rnd = np.random.default_rng(seed)
    n = int(sec * SR) + SR
    L, R = np.zeros(n), np.zeros(n)

    def put(sig, t, pan, gain):
        i = int(t * SR)
        if i >= n:
            return
        sig = sig[: n - i] * gain
        L[i:i + len(sig)] += sig * (1 - pan * 0.7)
        R[i:i + len(sig)] += sig * (0.3 + pan * 0.7)

    for ev in events:
        t, kind, x = ev[0], ev[1], ev[2]
        if kind == "launch":
            d = rnd.uniform(0.7, 1.1)
            tt = np.arange(int(d * SR)) / SR
            f = 700 + 900 * tt / d
            whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25 + _lp(rnd.standard_normal(len(tt)), 0.6) * 0.5
            env = np.minimum(1, tt / 0.08) * np.exp(-tt * 1.5)
            put(whistle * env, t, x, rnd.uniform(0.05, 0.11))
        elif kind == "boom":
            d = 2.2
            tt = np.arange(int(d * SR)) / SR
            noise = _lp(_lp(rnd.standard_normal(len(tt)), 0.93), 0.9)
            thump = np.sin(2 * np.pi * rnd.uniform(45, 70) * tt) * np.exp(-tt * 6)
            sig = (noise * 6 * np.exp(-tt * rnd.uniform(2.2, 3.5)) + thump * 0.9)
            sig[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
            put(sig, t + rnd.uniform(0.18, 0.35), x, rnd.uniform(0.35, 0.6))
        elif kind == "crackle":
            d = 1.6
            m = int(d * SR)
            sig = np.zeros(m)
            for _ in range(rnd.integers(60, 120)):
                j = int(rnd.uniform(0, 1) ** 1.6 * (m - 400))
                sig[j:j + 300] += rnd.standard_normal(300) * np.exp(-np.arange(300) / 40) * rnd.uniform(0.3, 1)
            put(sig, t, x, 0.18)
    # เสียงก้อง: ดีเลย์หลายชั้นแบบสะท้อนตึก
    for d, g in ((0.11, 0.35), (0.23, 0.25), (0.41, 0.18), (0.67, 0.12)):
        k = int(d * SR)
        L[k:] += _lp(R[:-k], 0.7) * g
        R[k:] += _lp(L[:-k], 0.7) * g
    # ลมกลางคืนเบาๆ
    amb = _lp(_lp(rnd.standard_normal(n), 0.995), 0.99) * 0.6
    L += amb
    R += np.roll(amb, 2000)
    st = np.stack([L, R], 1)[: int(sec * SR)]
    st /= max(1e-6, np.abs(st).max()) / 0.89
    fade = int(1.2 * SR)
    st[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return st


def _font() -> str:
    for f in ("~/.local/share/fonts/Kanit-ExtraBold.ttf", "~/.fonts/Kanit-ExtraBold.ttf", "/usr/share/fonts/truetype/tlwg/Loma-Bold.ttf"):
        p = Path(os.path.expanduser(f))
        if p.exists():
            return str(p)
    return ""


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


def make(out: Path, sec: float = 32, seed: int | None = None, theme: int | None = None,
         title: str = "", greet: str = "", brand: str = "", single: bool = False, slow: float = 1.0) -> Path:
    seed = seed if seed is not None else random.randint(1, 10 ** 6)
    theme = theme if theme is not None else random.randint(0, 3)
    exe = build()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        evf, wav = td / "ev.txt", td / "a.wav"
        silent = td / "v.mp4"
        p1 = subprocess.Popen([str(exe), str(sec), str(seed), str(theme), str(evf), "1" if single else "0", str(slow)], stdout=subprocess.PIPE)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "540x960", "-r", "30",
                        "-i", "-", "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "18", "-pix_fmt", "yuv420p", str(silent)], stdin=p1.stdout, check=True)
        p1.wait()
        evs = []
        for ln in evf.read_text().splitlines():
            a = ln.split()
            evs.append((float(a[0]), a[1], float(a[2])))
        st = synth(evs, sec, seed)
        import wave
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((st * 32767).astype("<i2").tobytes())
        font = _font()
        vf = ["eq=saturation=1.35"] if single else []
        if font and brand:
            vf.append(f"drawtext=fontfile='{font}':text='{_esc(brand)}':x=w-tw-36:y=60:fontsize=34:"
                      "fontcolor=white@0.75:box=1:boxcolor=black@0.35:boxborderw=12")
        if font and title:
            vf.append(f"drawtext=fontfile='{font}':text='{_esc(title)}':x=(w-tw)/2:y=h*0.80:fontsize=64:fontcolor=white:"
                      "borderw=5:bordercolor=black@0.8:alpha='if(lt(t,0.3),t/0.3,if(lt(t,3.2),1,max(0,1-(t-3.2)/0.5)))'")
        if font and greet:
            t0 = max(sec - 6.5, 1)
            vf.append(f"drawtext=fontfile='{font}':text='{_esc(greet)}':x=(w-tw)/2:y=h*0.80:fontsize=78:fontcolor=#ffd84a:"
                      f"borderw=6:bordercolor=black@0.85:enable='gte(t,{t0})':alpha='min(1,(t-{t0})/0.6)'")
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", str(wav)]
        if vf:
            cmd += ["-vf", ",".join(vf), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p"]
        else:
            cmd += ["-c:v", "copy"]
        cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True)
    print(f"🎆 ดอกไม้ไฟ seed={seed} theme={theme} -> {out}", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--sec", type=float, default=32)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--theme", type=int)
    ap.add_argument("--title", default="")
    ap.add_argument("--greet", default="")
    ap.add_argument("--brand", default="")
    ap.add_argument("--single", action="store_true", help="ลูกเดียวใหญ่ๆ พื้นหลังมืด")
    ap.add_argument("--slow", type=float, default=1.0, help="สโลว์โมชัน เช่น 2 = ช้าลง 2 เท่า")
    a = ap.parse_args()
    make(Path(a.out), a.sec, a.seed, a.theme, a.title, a.greet, a.brand, a.single, a.slow)
