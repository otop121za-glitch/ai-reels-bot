"""รันแบบไม่มีหน้าเว็บ (ใช้กับ GitHub Actions)
python cli.py                     -> ให้ AI เลือกหัวข้อจากเทรนด์
python cli.py --topic "หัวข้อ"     -> กำหนดหัวข้อเอง
python cli.py --publish           -> โพสต์ลง Reels ด้วย
"""
import argparse
import sys
from datetime import datetime
from bot import pipeline

p = argparse.ArgumentParser()
p.add_argument("--topic", default="")
p.add_argument("--publish", action="store_true")
a = p.parse_args()

job = pipeline.run_job(datetime.now().strftime("%Y%m%d-%H%M%S"), a.topic.strip() or None, a.publish)
sys.exit(0 if job["status"] == "done" else 1)
