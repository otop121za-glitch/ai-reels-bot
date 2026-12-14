"""อัปโหลดคลิปขึ้น YouTube Shorts (ฟรี: YouTube Data API อัปโหลดได้ 100 คลิป/วัน)

สิทธิ์ของช่องเก็บเป็น refresh token ที่เข้ารหัสแล้วใน youtube/<page>.enc (หรือ youtube/all.enc = ช่องเดียวทุกเพจ)
กุญแจถอดรหัสมาจาก secret YT_CLIENT_SECRET ซึ่งอยู่ใน GitHub Secrets เท่านั้น -> ไฟล์ .enc ใน repo สาธารณะอ่านไม่ออก
สร้างไฟล์ด้วย workflow "YouTube connect" (tools/yt_auth.py)
"""
import base64
import hashlib
import json
import os
from pathlib import Path

import requests
from cryptography.fernet import Fernet

CID = "".join(os.getenv("YT_CLIENT_ID", "").split())
CSEC = "".join(os.getenv("YT_CLIENT_SECRET", "").split())
DIR = Path(__file__).resolve().parent.parent / "youtube"
PRIVACY = os.getenv("YT_PRIVACY", "public")
SHOP = os.getenv("SHOP_URL", "https://samongsadung.pages.dev")


def _fernet():
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("yt-token-v1:" + CSEC).encode()).digest()))


def seal(refresh_token: str) -> bytes:
    return _fernet().encrypt(json.dumps({"rt": refresh_token}).encode())


def _token_file(page_key: str):
    for name in (page_key, "all"):
        f = DIR / f"{name}.enc"
        if name and f.exists():
            return f
    return None


def enabled(page_key: str) -> bool:
    return bool(CID and CSEC and _token_file(page_key))


def _access(page_key: str) -> str:
    rt = json.loads(_fernet().decrypt(_token_file(page_key).read_bytes()))["rt"]
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": CID, "client_secret": CSEC, "refresh_token": rt, "grant_type": "refresh_token"})
    if r.status_code != 200:
        raise RuntimeError(f"YouTube token ใช้ไม่ได้ ({r.status_code}): {r.text[:200]}")
    return r.json()["access_token"]


def upload(page_key: str, path: Path, title: str, caption: str) -> dict:
    tok = _access(page_key)
    tags = [w.lstrip("#") for w in caption.split() if w.startswith("#")][:12]
    t = (title or "คลิปสาระ").strip()
    t = (t[:90] + " #Shorts") if "#shorts" not in t.lower() else t[:100]
    body = {"snippet": {"title": t, "description": (caption[:4500] + (f"\n\n🎬 รับทำคลิปแบบนี้ให้ธุรกิจคุณ 👉 {SHOP}" if SHOP else "") + "\n\n#Shorts")[:4900], "tags": tags + ["Shorts"],
                        "categoryId": "27", "defaultLanguage": "th", "defaultAudioLanguage": "th"},
            "status": {"privacyStatus": PRIVACY, "selfDeclaredMadeForKids": False}}
    size = path.stat().st_size
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                      timeout=60, json=body, headers={"Authorization": f"Bearer {tok}", "X-Upload-Content-Type": "video/mp4",
                                                     "X-Upload-Content-Length": str(size)})
    if r.status_code != 200:
        raise RuntimeError(f"YouTube เริ่มอัปโหลดไม่ได้ ({r.status_code}): {r.text[:300]}")
    with open(path, "rb") as fh:
        r2 = requests.put(r.headers["Location"], data=fh, timeout=900,
                          headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"})
    if r2.status_code not in (200, 201):
        raise RuntimeError(f"YouTube อัปโหลดไม่สำเร็จ ({r2.status_code}): {r2.text[:300]}")
    v = r2.json()
    vid = v["id"]
    return {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}",
            "privacy": v.get("status", {}).get("privacyStatus", PRIVACY)}


def set_thumbnail(page_key: str, video_id: str, img: Path) -> bool:
    """ตั้งภาพปกคลิป (ช่องต้องยืนยันเบอร์โทรใน YouTube ก่อนถึงจะใช้ปกเองได้)"""
    import io
    from PIL import Image
    tok = _access(page_key)
    im = Image.open(img).convert("RGB")
    q, data = 90, b""
    while q >= 50:  # ไม่เกิน 2 MB ตามกฎ YouTube
        b = io.BytesIO()
        im.save(b, "JPEG", quality=q)
        data = b.getvalue()
        if len(data) < 1_900_000:
            break
        q -= 10
    r = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}&uploadType=media",
                      data=data, timeout=60, headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"})
    if r.status_code != 200:
        raise RuntimeError(f"ตั้งปกไม่ได้ ({r.status_code}): {r.text[:200]}")
    return True
