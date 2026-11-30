"""ตัวละครคนจริงแบบเต็มตัว (ภาพถ่าย Pixabay + ตัดพื้นหลังด้วย rembg) สำหรับห้อง 3 มิติบนหน้า Studio -> docs/people/p*.webp"""
import io, json, os, sys
from pathlib import Path
import requests
from PIL import Image
from rembg import remove, new_session
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import llm_gemini  # noqa: E402

KEY = os.environ["PIXABAY_API_KEY"]
OUT = Path("docs/people"); OUT.mkdir(parents=True, exist_ok=True)
W = ["asian woman standing full body", "young asian woman full length", "woman standing full body white background", "businesswoman full length isolated", "woman standing smiling full body", "young woman casual full body", "woman jeans standing full body"]
M = ["asian man standing full body", "young asian man full length", "man standing full body white background", "businessman full length isolated", "man standing smiling full body"]
GENDER = ["f", "m", "f", "m", "f", "f", "m", "f"]
ONLY = [k for k in os.getenv("ONLY", "").split(",") if k]
CRED = OUT / "sprites.json"
picked = json.loads(CRED.read_text()) if CRED.exists() else {}
used = {v["id"] for v in picked.values()}
users = {v.get("user") for k, v in picked.items() if k not in ONLY}
session = new_session("isnet-general-use")


def cutout(url):
    img = Image.open(io.BytesIO(requests.get(url, timeout=60).content)).convert("RGB")
    cut = remove(img, session=session, post_process_mask=True)
    a = cut.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    box = a.getbbox()
    if not box:
        return None, "empty"
    cut = cut.crop(box)
    w, h = cut.size
    if h / w < 1.7:
        return None, f"ไม่เต็มตัว h/w={h / w:.2f}"
    if box[3] < img.size[1] * .8 and box[1] > img.size[1] * .2:
        return None, "เล็กเกินไป"
    cut = cut.resize((round(w * 460 / h), 460), Image.LANCZOS)
    return cut, "ok"


for i, g in enumerate(GENDER):
    key = f"p{i}"
    if ONLY and key not in ONLY:
        continue
    if not ONLY and (OUT / f"{key}.webp").exists():
        continue
    done = False
    queries = (W if g == "f" else M)[:]
    queries = queries[i % 2:] + queries[:i % 2]
    for q in queries:
        r = requests.get("https://pixabay.com/api/", timeout=30, params={
            "key": KEY, "q": q, "per_page": 40, "safesearch": "true", "image_type": "photo", "orientation": "vertical"})
        hits = [h for h in r.json().get("hits", []) if h["id"] not in used and h.get("user") not in users
                and not any(t in h.get("tags", "") for t in ("3d", "render", "illustration", "cgi", "ai generated"))][:8]
        if not hits:
            continue
        want = ("ผู้หญิง" if g == "f" else "ผู้ชาย") + (" คนจริงคนเดียว เห็นทั้งตัวตั้งแต่หัวจรดเท้า ยืนหันหน้าเข้ากล้อง เห็นหน้าชัด"
                                                       " แต่งกายสุภาพแบบคนทำงาน ไม่ถือของใหญ่ ไม่ใช่ภาพวาด ไม่ใช่ภาพ 3D")
        good = llm_gemini.pick_image(want, q, [h["webformatURL"] for h in hits])
        if not good:
            print(key, q, "ไม่มีภาพที่ผ่าน", good, flush=True)
            continue
        for gi in good[:3]:
            h = hits[gi]
            cut, why = cutout(h["largeImageURL"])
            print(key, q, h["id"], why, flush=True)
            if cut is None:
                continue
            cut.save(OUT / f"{key}.webp", "WEBP", quality=82, method=6)
            used.add(h["id"]); users.add(h.get("user"))
            picked[key] = {"id": h["id"], "g": g, "tags": h["tags"], "user": h.get("user"), "page": h.get("pageURL")}
            done = True
            break
        if done:
            break
    if not done:
        print(key, "ไม่พบ", flush=True)
CRED.write_text(json.dumps(picked, ensure_ascii=False, indent=1))
print("ok", sorted(picked))
