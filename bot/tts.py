"""เสียงพากย์ภาษาไทยด้วย Microsoft Edge TTS (ฟรี)"""
import asyncio
import subprocess
from pathlib import Path
import edge_tts
from . import config


async def _speak(text: str, out: Path, voice: str):
    await edge_tts.Communicate(text, voice, rate="+8%").save(str(out))


def speak(text: str, out: Path, voice: str = None) -> float:
    asyncio.run(_speak(text, out, voice or config.TTS_VOICE))
    return duration(out)


def duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())
