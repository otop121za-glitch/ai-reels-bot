"""แจ้งเตือนเมื่อระบบไม่ทำงาน 100%: เปิด GitHub Issue (เจ้าของ repo ได้อีเมล/แจ้งเตือนในแอป GitHub)
+ เขียน docs/health.json ให้หน้าเว็บโชว์แถบเตือน (ห้ามใส่ข้อมูลลับ)"""
import json
import os
import time
import requests

REPO = os.getenv("GITHUB_REPOSITORY", "")
TOKEN = os.getenv("GITHUB_TOKEN", "")
OWNER = REPO.split("/")[0] if REPO else ""
API = "https://api.github.com"

# สาเหตุที่พบบ่อย -> วิธีแก้ (ภาษาคน)
FIX = {
    "token": "token ของ Facebook ใช้ไม่ได้/สิทธิ์ไม่ครบ → สร้าง token ใหม่ที่ Graph API Explorer (ติ๊กทุกเพจ) แล้วอัปเดต FBPAGETOKEN ใน GitHub",
    "token_soon": "สิทธิ์ของแอปใกล้หมด → เข้า Graph API Explorer กด Generate Access Token ใหม่ 1 ครั้ง แล้วอัปเดต FBPAGETOKEN",
    "quota": "โควตา AI ฟรีของวันนี้เต็ม → ไม่ต้องทำอะไร รีเซ็ตเองตอน 15:00 น. ถ้าเป็นทุกวัน ให้ลดจำนวนคลิป/เพจ หรือเปิดแบบจ่ายเงิน",
    "proofread": "AI ตรวจภาษา/ข้อเท็จจริงไม่ผ่าน คลิปจึงไม่ถูกโพสต์ → เปิดดูคลิปในหน้าเว็บ ถ้าโอเคดาวน์โหลดไปโพสต์เองได้",
    "crash": "ระบบหยุดกลางคัน → เปิดลิงก์บันทึกการทำงานดูบรรทัดสีแดง หรือส่งให้ผู้ช่วย AI ดู",
    "stale": "ไม่มีคลิปใหม่ขึ้นเพจนานเกินปกติ → เช็กแท็บ Actions ว่ารอบล่าสุดรันไหม (GitHub อาจปิดตารางเวลาอัตโนมัติ ต้องกด Enable)",
    "youtube": "อัปโหลด YouTube ไม่สำเร็จ → ถ้าขึ้นว่า token ใช้ไม่ได้ ให้กดรัน workflow YouTube connect ใหม่ ถ้าขึ้นว่า quota ให้รอวันถัดไป (คลิปยังขึ้น Facebook ตามปกติ)",
    "post": "อัปโหลดขึ้น Facebook ไม่สำเร็จ → ดูข้อความผิดพลาด ถ้าเกี่ยวกับ permission/token ให้ทำ token ใหม่",
}


def _h():
    return {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}


def raise_alert(kind: str, page: str, detail: str, run_url: str = ""):
    """เปิด issue ใหม่ หรือคอมเมนต์ต่อในอันเดิม (ไม่สแปมซ้ำ)"""
    title = f"⚠️ [{page}] {kind_label(kind)}"
    body = (f"**ปัญหา:** {kind_label(kind)}\n\n**รายละเอียด:** {detail[:600]}\n\n**วิธีแก้:** {FIX.get(kind, FIX['crash'])}\n\n"
            + (f"**บันทึกการทำงาน:** {run_url}\n\n" if run_url else "")
            + (f"@{OWNER} " if OWNER else "") + f"_{time.strftime('%d/%m %H:%M')}_")
    print(f"🚨 แจ้งเตือน: {title} — {detail[:150]}", flush=True)
    if not (REPO and TOKEN):
        return
    try:
        r = requests.get(f"{API}/repos/{REPO}/issues", headers=_h(), timeout=20,
                         params={"labels": "alert", "state": "open", "per_page": 50})
        same = [i for i in (r.json() if r.status_code == 200 else []) if i.get("title") == title]
        if not same:
            try:
                from . import notify
                notify.send(f"⚠️ ระบบมีปัญหา · {page}", f"{kind_label(kind)}\n{detail[:200]}",
                            url=f"https://github.com/{REPO}/issues", priority=4, tags="warning")
            except Exception:
                pass
        if same:
            requests.post(f"{API}/repos/{REPO}/issues/{same[0]['number']}/comments", headers=_h(), timeout=20,
                          json={"body": body})
        else:
            requests.post(f"{API}/repos/{REPO}/issues", headers=_h(), timeout=20,
                          json={"title": title, "body": body, "labels": ["alert", f"page:{page}"]})
    except Exception as e:
        print(f"[alerts] ส่งแจ้งเตือนไม่ได้: {e}", flush=True)


def resolve(page: str, kinds=None, note: str = "ระบบกลับมาทำงานปกติแล้ว ✅"):
    """ปิดแจ้งเตือนของเพจนี้เมื่อโพสต์สำเร็จ"""
    if not (REPO and TOKEN):
        return
    try:
        r = requests.get(f"{API}/repos/{REPO}/issues", headers=_h(), timeout=20,
                         params={"labels": f"alert,page:{page}", "state": "open", "per_page": 50})
        for i in (r.json() if r.status_code == 200 else []):
            if kinds and not any(kind_label(k) in i["title"] for k in kinds):
                continue
            requests.post(f"{API}/repos/{REPO}/issues/{i['number']}/comments", headers=_h(), timeout=20,
                          json={"body": note})
            requests.patch(f"{API}/repos/{REPO}/issues/{i['number']}", headers=_h(), timeout=20,
                           json={"state": "closed"})
    except Exception as e:
        print(f"[alerts] ปิดแจ้งเตือนไม่ได้: {e}", flush=True)


def kind_label(kind: str) -> str:
    return {"token": "Facebook token/สิทธิ์ใช้ไม่ได้", "token_soon": "สิทธิ์ Facebook ใกล้หมดอายุ",
            "quota": "โควตา AI เต็ม ข้ามรอบ", "proofread": "คลิปไม่ผ่านการตรวจ ไม่ได้โพสต์",
            "crash": "ระบบทำงานไม่จบ", "stale": "ไม่มีคลิปใหม่นานเกินปกติ",
            "post": "โพสต์ขึ้น Facebook ไม่สำเร็จ", "youtube": "อัปโหลด YouTube ไม่สำเร็จ"}.get(kind, kind)


def classify(err: str) -> str:
    e = err.lower()
    if any(k in e for k in ("permission", "token", "oauth", "session has expired", "(#200)", "(#190)", "(#10)")):
        return "token"
    if any(k in e for k in ("429", "quota", "resource_exhausted", "rate limit", "ทุกรุ่นใช้ไม่ได้")):
        return "quota"
    return "crash"
