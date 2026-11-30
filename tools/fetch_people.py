"""วิดีโอคนจริงสำหรับหน้า Studio (Pixabay ฟรี ใช้เชิงพาณิชย์ได้) -> docs/people/*.mp4 (+ภาพปก) ไฟล์เล็ก วนลูป"""
import json, os, subprocess, sys
from pathlib import Path
import requests

KEY = os.environ["PIXABAY_API_KEY"]
OUT = Path("docs/people"); OUT.mkdir(parents=True, exist_ok=True)
# ตำแหน่ง: (ไฟล์, คำค้นหลายแบบ)  เลือกคลิปแรกที่ผ่านเงื่อนไข
ROLES = [
 ("s0", ["woman looking at smartphone", "woman scrolling phone"]),
 ("s1", ["man reading book", "man researching laptop"]),
 ("s2", ["woman typing laptop", "woman working laptop"]),
 ("s3", ["man writing notebook", "man taking notes"]),
 ("s4", ["man microphone podcast", "man speaking microphone"]),
 ("s5", ["woman designer computer", "woman working computer office"]),
 ("s6", ["man video editing", "man working computer"]),
 ("s7", ["woman smartphone smiling", "woman happy phone"]),
 ("i0", ["coworkers coffee break", "colleagues talking office"]),
 ("i1", ["friends laughing office", "team meeting office laughing"]),
 ("i2", ["woman drinking coffee", "man drinking coffee"]),
]
picked = {}
used = set()
for key, queries in ROLES:
    for q in queries:
        r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
            "key": KEY, "q": q, "per_page": 30, "safesearch": "true", "video_type": "film", "order": "popular"})
        hits = [h for h in r.json().get("hits", []) if h["id"] not in used and 6 <= h.get("duration", 0) <= 40
                and not any(t in h.get("tags", "") for t in ("animation", "3d", "cartoon"))]
        if hits:
            h = hits[0]
            used.add(h["id"])
            v = h["videos"].get("small") or h["videos"]["medium"]
            raw = OUT / f"{key}.raw.mp4"
            raw.write_bytes(requests.get(v["url"], timeout=120).content)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "0.5", "-i", str(raw), "-t", "8", "-an",
                            "-vf", "scale=640:-2,fps=24", "-c:v", "libx264", "-crf", "30", "-preset", "slow",
                            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / f"{key}.mp4")], check=True)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "2", "-i", str(OUT / f"{key}.mp4"), "-frames:v", "1",
                            "-vf", "scale=320:-2", "-q:v", "5", str(OUT / f"{key}.jpg")], check=True)
            raw.unlink()
            picked[key] = {"id": h["id"], "tags": h["tags"], "user": h.get("user"), "page": h.get("pageURL")}
            print(key, q, "->", h["tags"], h.get("pageURL"), flush=True)
            break
    else:
        print(key, "ไม่พบ", flush=True)
(OUT / "credits.json").write_text(json.dumps(picked, ensure_ascii=False, indent=1))
