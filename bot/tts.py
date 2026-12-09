"""เสียงพากย์ภาษาไทย: Microsoft Edge TTS (เสียงดีกว่า) -> สำรองด้วย Google TTS"""
import asyncio
import os
import subprocess
import time
from pathlib import Path
from . import config


async def _edge(text: str, out: Path, voice: str, rate: str = "+0%", pitch: str = "+0Hz"):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(out))


def _gtts(text: str, out: Path):
    from gtts import gTTS
    raw = out.with_suffix(".g.mp3")
    gTTS(text, lang="th").save(str(raw))
    # gTTS พูดช้า เร่ง 1.2 เท่าให้กระชับแบบ Reels
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-filter:a", "atempo=1.2",
                    str(out)], check=True)


import re

_THAI = r"[\u0E00-\u0E7F]"


def speakable(scene: dict) -> str:
    """ข้อความสำหรับพากย์: ใช้ 'speak' ที่พิสูจน์อักษรแล้ว ถ้าไม่มีให้ตัดช่องว่างกลางวลีไทย
    (ช่องว่างในบทมีไว้ตัดซับ แต่ทำให้เสียงพากย์เว้นจังหวะกระตุก)"""
    if scene.get("speak"):
        return scene["speak"]
    return re.sub(f"(?<={_THAI}) (?={_THAI})", "", scene["text"])


_LOCKED: dict = {}  # ล็อกเสียงเดียวตลอดคลิป ไม่ให้เสียงปนกัน


def reset_voice():
    _LOCKED.clear()


def _rate() -> str:
    """ความเร็วเสียงพากย์: ปกติเร็วขึ้นนิด (+6%) ฟังกระชับ · เรื่องผีช้าลงนิดให้หลอน · ตั้งเองได้ด้วย TTS_RATE"""
    if os.getenv("TTS_RATE"):
        return os.getenv("TTS_RATE")
    return "-4%" if config.horror() else "+6%"


def speak(text: str, out: Path, voice: str = None) -> float:
    if "voice" in _LOCKED:
        voices = [_LOCKED["voice"]]
    else:
        voices = [voice or config.TTS_VOICE]  # เสียงเดียวตลอด ไม่สลับเพศ
    for v in dict.fromkeys(voices):
        if v == "gtts":
            break
        for attempt in range(3):
            try:
                asyncio.run(_edge(text, out, v, _rate()))
                if out.exists() and out.stat().st_size > 1000:
                    _LOCKED["voice"] = v
                    return duration(out)
            except Exception as e:
                print(f"[tts] edge {v} failed ({attempt + 1}): {e}", flush=True)
                time.sleep(1 + attempt)
    _LOCKED["voice"] = "gtts"
    print("[tts] ใช้เสียงสำรอง Google TTS", flush=True)
    _gtts(text, out)
    return duration(out)


def duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, errors="replace", check=True)
    return float(r.stdout.strip())


def speak_as(text: str, out: Path, voice: str, pitch: str = "+0Hz", rate: str = "+0%", key: str = "") -> float:
    """เสียงของตัวละครแต่ละตัว (ละคร): ล็อกเสียงต่อตัวละคร ไม่ให้เปลี่ยนกลางเรื่อง"""
    lk = f"char:{key}"
    chain = [_LOCKED[lk]] if lk in _LOCKED else (
        [voice, "th-TH-AcharaNeural"] if "Premwadee" in voice else [voice])
    for v in dict.fromkeys(chain):
        if v == "gtts":
            break
        for attempt in range(2):
            try:
                asyncio.run(_edge(text, out, v, rate, pitch))
                if out.exists() and out.stat().st_size > 1000:
                    _LOCKED[lk] = v
                    return duration(out)
            except Exception as e:
                print(f"[tts] {v} failed ({attempt + 1}): {e}", flush=True)
                time.sleep(1 + attempt)
    _LOCKED[lk] = "gtts"  # Google TTS ไทยเป็นเสียงผู้หญิง
    _gtts(text, out)
    return duration(out)
