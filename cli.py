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
    demo = {"title": "ทำไมแมวนอนเยอะ", "scenes": [
        {"text": "รู้ไหม แมวนอน วันละ 12 ถึง 16 ชั่วโมง", "keywords": "cat sleeping"},
        {"text": "เพราะบรรพบุรุษ ของแมว เป็นนักล่า ที่ต้องเก็บแรง", "keywords": "wild cat hunting"},
        {"text": "พวกมัน จึงตื่นตัวที่สุด ช่วงเช้ามืด และหัวค่ำ", "keywords": "cat night eyes"},
        {"text": "กดติดตาม ไว้ดูเรื่องน่ารู้ ทุกวัน", "keywords": "cute kitten"}],
        "caption": "ทำไมแมวถึงนอนเยอะขนาดนี้?", "hashtags": ["#สาระ", "#แมว"]}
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
