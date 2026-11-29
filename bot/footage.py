"""ค้นฟุตเทจถูกลิขสิทธิ์จาก Pixabay หรือ Pexels (ใช้เชิงพาณิชย์ได้ฟรี)"""
import random
import time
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


def search_pixabay(keywords: str, min_sec: float, used: set, strict: bool = True) -> str | None:
    r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
        "key": config.PIXABAY_API_KEY, "q": keywords[:100], "per_page": 50,
        "safesearch": "true", "video_type": "film"})
    r.raise_for_status()
    need = min_sec + 1.2 if strict else min(min_sec, 4)  # ยาวพอโดยไม่ต้องวนซ้ำ = ไม่มีภาพกระตุก/สะดุด
    hits = [h for h in r.json().get("hits", []) if f"pb{h['id']}" not in used and h.get("duration", 0) >= need]
    random.shuffle(hits)

    def score(h):
        v = h.get("videos", {})
        f = v.get("large") if (v.get("large") or {}).get("url") else v.get("medium") or {}
        vertical = f.get("height", 0) > f.get("width", 0)
        return (vertical, min(f.get("height", 0), 1920))  # แนวตั้ง + คมชัดมาก่อน

    for h in sorted(hits, key=score, reverse=True):
        v = h.get("videos", {})
        for size in ("large", "medium"):
            f = v.get(size) or {}
            if f.get("url") and f.get("height", 0) >= 720:
                used.add(f"pb{h['id']}")
                return f["url"]
    return None


def search(keywords: str, min_sec: float, used: set) -> str | None:
    if config.PIXABAY_API_KEY:
        return search_pixabay(keywords, min_sec, used) or search_pixabay(keywords, min_sec, used, False)
    if not config.PEXELS_API_KEY:
        raise RuntimeError("ยังไม่ได้ตั้ง PIXABAY_API_KEY (หรือ PEXELS_API_KEY)")
    for orientation in ("portrait", None):
        params = {"query": keywords, "per_page": 15}
        if orientation:
            params["orientation"] = orientation
        r = requests.get(API, params=params, timeout=30,
                         headers={"Authorization": config.PEXELS_API_KEY})
        r.raise_for_status()
        vids = [v for v in r.json().get("videos", [])
                if v["id"] not in used and v.get("duration", 0) >= min_sec + 1.2]
        random.shuffle(vids)
        for v in vids:
            link = _best_file(v)
            if link:
                used.add(v["id"])
                return link
    return None


def download(url: str, out: Path) -> Path:
    """ดาวน์โหลดพร้อมลองใหม่เมื่อโดนจำกัดความถี่ (429) หรือเน็ตสะดุด"""
    for attempt in range(5):
        try:
            with requests.get(url, stream=True, timeout=(15, 120),
                              headers={"User-Agent": "Mozilla/5.0 ai-reels-bot"}) as r:
                if r.status_code in (429, 503):
                    wait = int(r.headers.get("Retry-After", 0) or 0) or 6 * (attempt + 1)
                    print(f"[footage] โดนจำกัดความถี่ รอ {wait} วินาที", flush=True)
                    time.sleep(min(wait, 40))
                    continue
                r.raise_for_status()
                with open(out, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            time.sleep(0.8)  # สุภาพกับ CDN
            return out
        except requests.RequestException as e:
            print(f"[footage] ดาวน์โหลดสะดุด ({type(e).__name__}) ลองใหม่", flush=True)
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"ดาวน์โหลดไม่สำเร็จ: {url[:80]}")


def get_clip(keywords: str, min_sec: float, out: Path, used: set) -> Path:
    queries = [keywords, keywords.split()[0], "nature landscape", "abstract background"]
    last = None
    for q in queries:
        for _ in range(2):
            url = search(q, min_sec, used)
            if not url:
                break
            try:
                return download(url, out)
            except Exception as e:  # ไฟล์นี้มีปัญหา -> ลองคลิปถัดไป
                last = e
    raise RuntimeError(f"หาฟุตเทจไม่เจอ: {keywords} ({last})")
