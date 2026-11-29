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


PROMPT = (PROMPT.replace("{GENDER}", "ผู้ชาย" if config.NARRATOR_MALE else "ผู้หญิง")
          .replace("{POLITE}", config.POLITE).replace("{WRONG}", config.POLITE_WRONG))


def _ask(prompt: str) -> str:
    if config.ANTHROPIC_API_KEY:
        import anthropic
        msg = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY).messages.create(
            model=config.CLAUDE_MODEL, max_tokens=6000, messages=[{"role": "user", "content": prompt}])
        return msg.content[0].text
    from . import llm_gemini
    data = llm_gemini._post({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                             "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json",
                                                  "maxOutputTokens": 8192}}, {})
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def proofread(sc: dict, log=print, facts: str = "") -> dict:
    """คืนบทที่แก้แล้ว (ถ้าตรวจไม่สำเร็จ คืนบทเดิม)"""
    src = {"title": sc.get("title", ""), "caption": sc.get("caption", ""),
           "highlights": sc.get("highlights", []), "scenes": [{"text": s["text"]} for s in sc["scenes"]]}
    try:
        raw = _ask(PROMPT.replace("{N}", str(len(src["scenes"])))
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
        log(f"⚠️ พิสูจน์อักษรไม่สำเร็จ ({str(e)[:120]}) ใช้บทเดิม")
        return sc
