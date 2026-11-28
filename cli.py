"""รันแบบไม่มีหน้าเว็บ (ใช้กับ GitHub Actions)
python cli.py                     -> ให้ AI เลือกหัวข้อจากเทรนด์
python cli.py --topic "หัวข้อ"     -> กำหนดหัวข้อเอง
python cli.py --publish           -> โพสต์ลง Reels ด้วย
"""
import argparse
import sys
from datetime import datetime
from bot import pipeline, agent

p = argparse.ArgumentParser()
p.add_argument("--topic", default="")
p.add_argument("--publish", action="store_true")
p.add_argument("--demo", action="store_true", help="ทดสอบตัดต่อด้วยบทตัวอย่าง ไม่ใช้ AI")
p.add_argument("--simple", action="store_true", help="ใช้โหมดเดิม (ไม่ใช่ agent)")
a = p.parse_args()

jid = datetime.now().strftime("%Y%m%d-%H%M%S")
if a.demo:
    demo = {"title": "ทำไมแมวนอนทั้งวัน", "highlights": ["16 ชั่วโมง", "นักล่า", "70%", "เช้ามืด", "พลังงาน"],
            "caption": "แมวไม่ได้ขี้เกียจนะ! มีเหตุผลทางวิทยาศาสตร์ 🐱", "hashtags": ["#สาระ", "#แมว", "#รู้หรือไม่"],
            "scenes": [
        {"text": "รู้ไหม แมวใช้ชีวิต เกือบ 70% ไปกับการนอน", "keywords": "cat sleeping, sleepy cat"},
        {"text": "บางตัว นอนได้ถึง วันละ 16 ชั่วโมง", "keywords": "kitten sleeping, cat bed"},
        {"text": "แต่มัน ไม่ได้ขี้เกียจ อย่างที่เราคิด", "keywords": "cat yawning, lazy cat"},
        {"text": "เพราะบรรพบุรุษ ของแมว คือนักล่า ในป่า", "keywords": "wild cat, lion hunting"},
        {"text": "การล่า แต่ละครั้ง ใช้พลังงาน มหาศาล", "keywords": "cheetah running, leopard"},
        {"text": "มันจึงต้อง เก็บแรง ไว้ให้มากที่สุด", "keywords": "lion resting, tiger lying"},
        {"text": "และแมว จะตื่นตัวที่สุด ช่วงเช้ามืด กับหัวค่ำ", "keywords": "cat eyes night, cat sunset"},
        {"text": "นั่นคือเวลา ที่เหยื่อ ออกมาหากินพอดี", "keywords": "mouse, bird garden"},
        {"text": "ครั้งหน้า ที่เห็นแมวนอน อย่าเพิ่งปลุกนะ", "keywords": "cute cat, cat sleeping sofa"},
        {"text": "กดติดตาม ไว้ดูเรื่องน่ารู้ ทุกวัน", "keywords": "kitten playing, cute kitten"}]}
    from pathlib import Path
    from bot import config
    job = {"id": jid, "log": []}
    w = config.WORK_DIR / jid; w.mkdir(parents=True, exist_ok=True)
    r = pipeline.produce_video(job, demo, w, "demo-" + jid)
    print(r)
    sys.exit(0)
run = pipeline.run_job if a.simple else agent.run_agent
job = run(jid, a.topic.strip() or None, a.publish)
sys.exit(0 if job["status"] == "done" else 1)
