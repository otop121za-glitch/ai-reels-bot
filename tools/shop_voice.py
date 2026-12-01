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
    "จ่ายแล้วใช้ได้ทันที ไม่มีรายเดือน เริ่มต้นแค่ สิบเก้าบาท ได้หนึ่งคลิป",
    "ลองเลื่อนดูผลงานจริงของเรา แล้วเพิ่มเครดิตได้เลยครับ",
]
SHOW = [  # ข้อความที่ขึ้นในบับเบิล (สะกดแบบปกติ)
    "สวัสดีครับ 👋 ยินดีต้อนรับสู่ สมองสะดุ้ง AI Studio",
    "เราคือทีมหุ่นยนต์ ที่ทำคลิปสั้นให้ร้านของคุณ 🤖",
    "แค่พิมพ์เรื่องที่อยากได้ หุ่นยนต์เขียนบท พากย์ หาภาพ ตัดต่อให้ครบ",
    "พร้อมลง TikTok · Reels · Shorts ไม่ต้องถ่าย ไม่ต้องตัดต่อเอง",
    "จ่ายแล้วใช้ได้ทันที ⚡ ไม่มีรายเดือน เริ่มต้น 19 บาท",
    "ลองเลื่อนดูผลงานจริง แล้วเพิ่มเครดิตได้เลยครับ 👇",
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


# ตัวละครแนะนำตัวเอง (กดที่การ์ดตัวละครแล้วพูด) · key ตรงกับ docs/shop/characters.json · cm_m/cm_f = ตัวละครที่ลูกค้าสร้างเอง
N, P, A = "th-TH-NiwatNeural", "th-TH-PremwadeeNeural", "th-TH-AcharaNeural"
CHAR_LINES = {
    "sara": ("สวัสดีครับ ผมน้องสาระ หุ่นยนต์ช่างรู้ จะเล่าเรื่องร้านของคุณให้คนดูว้าว", N, "+18Hz", "+8%"),
    "adeet": ("สวัสดีครับ ลุงอดีตเอง เล่าเรื่องเก่งที่สุด ให้ลุงเล่าเรื่องร้านคุณนะ", N, "-14Hz", "-4%"),
    "kin": ("สวัสดีครับ เชฟกินมาแล้ว เมนูไหนก็ทำให้คนดูหิวได้", N, "+6Hz", "+6%"),
    "pink:bow": ("สวัสดีค่ะ น้องพิ้งกี้เองค่ะ ร้านแฟชั่น ร้านความงาม ให้หนูช่วยนะคะ", P, "+22Hz", "+8%"),
    "blue:glasses": ("สวัสดีครับ ผมดอกเตอร์ฟ้า อธิบายเรื่องยากให้เข้าใจง่าย และน่าเชื่อถือ", N, "-4Hz", "-2%"),
    "gold:crown": ("ข้าคือคิงโกลด์ สินค้าพรีเมียม ต้องคู่กับข้าเท่านั้น", N, "-20Hz", "-8%"),
    "green:explorer": ("สวัสดีค่ะ น้องใบเตยค่ะ สายเที่ยว สายธรรมชาติ ไปลุยกันเลย", A, "+10Hz", "+8%"),
    "white:chef": ("สวัสดีค่ะ เชฟหญิงขาวค่ะ ร้านอาหาร ร้านขนม ไว้ใจได้เลยค่ะ", P, "-4Hz", "+0%"),
    "dark:tophat": ("สวัสดีครับ มิสเตอร์ไนท์ ทุกเรื่องที่ผมเล่า จะทำให้คุณหยุดดูไม่ได้", N, "-24Hz", "-10%"),
    "blue:cap": ("เฮ้ บลูแคปมาแล้ว สายสปอร์ต สายสนุก ลุยกันเลย", N, "+26Hz", "+14%"),
    "pink:glasses": ("สวัสดีค่ะ ครูพิงค์ค่ะ สอนอะไรก็เข้าใจง่าย ไม่น่าเบื่อ", A, "+0Hz", "-2%"),
    "cream:crown": ("สวัสดีค่ะ เจ้าหญิงครีมค่ะ นิทานและของขวัญ ให้เจ้าหญิงเล่านะคะ", P, "+16Hz", "+0%"),
    "cm_m": ("สวัสดีครับ ผมคือตัวละครของคุณ พร้อมทำคลิปให้ร้านแล้วครับ", N, "+10Hz", "+4%"),
    "cm_f": ("สวัสดีค่ะ หนูคือตัวละครของคุณ พร้อมทำคลิปให้ร้านแล้วค่ะ", P, "+12Hz", "+4%"),
}


async def chars():
    meta = {}
    for k, (t, v, p, r) in CHAR_LINES.items():
        fn = "ch_" + k.replace(":", "-")
        raw, out = OUT / f"{fn}.raw.mp3", OUT / f"{fn}.mp3"
        await tts(t, raw, (v, P, N), p, r)
        d = fin(raw, out)
        meta[k] = {"f": f"voice/{fn}.mp3", "text": t, "dur": round(d, 2)}
        print("🗣️", k, d)
    (OUT / "chars.json").write_text(json.dumps(meta, ensure_ascii=False))


async def main():
    import sys
    if "crew" in sys.argv:
        return await crew()
    if "chars" in sys.argv:
        return await chars()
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
