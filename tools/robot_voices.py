"""อัดเสียงหุ่นยนต์สำหรับหน้าเว็บ Robot Studio -> web/voices/*.mp3 (ไฟล์เล็ก ฝังในหน้าเว็บได้)"""
import asyncio, subprocess, json
from pathlib import Path
import edge_tts

OUT = Path("web/voices"); OUT.mkdir(parents=True, exist_ok=True)
# (ไฟล์, ข้อความ, เสียง, ระดับเสียงหุ่นยนต์)
LINES = [
 ("b0", "พี่ค้นคว้าครับ เทรนด์วันนี้มาแล้ว ฝากเช็กข้อมูลด้วย", "th-TH-NiwatNeural", 1.18),
 ("b1", "เช็กแล้ว ข้อมูลจริงสองแหล่ง ส่งให้นักเขียนบทเลย", "th-TH-NiwatNeural", 1.3),
 ("b2", "บทเสร็จสิบสองฉาก ช่วยตรวจคำผิดให้หน่อยนะ", "th-TH-NiwatNeural", 0.9),
 ("b3", "แก้ไปสามจุด ผ่านแล้ว ส่งไปห้องพากย์ได้", "th-TH-NiwatNeural", 1.25),
 ("b4", "อัดเสียงเสร็จแล้ว ขอภาพสวยๆ ตรงเรื่องหน่อยครับ", "th-TH-NiwatNeural", 0.82),
 ("b5", "เลือกภาพครบสิบห้าช็อต ไม่มีภาพค้าง ส่งต่อเลย", "th-TH-NiwatNeural", 1.4),
 ("b6", "ตัดต่อเสร็จ ใส่เพลงกับซับแล้ว พร้อมโพสต์", "th-TH-NiwatNeural", 1.05),
 ("b7", "โพสต์ลงเพจสาระสะดุ้งเรียบร้อย เยี่ยมมากทุกคน", "th-TH-NiwatNeural", 1.15),
 ("c0", "วันนี้คนดูเยอะไหมนะ", "th-TH-NiwatNeural", 1.35),
 ("c1", "ใครเติมน้ำมันให้ผมที", "th-TH-NiwatNeural", 0.88),
 ("c2", "ฟุตเทจวันนี้สวยมาก", "th-TH-NiwatNeural", 1.2),
 ("c3", "อย่าลืมคำสำคัญสีเหลืองนะ", "th-TH-NiwatNeural", 1.1),
 ("c4", "เพลงรอบนี้ชิลดี", "th-TH-NiwatNeural", 1.3),
]
# บทคุยเล่นตอนเดินเจอกัน (คู่ ถาม-ตอบ) -> docs/voices/d*.mp3
CONVOS = [
 ("ไปเดินเล่นกันไหม นั่งนานจนขาจะเป็นสนิมแล้ว", "ไปสิ เดี๋ยวแวะชาร์จแบตด้วยนะ"),
 ("คลิปเมื่อเช้ามีคนกดไลก์เพียบเลย", "จริงเหรอ ดีใจจนไฟกะพริบเลย"),
 ("ละครหุ่นยนต์ของเราตลกไหมนะ", "ตลกสิ ผมหัวเราะจนน็อตหลุดไปตัวนึง"),
 ("หิวไฟจัง มีปลั๊กว่างไหม", "มุมห้องโน่นไง อย่าแย่งกันนะ"),
 ("รอบหน้าทำเรื่องอะไรดี", "เรื่องประวัติศาสตร์ไง คนชอบมาก"),
 ("วันนี้อากาศดีจังเลยนะ", "เราอยู่ในห้องแอร์ อากาศเหมือนเดิมทุกวันนั่นแหละ"),
 ("ช่วยดูหน่อย เสาอากาศผมเบี้ยวไหม", "ไม่เบี้ยว หล่อเหมือนเดิมเป๊ะ"),
 ("เมื่อคืนฝันว่าเป็นแมวด้วย", "หุ่นยนต์ฝันได้ด้วยเหรอ เล่าหน่อยสิ"),
 ("ใครแอบกินแบตสำรองของฉัน", "ไม่ใช่ผมนะ ผมกินแค่ไฟบ้าน"),
 ("ใกล้ได้เวลางานแล้ว กลับโต๊ะกันเถอะ", "ไปๆ รอบนี้ทำให้ปังกว่าเดิม"),
]
TONES = [("th-TH-NiwatNeural", 1.2), ("th-TH-PremwadeeNeural", 1.12), ("th-TH-NiwatNeural", 0.9),
         ("th-TH-PremwadeeNeural", 1.25), ("th-TH-NiwatNeural", 1.38)]
for i, (q, a) in enumerate(CONVOS):
    LINES.append((f"d{2 * i}", q, *TONES[i % 5]))
    LINES.append((f"d{2 * i + 1}", a, *TONES[(i + 2) % 5]))

async def make(name, text, voice, pitch):
    raw = OUT / f"{name}.raw.mp3"
    for _ in range(5):
        try:
            await edge_tts.Communicate(text, voice, rate="+5%").save(str(raw))
            if raw.stat().st_size > 1000: break
        except Exception as e:
            print("retry", name, e); await asyncio.sleep(3)
    # เอฟเฟกต์หุ่นยนต์: เปลี่ยนระดับเสียง + เสียงโลหะ (flanger + echo สั้น) แล้วบีบไฟล์ให้เล็ก
    af = (f"asetrate=24000*{pitch},aresample=24000,atempo={1/pitch:.3f},"
          "flanger=delay=2:depth=2:speed=0.6,aecho=0.8:0.6:18:0.25,highpass=f=180,loudnorm=I=-16")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", af, "-ac", "1",
                    "-ar", "24000", "-b:a", "40k", str(OUT / f"{name}.mp3")], check=True)
    raw.unlink()

async def main():
    for l in LINES:
        await make(*l)
    (OUT / "index.json").write_text(json.dumps([l[0] for l in LINES]))
    docs = Path("docs/voices"); docs.mkdir(parents=True, exist_ok=True)
    import shutil
    for l in LINES:
        shutil.copy(OUT / f"{l[0]}.mp3", docs / f"{l[0]}.mp3")
    print("ok", sum((OUT / f"{l[0]}.mp3").stat().st_size for l in LINES), "bytes")

asyncio.run(main())
