"""แจ้งเตือนขึ้นหน้าจอมือถือ (ฟรี) ผ่านแอป ntfy — ระดับ 5 = ดัง/สั่นแบบนาฬิกาปลุก
ตั้งค่า: secret NTFY_TOPIC (ชื่อห้องลับ) แล้วในแอป ntfy กด + ใส่ชื่อห้องเดียวกัน"""
import os

import requests

TOPIC = "".join(os.getenv("NTFY_TOPIC", "").split())
SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh")


def send(title: str, message: str, url: str = "", priority: int = 4, tags: str = "", image: str = "") -> bool:
    """ส่งแบบ JSON (รองรับภาษาไทยทุกช่อง)"""
    if not TOPIC:
        return False
    body = {"topic": TOPIC, "title": title, "message": message, "priority": priority}
    if tags:
        body["tags"] = [t for t in tags.split(",") if t]
    if url:
        body["click"] = url
        body["actions"] = [{"action": "view", "label": "เปิดดู", "url": url}]
    if image:
        body["attach"] = image
    try:
        r = requests.post(SERVER, json=body, timeout=20)
        if r.status_code != 200:
            print(f"[notify] {r.status_code}: {r.text[:200]}", flush=True)
        return r.status_code == 200
    except Exception as e:
        print(f"[notify] ส่งไม่ได้: {e}", flush=True)
        return False
