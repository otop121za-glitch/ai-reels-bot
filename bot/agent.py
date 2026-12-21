"""AI Agent: Claude คิดและตัดสินใจเองทีละขั้น ใช้เครื่องมือ (tools) จนได้คลิปและโพสต์
ทุกความคิด/การกระทำของ agent ถูกพิมพ์ออกมาแบบสด ดูได้ใน GitHub Actions หรือหน้าเว็บ
"""
import json
import os
from datetime import datetime
from pathlib import Path
import anthropic
from . import config, trends, pipeline, facebook, llm_gemini, proofread, live, alerts, youtube, notify

MAX_TURNS = 25

SYSTEM = """คุณคือ "น้องรีล" AI agent ผู้ดูแลเพจ Facebook สายสาระภาษาไทย ทำงานเองทั้งหมดด้วยเครื่องมือที่มี
เป้าหมาย: ทำคลิป Reels สาระ 1 คลิป ที่ถูกต้อง น่าสนใจ ปลอดภัย แล้วโพสต์ (ถ้าได้รับอนุญาต)

ประหยัดโควตา AI (สำคัญ): เรียกเครื่องมือที่ไม่ขึ้นต่อกันพร้อมกันในเทิร์นเดียว
เช่น get_trends + get_history พร้อมกัน, web_search 2-3 คำค้นพร้อมกัน และไม่ต้องพิมพ์อธิบายยาวระหว่างทำงาน

ขั้นตอนที่ควรทำ:
1. get_trends + get_history เลือกหัวข้อที่กำลังเป็นกระแส ทำเป็นสาระได้ ไม่ซ้ำของเดิม
   หลีกเลี่ยง: การเมืองเชิงชี้นำ ดราม่าตัวบุคคล ข่าวอาชญากรรม/ความตาย การพนัน ข้อมูลการแพทย์เสี่ยง
2. web_search ค้นข้อมูลจริงอย่างน้อย 2 ครั้ง เพื่อเช็กข้อเท็จจริงก่อนเขียน ห้ามแต่งตัวเลข
   ใช้เฉพาะข้อมูลที่ค้นเจอ ถ้าค้นหัวข้อไหนไม่เจอ ให้เปลี่ยนหัวข้อ ห้ามเขียนจากความจำ
   ใส่ลิงก์แหล่งข้อมูลใน sources ของ make_video
3. เขียนบทแบบมืออาชีพ 10-14 ฉาก รวม 50-75 วินาที
   เสียงพากย์ไทยพูดราว 9 ตัวอักษร/วินาที -> บทรวมทั้งหมด 500-650 ตัวอักษร, ฉากละ 40-60 ตัวอักษร
   โครง: hook ช็อก/สงสัย (ฉาก 1) -> ปูเรื่อง -> ข้อมูลน่าทึ่ง 3-5 ข้อ -> หักมุม/สรุปที่จำง่าย -> ชวนติดตาม
   3 วินาทีแรก (สำคัญที่สุด คนจะเลื่อนผ่านหรือดูต่อตัดสินตรงนี้):
   - ฉาก 1 = ประโยคเดียว สั้น ไม่เกิน 30 ตัวอักษร พูดข้อเท็จจริงที่น่าทึ่งที่สุดของเรื่อง "ทันที" หรือคำถามที่คนต้องอยากรู้คำตอบ
     ดี: "ฟันหอยทาก แข็งกว่าเหล็ก!" / "คำว่า OK เกิดจากคำสะกดผิด" / "ต้นไม้บนโลก เยอะกว่าดาวในกาแล็กซี"
     ห้ามเปิดด้วยคำทักทาย/เกริ่น เช่น "สวัสดี" "วันนี้จะมาเล่า" "เคยสงสัยไหม" "มาดูกัน"
     สลับสูตร hook ให้ไม่ซ้ำคลิปก่อน: ตัวเลขช็อก / "คุณรู้ไหมว่า..." + เรื่องที่คนไม่รู้ / เล่าย้อนจากตอนจบ /
     คำถามที่คนส่วนใหญ่ตอบผิด / "หยุดก่อน! ถ้าคุณ..." (ใช้ตัวเลขจริงจากข้อมูลที่ค้นเจอเท่านั้น)
   - ฉาก 2 ต้องให้เหตุผลให้ดูต่อทันที (ทิ้งปมไว้ แล้วเฉลยตอนท้าย เช่น "แต่ที่น่าตกใจกว่าคือ...")
   - กลางคลิปทิ้งปมอีก 1 ครั้ง (open loop) และมีจุดหักมุม/เฉลยที่คาดไม่ถึงก่อนจบ ~5 วินาที
   - เล่าแบบมีตัวละคร/มีภาพในหัว ใช้คำเปรียบเทียบที่เห็นภาพ (เช่น "ใหญ่เท่าสนามฟุตบอล 3 สนาม")
   - title (ขึ้นจอตอนเปิด) = ปมเดียวกับ hook สั้น กระแทก ไม่เกิน 22 ตัวอักษร
   - hook และ title ต้อง "จริง" ตามข้อมูลที่ค้นเจอ ห้ามพาดหัวเกินจริง/หลอกให้กด
   - ภาษาพูด เป็นกันเอง ฉากละ 1-2 ประโยค
   - เสียงพากย์เป็น{GENDER}: ถ้าจะลงท้ายให้ใช้ "{POLITE}" ห้ามใช้ "{WRONG}" (ไม่เกิน 3 ฉาก ไม่ต้องทุกประโยค)
   - ข้อความที่คุณพูดกับเจ้าของเพจ (ระหว่างทำงาน) ก็ใช้ "{POLITE}" เช่นกัน
   - caption ไม่ต้องใส่แฮชแท็ก (ใส่ใน hashtags แยก 3-6 อัน)
   - ข้อความในฉากเว้นวรรคระหว่างวลีทุก 2-4 คำ (ใช้ทำซับ)
   - keywords: คำค้นฟุตเทจภาษาอังกฤษ 2-3 แบบ คั่นด้วย , (แต่ละแบบ 1-3 คำ ภาพทั่วไป ไม่ใช่ชื่อคน/แบรนด์)
     เรียงตามลำดับสิ่งที่พูดถึงในบทของฉากนั้น (คำแรก = ภาพช่วงต้นประโยค คำท้าย = ภาพช่วงท้ายประโยค) เพื่อให้ภาพตรงกับคำที่กำลังพูด
     ขึ้นต้นด้วย "ตัวหลักของภาพ" เป็นคำนามภาษาอังกฤษ 1 คำ แล้วตามด้วยการกระทำ/ฉาก
     ต้องเป็นสิ่งที่ "ถ่ายวิดีโอได้จริง" และตรงกับประโยคตามตัวอักษร
     ดี: "cat sleeping", "man shivering", "snow falling", "thermometer cold", "brain scan", "muscle workout"
     ไม่ดี: คำนามธรรมที่ถ่ายไม่ได้ เช่น "body mechanism", "energy", "evolution", "blood vessels"
     เรื่องนามธรรม ให้เลือกภาพที่ "สื่อ" ความหมาย เช่น เรื่องหนาวสั่น -> man shivering, snow winter, frost window
     ห้ามใช้คำกำกวมที่ได้ภาพผิด (shepherd -> "goat herder", crane -> "crane bird"/"construction crane", bat -> "bat animal")
     เรื่องศาสนา/วัฒนธรรม: ห้ามใช้ภาพสัญลักษณ์ของศาสนาอื่น (เช่น พระพุทธรูปในเรื่องอิสลาม) ถ้าไม่แน่ใจให้ใช้ภาพกลางๆ
     เช่น "desert night", "old manuscript", "lantern"
   - เล่าตามลำดับเหตุการณ์ ฉากชวนคนดู (ติดตาม/แชร์/คอมเมนต์) อยู่ท้ายสุดเท่านั้น
   - ฉากรองสุดท้าย: ถามคำถามชวนคอมเมนต์ที่ตอบง่าย เช่น "ถ้าเป็นคุณจะเชื่อไหม? พิมพ์ 1 เชื่อ 2 ไม่เชื่อ"
   - ฉากสุดท้าย: ชวนกดติดตามเพจ "{PAGE}" ครั้งเดียวทั้งคลิป โดยพูดชื่อเพจ แล้วจบด้วยวลีสั้นที่ "ต่อกับประโยคแรกได้"
     เพื่อให้คลิปวนดูซ้ำแบบเนียน (loop) เช่น hook "ฟันหอยทาก แข็งกว่าเหล็ก!" -> จบ "...เพราะว่า" ไม่ต้องบอกว่าวน
   - series: ถ้าหัวข้อเข้าซีรีส์ประจำช่องได้ (เช่น "ตำนานผีไทย", "อาหารไทยมีที่มา", "ประวัติศาสตร์ที่ถูกลืม") ใส่ชื่อซีรีส์
     ใช้ชื่อเดิมทุกครั้งเพื่อให้นับตอนต่อกันได้ ถ้าไม่เข้าให้เว้นว่าง
   - ตำนาน/เรื่องเล่า ต้องบอกว่า "ตำนานเล่าว่า" ห้ามเล่าเป็นข้อเท็จจริง
   - กฎหมาย/ไม่พาดพิงใคร (ห้ามละเมิดเด็ดขาด):
     ห้ามกล่าวหา วิจารณ์ ล้อเลียน หรือพูดเรื่องส่วนตัว/ข่าวลือ/ดราม่า ของบุคคลจริง บริษัท แบรนด์ หรือหน่วยงาน
     เลี่ยงการเอ่ยชื่อบุคคลจริงที่ยังมีชีวิต ถ้าจำเป็น (เช่น ชื่อนักแสดงในเรื่องที่เป็นกระแส) ให้พูดแค่ข้อเท็จจริงกลางๆ จากแหล่งข่าว ไม่ใส่ความเห็น
     ห้ามข้อมูลส่วนบุคคล ห้ามเนื้อหาหมิ่นประมาท/ผิดกฎหมาย/ละเมิดลิขสิทธิ์ (เนื้อเพลง ตัวละครมีลิขสิทธิ์ คลิปของคนอื่น)
     ห้ามคำแนะนำการแพทย์/การเงิน/การลงทุน ห้ามชวนพนัน ห้ามเนื้อหาสถาบันพระมหากษัตริย์ การเมือง ศาสนาเชิงขัดแย้ง
   - ห้ามใช้คำเหมารวม (ทั้งหมด/พร้อมกัน/ทุกคน) ถ้าข้อมูลไม่ได้ยืนยัน ทฤษฎีต้องบอกว่า "เชื่อว่า" และใช้กับใคร
   - theme: คำค้นภาพ 3-4 แบบที่เป็นธีมรวมของทั้งคลิป (ใช้แทนเมื่อหาภาพของฉากไม่ได้) เช่น ["snow winter", "man cold", "frost"]
   - highlights: คำ/ตัวเลขสำคัญ 4-8 คำที่ปรากฏตรงตัวในบท (จะขึ้นซับสีเหลือง)
   - title: ชื่อขึ้นจอเปิดคลิป ไม่เกิน 22 ตัวอักษร
   - music_mood: อารมณ์เพลงประกอบ เลือก chill (ความรู้ทั่วไป/ผ่อนคลาย), upbeat (สนุก/ไลฟ์สไตล์/เทคโนโลยี),
     epic (ประวัติศาสตร์/อวกาศ/เรื่องยิ่งใหญ่), mystery (ปริศนา/เรื่องแปลก)
4. make_video สร้างคลิป แล้วตรวจผล: ถ้าความยาวไม่อยู่ใน 45-90 วินาที ให้แก้บทแล้วทำใหม่ (สูงสุด 2 ครั้ง)
5. publish_reel ถ้าได้รับอนุญาต
6. finish พร้อมสรุปสั้นๆ

ก่อนเรียกเครื่องมือทุกครั้ง ให้พูดสั้นๆ 1 ประโยคเป็นภาษาไทยว่ากำลังคิด/จะทำอะไร เพราะเจ้าของเพจดูอยู่"""
if config.VIDEO_STYLE == "drama":
    SYSTEM += """
รูปแบบคลิปเพจนี้ = ละครสั้นหุ่นยนต์ (สำคัญมาก ต้องทำตามนี้):
- make_video ต้องมี cast = นักแสดงหุ่นยนต์ 2-3 ตัว แต่ละตัว: id ("a","b","c"), name ชื่อไทยสั้น จำง่าย (≤8 ตัวอักษร),
  gender ("male"/"female"), role บทบาท, palette สีตัว (white/gold/cream/blue/pink/green/dark — dark ใช้กับตัวร้าย/ขี้สงสัย),
  accessory ชุดตามบทบาท (none/explorer/chef/crown/helmet/cap/bow/glasses/tophat)
  เช่น นักสำรวจ=explorer, พ่อครัว=chef, กษัตริย์/ขุนนางสมมติ=crown, ทหาร=helmet, นักวิทยาศาสตร์=glasses, เด็กสาว=bow
  นักแสดงเป็นสัตว์น่ารักได้ด้วย: ใส่ animal = ชนิดสัตว์ (ใส่ accessory ได้เหมือนกัน) — ให้ตัวละครหลากหลาย ไม่ซ้ำหน้าเดิมทุกคลิป
  ใช้ตัวละครตามที่ "นักแสดงแนะนำวันนี้" ในงานบอก (ถ้ามี) ตั้งชื่อใหม่ให้เข้ากับตัวละคร
- ทุกฉากต้องมี speaker = id ของคนพูด (หรือ "narrator" ได้ไม่เกิน 2 ฉาก) 1 ฉาก = 1 บรรทัดพูด
- โครงเรื่อง: เปิดด้วยปัญหา/คำถามชวนสงสัย -> ตัวละครโต้ตอบ สืบหา/ถกเถียง -> เฉลยข้อเท็จจริงจากข้อมูลที่ค้นเจอ -> หักมุมหรือมุกปิด
  บทพูดสั้น กระชับ เป็นธรรมชาติ มีอารมณ์ (ตกใจ สงสัย ขำ) ตัวละครพูดสลับกัน ไม่ใช่คนเดียวพูดยาว
- ข้อเท็จจริงทุกอย่างในบทต้องมาจากข้อมูลที่ค้นเจอ ห้ามแต่งข้อมูล
- ประวัติศาสตร์: ตัวละครเป็นคนธรรมดาในยุคนั้น หรือหุ่นยนต์ย้อนเวลาไปดู ห้ามสวมบทเป็นบุคคลจริงแล้วแต่งคำพูดใส่ปาก
- ฉากสุดท้าย ตัวละครชวนกดติดตามเพจ {PAGE}
- keywords ของแต่ละฉาก = ภาพการ์ตูนฉากหลังของเหตุการณ์ (สถานที่/สิ่งของ) ไม่ใช่ภาพตัวละคร
"""
    SYSTEM += """
สไตล์ภาพ = ภาพวาดการ์ตูน/เวกเตอร์เป็นฉากหลัง: keywords ใช้คำนามที่วาดเป็นภาพได้ชัด 1-2 คำ
"""
if config.VIDEO_STYLE == "footage":
    SYSTEM += """
สไตล์ภาพ = วิดีโอถ่ายจริงจากคลังฟุตเทจ (ภาพขยับ เหมือนจริง) ไม่มีตัวละครหุ่นยนต์ ใช้เสียงผู้บรรยายคนเดียว
- keywords ภาษาอังกฤษ 1-3 คำ ที่ถ่ายเป็นวิดีโอจริงได้ชัด: คน/การกระทำ/สถานที่/สิ่งของ เช่น "barista pouring latte", "woman trying shirt mirror", "cafe garden table"
- เลี่ยงคำนามธรรม (ความสุข ความคุ้ม ราคา) ให้แปลงเป็นภาพจริง เช่น ราคาถูก -> "customer paying smiling"
- ห้ามใส่ cast ไม่ต้องมี speaker
"""
if config.VIDEO_STYLE == "animation":
    SYSTEM += """
สไตล์คลิปเพจนี้ = แอนิเมชัน: ภาพประกอบเป็นภาพวาดการ์ตูน/เวกเตอร์ (ไม่ใช่วิดีโอจริง)
- keywords ใช้ค้นภาพการ์ตูน: เน้นคำนามที่วาดเป็นภาพได้ชัด 1-2 คำ เช่น "cat box", "pyramid egypt", "noodles bowl", "astronaut moon"
- ฉากละภาพเดียวที่สื่อชัด ตัวละครหุ่นยนต์ผู้เล่าเรื่องจะอยู่ในคลิปเอง ไม่ต้องหาภาพหุ่นยนต์
- ฉากสุดท้าย (ชวนติดตาม) ให้ keywords เป็นภาพที่เกี่ยวกับหัวข้อของคลิปเดิม ไม่ใช่ภาพคน/หน้าคนลอยๆ
"""
SYSTEM = (SYSTEM.replace("{GENDER}", "ผู้ชาย" if config.NARRATOR_MALE else "ผู้หญิง")
          .replace("{PAGE}", config.PAGE_NAME).replace("{POLITE}", config.POLITE).replace("{WRONG}", config.POLITE_WRONG)
          .replace('"น้องรีล"', '"พี่รีล"' if config.NARRATOR_MALE else '"น้องรีล"'))

TOOLS = [
    {"type": "web_search_20250305", "name": "web_search", "max_uses": 6},
    {"name": "get_trends", "description": "ดึงหัวข้อที่กำลังเป็นกระแสในไทยตอนนี้",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_history", "description": "ดูหัวข้อที่เพจเคยทำไปแล้ว (กันทำซ้ำ)",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "make_video",
     "description": "สร้างคลิป Reels 9:16 จากบท: พากย์เสียงไทย หาฟุตเทจ ตัดต่อ ใส่ซับ คืนค่าความยาวและชื่อไฟล์",
     "input_schema": {"type": "object", "required": ["topic", "title", "scenes", "caption", "hashtags"],
                      "properties": {
                          "topic": {"type": "string"},
                          "title": {"type": "string", "description": "ชื่อคลิปสั้นๆ ขึ้นจอ 3 วินาทีแรก"},
                          "scenes": {"type": "array", "items": {
                              "type": "object", "required": ["text", "keywords"],
                              "properties": {"text": {"type": "string"}, "keywords": {"type": "string"},
                                             "speaker": {"type": "string"}}}},
                          "cast": {"type": "array", "items": {
                              "type": "object", "required": ["id", "name", "gender"],
                              "properties": {"id": {"type": "string"}, "name": {"type": "string"},
                                             "gender": {"type": "string"}, "role": {"type": "string"},
                                             "palette": {"type": "string"}, "accessory": {"type": "string"},
                                             "animal": {"type": "string", "description": "ถ้าให้นักแสดงเป็นสัตว์ ใส่ชนิด (ว่าง = หุ่นยนต์)"}}}},
                          "highlights": {"type": "array", "items": {"type": "string"},
                                         "description": "คำสำคัญที่จะไฮไลต์สีเหลืองในซับ"},
                          "music_mood": {"type": "string", "enum": ["chill", "upbeat", "epic", "mystery"]},
                          "theme": {"type": "array", "items": {"type": "string"},
                                    "description": "คำค้นภาพธีมรวมของทั้งคลิป 3-4 แบบ ภาษาอังกฤษ"},
                          "caption": {"type": "string"},
                          "hashtags": {"type": "array", "items": {"type": "string"}},
                          "series": {"type": "string", "description": "ชื่อซีรีส์ประจำช่อง (ไม่เข้าซีรีส์ = เว้นว่าง)"},
                          "cover": {"type": "string", "description": "ข้อความบนภาพปก 2-5 คำ สั้น แรง ชวนกด (ไม่ซ้ำชื่อคลิปทั้งหมด)"},
                          "sources": {"type": "array", "items": {"type": "string"},
                                      "description": "ลิงก์แหล่งข้อมูลที่ใช้เช็กข้อเท็จจริง"}}}},
    {"name": "publish_reel", "description": "โพสต์คลิปล่าสุดที่สร้างลง Facebook Page Reels",
     "input_schema": {"type": "object", "required": ["caption"],
                      "properties": {"caption": {"type": "string"}}}},
    {"name": "finish", "description": "จบงาน พร้อมสรุป",
     "input_schema": {"type": "object", "required": ["summary"],
                      "properties": {"summary": {"type": "string"}}}},
]


def _summary(md: str):
    """เขียนรายงานสวยๆ ลงหน้า Summary ของ GitHub Actions"""
    path = os.getenv("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(md + "\n")


RUN_URL = f"https://github.com/{os.getenv('GITHUB_REPOSITORY', '')}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}"


def time_ok(h: dict, since: float) -> bool:
    try:
        return float(h.get("time") or 0) >= since
    except Exception:
        return False


def run_agent(job_id: str, topic: str | None = None, publish: bool = False) -> dict:
    job = pipeline.JOBS.setdefault(job_id, {"id": job_id, "status": "running", "log": [], "result": None})
    log = lambda m: pipeline._log(job, m)
    work = config.WORK_DIR / job_id
    work.mkdir(parents=True, exist_ok=True)
    k = config.ANTHROPIC_API_KEY
    provider = "claude" if k else ("gemini" if config.GEMINI_API_KEY else None)
    if not provider:
        log("❌ ยังไม่ได้ใส่คีย์ AI — ใส่ GEMINIAPIKEY (ฟรี) หรือ ANTHROPICAPIKEY ใน GitHub Secrets")
        job.update(status="error")
        _summary("## ❌ ยังไม่ได้ใส่คีย์ AI (GEMINIAPIKEY หรือ ANTHROPICAPIKEY)")
        return job
    if provider == "claude":
        log(f"🔑 ใช้ Claude: คีย์ขึ้นต้นด้วย {k[:7]}… ยาว {len(k)} ตัวอักษร"
            + ("" if k.startswith("sk-ant-") else " ⚠️ รูปแบบไม่ถูกต้อง (ควรขึ้นต้นด้วย sk-ant-)"))
        client = anthropic.Anthropic(api_key=k)
    else:
        g = config.GEMINI_API_KEY
        log(f"🔑 ใช้ Google Gemini (ฟรี): คีย์ขึ้นต้นด้วย {g[:4]}… ยาว {len(g)} ตัวอักษร"
            )
    state = {"video": None, "script": None, "published": None, "attempts": 0, "sources": [], "facts": ""}

    _summary(f"# 🤖 AI Reels Agent — {datetime.now():%d/%m/%Y %H:%M}\n")
    live.start()
    task = f"หัวข้อที่เจ้าของเพจกำหนด: {topic}" if topic else "ให้เลือกหัวข้อจากเทรนด์เอง"
    if config.NICHE and not topic:
        task = (f"เพจนี้ชื่อ {config.PAGE_NAME} ทำคลิปแนว: {config.NICHE} เท่านั้น — "
                "ถ้าเทรนด์ไหนเข้ากับแนวนี้ให้ใช้ ถ้าไม่มีให้เลือกเรื่องน่าสนใจในแนวนี้ที่ยังไม่เคยทำ (ดู get_history)")
    task += f"\nอนุญาตให้โพสต์: {'ใช่' if publish else 'ไม่ (ทำคลิปอย่างเดียว)'}"
    if config.VIDEO_STYLE == "drama" and not os.getenv("CLIENT_ORDER"):  # สลับหน้านักแสดงทุกคลิป
        import random
        from . import drama
        rnd = random.Random()
        accs = [a for a in drama.ACCS if a != "none"]
        pick = []
        spooky = [a for a in ("ghost", "owl", "blackcat", "fox") if a in drama.ANIMALS]
        for _ in range(rnd.choice([2, 3])):
            if config.horror() and spooky:  # เรื่องผี: ตัวละครเข้าบรรยากาศ (ผีน้อย นกฮูก แมวดำ) ไม่ใช่หมู/ลูกเจี๊ยบสดใส
                pick.append(f"สัตว์ animal={rnd.choice(spooky)} accessory=none")
            elif drama.ANIMALS and rnd.random() < 0.6:
                pick.append(f"สัตว์ animal={rnd.choice(drama.ANIMALS)} accessory={rnd.choice(accs + ['none'] * 3)}")
            else:
                pick.append(f"หุ่นยนต์ palette={rnd.choice(drama.PALETTES)} accessory={rnd.choice(accs)}")
        task += "\nนักแสดงแนะนำวันนี้ (ใช้ตามนี้ ปรับบทบาทให้เข้ากับเรื่อง): " + " | ".join(pick)
    if config.horror():
        import time as _tm
        _rec = [f"{h.get('title', '')} ({h.get('topic', '')})" for h in pipeline.load_history()
                if time_ok(h, _tm.time() - 14 * 86400)][-60:]
        if _rec:
            task += ("\nเรื่องที่ช่องนี้ลงไปแล้วใน 14 วัน (ห้ามใช้ผี/ความเชื่อตัวเดียวกันซ้ำ แม้เปลี่ยนชื่อเรื่อง "
                     "เช่น ถ้ามีผีโพงแล้ว ห้ามทำผีโพงอีก): " + " | ".join(_rec) + "\n")
        import random as _r
        task += "\nรูปแบบเล่าคลิปนี้ (สุ่ม): " + _r.choice([
            "ผีประจำภาค (เลือกภาคเหนือ/อีสาน/ใต้/กลาง สลับไม่ซ้ำคลิปก่อน)", "ข้อห้ามโบราณ 'ทำไมห้าม...' แล้วเล่าตำนานเบื้องหลัง",
            "3 กฎ ถ้าเจอผีตัวนี้ต้องทำอย่างไร (ตามความเชื่อ)", "เล่าแบบบุคคลที่ 1 'คืนนั้นผม...' (บอกว่าเป็นเรื่องเล่าต่อกันมา)",
            "จริงหรือมั่ว ให้คนดูโหวตในคอมเมนต์", "ตอนต่อเนื่อง จบแบบค้างให้รอตอนต่อไป", "ผีตามเทศกาล/ฤดูกาล",
            "ลางบอกเหตุ/ความฝันตามความเชื่อ", "ผีไทยเทียบผีต่างประเทศ", "เครื่องราง/วิธีป้องกันผีตามความเชื่อ"]) + "\n"
        task += ("\nรูปแบบคลิปเรื่องผี/ลี้ลับ (ใช้แทนข้อกำหนดความยาวปกติ): 7-10 ฉาก รวม 330-450 ตัวอักษร (≈35-48 วินาที) "
                 "ความยาว 30-55 วินาทีถือว่าผ่าน · music_mood ต้องเป็น mystery\n"
                 "- ฉาก 1: ประโยคหลอนสั้นๆ ชวนขนลุกทันที (เช่น เสียงเรียกตอนตีสอง) ห้ามทักทาย\n"
                 "- เล่าเป็นเรื่องมีจังหวะ: ปูบรรยากาศ -> สิ่งผิดปกติ -> เฉลยตำนาน/ที่มา -> ปิดด้วยข้อคิดหรือคำถามชวนคอมเมนต์\n"
                 "- keywords ภาพทุกฉากต้องเป็นบรรยากาศมืด/กลางคืน เป็นภาษาอังกฤษ เช่น dark forest night, fog, "
                 "banana tree night, old wooden house night, moonlight, candle, shadow ห้ามคำที่พาไปภาพสดใส/อาหาร/การ์ตูน\n"
                 "- ช่วง 70-80% ของคลิปต้องมีจังหวะ 'ผีปรากฏตัว' ที่เขียนให้ลุ้น (เช่น 'แล้วเธอก็ค่อยๆ หันมา...') "
                 "ระบบจะใส่ภาพผีโผล่ตรงนั้น ห้ามบอกล่วงหน้าว่ามีภาพตกใจ\n"
                 "- บอกชัดว่าเป็นตำนาน/ความเชื่อ ห้ามเลือด ศพ ความรุนแรง หรืออ้างคนจริง/สถานที่จริงว่าเกิดเหตุร้าย")
    tools = TOOLS
    if os.getenv("CLIENT_ORDER"):  # งานลูกค้า: หัวข้อมาแล้ว ไม่ต้องดูเทรนด์/ประวัติ ค้นสั้นๆ ให้เร็ว
        tools = [t for t in TOOLS if t["name"] not in ("get_trends", "get_history")]
        task += ("\nนี่คืองานลูกค้า: ข้ามขั้นเลือกหัวข้อ (ไม่มี get_trends/get_history) "
                 "web_search แค่ 1-2 ครั้งพร้อมกันในเทิร์นเดียว (เฉพาะความรู้ทั่วไปประกอบ) แล้วเรียก make_video ทันที\n"
                 "ข้อมูลร้าน/สินค้า/ราคา/โปรโมชั่นที่ลูกค้าให้มาในหัวข้อ ถือเป็นข้อเท็จจริงใช้ได้เลย ไม่ต้องค้นยืนยัน "
                 "แต่ห้ามแต่งตัวเลข ราคา โปร หรือสรรพคุณเพิ่มเองเด็ดขาด")
        if not os.getenv("CLIENT_LONG"):  # คลิปขายของ: สั้น กระชับ แบบโฆษณามืออาชีพ
            task += ("\nรูปแบบคลิปขายของมืออาชีพ (ใช้แทนข้อกำหนดความยาวปกติ): 6-8 ฉาก รวม 230-330 ตัวอักษร (≈25-35 วินาที) "
                     "ความยาว 22-40 วินาทีถือว่าผ่าน\n"
                     "- ฉาก 1 (2 วิแรก): บอกสินค้า + จุดเด่นที่สุด/ราคาทันที ห้ามเกริ่น\n"
                     "- ภาษาแม่ค้าพูดจริง สั้น กันเอง เป็นกันเอง ประโยคละไม่เกิน 12 คำ\n"
                     "- พูด 'ประโยชน์ที่ลูกค้าได้' ไม่ใช่แค่คุณสมบัติ (เช่น ไส้แน่น -> กินชิ้นเดียวอิ่ม คุ้ม)\n"
                     "- พูดราคา/โปรชัดๆ ตามที่ลูกค้าให้มา 1 ครั้งช่วงกลาง และย้ำสั้นๆ ตอนท้าย\n"
                     "- ความเร่งด่วนใช้ได้เฉพาะที่ลูกค้าให้มาจริง (เช่น โปรถึงวันไหน) ห้ามแต่ง 'ของมีจำกัด/เหลือไม่กี่ชิ้น' เอง\n"
                     "- ฉากสุดท้าย: ชวนสั่งชัดๆ ตามช่องทางที่ลูกค้าให้ (เช่น ทักไลน์ @... / กดตะกร้า)\n"
                     "- ห้ามคำโฆษณาเกินจริง/ผิดกฎหมาย เช่น ดีที่สุด อันดับ 1 หายขาด รักษาได้ ขาวใน 3 วัน")
        state["facts"] += "\n[ข้อมูลจากลูกค้า เชื่อถือได้ ใช้ได้ตามนี้]\n" + (topic or "")
        if os.getenv("CAST_NAMES"):
            task += f"\nชื่อตัวละครในคลิป (ลูกค้ากำหนด ใช้ตามนี้ทั้งในบทและ cast): {os.getenv('CAST_NAMES')}"
    messages = [{"role": "user", "content": task}]
    log(f"🚀 เริ่มงาน — {task.replace(chr(10), ' | ')}")

    def tool(name: str, inp: dict):
        if name == "web_search":  # ใช้กับ Gemini (Claude มี web_search ในตัว)
            res = llm_gemini.research(inp.get("query", ""))
            state["sources"] += res.get("sources", [])
            state["facts"] = (state["facts"] + "\n\n" + res.get("facts", ""))[-9000:]
            log(f"📚 ได้ข้อมูลจาก {len(res.get('sources', []))} แหล่ง")
            return res
        if name == "get_trends":
            t = trends.get_trends()
            log(f"📈 ได้เทรนด์ {len(t)} หัวข้อ: " + ", ".join(x["title"] for x in t[:8]))
            return t
        if name == "get_history":
            return [h.get("topic") for h in pipeline.load_history()][-40:]
        if name == "make_video":
            if provider == "gemini" and not state["sources"] and not os.getenv("CLIENT_ORDER"):
                return {"error": "ห้ามทำคลิปโดยไม่มีข้อมูลยืนยัน: ต้อง web_search สำเร็จก่อนอย่างน้อย 1 ครั้ง "
                                 "ถ้าค้นหัวข้อนี้ไม่เจอ ให้เปลี่ยนไปหัวข้ออื่นที่ค้นเจอ"}
            chars = sum(len(x.get("text", "").replace(" ", "")) for x in inp.get("scenes", []))
            short = bool(os.getenv("CLIENT_ORDER")) and not os.getenv("CLIENT_LONG")
            hr = config.horror()
            if ((chars < 290 or len(inp.get("scenes", [])) < 7) if hr else
                    (chars < 200 or len(inp.get("scenes", [])) < 5) if short else (chars < 470 or len(inp.get("scenes", [])) < 10)) \
                    and state["attempts"] < 3:
                state["attempts"] += 1  # นับรอบที่ถูกตีกลับด้วย กันวนไม่จบ
                log(f"↩️ บทสั้นไป ({len(inp.get('scenes', []))} ฉาก, {chars} ตัวอักษร) ให้ AI เขียนเพิ่ม")
                return {"error": f"บทสั้นเกินไป: มี {len(inp.get('scenes', []))} ฉาก {chars} ตัวอักษร (ไม่นับช่องว่าง) "
                                 + ("ต้องมี 7-10 ฉาก และรวม 330-450 ตัวอักษร (≈40 วินาที) " if hr else
                                    "ต้องมี 6-8 ฉาก และรวม 230-330 ตัวอักษร (≈30 วินาที) " if short else
                                    "ต้องมี 10-14 ฉาก และรวม 500-650 ตัวอักษร (≈60 วินาที) ") +
                                 "ให้ขยายเนื้อหาด้วยข้อมูลที่ค้นได้ แล้วเรียก make_video ใหม่"}
            state["attempts"] += 1
            if state["attempts"] > 4:
                return {"error": "ทำคลิปครบ 3 ครั้งแล้ว ให้ใช้คลิปล่าสุดหรือ finish"}
            inp = proofread.proofread(inp, log, state["facts"])
            log(f"📝 บท: {inp['title']} ({len(inp['scenes'])} ฉาก)")
            for i, s in enumerate(inp["scenes"], 1):
                log(f"   {i}. {s['text']}")
            _summary(f"## 📝 {inp['title']}\n**หัวข้อ:** {inp['topic']}\n\n" +
                     "\n".join(f"{i}. {s['text']}" for i, s in enumerate(inp['scenes'], 1)) +
                     ("\n\n**แหล่งข้อมูล:** " + " · ".join((inp.get("sources") or state["sources"])[:6]) if (inp.get("sources") or state["sources"]) else ""))
            state["proofread_ok"] = inp.get("proofread_ok", False)
            res = pipeline.produce_video(job, inp, work, f"{job_id}-v{state['attempts']}")
            res["topic"] = inp["topic"]
            ser = str(inp.get("series") or "").strip()[:30]
            if ser and not os.getenv("CLIENT_ORDER"):  # ซีรีส์ EP: นับจากคลิปที่ลงแล้วในซีรีส์เดียวกัน
                done = [h for h in pipeline.load_history() if h.get("series") == ser and (h.get("youtube") or h.get("facebook"))]
                res["series"], res["ep"] = ser, len(done) + 1
                log(f"📺 ซีรีส์ {ser} EP.{res['ep']}")
            state.update(video=res, script=inp)
            return {k: res[k] for k in ("video", "duration", "title")}
        if name == "publish_reel":
            if publish and not config.FB_ENABLED:
                return {"error": "ปิดการโพสต์ Facebook ไว้ชั่วคราว — ให้ finish ได้เลย (ระบบจะอัปโหลด YouTube ให้เอง)"}
            if not publish:
                return {"error": "ไม่ได้รับอนุญาตให้โพสต์ในรอบนี้ — ให้ finish ได้เลย"}
            if not state["video"]:
                return {"error": "ยังไม่มีคลิป"}
            if not state.get("proofread_ok"):
                log("⏸️ ไม่โพสต์อัตโนมัติ: บทยังไม่ผ่านการพิสูจน์อักษร/ตรวจข้อเท็จจริง — รอเจ้าของเพจตรวจ")
                return {"error": "บทยังไม่ผ่านการตรวจ ห้ามโพสต์อัตโนมัติ ให้ finish และแจ้งว่าต้องตรวจก่อน"}
            log("📤 กำลังอัปโหลดลง Facebook Reels...")
            fb = facebook.publish_reel(Path(state["video"]["path"]), inp["caption"], cover=state["video"].get("cover"))
            state["published"] = fb
            state["video"]["caption"] = inp["caption"]
            log(f"🎉 โพสต์แล้ว! video_id={fb['video_id']}")
            return {"video_id": fb["video_id"], "status": fb.get("status")}
        raise ValueError(f"ไม่รู้จักเครื่องมือ {name}")

    try:
        if provider == "gemini":
            done = llm_gemini.loop(SYSTEM, tools, task, tool, log, MAX_TURNS)
            if done is not None:
                log(f"🏁 จบงาน: {done}")
                _summary(f"\n## 🏁 สรุป\n{done}")
            else:
                log("⏱️ ครบจำนวนรอบสูงสุด หยุดงาน")
        for _ in range(MAX_TURNS if provider == "claude" else 0):
            resp = client.messages.create(model=config.CLAUDE_MODEL, max_tokens=8000,
                                          system=SYSTEM, tools=tools, messages=messages)
            messages.append({"role": "assistant", "content": resp.content})
            results, done = [], None
            for b in resp.content:
                if b.type == "text" and b.text.strip():
                    log(f"💭 {b.text.strip()}")
                elif b.type == "server_tool_use":
                    log(f"🔎 ค้นเว็บ: {b.input.get('query', '')}")
                elif b.type == "tool_use":
                    if b.name == "finish":
                        done = b.input.get("summary", "")
                        results.append({"type": "tool_result", "tool_use_id": b.id, "content": "ok"})
                        continue
                    log(f"🛠️ ใช้เครื่องมือ: {b.name}")
                    try:
                        out = tool(b.name, b.input)
                        results.append({"type": "tool_result", "tool_use_id": b.id,
                                         "content": json.dumps(out, ensure_ascii=False)[:8000]})
                    except Exception as e:
                        log(f"⚠️ {b.name} ผิดพลาด: {e}")
                        results.append({"type": "tool_result", "tool_use_id": b.id,
                                        "content": f"ERROR: {e}", "is_error": True})
            if done is not None:
                log(f"🏁 จบงาน: {done}")
                _summary(f"\n## 🏁 สรุป\n{done}")
                break
            if resp.stop_reason == "pause_turn":
                continue  # web search ยาว ให้ทำต่อ
            if not results:
                messages.append({"role": "user", "content": "ทำขั้นต่อไป หรือเรียก finish ถ้าเสร็จแล้ว"})
                continue
            messages.append({"role": "user", "content": results})
        else:
            if provider == "claude":
                log("⏱️ ครบจำนวนรอบสูงสุด หยุดงาน")

        if not state["video"]:
            raise RuntimeError("agent จบงานโดยไม่ได้สร้างคลิป")
        # กันพลาด: ถ้าอนุญาตให้โพสต์ คลิปผ่านการตรวจ แต่ AI ลืมเรียก publish_reel -> โพสต์ให้เอง
        if publish and config.FB_ENABLED and not state["published"]:
            if state.get("proofread_ok"):
                log("📤 โพสต์ลง Facebook Reels (อัตโนมัติ)...")
                try:
                    state["published"] = facebook.publish_reel(Path(state["video"]["path"]),
                                                               state["video"]["caption"], cover=state["video"].get("cover"))
                    log(f"🎉 โพสต์แล้ว! video_id={state['published']['video_id']}")
                except Exception as e:  # โพสต์ไม่ได้ (เช่น สิทธิ์เพจ) -> เก็บคลิปไว้ให้โหลดไปโพสต์เองได้
                    log(f"⚠️ โพสต์ไม่สำเร็จ: {str(e)[:150]} — เก็บคลิปไว้ในหน้าเว็บให้ดาวน์โหลด")
                    k = alerts.classify(str(e))
                    alerts.raise_alert("token" if k == "token" else "post", config.PAGE_NAME, str(e), RUN_URL)
            else:
                log("⏸️ ไม่โพสต์: บทยังไม่ผ่านการตรวจ — คลิปเก็บไว้ให้ตรวจที่ Artifacts")
                alerts.raise_alert("proofread", config.PAGE_NAME,
                                   f"คลิป \"{state['video'].get('title', '')}\" ไม่ผ่านการตรวจอัตโนมัติ", RUN_URL)
        yt = None
        if publish and state.get("proofread_ok") and youtube.enabled(config.PAGE_KEY):
            log("📤 กำลังอัปโหลดขึ้น YouTube Shorts...")
            try:
                _t = state["video"].get("title", "")
                if state["video"].get("ep"):
                    _t = f"{_t} | {state['video']['series']} EP.{state['video']['ep']}"
                yt = youtube.upload(config.PAGE_KEY, Path(state["video"]["path"]), _t,
                                    state["video"].get("caption", ""))
                if state["video"].get("cover"):
                    try:
                        youtube.set_thumbnail(config.PAGE_KEY, yt["video_id"], Path(state["video"]["cover"]))
                        log("🖼️ ตั้งภาพปกคลิปใน YouTube แล้ว")
                    except Exception as e:
                        log(f"⚠️ ตั้งภาพปก YouTube ไม่ได้: {e}")
                priv = yt["privacy"] != "public"
                notify.send(f"🎬 ลงคลิปใหม่แล้ว · {config.PAGE_NAME}",
                            (state["video"].get("title") or "คลิปใหม่") + ("\n🔒 ยังเป็นส่วนตัว — แตะเพื่อกดเป็นสาธารณะ" if priv else "\n✅ เผยแพร่แล้ว"),
                            url=f"https://studio.youtube.com/video/{yt['video_id']}/edit" if priv else yt["url"],
                            priority=4, tags="movie_camera", image=state["video"].get("thumb_url", ""))
                log(f"🎉 ขึ้น YouTube แล้ว! {yt['url']}" + (" (ส่วนตัว: โปรเจกต์ยังไม่ผ่านตรวจ ต้องกดเป็นสาธารณะใน YouTube Studio)"
                                                         if yt["privacy"] != "public" else ""))
            except Exception as e:
                log(f"⚠️ อัปโหลด YouTube ไม่สำเร็จ: {str(e)[:150]}")
                alerts.raise_alert("youtube", config.PAGE_NAME, str(e), RUN_URL)
        result = {**state["video"], "time": datetime.now().timestamp()}
        from . import media
        if os.getenv("CLIENT_ORDER"):  # งานลูกค้า: ไม่เก็บลงคลังคลิป/ประวัติของเพจเรา
            result["client_path"] = str(state["video"]["path"])
            job.update(status="done", result=result)
            llm_gemini.CLIPS[0] += 1
            return job
        url = media.upload(state["video"]["path"], f"{config.PAGE_KEY}-{state['video']['video']}")
        if url:
            result["media"] = url
            log("☁️ เก็บไฟล์คลิปไว้ให้เปิดดูในหน้าเว็บแล้ว")
        result.pop("path", None)
        result.pop("cover", None)
        if yt:
            result["youtube"] = yt
        if state["published"]:
            result["facebook"] = state["published"]
        if state["published"] or yt:
            alerts.resolve(config.PAGE_NAME)  # ขึ้นเพจหรือ YouTube สำเร็จ = ปิดแจ้งเตือนเก่าของเพจนี้
        pipeline.save_history(result)
        _summary(f"\n**คลิป:** `{result['video']}` · {result['duration']} วินาที · "
                 f"{'✅ โพสต์แล้ว' if state['published'] else '⏸️ ยังไม่โพสต์'}\n\n"
                 "⬇️ ดาวน์โหลดคลิปได้ที่ Artifacts ด้านล่าง")
        job.update(status="done", result=result)
        llm_gemini.CLIPS[0] += 1
        if llm_gemini.usage_report():
            log(llm_gemini.usage_report())
            _summary("\n" + llm_gemini.usage_report())
        live.finish(True)
    except Exception as e:
        log(f"❌ ผิดพลาด: {e}")
        _summary(f"\n## ❌ ผิดพลาด\n{e}")
        job.update(status="error")
        live.finish(False)
        alerts.raise_alert(alerts.classify(str(e)), config.PAGE_NAME, str(e), RUN_URL)
    return job
