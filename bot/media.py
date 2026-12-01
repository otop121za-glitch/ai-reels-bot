"""เก็บไฟล์คลิปไว้ใน GitHub Release (ฟรี ไม่จำกัดพื้นที่สำหรับ repo สาธารณะ) ให้หน้า Robot Studio เปิดดูได้"""
import os
from pathlib import Path
import requests

REPO = os.getenv("GITHUB_REPOSITORY", "")
TOKEN = os.getenv("GITHUB_TOKEN", "")
TAG = os.getenv("MEDIA_TAG", "clips")
API = "https://api.github.com"


def _h():
    return {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}


def _release() -> dict:
    r = requests.get(f"{API}/repos/{REPO}/releases/tags/{TAG}", headers=_h(), timeout=20)
    if r.status_code == 200:
        return r.json()
    r = requests.post(f"{API}/repos/{REPO}/releases", headers=_h(), timeout=20, json={
        "tag_name": TAG, "name": "คลิปทั้งหมดของบอท",
        "body": "ไฟล์คลิปที่บอททำ (ดาวน์โหลดไปโพสต์เองได้) — อัปโหลดอัตโนมัติ"})
    r.raise_for_status()
    return r.json()


def upload(path: str | Path, name: str | None = None) -> str | None:
    """อัปโหลดไฟล์ คืนลิงก์ดาวน์โหลด/เล่น (None ถ้าทำไม่ได้)"""
    if not (REPO and TOKEN):
        return None
    path = Path(path)
    name = name or path.name
    try:
        rel = _release()
        for a in rel.get("assets", []):
            if a["name"] == name:
                return a["browser_download_url"]
        with open(path, "rb") as f:
            r = requests.post(rel["upload_url"].split("{")[0], params={"name": name}, data=f, timeout=600,
                              headers={**_h(), "Content-Type": "video/mp4" if name.endswith(".mp4") else "image/jpeg"})
        r.raise_for_status()
        return r.json()["browser_download_url"]
    except Exception as e:
        print(f"[media] อัปโหลดไม่ได้: {e}", flush=True)
        return None
