"""เสียงพูดของทีมงานคนจริงในหน้า Studio: ชาย = Niwat (เสียงธรรมชาติ), หญิง = Google TTS ไทย -> docs/voices/h*.mp3"""
import asyncio, subprocess
from pathlib import Path
import edge_tts
from gtts import gTTS

OUT = Path("docs/voices"); OUT.mkdir(parents=True, exist_ok=True)
STAFF = [  # (เพศ, ประโยคตอนส่งงาน)
 ("f", "ได้เทรนด์วันนี้แล้วนะ ฝากเช็กข้อมูลต่อด้วยค่ะ"),
 ("m", "เช็กข้อมูลจากสองแหล่งแล้วครับ ส่งให้เขียนบทได้เลย"),
 ("f", "เขียนบทเสร็จแล้วค่ะ ช่วยตรวจคำผิดให้หน่อยนะคะ"),
 ("m", "ตรวจเรียบร้อย แก้ไปสามจุด ส่งไปอัดเสียงได้ครับ"),
 ("f", "เสียงพากย์ชัดดีค่ะ ขอภาพประกอบสวยๆ ด้วยนะ"),
 ("f", "เลือกภาพครบทุกฉากแล้วค่ะ ส่งไปตัดต่อเลย"),
 ("m", "ตัดต่อเสร็จ ใส่เพลงกับซับแล้วครับ พร้อมโพสต์"),
 ("f", "โพสต์ลงเพจเรียบร้อยค่ะ เยี่ยมมากทุกคน"),
]
CONVOS = [  # (เพศคนถาม, คำถาม, เพศคนตอบ, คำตอบ)
 ("m", "พักดื่มกาแฟกันก่อนไหมครับ", "f", "ดีเลยค่ะ เอาลาเต้แก้วนึงนะ"),
 ("f", "คลิปเมื่อเช้ามีคนกดไลก์เยอะมากเลยนะ", "m", "จริงเหรอครับ ดีใจจังเลย"),
 ("m", "รอบหน้าทำเรื่องอะไรดีครับ", "f", "เรื่องประวัติศาสตร์ไง คนชอบมากเลยค่ะ"),
 ("f", "เมื่อคืนนอนดึกไปหน่อย ง่วงจัง", "m", "ดื่มกาแฟเพิ่มอีกแก้วสิครับ"),
 ("m", "ละครเรื่องล่าสุดตลกดีนะครับ", "f", "ใช่ ฉันดูแล้วหัวเราะไม่หยุดเลยค่ะ"),
 ("f", "ใครเอาขนมมาวางไว้ตรงนี้คะ", "m", "ของผมเองครับ หยิบได้เลย"),
 ("m", "วันนี้อากาศดีนะครับ", "f", "ใช่ค่ะ เลิกงานไปเดินเล่นกันไหม"),
 ("f", "ใกล้ถึงรอบงานแล้วนะ กลับโต๊ะกันเถอะ", "m", "ไปครับ รอบนี้ทำให้ปังกว่าเดิม"),
]
async def male(text, out):
    for _ in range(5):
        try:
            await edge_tts.Communicate(text, "th-TH-NiwatNeural", rate="+5%").save(str(out))
            if out.stat().st_size > 1000:
                return
        except Exception as e:
            print("retry", e); await asyncio.sleep(3)
def female(text, out):
    gTTS(text, lang="th").save(str(out))
async def make(name, g, text):
    raw = OUT / f"{name}.raw.mp3"
    if g == "m":
        await male(text, raw)
    else:
        female(text, raw)
    tempo = "atempo=1.12," if g == "f" else ""  # Google TTS ช้าไปนิด
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", f"{tempo}highpass=f=90,loudnorm=I=-16",
                    "-ac", "1", "-ar", "24000", "-b:a", "40k", str(OUT / f"{name}.mp3")], check=True)
    raw.unlink()
async def main():
    for i, (g, t) in enumerate(STAFF):
        await make(f"h{i}", g, t)
    for i, (g1, q, g2, a) in enumerate(CONVOS):
        await make(f"hc{2 * i}", g1, q)
        await make(f"hc{2 * i + 1}", g2, a)
    print("ok")
asyncio.run(main())
