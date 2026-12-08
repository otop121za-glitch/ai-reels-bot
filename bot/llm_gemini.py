"""Google Gemini (ใช้ฟรี) สำหรับ AI agent: function calling + ค้นข้อมูลด้วย Google Search"""
import json
import os
import re
import time
import requests
from . import config

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# ลองตามลำดับ ถ้ารุ่นไหนไม่มี/หมดโควตา จะข้ามไปรุ่นถัดไป
# แต่ละรุ่นมีโควตาฟรีแยกกัน (~20 ครั้ง/วัน) -> เรียงจากเก่งสุด แล้วสลับไปรุ่นถัดไปเมื่อเต็ม
MODELS = list(dict.fromkeys(m for m in [config.GEMINI_MODEL, "gemini-3.5-flash", "gemini-flash-latest",
                                       "gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-flash-lite-latest",
                                       "gemini-3.1-flash-lite", "gemini-3.1-flash-lite-preview"] if m))


def _schema(s: dict) -> dict:
    """แปลง JSON schema แบบ Claude -> แบบ Gemini"""
    out = {"type": s.get("type", "string").upper()}
    if "description" in s:
        out["description"] = s["description"]
    if "enum" in s:
        out["enum"] = s["enum"]
    if "properties" in s:
        out["properties"] = {k: _schema(v) for k, v in s["properties"].items()}
        if s.get("required"):
            out["required"] = s["required"]
    if "items" in s:
        out["items"] = _schema(s["items"])
    return out


USAGE: dict = {}  # model -> [ครั้ง, input tokens, output+thinking tokens]
DAYFULL: set = set()  # รุ่นที่โควตารายวันหมดในรอบนี้
CLIPS = [0]  # จำนวนคลิปที่ทำเสร็จในรอบนี้


def _ledger():
    """บันทึกโควตาที่ใช้ของรอบนี้ -> docs/quota/<วันที่ตามเวลาแปซิฟิก>/ (หลังร้านใช้คำนวณ "วันนี้ทำได้อีกกี่คลิป")
    แยกไฟล์ต่อรอบ จะได้ไม่ชนกันตอนหลายงานรันพร้อมกัน · ไม่มีข้อมูลลับ"""
    if not USAGE and not DAYFULL:
        return
    try:
        import time as _t
        from datetime import datetime
        from pathlib import Path
        from zoneinfo import ZoneInfo
        day = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")
        d = Path(__file__).resolve().parents[1] / "docs" / "quota" / day
        d.mkdir(parents=True, exist_ok=True)
        rec = {"t": int(_t.time()), "use": {k: v[0] for k, v in USAGE.items()}, "full": sorted(DAYFULL),
               "clips": CLIPS[0], "k": __import__("hashlib").sha256(config.GEMINI_API_KEY.encode()).hexdigest()[:6], "src": "client" if os.getenv("CLIENT_ORDER") else os.getenv("PAGE_KEY", "")}
        (d / f"{rec['t']}-{os.getpid()}.json").write_text(json.dumps(rec), "utf-8")
    except Exception as e:
        print(f"[quota] บันทึกไม่ได้: {e}", flush=True)


import atexit as _atexit  # noqa: E402
_atexit.register(_ledger)


def _count(model: str, data: dict):
    u = data.get("usageMetadata") or {}
    m = USAGE.setdefault(model, [0, 0, 0])
    m[0] += 1
    m[1] += u.get("promptTokenCount", 0)
    m[2] += u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)


def usage_report() -> str:
    """สรุปการใช้ AI ของรอบนี้ (ไว้คำนวณค่าใช้จ่ายถ้าเปิดแบบจ่ายเงิน)"""
    if not USAGE:
        return ""
    n = sum(v[0] for v in USAGE.values())
    i = sum(v[1] for v in USAGE.values())
    o = sum(v[2] for v in USAGE.values())
    parts = ", ".join(f"{k} {v[0]}" + (f" (เต็ม {v.count('429')})" if "429" in v else "") for k, v in USAGE.items())
    return f"💰 ใช้ AI {n} ครั้ง ({parts}) · input {i:,} · output {o:,} tokens"


def _post(body: dict, state: dict, fast: bool = False) -> dict:
    last = None
    models = MODELS[state.get("mi", 0):]
    for model in (models[:2] if fast else models):
        for attempt in range(1 if fast else 4):
            try:
                r = requests.post(API.format(model=model), json=body, timeout=(15, 100),
                                  headers={"x-goog-api-key": config.GEMINI_API_KEY})
            except requests.RequestException as e:  # หมดเวลา/เน็ตสะดุด -> ลองใหม่/รุ่นถัดไป
                last = f"{model}: {type(e).__name__}"
                print(f"[gemini] {last}", flush=True)
                if attempt >= 1:
                    break
                continue
            if r.status_code == 200:
                state["model"] = model
                data = r.json()
                _count(model, data)
                return data
            last = f"{model}: HTTP {r.status_code} {r.text[:300]}"
            if r.status_code == 429:
                USAGE.setdefault(model, [0, 0, 0]).append("429")
                # โควตารายวัน/รายนาทีเต็ม: ลองซ้ำรุ่นเดิมก็ไม่ผ่าน -> เปลี่ยนรุ่นทันที (เดิมรอ ~80 วินาทีต่อรุ่น)
                m = re.search(r'"retryDelay":\s*"(\d+)', r.text)
                if m and int(m.group(1)) <= 8 and attempt == 0:
                    time.sleep(int(m.group(1)) + 1)
                    continue
                if "PerDay" in r.text:
                    DAYFULL.add(model)
                else:  # เต็มแค่รายนาที: ข้ามรุ่นเฉพาะครั้งนี้ ไม่ลดรุ่นถาวร
                    last = f"{model}: 429 per-minute"
                    print(f"[gemini] {last} -> ใช้รุ่นถัดไปชั่วคราว", flush=True)
                    model = None
                break
            if r.status_code in (500, 503):  # เซิร์ฟเวอร์ยุ่งชั่วคราว: ลองซ้ำครั้งเดียวแล้วเปลี่ยนรุ่น
                if attempt == 0:
                    time.sleep(3)
                    continue
                break
            break  # 404/400 -> ลองรุ่นถัดไป
        if model is None:
            continue
        state["mi"] = MODELS.index(model) + 1
        print(f"[gemini] เปลี่ยนรุ่น: {last}", flush=True)
    raise RuntimeError(f"Gemini ใช้ไม่ได้: {last}")


def wikipedia(query: str) -> dict:
    """แหล่งข้อมูลสำรอง ฟรี ไม่มีโควตา: Wikipedia ภาษาไทย แล้วค่อยภาษาอังกฤษ"""
    ua = {"User-Agent": "ai-reels-bot/1.0 (https://github.com/otop121za-glitch; educational shorts)"}

    def get(api, params):
        for attempt in range(3):
            try:
                r = requests.get(api, headers=ua, timeout=20, params=params)
                if r.status_code == 200 and r.text.strip().startswith("{"):
                    return r.json()
            except requests.RequestException:
                pass
            time.sleep(2 * (attempt + 1))
        return {}

    for lang in ("th", "en"):
        api = f"https://{lang}.wikipedia.org/w/api.php"
        hits = get(api, {"action": "query", "list": "search", "srsearch": query, "srlimit": 3,
                         "format": "json"}).get("query", {}).get("search", [])
        if not hits:
            continue
        titles = "|".join(h["title"] for h in hits[:2])
        pages = get(api, {"action": "query", "prop": "extracts", "explaintext": 1, "exchars": 2500,
                          "titles": titles, "format": "json"}).get("query", {}).get("pages", {}).values()
        facts = "\n\n".join(f"[{p['title']}]\n{p.get('extract', '')}" for p in pages if p.get("extract"))
        if facts.strip():
            return {"facts": facts[:5000], "sources": [
                f"https://{lang}.wikipedia.org/wiki/{p['title'].replace(' ', '_')}" for p in pages]}
    return {}


_GOOGLE = {"ok": config.GOOGLE_SEARCH}  # แบบฟรีมักโดนจำกัด -> ปิดไว้ ใช้ Wikipedia (ประหยัดเวลา)


def research(query: str) -> dict:
    """ค้นข้อมูลด้วย Google Search ผ่าน Gemini -> สำรองด้วย Wikipedia"""
    if _GOOGLE["ok"]:
        try:
            return _google(query)
        except Exception as e:
            _GOOGLE["ok"] = False  # โควตาหมด: รอบนี้ใช้ Wikipedia ไปเลย ไม่ต้องเสียเวลาลองซ้ำ
            print(f"[research] Google Search ใช้ไม่ได้ ({str(e)[:80]}) -> ใช้ Wikipedia", flush=True)
    w = wikipedia(query)
    if not w:
        raise RuntimeError("ค้นไม่เจอทั้ง Google และ Wikipedia — ลองคำค้นที่สั้นลง/กว้างขึ้น หรือเปลี่ยนหัวข้อ")
    return w


def _google(query: str) -> dict:
    body = {"contents": [{"role": "user", "parts": [{"text":
            f"ค้นข้อมูลล่าสุดที่ถูกต้องเกี่ยวกับ: {query}\nสรุปข้อเท็จจริงสำคัญเป็นข้อๆ ภาษาไทย พร้อมตัวเลขที่ยืนยันได้"}]}],
            "tools": [{"google_search": {}}]}
    data = _post(body, {}, fast=True)
    cand = data["candidates"][0]
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
    chunks = cand.get("groundingMetadata", {}).get("groundingChunks", [])
    sources = [c["web"].get("title", "") + " " + c["web"].get("uri", "") for c in chunks if "web" in c][:6]
    return {"facts": text[:4000], "sources": sources}


def loop(system: str, tools: list[dict], task: str, tool_fn, log, max_turns: int) -> str | None:
    decls = [{"name": t["name"], "description": t["description"], "parameters": _schema(t["input_schema"])}
             for t in tools if "input_schema" in t]
    decls.append({"name": "web_search", "description": "ค้นข้อมูลจริงบน Google เพื่อเช็กข้อเท็จจริง",
                  "parameters": {"type": "OBJECT", "required": ["query"],
                                 "properties": {"query": {"type": "STRING"}}}})
    contents = [{"role": "user", "parts": [{"text": task}]}]
    state: dict = {}
    for _ in range(max_turns):
        data = _post({"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                      "tools": [{"functionDeclarations": decls}],
                      "generationConfig": {"temperature": 0.8, "maxOutputTokens": 8192}}, state)
        if "model" in state and not state.get("announced"):
            log(f"🧠 ใช้ Gemini รุ่น {state['model']} (ฟรี)")
            state["announced"] = True
        cand = (data.get("candidates") or [{}])[0]
        parts = cand.get("content", {}).get("parts", [])
        if not parts:
            contents.append({"role": "user", "parts": [{"text": "ทำขั้นต่อไป หรือเรียก finish ถ้าเสร็จแล้ว"}]})
            continue
        contents.append({"role": "model", "parts": parts})  # เก็บทั้งหมด (รวม thoughtSignature)
        responses, done = [], None
        for p in parts:
            if p.get("text", "").strip() and not p.get("thought"):
                log(f"💭 {p['text'].strip()}")
            fc = p.get("functionCall")
            if not fc:
                continue
            name, args = fc["name"], fc.get("args", {}) or {}
            if name == "finish":
                done = args.get("summary", "")
                responses.append({"functionResponse": {"name": name, "response": {"result": "ok"}}})
                continue
            if name == "web_search":
                log(f"🔎 ค้นเว็บ: {args.get('query', '')}")
            else:
                log(f"🛠️ ใช้เครื่องมือ: {name}")
            try:
                out = tool_fn("web_search", args) if name == "web_search" else tool_fn(name, args)
                resp = {"result": json.loads(json.dumps(out, ensure_ascii=False, default=str))}
            except Exception as e:
                log(f"⚠️ {name} ผิดพลาด: {e}")
                resp = {"error": str(e)[:1000]}
            responses.append({"functionResponse": {"name": name, "response": resp}})
        if done is not None:
            return done
        if responses:
            contents.append({"role": "user", "parts": responses})
        else:
            contents.append({"role": "user", "parts": [{"text": "ทำขั้นต่อไปด้วยการเรียกเครื่องมือ หรือ finish ถ้าเสร็จแล้ว"}]})
    return None


VISION_MODELS = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.1-flash-lite",
                 "gemini-3.1-flash-lite-preview"]
_VISION = {"ok": True, "n": 0}
VISION_MAX = int(os.getenv("VISION_MAX", "0") or 0)  # จำกัดครั้งที่ให้ AI ดูภาพต่อคลิป (0 = ไม่จำกัด) ประหยัดโควตาฟรี


def pick_image(sentence: str, keywords: str, thumbs: list[str]) -> list[int] | None:
    """ให้ AI ดูภาพตัวอย่างครั้งเดียว แล้วจัดอันดับทุกภาพที่ใช้ได้ (ใช้ซ้ำกับช็อตถัดไปของฉากเดียวกัน = ประหยัดโควตา)
    คืน [index เรียงจากดีสุด], [] = ไม่มีภาพไหนเหมาะ, None = ใช้งานไม่ได้ (โควตา/ผิดพลาด)"""
    if not _VISION["ok"] or not thumbs or (VISION_MAX and _VISION["n"] >= VISION_MAX):
        return None  # เกินโควตาที่ตั้ง -> ใช้ภาพที่แท็กตรงที่สุดแทน
    _VISION["n"] += 1
    import base64
    parts = [{"text": f"ประโยคที่พากย์ในฉากนี้: \"{sentence}\"\nคำค้นภาพ: {keywords}\n"
                      f"ภาพตัวอย่างจากคลิปวิดีโอ {len(thumbs)} ภาพ (หมายเลข 0-{len(thumbs) - 1}) ด้านล่าง\n"
                      "เลือกภาพที่สื่อความหมายของประโยคได้ตรงที่สุด สวยและดูเป็นมืออาชีพ "
                      "ห้ามเลือกภาพที่มีตัวหนังสือ/ป้าย/โลโก้ใหญ่ สัญลักษณ์ศาสนาที่ไม่เกี่ยวข้อง "
                      "หรือมุมกล้องล่อแหลม/โฟกัสสัดส่วนร่างกาย (ต้องเหมาะกับเพจความรู้ทุกวัย)\n"
                      "ห้ามเลือกภาพที่มีตัวการ์ตูนหรือตัวละครที่มีลิขสิทธิ์ (เช่น มินเนียน ดิสนีย์ โปเกมอน มาริโอ) "
                      "หรือหน้าคนที่ไม่เกี่ยวกับเนื้อหา\n"
                      + (f"คลิปนี้โฆษณาร้านลูกค้า: \"{os.getenv('BRIEF', '').strip()[:160]}\" "
                         "ภาพต้องเกี่ยวกับร้านนี้: สินค้า/อาหารแบบที่ร้านขาย หรือบรรยากาศทั่วไปที่เข้ากับร้าน "
                         "(เช่น ร้านกาแฟ: คนชงกาแฟ แก้วกาแฟ โต๊ะในคาเฟ่ ลูกค้านั่งดื่ม ใช้ได้) "
                         "ห้ามเลือกอาหารหรือสินค้าชนิดอื่น (เช่น ร้านข้าวมันไก่ ห้ามภาพข้าวหมก ผัดไทย ไก่ทอด) "
                         "ห้ามภาพธรรมชาติ/สัตว์/วิวที่ไม่เกี่ยวกับร้าน ถ้าไม่มีภาพที่เข้ากับร้านเลย ให้ตอบว่าไม่มีภาพที่ใช้ได้\n" if os.getenv("BRIEF", "").strip() else "")
                      + ("คลิปนี้เป็นเรื่องผี/ตำนานลี้ลับ: ภาพต้องมืด ลึกลับ บรรยากาศกลางคืน/หมอก/แสงจันทร์/บ้านเก่า/ป่า "
                         "ห้ามภาพสดใส การ์ตูนน่ารัก อาหาร ผลไม้ คนยิ้ม ห้ามเลือด ศพ อาวุธ หรือภาพสยองจริง\n" if config.horror() else "")
                      + 'ตอบ JSON: {"good": [หมายเลขภาพที่ใช้ได้ทั้งหมด เรียงจากตรงที่สุด]} '
                      '(ใส่เฉพาะภาพที่เกี่ยวข้องจริง ถ้าไม่มีเลยตอบ {"good": []})'}]
    ok = 0
    for i, url in enumerate(thumbs):
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and r.content:
                parts += [{"text": f"ภาพ {i}:"},
                          {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(r.content).decode()}}]
                ok += 1
        except requests.RequestException:
            pass
    if ok == 0:
        return None
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": 200}}
    for model in VISION_MODELS:
        try:
            r = requests.post(API.format(model=model), json=body, timeout=(10, 40),
                              headers={"x-goog-api-key": config.GEMINI_API_KEY})
        except requests.RequestException:
            continue
        if r.status_code != 200:
            if r.status_code == 429 and "PerDay" in r.text:
                DAYFULL.add(model)
            continue
        try:
            _count(model, r.json())
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
            good = json.loads(txt[txt.index("{"):txt.rindex("}") + 1]).get("good", [])
            return list(dict.fromkeys(int(i) for i in good if 0 <= int(i) < len(thumbs)))
        except Exception:
            return None
    _VISION["ok"] = False  # ทุกรุ่นใช้ไม่ได้ (น่าจะโควตาหมด) รอบนี้เลิกใช้
    print("[vision] ใช้ AI ดูภาพไม่ได้ ใช้การจับคู่แท็กแทน", flush=True)
    return None


def match_photos(scenes: list[str], images: list) -> list[int] | None:
    """รูปสินค้าจริงของลูกค้า: ให้ AI ดูรูปทั้งหมดครั้งเดียว แล้วจับคู่ว่าฉากไหนควรใช้รูปไหน (ภาพตรงกับคำพูด)
    คืน [หมายเลขรูปต่อฉาก, -1 = ไม่มีรูปที่ตรง] หรือ None ถ้าใช้ไม่ได้ (ใช้โควตา 1 ครั้งต่อคลิป)"""
    if not config.GEMINI_API_KEY or not images or not scenes:
        return None
    import base64
    import io
    from PIL import Image, ImageOps
    lines = "\n".join(f"ฉาก {i}: {t}" for i, t in enumerate(scenes))
    parts = [{"text": f"บทพากย์คลิปขายของ {len(scenes)} ฉาก:\n{lines}\n\n"
                      f"รูปจริงของร้าน {len(images)} รูป (หมายเลข 0-{len(images) - 1}) ด้านล่าง\n"
                      "จับคู่ให้แต่ละฉากใช้รูปที่ตรงกับสิ่งที่พูดในฉากนั้นมากที่สุด (เช่น พูดถึงกุ้ง -> รูปที่เห็นกุ้ง, "
                      "พูดถึงราคา -> รูปป้ายราคา/เมนู, พูดถึงร้าน/ที่ตั้ง/สั่งซื้อ -> รูปหน้าร้าน) "
                      "ฉากแรกให้ใช้รูปสินค้าที่น่ากิน/น่าซื้อที่สุด ใช้รูปซ้ำได้แต่ไม่ควรติดกัน "
                      "พยายามใช้ทุกรูปอย่างน้อย 1 ครั้ง ถ้าไม่มีรูปไหนเกี่ยวเลยใส่ -1\n"
                      'ตอบ JSON: {"scenes": [หมายเลขรูปของฉาก 0, ฉาก 1, ...]}'}]
    for i, p in enumerate(images):
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
            im.thumbnail((384, 384))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=80)
            parts += [{"text": f"รูป {i}:"}, {"inline_data": {"mime_type": "image/jpeg",
                                                              "data": base64.b64encode(b.getvalue()).decode()}}]
        except Exception:
            parts += [{"text": f"รูป {i}: (เปิดไม่ได้)"}]
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": 300}}
    for model in VISION_MODELS:
        try:
            r = requests.post(API.format(model=model), json=body, timeout=(10, 60),
                              headers={"x-goog-api-key": config.GEMINI_API_KEY})
            if r.status_code != 200:
                continue
            _count(model, r.json())
            txt = "".join(x.get("text", "") for x in r.json()["candidates"][0]["content"]["parts"])
            got = json.loads(txt[txt.index("{"):txt.rindex("}") + 1]).get("scenes", [])
            out = [int(x) if isinstance(x, (int, float)) and 0 <= int(x) < len(images) else -1 for x in got]
            return (out + [-1] * len(scenes))[:len(scenes)]
        except Exception:
            continue
    return None


def probe_models():
    """เช็กว่าคีย์นี้ใช้รุ่นไหนได้บ้าง และเขียนไทยได้ไหม (ใช้โควตารุ่นละ 1 ครั้ง)"""
    r = requests.get("https://generativelanguage.googleapis.com/v1beta/models", timeout=30,
                     headers={"x-goog-api-key": config.GEMINI_API_KEY}, params={"pageSize": 200})
    names = [m["name"].split("/")[-1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    print("รุ่นที่ใช้ได้:", ", ".join(names), flush=True)
    want = [n for n in names if any(k in n for k in ("flash", "gemma-3-27b", "gemma-3n", "gemma-4"))
            and not any(k in n for k in ("image", "tts", "audio", "live", "embedding", "robotics", "computer"))]
    for n in want[:14]:
        try:
            r = requests.post(API.format(model=n), timeout=(10, 60), headers={"x-goog-api-key": config.GEMINI_API_KEY},
                              json={"contents": [{"role": "user", "parts": [{"text":
                                    "เล่าเรื่องจริงน่ารู้เกี่ยวกับปลาหมึก 1 ประโยค ภาษาไทยที่ถูกต้อง"}]}],
                                    "generationConfig": {"maxOutputTokens": 300}})
            if r.status_code == 200:
                c = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                print(f"✅ {n}: " + "".join(p.get("text", "") for p in c if not p.get("thought"))[:150].replace("\n", " "), flush=True)
            else:
                print(f"❌ {n}: HTTP {r.status_code} {r.text[:120]}", flush=True)
        except Exception as e:
            print(f"❌ {n}: {e}", flush=True)
