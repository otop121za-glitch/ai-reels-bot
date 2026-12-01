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


async def tts(text, out):
    for voice in ("th-TH-NiwatNeural",):
        for _ in range(5):
            try:
                await edge_tts.Communicate(text, voice, rate="+4%").save(str(out))
                if out.stat().st_size > 1000:
                    return
            except Exception as e:
                print("retry", e)
                await asyncio.sleep(3)
    raise SystemExit("❌ สร้างเสียงไม่ได้")


async def main():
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
