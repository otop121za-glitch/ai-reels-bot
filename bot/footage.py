"""ค้นฟุตเทจถูกลิขสิทธิ์จาก Pexels (ใช้เชิงพาณิชย์ได้ฟรี)"""
import random
from pathlib import Path
import requests
from . import config

API = "https://api.pexels.com/videos/search"


def _best_file(video: dict) -> str | None:
    files = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4"]
    # ชอบแนวตั้ง ความสูง >= 1280 แต่ไม่ใหญ่เกิน 4K
    files.sort(key=lambda f: (f.get("height", 0) > f.get("width", 0),
                              -abs(f.get("height", 0) - 1920)), reverse=True)
    return files[0]["link"] if files else None


def search(keywords: str, min_sec: float, used: set) -> str | None:
    if not config.PEXELS_API_KEY:
        raise RuntimeError("ยังไม่ได้ตั้ง PEXELS_API_KEY ในไฟล์ .env")
    for orientation in ("portrait", None):
        params = {"query": keywords, "per_page": 15}
        if orientation:
            params["orientation"] = orientation
        r = requests.get(API, params=params, timeout=30,
                         headers={"Authorization": config.PEXELS_API_KEY})
        r.raise_for_status()
        vids = [v for v in r.json().get("videos", [])
                if v["id"] not in used and v.get("duration", 0) >= min(min_sec, 4)]
        random.shuffle(vids)
        for v in vids:
            link = _best_file(v)
            if link:
                used.add(v["id"])
                return link
    return None


def download(url: str, out: Path) -> Path:
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(out, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return out


def get_clip(keywords: str, min_sec: float, out: Path, used: set) -> Path:
    url = search(keywords, min_sec, used) or search(keywords.split()[0], min_sec, used) \
        or search("abstract background", min_sec, used)
    if not url:
        raise RuntimeError(f"หาฟุตเทจไม่เจอ: {keywords}")
    return download(url, out)
