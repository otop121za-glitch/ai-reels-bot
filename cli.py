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
p.add_argument("--simple", action="store_true", help="ใช้โหมดเดิม (ไม่ใช่ agent)")
a = p.parse_args()

jid = datetime.now().strftime("%Y%m%d-%H%M%S")
run = pipeline.run_job if a.simple else agent.run_agent
job = run(jid, a.topic.strip() or None, a.publish)
sys.exit(0 if job["status"] == "done" else 1)
