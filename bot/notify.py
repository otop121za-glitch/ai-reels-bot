"""แจ้งเตือนขึ้นหน้าจอมือถือ (ฟรี) ผ่านแอป ntfy — ระดับ 5 = ดัง/สั่นแบบนาฬิกาปลุก
ตั้งค่า: secret NTFY_TOPIC (ชื่อห้องลับ) แล้วในแอป ntfy กด + ใส่ชื่อห้องเดียวกัน"""
import os

import requests

TOPIC = "".join(os.getenv("NTFY_TOPIC", "").split())
SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh")


def send(title: str, message: str, url: str = "", priority: int = 5, tags: str = "", image: str = "") -> bool:
    if not TOPIC:
        return False
    headers = {"Title": title.encode("utf-8"), "Priority": str(priority), "Markdown": "no"}
    if tags:
        headers["Tags"] = tags
    if url:
        headers["Click"] = url
        headers["Actions"] = f"view, เปิดดู, {url}"
    if image:
        headers["Attach"] = image
    try:
        r = requests.post(f"{SERVER}/{TOPIC}", data=message.encode("utf-8"), headers=headers, timeout=20)
        return r.status_code == 200
    except Exception as e:
        print(f"[notify] ส่งไม่ได้: {e}", flush=True)
        return False
