"""พิสูจน์อักษรภาษาไทยก่อนทำคลิป: สะกดถูกทุกคำ + แยกข้อความ 'ซับ' กับ 'เสียงพากย์'"""
import json
import re
from . import config

PROMPT = """คุณคือบรรณาธิการและนักพิสูจน์อักษรภาษาไทยมืออาชีพ ตรวจบทคลิป Reels ด้านล่างให้ถูกต้องสมบูรณ์

สำหรับแต่ละฉาก ให้คืน 2 ฟิลด์:
1. "text" = ข้อความขึ้นซับ
   - สะกดถูกต้องตามราชบัณฑิตยสถาน ทุกคำ (ระวัง: ค่ะ/คะ, นะคะ, ครับ, น่ะ/นะ, ทำไม, อนุญาต, โอกาส, ศรีษะ→ศีรษะ, สังเกต, ปรากฏ, กะทันหัน, ผลลัพธ์, เกร็ดความรู้, อีเมล, เว็บไซต์ ฯลฯ)
   - การันต์ วรรณยุกต์ สระ ครบถ้วน ไม่มีคำตกหล่น ไวยากรณ์ลื่นไหลเป็นธรรมชาติ
   - เว้นวรรค 1 ช่องระหว่างวลีสั้นๆ ทุก 2-4 คำ (ใช้ตัดบรรทัดซับ) ห้ามเว้นวรรคกลางคำ
   - ชื่อเฉพาะภาษาอังกฤษเขียนทับศัพท์ไทยตามหลักราชบัณฑิตยสถาน (เช่น ดันนิง-ครูเกอร์)
   - ผู้พากย์เป็น{GENDER}: คำลงท้ายต้องเป็น {POLITE} เท่านั้น เปลี่ยน {WRONG} ให้ถูกเพศทั้งหมด
   - คำลงท้ายใช้ได้ไม่เกิน 3 ฉากทั้งคลิป (ตัดที่เกินออกให้ประโยคยังลื่น) ฟังเป็นผู้ประกาศมืออาชีพ ไม่ซ้ำซาก
   - ห้ามเปลี่ยนความหมาย ห้ามเพิ่มข้อมูลใหม่ ห้ามใช้อีโมจิ
2. "speak" = ข้อความให้ AI พากย์อ่านออกเสียง
   - เนื้อหาเหมือน text ทุกคำ แต่เขียนแบบภาษาไทยปกติ (ไม่เว้นวรรคกลางวลี เว้นวรรคเฉพาะระหว่างประโยค/อนุประโยค)
   - แปลงตัวเลข หน่วย สัญลักษณ์ ตัวย่อ และคำอังกฤษ เป็นคำอ่านไทย เช่น 70% → เจ็ดสิบเปอร์เซ็นต์,
     PM2.5 → พีเอ็มสองจุดห้า, ค.ศ. 1999 → คริสต์ศักราชหนึ่งพันเก้าร้อยเก้าสิบเก้า, AI → เอไอ, km → กิโลเมตร
   - ไม่มีเครื่องหมาย " ' ( ) …

ตรวจงานบรรณาธิการเพิ่ม:
- ลำดับเล่าเรื่องต้องลื่นไหล: hook -> เนื้อเรื่องตามลำดับเหตุการณ์ -> สรุป -> ชวนติดตาม/แชร์ (ฉากชวนคนดูต้องอยู่ท้ายสุด)
  ถ้าลำดับสะดุด ให้ตอบ "order" = ลำดับใหม่ของเลขฉากเดิม (เริ่มที่ 0) เช่น [0,1,2,4,3,5] ถ้าดีอยู่แล้วตอบลำดับเดิม
- ตำนาน/เรื่องเล่า/ความเชื่อ ต้องบอกให้ชัดว่าเป็นตำนาน (เช่น "ตำนานเล่าว่า") ห้ามเล่าเหมือนข้อเท็จจริง
- ตรวจข้อเท็จจริงทุกฉากเทียบกับ "ข้อมูลอ้างอิง" ด้านล่าง และต้องไม่ขัดกันเองระหว่างฉาก
  ถ้าฉากไหนผิด/ขัดแย้ง ให้แก้คำให้ถูกตามข้อมูลอ้างอิง (แก้น้อยที่สุด) และระบุใน fixes
  ระวังเป็นพิเศษ: คำเหมารวม (ทั้งหมด, ทุกคน, พร้อมกัน, เสมอ, ไม่เคย, ที่สุดในโลก) ที่ข้อมูลไม่ได้ยืนยัน
  ทฤษฎี/ข้อสันนิษฐาน ต้องใช้คำว่า "เชื่อว่า/สันนิษฐานว่า" และระบุว่าใช้กับกลุ่มไหน
  อ่านทุกฉากต่อกันแล้วเช็กว่าไม่มีฉากไหนขัดกับฉากก่อนหน้า (เช่น ฉากแรกบอกคนละยุค ฉากหลังบอกตายพร้อมกัน = ผิด)
- คำเรียกบุคคลทางศาสนาต้องถูกต้อง (เช่น นักบวชซูฟี ไม่ใช่ "พระ" ในศาสนาอิสลาม)

นอกจากนี้ตรวจ "title" (≤22 ตัวอักษร), "caption" (ไม่มีแฮชแท็ก) ให้สะกดถูก
และ "highlights" = คำสำคัญ 4-8 คำ ที่ต้องปรากฏตรงตัวใน text ของฉากใดฉากหนึ่ง

ตอบเป็น JSON เท่านั้น รูปแบบ:
{"title": "...", "caption": "...", "highlights": ["..."], "scenes": [{"text": "...", "speak": "..."}], "order": [0, 1, 2], "fixes": ["สรุปจุดที่แก้สั้นๆ"]}
(scenes ให้เรียงตามลำดับเดิม ระบบจะจัดลำดับใหม่ตาม order เอง)
จำนวนฉากต้องเท่าเดิม ({N} ฉาก) เรียงตามลำดับเดิม

ข้อมูลอ้างอิง (จากการค้นคว้า):
{FACTS}

บทต้นฉบับ:
{SRC}"""


DRAMA_RULES = """   - บทนี้เป็นละคร: แต่ละฉากมี speaker (ชื่อและเพศคนพูด) คำลงท้ายต้องตรงเพศคนพูด (ชาย: ครับ, หญิง: ค่ะ/คะ)
     เป็นภาษาพูดที่เป็นธรรมชาติ ใช้คำลงท้ายพอประมาณ ห้ามแก้ชื่อหรือสลับคนพูด"""
PROMPT = (PROMPT.replace("{GENDER}", "ผู้ชาย" if config.NARRATOR_MALE else "ผู้หญิง")
          .replace("{POLITE}", config.POLITE).replace("{WRONG}", config.POLITE_WRONG))
_l = PROMPT.split("\n")
PART_RULES = "\n".join(x for x in _l if "ผู้พากย์เป็น" in x or "คำลงท้ายใช้ได้ไม่เกิน" in x)


def _ask(prompt: str) -> str:
    if config.ANTHROPIC_API_KEY:
        import anthropic
        msg = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY).messages.create(
            model=config.CLAUDE_MODEL, max_tokens=6000, messages=[{"role": "user", "content": prompt}])
        return msg.content[0].text
    from . import llm_gemini
    S, A, O = "STRING", "ARRAY", "OBJECT"
    schema = {"type": O, "required": ["title", "caption", "highlights", "scenes", "order", "fixes"], "properties": {
        "title": {"type": S}, "caption": {"type": S},
        "highlights": {"type": A, "items": {"type": S}},
        "scenes": {"type": A, "items": {"type": O, "required": ["text", "speak"],
                                         "properties": {"text": {"type": S}, "speak": {"type": S}}}},
        "order": {"type": A, "items": {"type": "INTEGER"}},
        "fixes": {"type": A, "items": {"type": S}}}}
    data = llm_gemini._post({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                             "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json",
                                                  "responseSchema": schema, "maxOutputTokens": 16384}}, {})
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


_EMOJI = __import__("re").compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u200d\ufe0f\u2B00-\u2BFF]")


def clean(sc: dict) -> dict:
    """ลบอีโมจิออกจากชื่อ/ซับ/เสียงพากย์ (ฟอนต์ซับแสดงอีโมจิไม่ได้) — แคปชันเก็บไว้ได้"""
    f = lambda t: " ".join(_EMOJI.sub("", t or "").split())
    out = {**sc, "title": f(sc.get("title")), "highlights": [f(h) for h in sc.get("highlights", []) if f(h)]}
    out["scenes"] = [{**x, "text": f(x.get("text")), **({"speak": f(x["speak"])} if x.get("speak") else {})}
                     for x in sc["scenes"]]
    return out


def limit_particles(sc: dict, keep: int = 3) -> dict:
    """กันคำลงท้าย ครับ/ค่ะ ซ้ำซาก: เก็บไว้ไม่เกิน keep ฉาก (ฉากแรก + ท้ายๆ) ที่เหลือตัดออก"""
    import re as _re
    pat = _re.compile(r"\s*(นะครับ|ครับ|นะคะ|ค่ะ)(?=[\s?!.]*$)")
    scenes = sc["scenes"]
    hits = [i for i, x in enumerate(scenes) if pat.search(x["text"])]
    allow = set(hits[:1] + hits[-(keep - 1):]) if keep > 1 else set(hits[:1])
    out = []
    for i, x in enumerate(scenes):
        if i in hits and i not in allow:
            x = {**x, "text": pat.sub("", x["text"]).rstrip(),
                 "speak": pat.sub("", x["speak"]).rstrip() if x.get("speak") else x.get("speak")}
        out.append(x)
    return {**sc, "scenes": out}


_MIXED = re.compile(r"[ก-ฮะ-ู็-์][A-Za-z]|[A-Za-z][ก-ฮ]")


def proofread(sc: dict, log=print, facts: str = "") -> dict:
    """คืนบทที่แก้แล้ว + ok=True/False (ถ้าตรวจไม่สำเร็จ คืนบทเดิมที่ตัดคำลงท้ายแล้ว ok=False)"""
    for attempt in range(2):
        res = _proofread_once(sc, log, facts, strict_note=attempt > 0)
        if res is not None:
            res = clean(res) if sc.get("cast") else limit_particles(clean(res))
            bad = [x["text"] for x in res.get("scenes", []) if _MIXED.search(x.get("text", "") + x.get("speak", ""))]
            if bad:  # เช่น "ปlaหมึก" = AI รุ่นเล็กพิมพ์ปนอังกฤษ -> ห้ามโพสต์
                log(f"⚠️ พบคำไทยปนอักษรอังกฤษ: {bad[0][:60]}")
                continue
            res["proofread_ok"] = True
            return res
    log("⚠️ พิสูจน์อักษรไม่สำเร็จ ใช้บทเดิม (คลิปนี้จะไม่โพสต์อัตโนมัติ ต้องตรวจก่อน)")
    out = limit_particles(clean(sc))
    out["proofread_ok"] = False
    return out


def _proofread_once(sc: dict, log, facts: str, strict_note: bool) -> dict | None:
    cast = {str(c.get("id", "")).lower(): c for c in (sc.get("cast") or []) if isinstance(c, dict)}

    def who(x):
        c = cast.get(str(x.get("speaker", "")).lower())
        if not c:
            return "ผู้บรรยาย (ชาย)"
        g = "หญิง" if str(c.get("gender", "")).lower().startswith(("f", "ห")) else "ชาย"
        return f"{c.get('name', '')} ({g})"
    src = {"title": sc.get("title", ""), "caption": sc.get("caption", ""),
           "highlights": sc.get("highlights", []),
           "scenes": [({"speaker": who(s)} if cast else {}) | {"text": s["text"]} for s in sc["scenes"]]}
    try:
        prompt_extra = ("\n\nสำคัญมาก: ครั้งก่อนตอบจำนวนฉากไม่ตรง ต้องคืน scenes ให้ครบ "
                        f"{len(src['scenes'])} ฉากพอดี ห้ามรวมหรือแยกฉาก") if strict_note else ""
        base = PROMPT
        if cast:  # ละคร: คำลงท้ายตามเพศของคนพูดแต่ละบรรทัด
            base = base.replace(PART_RULES, DRAMA_RULES)
        raw = _ask(prompt_extra + base.replace("{N}", str(len(src["scenes"])))
                   .replace("{FACTS}", (facts or "(ไม่มี — ตรวจตามความรู้ทั่วไปและความสอดคล้องภายใน)")[:9000])
                   .replace("{SRC}", json.dumps(src, ensure_ascii=False, indent=1)))
        m = re.search(r"\{.*\}", raw, re.S)
        fixed = json.loads(m.group(0))
        scenes = fixed.get("scenes", [])
        if len(scenes) != len(sc["scenes"]) or not all(x.get("text") for x in scenes):
            raise ValueError(f"จำนวนฉากไม่ตรง ({len(scenes)}/{len(sc['scenes'])})")
        out = dict(sc)
        out["scenes"] = [{**orig, "text": f["text"].strip(), "speak": (f.get("speak") or "").strip() or None}
                         for orig, f in zip(sc["scenes"], scenes)]
        order = fixed.get("order")
        if isinstance(order, list) and sorted(order) == list(range(len(out["scenes"]))) \
                and order != list(range(len(out["scenes"]))):
            out["scenes"] = [out["scenes"][k] for k in order]
            log(f"🔀 จัดลำดับเล่าเรื่องใหม่: {order}")
        out["title"] = (fixed.get("title") or sc.get("title", "")).strip()
        out["caption"] = (fixed.get("caption") or sc.get("caption", "")).strip()
        alltext = " ".join(x["text"] for x in out["scenes"])
        out["highlights"] = [h for h in fixed.get("highlights", []) if h and h in alltext][:8]
        fixes = fixed.get("fixes", [])
        log(f"🔤 พิสูจน์อักษรแล้ว: แก้ {len(fixes)} จุด" + (f" — {'; '.join(map(str, fixes[:4]))}" if fixes else ""))
        return out
    except Exception as e:
        log(f"⚠️ พิสูจน์อักษรรอบนี้ไม่ผ่าน ({str(e)[:120]})")
        return None
