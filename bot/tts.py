"""เสียงพากย์ภาษาไทย: Microsoft Edge TTS (เสียงดีกว่า) -> สำรองด้วย Google TTS"""
import asyncio
import subprocess
import time
from pathlib import Path
from . import config


async def _edge(text: str, out: Path, voice: str):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate="+0%").save(str(out))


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


def speak(text: str, out: Path, voice: str = None) -> float:
    if "voice" in _LOCKED:
        voices = [_LOCKED["voice"]]
    else:
        voices = [voice or config.TTS_VOICE, "th-TH-NiwatNeural"]
    for v in dict.fromkeys(voices):
        if v == "gtts":
            break
        for attempt in range(4 if "voice" in _LOCKED else 2):
            try:
                asyncio.run(_edge(text, out, v))
                if out.exists() and out.stat().st_size > 1000:
                    _LOCKED["voice"] = v
                    return duration(out)
            except Exception as e:
                print(f"[tts] edge {v} failed ({attempt + 1}): {e}", flush=True)
                time.sleep(2 + attempt * 2)
    _LOCKED["voice"] = "gtts"
    print("[tts] ใช้เสียงสำรอง Google TTS", flush=True)
    _gtts(text, out)
    return duration(out)


def duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())
