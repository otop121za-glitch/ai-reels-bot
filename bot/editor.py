"""ตัดต่ออัตโนมัติด้วย ffmpeg: ครอป 9:16, ต่อฉาก, ใส่เสียงพากย์, ซับไทย, เพลงพื้นหลัง"""
import subprocess
import unicodedata
from pathlib import Path
from . import config

W, H, FPS = config.WIDTH, config.HEIGHT, config.FPS


def run(cmd: list):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg error:\n" + p.stderr[-1500:])


def make_scene(clip: Path, audio: Path, dur: float, out: Path):
    """ฟุตเทจ 1 ฉาก: วนซ้ำถ้าสั้นไป, ครอปเต็มจอแนวตั้ง, ซูมช้าๆ ให้ดูมีชีวิต, ใส่เสียงพากย์"""
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"zoompan=z='min(zoom+0.0006,1.08)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
          f":s={W}x{H}:fps={FPS},setsar=1,format=yuv420p")
    run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(clip), "-i", str(audio),
         "-t", f"{dur:.3f}", "-map", "0:v", "-map", "1:a", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
         "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(out)])


def _chunks(text: str, max_len: int = 22) -> list[str]:
    """ตัดข้อความไทยเป็นท่อนซับ (ตัดตามช่องว่างก่อน แล้วค่อยตัดตามความยาวโดยไม่แยกสระ/วรรณยุกต์)"""
    trailing = set("ะาำิีึืุูๅ็่้๊๋์ั")  # ห้ามขึ้นต้นบรรทัดด้วยตัวเหล่านี้
    out = []
    for word in text.split():
        while len(word) > max_len:
            cut = max_len
            while cut < len(word) and (word[cut] in trailing or unicodedata.combining(word[cut])):
                cut += 1
            if cut >= len(word):
                break
            out.append(word[:cut])
            word = word[cut:]
        if out and len(out[-1]) + len(word) + 1 <= max_len:
            out[-1] += " " + word
        elif word:
            out.append(word)
    return out


def _ts(t: float) -> str:
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


def write_ass(scenes: list[dict], out: Path):
    """scenes: [{text, start, dur}] -> ไฟล์ซับ .ass สไตล์ Reels (ตัวใหญ่ ขอบดำ กลางจอล่าง)"""
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{config.FONT_NAME},78,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,6,2,2,60,60,520,1
Style: Title,{config.FONT_NAME},92,&H0000E5FF,&H0000FFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,7,3,8,60,60,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for s in scenes:
        parts = _chunks(s["text"])
        total = sum(len(p) for p in parts) or 1
        t = s["start"]
        for p in parts:
            d = s["dur"] * len(p) / total
            lines.append(f"Dialogue: 0,{_ts(t)},{_ts(t + d)},Sub,,0,0,0,,{{\\fad(80,80)}}{p}")
            t += d
    out.write_text(head + "\n".join(lines), encoding="utf-8")


def write_title(title: str, dur: float, ass: Path):
    with open(ass, "a", encoding="utf-8") as f:
        f.write(f"\nDialogue: 1,{_ts(0)},{_ts(min(dur, 3.0))},Title,,0,0,0,,{{\\fad(150,300)}}{title}")


def assemble(scene_files: list[Path], ass: Path, out: Path, work: Path):
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in scene_files))
    joined = work / "joined.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])

    sub = f"subtitles='{ass.resolve().as_posix()}'"
    if config.BG_MUSIC and Path(config.BG_MUSIC).exists():
        run(["ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", config.BG_MUSIC,
             "-filter_complex",
             f"[0:v]{sub}[v];[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first[a]",
             "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])
    else:
        run(["ffmpeg", "-y", "-i", str(joined), "-vf", sub,
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "copy", "-movflags", "+faststart", str(out)])
    return out
