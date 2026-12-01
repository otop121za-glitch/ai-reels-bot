"""เสียงแนะนำร้าน (หน้าเว็บลูกค้า) -> docs/shop/voice/intro{i}.mp3 + lines.json (ข้อความ/ความยาว ไว้ขึ้นบับเบิลตามเสียง)"""
import asyncio
import json
import subprocess
from pathlib import Path
import edge_tts

OUT = Path("docs/shop/voice"); OUT.mkdir(parents=True, exist_ok=True)
LINES = [
    "สวัสดีครับ ยินดีต้อนรับสู่ สมองสะดุ้ง เอไอ สตูดิโอ",
    "เราคือทีมหุ่นยนต์ ที่ทำคลิปสั้นให้ร้านของคุณ",
    "แค่พิมพ์ว่าอยากได้คลิปเรื่องอะไร หุ่นยนต์จะเขียนบท พากย์เสียง หาภาพ และตัดต่อให้ครบ",
    "ได้คลิปพร้อมลง ติ๊กต็อก รีลส์ และยูทูบชอตส์ ไม่ต้องถ่าย ไม่ต้องตัดต่อเอง",
    "จ่ายแล้วใช้ได้ทันที ไม่ต้องรอแอดมิน เริ่มต้นแค่ เก้าร้อยเก้าสิบบาท ได้สามคลิป",
    "ลองเลื่อนดูผลงานจริงของเรา แล้วเลือกแพ็กเกจที่ใช่ได้เลยครับ",
]
SHOW = [  # ข้อความที่ขึ้นในบับเบิล (สะกดแบบปกติ)
    "สวัสดีครับ 👋 ยินดีต้อนรับสู่ สมองสะดุ้ง AI Studio",
    "เราคือทีมหุ่นยนต์ ที่ทำคลิปสั้นให้ร้านของคุณ 🤖",
    "แค่พิมพ์เรื่องที่อยากได้ หุ่นยนต์เขียนบท พากย์ หาภาพ ตัดต่อให้ครบ",
    "พร้อมลง TikTok · Reels · Shorts ไม่ต้องถ่าย ไม่ต้องตัดต่อเอง",
    "จ่ายแล้วใช้ได้ทันที ⚡ เริ่มต้น 990 บาท ได้ 3 คลิป",
    "ลองเลื่อนดูผลงานจริง แล้วเลือกแพ็กเกจได้เลยครับ 👇",
]


CREW = [  # (เสียงที่อ่าน, เสียงพากย์, pitch, rate) หุ่นยนต์แต่ละตัวแนะนำหน้าที่ตัวเอง
    ("ผมน้องเทรนด์ครับ หาเรื่องที่คนกำลังสนใจ แล้วจับคู่กับร้านของคุณ", "th-TH-NiwatNeural", "+25Hz", "+12%"),
    ("พี่ค้นคว้าครับ เช็กข้อมูลจากหลายแหล่ง ให้คลิปถูกต้อง ไม่มั่ว", "th-TH-NiwatNeural", "-12Hz", "+0%"),
    ("หนูนักเขียนบทค่ะ เขียนบทหนึ่งนาที เปิดเรื่องให้น่าดู ปิดท้ายชวนซื้อ", "th-TH-PremwadeeNeural", "+10Hz", "+6%"),
    ("ครูภาษาไทยค่ะ ตรวจคำผิด ให้ภาษาอ่านลื่น ฟังเป็นธรรมชาติ", "th-TH-AcharaNeural", "-6Hz", "-4%"),
    ("นักพากย์ครับ พากย์เสียงไทย ทำซับตัวใหญ่ให้ตรงทุกคำ", "th-TH-NiwatNeural", "-4Hz", "-2%"),
    ("ตาเหยี่ยวค่ะ ดูภาพทีละช็อต เลือกภาพที่ตรงกับเรื่องที่สุด", "th-TH-PremwadeeNeural", "+22Hz", "+10%"),
    ("บรรณาธิการครับ ตัดต่อ ใส่เพลง เอฟเฟกต์ ให้เป็นคลิปพร้อมโพสต์", "th-TH-NiwatNeural", "+6Hz", "+4%"),
    ("ผู้ส่งงานค่ะ ตรวจรอบสุดท้าย แล้วส่งคลิปเข้าห้องของคุณ กดดาวน์โหลดได้เลย", "th-TH-AcharaNeural", "+8Hz", "+6%"),
]


async def tts(text, out, voices=("th-TH-NiwatNeural",), pitch="+0Hz", rate="+4%"):
    for voice in voices:
        for _ in range(5):
            try:
                await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(out))
                if out.stat().st_size > 1000:
                    return
            except Exception as e:
                print("retry", e)
                await asyncio.sleep(3)
    raise SystemExit("❌ สร้างเสียงไม่ได้")


def fin(raw, out):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                    "loudnorm=I=-16,aresample=44100", "-b:a", "64k", str(out)], check=True)
    raw.unlink()
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                          "csv=p=0", str(out)]).decode().strip())


async def crew():
    meta = []
    for i, (t, v, p, r) in enumerate(CREW):
        raw, out = OUT / f"crew{i}.raw.mp3", OUT / f"crew{i}.mp3"
        await tts(t, raw, (v, "th-TH-PremwadeeNeural", "th-TH-NiwatNeural"), p, r)
        d = fin(raw, out)
        meta.append({"f": f"voice/crew{i}.mp3", "text": t, "dur": round(d, 2)})
        print("🤖", i, d)
    (OUT / "crew.json").write_text(json.dumps(meta, ensure_ascii=False))


async def main():
    import sys
    if "crew" in sys.argv:
        return await crew()
    meta = []
    for i, (t, s) in enumerate(zip(LINES, SHOW)):
        raw, out = OUT / f"intro{i}.raw.mp3", OUT / f"intro{i}.mp3"
        await tts(t, raw)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                        "loudnorm=I=-16,aresample=44100", "-b:a", "64k", str(out)], check=True)
        raw.unlink()
        d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                           "csv=p=0", str(out)]).decode().strip())
        meta.append({"f": f"voice/intro{i}.mp3", "text": s, "dur": round(d, 2)})
        print("✅", i, d)
    (OUT / "lines.json").write_text(json.dumps(meta, ensure_ascii=False))

asyncio.run(main())
