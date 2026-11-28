"""เสียงพากย์ภาษาไทย: Microsoft Edge TTS (เสียงดีกว่า) -> สำรองด้วย Google TTS"""
import asyncio
import subprocess
import time
from pathlib import Path
from . import config


async def _edge(text: str, out: Path, voice: str):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate="+8%").save(str(out))


def _gtts(text: str, out: Path):
    from gtts import gTTS
    raw = out.with_suffix(".g.mp3")
    gTTS(text, lang="th").save(str(raw))
    # gTTS พูดช้า เร่ง 1.2 เท่าให้กระชับแบบ Reels
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-filter:a", "atempo=1.2",
                    str(out)], check=True)


def speak(text: str, out: Path, voice: str = None) -> float:
    voices = [voice or config.TTS_VOICE, "th-TH-NiwatNeural", "th-TH-AcharaNeural"]
    for v in dict.fromkeys(voices):
        for attempt in range(2):
            try:
                asyncio.run(_edge(text, out, v))
                if out.exists() and out.stat().st_size > 1000:
                    return duration(out)
            except Exception as e:
                print(f"[tts] edge {v} failed ({attempt + 1}): {e}", flush=True)
                time.sleep(2)
    print("[tts] ใช้เสียงสำรอง Google TTS", flush=True)
    _gtts(text, out)
    return duration(out)


def duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())
