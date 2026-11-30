"""วิดีโอคนจริงสำหรับหน้า Studio (Pixabay ฟรี ใช้เชิงพาณิชย์ได้) -> docs/people/*.mp4 (+ภาพปก) ไฟล์เล็ก วนลูป"""
import json, os, subprocess, sys
from pathlib import Path
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import llm_gemini  # noqa: E402

KEY = os.environ["PIXABAY_API_KEY"]
OUT = Path("docs/people"); OUT.mkdir(parents=True, exist_ok=True)
# ตำแหน่ง: (ไฟล์, คำค้นหลายแบบ)  เลือกคลิปแรกที่ผ่านเงื่อนไข
ROLES = [
 ("s0", "ผู้หญิงกำลังดูโทรศัพท์ เห็นหน้าชัด", ["woman smartphone face", "young woman phone smiling", "woman looking at phone"]),
 ("s1", "ผู้ชายกำลังอ่านหนังสือ/ค้นข้อมูล เห็นหน้าชัด", ["man reading book", "man researching laptop", "student man library"]),
 ("s2", "ผู้หญิงพิมพ์งานบนแล็ปท็อป เห็นหน้าชัด", ["woman working laptop smiling", "businesswoman laptop", "woman typing laptop face"]),
 ("s3", "ผู้ชายตรวจเอกสาร/เขียนโน้ต เห็นหน้าชัด", ["man writing notes office", "businessman reading documents", "man thinking office"]),
 ("s4", "คนพูด/ร้องใส่ไมโครโฟน ใส่หูฟัง เห็นหน้าชัด", ["woman podcast microphone", "woman headphones microphone", "woman recording studio", "singer microphone studio", "woman singing microphone"]),
 ("s5", "ผู้หญิงทำงานหน้าคอมพิวเตอร์/ออกแบบ เห็นหน้าชัด", ["woman office computer", "woman working desk computer", "businesswoman computer", "woman designer"]),
 ("s6", "ผู้ชายตัดต่อวิดีโอหน้าคอมพิวเตอร์ เห็นหน้าชัด", ["man video editing computer", "man working computer office", "editor man monitor"]),
 ("s7", "ผู้หญิงยิ้มดีใจดูโทรศัพท์ เห็นหน้าชัด", ["woman happy smartphone", "woman celebrating phone", "excited woman phone"]),
 ("i0", "คนหลายคน ชายและหญิง คุยกันพักดื่มกาแฟ เห็นหน้า", ["friends talking coffee", "colleagues talking office", "people talking cafe", "friends cafe conversation"]),
 ("i1", "ทีมงานหัวเราะคุยกันในออฟฟิศ เห็นหน้า", ["colleagues laughing", "business team meeting", "team office happy", "friends laughing"]),
 ("i2", "คนดื่มกาแฟผ่อนคลาย เห็นหน้า", ["woman drinking coffee", "man drinking coffee cafe", "relaxing coffee"]),
]
ONLY = [k for k in os.getenv("ONLY", "").split(",") if k]
picked = json.loads((OUT / "credits.json").read_text()) if (OUT / "credits.json").exists() else {}
used = set()
for key, want, queries in ROLES:
    if ONLY and key not in ONLY:
        continue
    for q in queries:
        r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
            "key": KEY, "q": q, "per_page": 30, "safesearch": "true", "video_type": "film", "order": "popular"})
        hits = [h for h in r.json().get("hits", []) if h["id"] not in used and 6 <= h.get("duration", 0) <= 40
                and not any(t in h.get("tags", "") for t in ("animation", "3d", "cartoon"))]
        hits = hits[:6]
        if hits:
            good = llm_gemini.pick_image(want + " (ต้องเป็นคนจริง เห็นใบหน้าชัดเจน ไม่ใช่แค่มือหรือสิ่งของ)", q,
                                         [x["videos"]["tiny"]["thumbnail"] for x in hits])
            if not good:  # [] = ไม่มีคลิปที่เห็นหน้าคน, None = AI ดูภาพไม่ได้ -> ไม่เดาเอง ค้นคำถัดไป
                print(key, q, "ไม่มีคลิปที่เห็นหน้าคน/AI ดูไม่ได้ -> ค้นคำถัดไป", good, flush=True)
                continue
            h = hits[good[0]]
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
