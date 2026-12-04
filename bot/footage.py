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


STOP = {"a", "an", "the", "of", "and", "in", "on", "with", "at", "to", "for", "background", "video",
        "close", "up", "closeup", "slow", "motion", "beautiful", "cute", "big", "small", "young", "old"}


def _words(keywords: str) -> list[str]:
    return [w.lower().rstrip("s") for w in keywords.replace("-", " ").replace(",", " ").split()
            if w.lower() not in STOP and len(w) > 1]


def _relevant(tags: str, keywords: str, strict: bool = True) -> bool:
    """ภาพต้องตรงเนื้อหา: แท็กต้องมี 'ตัวหลัก' (คำนามแรก) และถ้า strict ต้องมีคำอื่นด้วย"""
    words = _words(keywords)
    if not words:
        return True
    tags = tags.lower()
    if words[0] not in tags:  # ตัวหลัก เช่น cat, cheetah ต้องอยู่ในภาพ
        return False
    if not strict or len(words) == 1:
        return True
    return sum(w in tags for w in words[1:]) >= 1


def candidates_pixabay(keywords: str, min_sec: float, used: set, strict: bool = True, k: int = 6) -> list[dict]:
    """คลิปที่เข้าเกณฑ์ (ยาวพอ แท็กตรง ความละเอียดดี) พร้อมภาพตัวอย่าง เรียงตามความเหมาะสม"""
    r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
        "key": config.PIXABAY_API_KEY, "q": keywords[:100], "per_page": 40,
        "safesearch": "true", "video_type": "film", "order": "popular"})
    r.raise_for_status()
    need = min_sec + 1.2 if strict else min(min_sec, 4)  # ยาวพอโดยไม่ต้องวนซ้ำ = ไม่มีภาพกระตุก/สะดุด
    hits = [h for h in r.json().get("hits", []) if f"pb{h['id']}" not in used
            and h.get("duration", 0) >= need and _relevant(h.get("tags", ""), keywords, strict)][:12]

    def best(h):
        v = h.get("videos", {})
        for size in ("large", "medium"):
            f = v.get(size) or {}
            if f.get("url") and f.get("height", 0) >= 720:
                return f
        return None

    out = []
    for h in hits:
        f = best(h)
        if f:
            out.append({"id": f"pb{h['id']}", "url": f["url"], "thumb": f.get("thumbnail") or
                        (h.get("videos", {}).get("small") or {}).get("thumbnail", ""),
                        "tags": h.get("tags", ""), "vertical": f.get("height", 0) > f.get("width", 0)})
    out.sort(key=lambda c: c["vertical"], reverse=True)  # แนวตั้งมาก่อน (คงลำดับความนิยมในกลุ่ม)
    return out[:k]


# ตัวการ์ตูน/แบรนด์ที่มีลิขสิทธิ์ ห้ามใช้เด็ดขาด (กันโดนลบคลิป/ลดการมองเห็น)
_IP_TAGS = ("minion", "disney", "mickey", "pokemon", "pikachu", "mario", "marvel", "spiderman", "batman", "superman",
            "frozen", "elsa", "simpson", "spongebob", "hello kitty", "doraemon", "naruto", "anime character", "shrek",
            "barbie", "lego", "star wars", "harry potter", "logo", "brand", "trademark")


def candidates_art(keywords: str, min_sec: float, used: set, strict: bool = True, k: int = 6) -> list[dict]:
    """ภาพวาดการ์ตูน/เวกเตอร์จาก Pixabay (ฟรี ใช้เชิงพาณิชย์ได้) สำหรับคลิปแนวแอนิเมชัน"""
    hits = []
    for kind in ("illustration", "vector"):
        r = requests.get("https://pixabay.com/api/", timeout=30, params={
            "key": config.PIXABAY_API_KEY, "q": keywords[:100], "per_page": 30, "image_type": kind,
            "safesearch": "true", "order": "popular"})
        r.raise_for_status()
        hits += r.json().get("hits", [])
    seen, out = set(), []
    for h in hits:
        cid = f"pi{h['id']}"
        if cid in used or cid in seen or not _relevant(h.get("tags", ""), keywords, strict):
            continue
        if any(t in h.get("tags", "").lower() for t in _IP_TAGS):
            continue
        if min(h.get("imageWidth", 0), h.get("imageHeight", 0)) < 900:
            continue
        seen.add(cid)
        web = h.get("webformatURL", "")
        out.append({"id": cid, "url": h.get("largeImageURL") or web, "thumb": web.replace("_640.", "_340."),
                    "tags": h.get("tags", ""), "vertical": h.get("imageHeight", 0) >= h.get("imageWidth", 0)})
    out.sort(key=lambda c: c["vertical"], reverse=True)
    return out[:k]


def candidates_pexels(keywords: str, min_sec: float, used: set, strict: bool = True, k: int = 6) -> list[dict]:
    """วิดีโอถ่ายจริงจาก Pexels (ฟรี ใช้เชิงพาณิชย์ได้) · คลังภาพไลฟ์สไตล์/ร้านค้า/คนจริงดีกว่า Pixabay
    แท็ก = ชื่อคลิปจากลิงก์ ใช้ให้ AI ดูภาพตัวอย่างตัดสินอีกชั้น"""
    if not config.PEXELS_API_KEY:
        return []
    out = []
    for orientation in ("portrait", None):
        params = {"query": keywords[:100], "per_page": 20, "size": "medium"}
        if orientation:
            params["orientation"] = orientation
        try:
            r = requests.get(API, params=params, timeout=30, headers={"Authorization": config.PEXELS_API_KEY})
            r.raise_for_status()
        except requests.RequestException:
            break
        need = min_sec + 1.2 if strict else min(min_sec, 4)
        for v in r.json().get("videos", []):
            cid = f"px{v['id']}"
            if cid in used or any(c["id"] == cid for c in out) or v.get("duration", 0) < need:
                continue
            link = _best_file(v)
            if not link or not v.get("image"):
                continue
            slug = v.get("url", "").rstrip("/").rsplit("/", 1)[-1]
            out.append({"id": cid, "url": link, "thumb": v["image"], "tags": " ".join(slug.split("-")[:-1]) or keywords,
                        "vertical": v.get("height", 0) >= v.get("width", 0)})
        if len(out) >= k:
            break
    out.sort(key=lambda c: c["vertical"], reverse=True)
    return out[:k]


def candidates_real(keywords: str, min_sec: float, used: set, strict: bool = True, k: int = 6) -> list[dict]:
    """วิดีโอจริง: Pexels ก่อน (ภาพคน/ร้าน/สินค้าดีกว่า) แล้วเสริมด้วย Pixabay"""
    a = candidates_pexels(keywords, min_sec, used, strict, k)
    b = candidates_pixabay(keywords, min_sec, used, strict, k) if config.PIXABAY_API_KEY and len(a) < k else []
    return (a + b)[:k]


def search_pixabay(keywords: str, min_sec: float, used: set, strict: bool = True) -> str | None:
    c = candidates_pixabay(keywords, min_sec, used, strict, k=4)
    if not c:
        return None
    pick = random.choice(c[:3])
    used.add(pick["id"])
    return pick["url"]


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
    for attempt in range(3):
        try:
            with requests.get(url, stream=True, timeout=(15, 120),
                              headers={"User-Agent": "Mozilla/5.0 ai-reels-bot"}) as r:
                if r.status_code in (429, 503):  # รอสั้นๆ ถ้ายังไม่ได้ ให้ไปใช้ภาพสำรองแทน (เดิมรอได้ถึง 90 วินาที)
                    wait = min(int(r.headers.get("Retry-After", 0) or 0) or 3 * (attempt + 1), 8)
                    print(f"[footage] โดนจำกัดความถี่ รอ {wait} วินาที", flush=True)
                    time.sleep(wait)
                    continue
                r.raise_for_status()
                with open(out, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            time.sleep(0.8)  # สุภาพกับ CDN
            return out
        except requests.RequestException as e:
            print(f"[footage] ดาวน์โหลดสะดุด ({type(e).__name__}) ลองใหม่", flush=True)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"ดาวน์โหลดไม่สำเร็จ: {url[:80]}")


_VCACHE: dict = {}  # (ประโยค, คำค้น) -> ภาพที่ AI จัดอันดับไว้แล้วแต่ยังไม่ได้ใช้


class NoMatch(RuntimeError):
    """คลิปร้านลูกค้า: AI ดูแล้วไม่มีภาพไหนตรงกับสินค้า/ร้าน -> ให้ pipeline ใช้รูปสินค้าลูกค้าหรือการ์ดสินค้าแทน"""


def get_clip(keywords: str, min_sec: float, out: Path, used: set, alts: list[str] = (),
             theme: list[str] = (), context: str = "", log=print, art: bool = False) -> Path:
    cand_fn = candidates_art if art else candidates_real
    # คำค้นหลัก -> คำค้นอื่นของฉากเดียวกัน -> ธีมภาพของทั้งคลิป -> ตัวหลักคำเดียว (ไม่สุ่มภาพนอกเรื่อง)
    words = keywords.split()
    import os
    client = bool(os.getenv("BRIEF", "").strip())
    if client:  # คลิปร้านลูกค้า: ไม่ใช้คำธีมกว้างๆ (เช่น nature) ที่พาไปเจอภาพป่า/สัตว์ ไม่เกี่ยวกับร้าน
        theme = ()
    queries = [keywords, *[a for a in alts if a != keywords], *theme]
    if len(words) > 1:
        queries += [" ".join(words[:2]), words[0]]
    queries += [t.split()[0] for t in theme if t.split()]
    queries = list(dict.fromkeys(q for q in queries if q.strip()))

    vision = bool((config.PIXABAY_API_KEY or config.PEXELS_API_KEY) and config.GEMINI_API_KEY and context)
    fallback, last, rejected = None, None, False
    for qi, q in enumerate(queries):
        if config.PIXABAY_API_KEY or (not art and config.PEXELS_API_KEY):
            cands = cand_fn(q, min_sec, used, True) or cand_fn(q, min_sec, used, False)
            if not cands:
                continue
            fallback = fallback or cands[0]
            pick = cands[0]
            key = (context, q)
            cached = [c for c in _VCACHE.get(key, []) if c["id"] not in used]
            if cached:  # AI เคยดูภาพชุดนี้แล้ว -> ใช้อันดับถัดไปได้เลย ไม่ต้องถาม AI ซ้ำ
                pick = cached[0]
                _VCACHE[key] = cached[1:]
                log(f"   👁️ ใช้ภาพที่ AI จัดอันดับไว้แล้ว ({pick['tags'][:40]})")
            elif vision and key not in _VCACHE:
                from . import llm_gemini
                good = llm_gemini.pick_image(context, q, [c["thumb"] for c in cands])
                if good is None:  # ใช้ AI ดูภาพไม่ได้ (โควตา) -> ใช้ตัวที่ดีที่สุดตามแท็ก
                    if client:  # คลิปลูกค้า: ภาพที่ AI ไม่ได้ตรวจ ห้ามใช้ -> ใช้รูปสินค้า/การ์ดสินค้าแทน
                        raise NoMatch("AI ตรวจภาพไม่ได้ (โควตา)")
                    vision = False
                elif not good:
                    _VCACHE[key] = []
                    rejected = True
                    log(f"   👁️ AI ดูภาพแล้วไม่ตรงกับ '{q}' -> ค้นใหม่")
                    if qi < 3 or client:  # คลิปลูกค้า: ไม่ใช้ภาพที่ AI บอกว่าไม่ตรงเด็ดขาด
                        continue
                else:
                    pick = cands[good[0]]
                    _VCACHE[key] = [cands[i] for i in good[1:]]
                    log(f"   👁️ AI เลือกภาพที่ {good[0] + 1}/{len(cands)} ({pick['tags'][:40]}) · สำรองอีก {len(good) - 1}")
            elif key in _VCACHE and (qi < 3 or client):
                continue  # ภาพชุดนี้ AI ดูแล้วว่าไม่ตรง / ใช้หมดแล้ว -> ลองคำค้นถัดไป
            elif client:
                raise NoMatch("ตรวจภาพด้วย AI ไม่ได้")
            used.add(pick["id"])
            try:
                return download(pick["url"], out)
            except Exception as e:
                last = e
                continue
        else:
            url = search(q, min_sec, used)
            if url:
                try:
                    return download(url, out)
                except Exception as e:
                    last = e
    if client:  # คลิปลูกค้า: ใช้เฉพาะภาพที่ AI ตรวจแล้วว่าตรงร้าน ไม่มี = ใช้รูปสินค้า/การ์ดสินค้าแทน (ไม่ยัดภาพมั่ว)
        raise NoMatch(f"ไม่มีภาพที่ตรงกับร้าน: {keywords}")
    if fallback:
        used.add(fallback["id"])
        return download(fallback["url"], out)
    raise RuntimeError(f"หาฟุตเทจไม่เจอ: {keywords} ({last})")
