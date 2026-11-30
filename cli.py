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
p.add_argument("--branding", action="store_true", help="ตั้งรูปโปรไฟล์และภาพปกเพจ")
p.add_argument("--check-fb", action="store_true", help="เช็กการเชื่อมต่อเพจ ไม่โพสต์")
p.add_argument("--probe", action="store_true", help="เช็กรุ่น AI ที่ใช้ได้")
p.add_argument("--demo", action="store_true", help="ทดสอบตัดต่อด้วยบทตัวอย่าง ไม่ใช้ AI")
p.add_argument("--simple", action="store_true", help="ใช้โหมดเดิม (ไม่ใช่ agent)")
a = p.parse_args()

jid = datetime.now().strftime("%Y%m%d-%H%M%S")
if a.branding:
    from pathlib import Path
    from bot import facebook
    import json
    res = facebook.set_branding(Path("web/brand/sara-profile.png"), Path("web/brand/sara-cover.png"))
    print("🖼️", json.dumps(res, ensure_ascii=False)[:800])
    sys.exit(0)
if a.probe:
    from bot import llm_gemini
    llm_gemini.probe_models()
    raise SystemExit(0)
if a.check_fb:
    from bot import facebook
    info = facebook.check()
    print("✅ เชื่อมต่อเพจ:", info.get("name"), info.get("id"), "| โพสต์ Reels ได้:", info.get("can_post_reels"),
          "|", info.get("post_error", ""), "|", str(info.get("error", ""))[:300])
    import json
    for v in facebook.recent_status():
        print("🎬", json.dumps(v, ensure_ascii=False)[:600])
    sys.exit(0)
if a.demo:
    demo = {"title": "ทำไมแมวนอนทั้งวัน", "music_mood": "upbeat", "highlights": ["16 ชั่วโมง", "นักล่า", "70%", "เช้ามืด", "พลังงาน"],
            "caption": "แมวไม่ได้ขี้เกียจนะ! มีเหตุผลทางวิทยาศาสตร์ 🐱", "hashtags": ["#สาระ", "#แมว", "#รู้หรือไม่"],
            "scenes": [
        {"text": "รู้ไหม แมวใช้ชีวิต เกือบ 70% ไปกับการนอน มากกว่าสัตว์เลี้ยง แทบทุกชนิด", "keywords": "cat sleeping, sleepy cat"},
        {"text": "แมวโตเต็มวัย นอนเฉลี่ย วันละ 12 ถึง 16 ชั่วโมง ส่วนลูกแมว นอนมากกว่านั้นอีก", "keywords": "kitten sleeping, cat bed"},
        {"text": "แต่เดี๋ยวก่อน มันไม่ได้ขี้เกียจ อย่างที่เราคิดกันเลย", "keywords": "cat yawning, lazy cat"},
        {"text": "เพราะบรรพบุรุษ ของแมวบ้าน คือนักล่า ที่ต้องหาอาหาร ด้วยตัวเองในป่า", "keywords": "wild cat, lion hunting"},
        {"text": "การล่าแต่ละครั้ง ทั้งซุ่ม ทั้งวิ่ง ทั้งกระโจน ใช้พลังงาน มหาศาล", "keywords": "cheetah running, leopard"},
        {"text": "ร่างกายมันจึงถูกออกแบบ ให้เก็บแรง ไว้ให้มากที่สุด ระหว่างรอโอกาส", "keywords": "lion resting, tiger lying"},
        {"text": "และรู้ไหม แมวจะตื่นตัวที่สุด ช่วงเช้ามืด กับหัวค่ำ ไม่ใช่กลางคืน อย่างที่หลายคนเข้าใจ", "keywords": "cat eyes night, cat sunset"},
        {"text": "เพราะนั่นคือเวลา ที่หนูและนก ออกมาหากินพอดี", "keywords": "mouse, bird garden"},
        {"text": "ครั้งหน้า ที่เห็นแมวนอน ทั้งวัน ไม่ต้องห่วง มันแค่ชาร์จพลัง ตามสัญชาตญาณ", "keywords": "cute cat, cat sleeping sofa"},
        {"text": "ถ้าชอบเรื่องน่ารู้ แบบนี้ กดติดตามไว้ แล้วเจอกันคลิปหน้า", "keywords": "kitten playing, cute kitten"}]}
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
