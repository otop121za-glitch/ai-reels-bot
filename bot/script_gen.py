"""ให้ AI เลือกหัวข้อ + เขียนบทเล่าเรื่องสาระแบบ Reels"""
import json
import re
import anthropic
from . import config

SYSTEM = """คุณคือนักเขียนบทคลิปสั้นสายสาระภาษาไทย สำหรับ Facebook Reels ยาว 30-60 วินาที
กฎ:
- เปิดด้วย hook 1 ประโยคที่ทำให้คนหยุดเลื่อน
- เล่าข้อเท็จจริงที่ถูกต้อง ห้ามแต่งตัวเลข/ข่าวขึ้นเอง ถ้าไม่แน่ใจให้เล่าเชิงความรู้ทั่วไปของหัวข้อ
- ห้ามหมิ่นประมาท ห้ามเนื้อหาการเมืองเชิงชี้นำ ห้ามข้อมูลการแพทย์อันตราย
- ปิดด้วยคำชวนกดติดตาม
- แบ่งเป็น 10-14 ฉาก ฉากละ 40-60 ตัวอักษร (บทรวม 500-650 ตัวอักษร ≈ 60 วินาที)
- ในบทพากย์ให้เว้นวรรคระหว่างวลีสั้นๆ ทุก 2-4 คำ (ใช้ทำซับขึ้นจอ)
- ทุกฉากมี keywords ภาษาอังกฤษ 2-3 แบบ คั่นด้วย , สำหรับค้นฟุตเทจ stock (ภาพทั่วไป ไม่ใช่ชื่อคน/แบรนด์)
- มี highlights คำสำคัญ 4-8 คำที่อยู่ในบทตรงตัว
ตอบเป็น JSON อย่างเดียว"""

SCHEMA = """{
  "topic": "หัวข้อที่เลือก",
  "title": "ชื่อคลิปสั้นๆ",
  "scenes": [{"text": "บทพากย์ภาษาไทย", "keywords": "english stock keywords"}],
  "highlights": ["คำสำคัญ"],
  "caption": "แคปชันโพสต์ 1-3 บรรทัด",
  "hashtags": ["#สาระ", "..."]
}"""


def _client():
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError("ยังไม่ได้ตั้ง ANTHROPIC_API_KEY ในไฟล์ .env")
    return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _parse_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("AI ไม่ได้ตอบเป็น JSON: " + text[:200])
    return json.loads(m.group(0))


def pick_topic(trends: list[dict], history: list[str]) -> dict:
    """ให้ AI เลือกเทรนด์ที่เอามาทำคลิปสาระได้ดีที่สุด (ข้ามหัวข้อที่เคยทำแล้ว)"""
    lines = "\n".join(f"- {t['title']} ({t['traffic']}) :: {t['context']}" for t in trends)
    msg = _client().messages.create(
        model=config.CLAUDE_MODEL, max_tokens=500,
        messages=[{"role": "user", "content":
                   f"เทรนด์ตอนนี้:\n{lines}\n\nหัวข้อที่เคยทำแล้ว: {history[-30:]}\n"
                   "เลือก 1 หัวข้อที่ทำเป็นคลิปสาระ/ความรู้ได้ดีที่สุด ปลอดภัย ไม่ดราม่า ไม่การเมือง "
                   'ตอบ JSON: {"topic": "...", "angle": "มุมเล่าเชิงสาระ", "context": "..."}'}],
    )
    return _parse_json(msg.content[0].text)


def write_script(topic: str, angle: str = "", context: str = "") -> dict:
    msg = _client().messages.create(
        model=config.CLAUDE_MODEL, max_tokens=4000, system=SYSTEM,
        messages=[{"role": "user", "content":
                   f"หัวข้อ: {topic}\nมุมเล่า: {angle}\nบริบทข่าว: {context}\n\nรูปแบบ JSON:\n{SCHEMA}"}],
    )
    data = _parse_json(msg.content[0].text)
    data["scenes"] = [s for s in data.get("scenes", []) if s.get("text")]
    if not data["scenes"]:
        raise ValueError("บทไม่มีฉาก")
    return data
