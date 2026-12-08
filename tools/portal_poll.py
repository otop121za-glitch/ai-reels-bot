"""อ่านคำสั่งจากหน้าลูกค้า (ntfy, เข้ารหัส) -> ทำคลิปให้ลูกค้าที่มีเครดิต -> อัปเดต customers/<id>.json"""
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import notify, youtube  # noqa: E402
from tools.customer_add import cid  # noqa: E402
from tools import slipcheck  # noqa: E402
from tools import custstore as CS  # noqa: E402

REQ = os.getenv("REQ_TOPIC", "req-7f3c91b2e4d05a68")
STATE = ROOT / "customers" / "_state.json"
# สไตล์คลิปที่ลูกค้าเลือกได้ (ใช้ไฟล์เดียวกับหน้าเว็บ): base = หุ่นยนต์/หน้าปก, voice = เสียงพากย์, guide = แนวทางเขียนบท
STYLES = {x["k"]: x for x in json.load(open(ROOT / "docs/shop/styles.json", encoding="utf-8"))}
# ตัวละครที่ลูกค้าเลือกให้ออกในคลิป (เสียงพากย์ตามเพศตัวละคร) · ไม่เลือก = ตามสไตล์
CHARS = {x["k"]: x for x in json.load(open(ROOT / "docs/shop/characters.json", encoding="utf-8"))}
# ตัวละครที่ลูกค้าสร้างเอง (docs/shop/charmaker.js): c:<สีหลัก>:<สีรอง>:<เครื่องประดับ>:<m|f>
_ACC = "chef|crown|tophat|explorer|helmet|cap|bow|glasses"
CUSTOM = re.compile(rf"c:(?:[0-9a-f]{{6}}|gold|dark|white):(?:[0-9a-f]{{6}})?:(?:none|(?:{_ACC})(?:\+(?:{_ACC})){{0,2}}):[mf]")
MAX = int(os.getenv("MAX_JOBS", "3"))
# แพ็กเครดิต + โปรโมชั่น: อ่านจาก docs/shop/promo.json (ไฟล์เดียวกับหน้าเว็บ) · 1 เครดิต = 1 คลิป · ใช้ได้ 90 วันนับจากเติมล่าสุด
PROMO = json.load(open(ROOT / "docs/shop/promo.json", encoding="utf-8"))
PLANS = {x["k"]: (f"{x['c']} เครดิต", x["c"], x.get("days", 90)) for x in PROMO["packs"]}
PLANS.update({"c1": ("1 เครดิต", 1, 90), "c3": ("3 เครดิต", 3, 90), "c7": ("7 เครดิต", 7, 90), "c15": ("15 เครดิต", 15, 90),
              "c35": ("35 เครดิต", 35, 90), "start": ("เริ่มต้น", 3, 30), "shop": ("ร้านค้า", 12, 30), "pro": ("โปร", 30, 30)})
PRICE = {x["k"]: x["p"] for x in PROMO["packs"]}


def coupon(req: dict, c=None) -> int:
    """โค้ดโปร (promo.json -> coupons): ได้เครดิตเพิ่ม · แพ็กราคาถึงขั้นต่ำ · ยังไม่หมดเขต · ใช้ได้ครั้งเดียวต่อบัญชี"""
    k = str(req.get("cp") or "").strip().upper()
    x = PROMO.get("coupons", {}).get(k)
    if not k or not x or time.time() > x.get("until", 0) or PRICE.get(req.get("plan"), 0) < x.get("min", 0):
        return 0
    if c and k in (c.get("coupons") or []):
        return 0
    return int(x.get("bonus", 0))


def bonus(plan: str) -> int:
    """โบนัสโปรเปิดร้าน (หมดเขตตามวันที่ในไฟล์ ไม่ต่ออายุเอง)"""
    return int(PROMO.get("bonus", {}).get(plan, 0)) if time.time() < PROMO.get("until", 0) else 0


def refcode(i: str) -> str:
    """รหัสชวนเพื่อน (ไม่เปิดเผย id บัญชีจริง)"""
    return hashlib.sha256(f"ref:{i}".encode()).hexdigest()[:8]


def find_ref(code: str):
    for g in (ROOT / "customers").glob("*.json"):
        if g.name.startswith("_"):
            continue
        try:
            x = json.loads(g.read_text("utf-8"))
        except Exception:
            continue
        if refcode(x.get("id", g.stem)) == code:
            return g, CS.load(g)
    return None, None


DAILY = int(os.getenv("DAILY_LIMIT", "3"))
REF_ON = False  # ปิดโปรชวนเพื่อน (ไม่แจกเครดิตฟรี)


def bkk_day(t: float) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t + 7 * 3600))
ACCOUNTS_ONLY = os.getenv("ACCOUNTS_ONLY") == "1"  # รอบเร็ว (ไม่ต้องติดตั้ง ffmpeg): เปิดบัญชี + เพิ่มเครดิตทันที


PENDING = ROOT / "customers" / "_pending"  # งานที่รอโควตา (เก็บคำสั่งแบบเข้ารหัสเดิม ไม่มีข้อมูลอ่านออก)


def next_reset() -> int:
    """โควตา AI รายวันรีเซ็ตเที่ยงคืนเวลาแปซิฟิก (= 15:00 หรือ 14:00 เวลาไทย)"""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    return int((now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).timestamp()) + 120


def quota_out() -> bool:
    """วันนี้ทุกรุ่น AI ของคีย์ลูกค้าแจ้ง "โควตารายวันหมด" แล้วหรือยัง (ดูจากบันทึก docs/quota ของรอบก่อนๆ)"""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from bot import llm_gemini, config
        k = hashlib.sha256(config.GEMINI_API_KEY.encode()).hexdigest()[:6]
        d = ROOT / "docs" / "quota" / datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")
        full = set()
        for g in d.glob("*.json") if d.exists() else []:
            r = json.loads(g.read_text())
            if r.get("k") in (None, k):
                full |= set(r.get("full") or [])
        return bool(full) and set(llm_gemini.MODELS) <= full
    except Exception as e:
        print(f"[quota] เช็กไม่ได้: {e}", flush=True)
        return False


def defer(c: dict, q: dict, blob: str, why: str):
    """เลื่อนงานไปทำหลังโควตารีเซ็ต: ไม่หักเครดิต เก็บคำสั่งเข้ารหัสไว้ทำต่ออัตโนมัติ"""
    after = next_reset()
    PENDING.mkdir(parents=True, exist_ok=True)
    (PENDING / f"{after}-{q['rid']}.txt").write_text(blob)
    q["status"], q["after"] = "waiting", after
    q["note"] = why + " หุ่นยนต์จะทำให้อัตโนมัติหลังรีเซ็ต (ยังไม่หักเครดิต)"
    c["queue"] = [x for x in c.get("queue", []) if x["rid"] != q["rid"]] + [q]


def git_save(msg):
    subprocess.run(f'git add -A customers && git commit -qm "{msg}" && '
                   'for i in 1 2 3; do git pull --rebase -q && git push -q && break; sleep 5; done', shell=True)


def decrypt(priv, blob: str) -> dict:
    j = json.loads(base64.b64decode(blob))
    key = priv.decrypt(base64.b64decode(j["k"]), padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return json.loads(AESGCM(key).decrypt(base64.b64decode(j["iv"]), base64.b64decode(j["d"]), None))


priv = serialization.load_pem_private_key(youtube._fernet().decrypt((ROOT / "keys/req.pem.enc").read_bytes()), None)
st = json.loads(STATE.read_text()) if STATE.exists() else {"since": "all", "seen": []}
r = requests.get(f"https://ntfy.sh/{REQ}/json", params={"poll": "1", "since": st["since"]}, timeout=30)
msgs = [json.loads(x) for x in r.text.splitlines() if x.strip()]
msgs = [m for m in msgs if m.get("event") == "message" and m["id"] not in st["seen"]]
print(f"📬 คำสั่งใหม่ {len(msgs)} รายการ", flush=True)
if not ACCOUNTS_ONLY and PENDING.exists():  # งานที่รอโควตา ถึงเวลาแล้ว -> ทำต่อ
    for g in sorted(PENDING.glob("*.txt")):
        try:
            due, rid = g.stem.split("-", 1)
            if int(due) <= time.time():
                msgs.append({"id": rid, "event": "message", "message": g.read_text(), "_pending": str(g)})
        except ValueError:
            pass
jobs = 0
for m in msgs:
    if jobs >= MAX:  # ที่เหลือรอรอบหน้า
        break
    if m.get("_pending"):  # งานค้างจากคิว: ใช้แล้วลบ (ถ้ายังติดโควตาจะถูกเลื่อนใหม่)
        Path(m["_pending"]).unlink(missing_ok=True)
    elif not ACCOUNTS_ONLY:
        st["seen"] = (st["seen"] + [m["id"]])[-300:]
        st["since"] = m["id"]
    # กันส่งข้อความเดิมซ้ำ (replay): จำลายนิ้วมือข้อความ + ไม่รับคำสั่งเก่าเกิน 3 วัน
    if m.get("attachment"):  # คำสั่งที่มีรูปสลิป (ใหญ่) ส่งมาเป็นไฟล์แนบ (เข้ารหัสแล้ว)
        try:
            a = m["attachment"]
            if int(a.get("size") or 0) > 4_000_000:
                raise ValueError("ใหญ่เกิน")
            m["message"] = requests.get(a["url"], timeout=30).text
        except Exception as e:
            print(f"⚠️ โหลดไฟล์แนบไม่ได้: {type(e).__name__}", flush=True)
            continue
    hsh = hashlib.sha256(m.get("message", "").encode()).hexdigest()[:20]
    if hsh in st.setdefault("h", []) and not m.get("_pending"):
        print("⚠️ ข้ามข้อความที่ทำไปแล้ว", flush=True)
        continue
    try:
        req = decrypt(priv, m.get("message", ""))
    except Exception:
        st["h"] = (st["h"] + [hsh])[-2000:]
        print("⚠️ ข้ามคำสั่งที่อ่านไม่ได้", flush=True)
        continue
    if ACCOUNTS_ONLY and req.get("type") not in ("signup", "key", "rate", "ask"):
        continue  # รอบเร็ว: เปิดบัญชี/เพิ่มเครดิตก่อน งานทำคลิปรอรอบหลัก
    st["h"] = (st["h"] + [hsh])[-2000:]
    if abs(time.time() - (req.get("ts") or 0) / 1000) > 3 * 86400 and not m.get("_pending"):
        print("⚠️ ข้ามคำสั่งที่เก่าเกินไป", flush=True)
        continue
    i = cid(req.get("c", ""))
    f = ROOT / "customers" / f"{i}.json"
    if req.get("type") == "ask":  # แชทบอท -> ส่งถึงเจ้าของร้าน
        msg = str(req.get("m", ""))[:500].strip()
        OWN = "https://otop121za-glitch.github.io/ai-reels-bot/docs/owner.html"
        if msg and req.get("c") and f.exists():
            c = CS.load(f)
            c.setdefault("msgs", []).append({"f": "c", "t": msg, "ts": int(time.time())})
            c["nt"] = "ssc-" + hashlib.sha256(("ntfy:" + CS.norm(req["c"])).encode()).hexdigest()[:20]
            CS.save(f, c, req.get("c"))
            STATE.write_text(json.dumps(st))
            git_save(f"portal: msg {i}")
            notify.send(f"💬 ลูกค้าถาม · {c.get('customer', '')}", msg[:300] + "\n\nแตะเพื่อตอบในหน้าหลังร้าน", url=OWN + "?msg=1",
                        priority=4, tags="speech_balloon")
        elif msg:
            box = CS.inbox_load()
            recent = sum(1 for x in box if time.time() - x.get("ts", 0) < 3600)
            if recent < 30:  # กันสแปม: ชั่วโมงละไม่เกิน 30 ข้อความ
                box.append({"id": m["id"], "t": msg, "ct": str(req.get("ct", ""))[:80], "pg": str(req.get("pg", ""))[:30],
                            "ts": int(time.time()), "done": False})
                CS.inbox_save(box)
                STATE.write_text(json.dumps(st))
                subprocess.run('git add customers/_inbox.json && git commit -qm "portal: inbox" && '
                               'for i in 1 2 3; do git pull --rebase -q && git push -q && break; sleep 5; done', shell=True)
                notify.send("💬 มีคนถามจากหน้าเว็บ", msg[:300] + f"\nติดต่อกลับ: {str(req.get('ct', ''))[:80]}", url=OWN + "?msg=1",
                            priority=4, tags="speech_balloon")
        continue
    if req.get("type") == "key":  # หน้าลูกค้าขอกุญแจฝั่งลูกค้า (บัญชีเก่าก่อนเข้ารหัส) -> ลูกค้าเปิดอ่านข้อมูลตัวเองได้
        if f.exists():
            CS.save(f, CS.load(f), req.get("c"))
            STATE.write_text(json.dumps(st))
            git_save(f"portal: key {i}")
        continue
    if req.get("type") == "signup":  # ซื้อแพ็กเกจในหน้าชำระเงิน -> ตรวจสลิปอัตโนมัติ -> เปิดใช้ทันที
        pl = PLANS.get(req.get("plan"))
        sv = {"ok": None, "why": ""}
        if pl and not req.get("test") and slipcheck.enabled():  # ยังไม่ได้ใส่คีย์ = ทำงานแบบเดิม
            try:
                img = base64.b64decode(req.get("slip") or "") or None
            except Exception:
                img = None
            used = set(st.setdefault("slips", []))
            sv = slipcheck.check(img, PRICE.get(req["plan"], req.get("amt") or 0), used)
            sref = hashlib.sha256(str(sv.get("ref") or "").encode()).hexdigest()[:16] if sv.get("ref") else ""
            if sref and sref in used and sv["ok"] is not False:
                sv = {**sv, "ok": False, "why": "สลิปนี้เคยใช้แล้ว"}
            if sv["ok"] and sref:
                st["slips"] = (st["slips"] + [sref])[-5000:]
            print(f"🧾 ตรวจสลิป: {sv['ok']} · {sv['why']}", flush=True)
        SV = {"ok": sv["ok"], "why": sv["why"]} if sv.get("why") else None
        BAD = sv["ok"] is False
        stag = ("\n✅ ตรวจสลิปอัตโนมัติผ่าน ไม่ต้องเช็กเอง" if sv["ok"] else
                f"\n❌ สลิปไม่ผ่าน: {sv['why']} — ยังไม่ให้เครดิต (ถ้าเงินเข้าจริง แก้เครดิตในหลังร้าน)" if BAD else
                (f"\n⚠️ {sv['why']}" if sv.get("why") else "") + "\n⚠️ เช็กเงินเข้าในแอปธนาคาร ถ้าไม่เข้า กด ⛔ ระงับ ในหน้าหลังร้าน")
        NOTE = f"การชำระเงินล่าสุดไม่ผ่านการตรวจสลิป: {sv['why']} · ถ้าโอนเงินจริงแล้ว ร้านจะตรวจและเติมเครดิตให้" if BAD else ""
        if pl and f.exists():  # เติมเครดิตเข้าบัญชีเดิม
            c = CS.load(f)
            if any(t.get("ref") == req.get("ref") for t in c.get("topups", [])):
                print("⚠️ ออเดอร์นี้เติมไปแล้ว", flush=True)
            elif c.get("revoked"):
                notify.send("⚠️ บัญชีที่ถูกระงับพยายามเติมเครดิต", f"{c['customer']} · ยอด {req.get('amt')} บาท · ออเดอร์ {req.get('ref')}\nตรวจสอบแล้วคืนเงินถ้าจำเป็น", priority=4)
            else:
                cb = 0 if BAD else coupon(req, c)
                bn = 0 if BAD else bonus(req["plan"]) + cb
                if cb:
                    c.setdefault("coupons", []).append(str(req.get("cp")).strip().upper())
                add = 0 if BAD else pl[1] + bn
                again = req["plan"] == "t1" and any(t.get("plan") == "t1" for t in c.get("topups", []))
                c["credits"] = c.get("credits", 0) + add
                if not BAD:
                    c["expires"] = max(c.get("expires", 0), time.time() + pl[2] * 86400)
                c["notice"] = NOTE
                c.setdefault("topups", []).append({"plan": req["plan"], "credits": add, "bonus": bn, "amt": req.get("amt"),
                                                  "ref": req.get("ref"), "time": time.time(), "test": bool(req.get("test")),
                                                  "agree": str(req.get("agree") or "")[:10], **({"slip": SV} if SV else {})})
                CS.save(f, c, req.get("c"))
                notify.send(("🧪 [ทดสอบ] " if req.get("test") else "") + ("❌ สลิปไม่ผ่าน · " if BAD else "") + f"💳 {c['customer']} เติม {pl[0]}" + (f" +โบนัส {bn}" if bn else "") + ("" if BAD else " แล้ว"),
                            ("⚠️ ซื้อแพ็กทดลอง 19 บาทซ้ำ\n" if again else "") + f"ยอด {req.get('amt')} บาท · ออเดอร์ {req.get('ref')} · เครดิตคงเหลือ {c['credits']}" + stag,
                            priority=3 if sv["ok"] else 5, tags="credit_card")
            STATE.write_text(json.dumps(st))
            git_save(f"portal: topup {i}")
        elif pl and not f.exists():
            name = str(req.get("name", "ลูกค้า"))[:60]
            cb = 0 if BAD else coupon(req)
            bn = 0 if BAD else bonus(req["plan"]) + cb
            # ชวนเพื่อน: เพื่อนซื้อแพ็กแรกตั้งแต่ ref_min บาท -> ได้เครดิตฟรีทั้งคู่ (ครั้งเดียวต่อบัญชีใหม่)
            rb, rinfo = 0, ""
            rc = str(req.get("rf") or "")[:8].lower()
            if REF_ON and not BAD and re.fullmatch(r"[0-9a-f]{8}", rc) and PRICE.get(req["plan"], 0) >= PROMO.get("ref_min", 179):
                rf, rx = find_ref(rc)
                if rx and not rx.get("revoked") and rx.get("id") != i:
                    rb = int(PROMO.get("ref_bonus", 3))
                    rx["credits"] = rx.get("credits", 0) + rb
                    rx["expires"] = max(rx.get("expires", 0), time.time() + 90 * 86400)
                    rx.setdefault("referrals", []).append({"name": name[:20], "time": time.time(), "bonus": rb, "test": bool(req.get("test"))})
                    CS.save(rf, rx)
                    rinfo = f"\n🤝 ชวนโดย {rx.get('customer')} (ได้ +{rb} ทั้งคู่)"
            CS.save(f, {"id": i, "customer": name, "contact": str(req.get("contact", ""))[:80], "plan": req["plan"], "credits": 0 if BAD else pl[1] + bn + rb,
                                     "expires": time.time() + pl[2] * 86400, "created": time.time(), "paid": not BAD,
                                     "verified": bool(sv["ok"]), "notice": NOTE, "test": bool(req.get("test")), "clips": [], "queue": [],
                                     "referred_by": rc if rb else "", "coupons": [str(req.get("cp")).strip().upper()] if cb else [],
                                     "topups": [{"plan": req["plan"], "credits": 0 if BAD else pl[1] + bn + rb, "bonus": bn + rb, "amt": req.get("amt"), "ref": req.get("ref"),
                                                 "time": time.time(), "test": bool(req.get("test")), "agree": str(req.get("agree") or "")[:10], **({"slip": SV} if SV else {})}]},
                    req.get("c"))
            notify.send(("🧪 [ทดสอบ] " if req.get("test") else "") + ("❌ สลิปไม่ผ่าน · " if BAD else "") + f"🛍️ ลูกค้าใหม่ {name} ซื้อ {pl[0]}" + (f" +โบนัส {bn}" if bn else ""),
                        f"ยอด {req.get('amt')} บาท · ออเดอร์ {req.get('ref')}\nติดต่อ: {str(req.get('contact', ''))[:80]}{rinfo}" + stag,
                        priority=3 if sv["ok"] else 5, tags="shopping_bags")
            STATE.write_text(json.dumps(st))
            git_save(f"portal: signup {i}")
        continue
    if not f.exists():
        print("⚠️ รหัสไม่ถูกต้อง", flush=True)
        continue
    c = CS.load(f)
    if req.get("type") == "rate":  # ลูกค้าให้ดาวคลิป 1-5
        n, r = int(req.get("n") or 0), int(req.get("r") or 0)
        cl = next((x for x in c.get("clips", []) if x.get("n") == n), None)
        if cl and 1 <= r <= 5:
            cl["rate"] = r
            CS.save(f, c, req.get("c"))
            STATE.write_text(json.dumps(st))
            git_save(f"portal: rate {i}")
            if r <= 3:
                notify.send(f"{'⭐' * r} ลูกค้าให้ {r} ดาว · {c['customer']}", f"คลิป: {cl.get('title', '')}\nลองดูว่าควรปรับอะไร", priority=3, tags="star")
        continue
    FREE = 0
    if req.get("type") == "fix":  # ขอแก้คลิปฟรี 1 ครั้งต่อคลิป ภายใน 48 ชม.
        n = int(req.get("n") or 0)
        cl = next((x for x in c.get("clips", []) if x.get("n") == n), None)
        src = next((x for x in c.get("queue", []) if x.get("clip") == n), None) or (next(
            (x for x in reversed(c.get("queue", [])) if x.get("status") == "done" and x.get("time", 0) <= cl.get("time", 0)), None) if cl else None)
        if not cl or cl.get("rev") or cl.get("fixof") or time.time() - cl.get("time", 0) > 2 * 86400 or not src:
            c["queue"] = c.get("queue", []) + [{"rid": m["id"], "topic": f"ขอแก้คลิปที่ {n}", "time": time.time(), "status": "rejected",
                                                "note": "ขอแก้ได้ฟรี 1 ครั้งต่อคลิป ภายใน 48 ชั่วโมงหลังได้คลิป"}]
            CS.save(f, c, req.get("c"))
            continue
        note = str(req.get("note", ""))[:300].strip()
        req = {**req, "t": f"{src.get('topic', '')}\n\n[ลูกค้าขอแก้ไขคลิปเดิม \"{cl.get('title', '')}\"]: {note}",
               "s": src.get("style"), "m": src.get("char"), "v": src.get("voice"), "vs": src.get("vs"),
               "sr": next((k for k, e in (c.get("ser") or {}).items() if any(x.get("clip") == n for x in e.get("eps", []))), "")}
        cl["rev"] = True
        FREE = n
    topic = str(req.get("t", ""))[:900].strip()
    style = req.get("s") if req.get("s") in STYLES else "sara"
    ch = str(req.get("m") or "")[:80]
    if ch not in CHARS and not CUSTOM.fullmatch(ch) and ch != "face":
        ch = ""
    vg = req.get("v") if req.get("v") in ("m", "f") else ""
    vs = "footage" if req.get("vs") == "footage" else ""  # ภาพในคลิป: วิดีโอจริง (ไม่ระบุ = การ์ตูนหุ่นยนต์)
    K = 1 if FREE else (3 if req.get("n") == 3 else 1)  # สั่งเป็นชุด 3 คลิป (คนละมุม)
    # ซีรีส์ต่อเนื่อง: ชื่อเรื่องจากลูกค้า · ทำทีละตอน · ระบบจำเรื่องย่อตอนก่อนไว้ (เก็บในส่วนลับของไฟล์ลูกค้า)
    sr = re.sub(r"[\x00-\x1f<>\\`$\"{}]", "", str(req.get("sr") or "")).strip()[:40] if style == "series" else ""
    if sr:
        K = 1
    q = {"rid": m["id"], "topic": topic, "style": style, "char": ch, "voice": vg, **({"vs": vs} if vs else {}), "time": time.time(), "status": "queued",
         **({"fix": FREE} if FREE else {}), **({"count": K} if K > 1 else {})}
    if c.get("expires", 0) < time.time():
        q["status"], q["note"] = "rejected", "เครดิตหมดอายุแล้ว เพิ่มเครดิตเพื่อใช้ต่อ"
    elif not FREE and c.get("credits", 0) < K:
        q["status"], q["note"] = "rejected", ("เครดิตไม่พอสำหรับชุด 3 คลิป สั่งทีละคลิปได้ หรือเพิ่มเครดิต" if K > 1
                                              else "เครดิตหมดแล้ว เพิ่มเครดิตได้เลย (เริ่ม 19 บาท)")
    elif c.get("revoked"):
        q["status"], q["note"] = "rejected", "บัญชีถูกระงับ กรุณาติดต่อร้าน"
    elif not c.get("vip") and sum(x.get("count", 1) for x in c.get("queue", []) if x.get("status") in ("done", "working", "queued")
             and x["rid"] != q["rid"] and bkk_day(x.get("time", 0)) == bkk_day(time.time())) + K > DAILY:  # นับตามวัน (เวลาไทย) รีเซ็ตเที่ยงคืน
        q["status"], q["note"] = "rejected", f"วันนี้สั่งครบ {DAILY} คลิปแล้ว สั่งต่อได้หลังเที่ยงคืน (ไม่เสียเครดิต)"
    elif not topic:
        q["status"], q["note"] = "rejected", "ไม่มีรายละเอียดงาน"
    c["queue"] = [x for x in c.get("queue", []) if x["rid"] != q["rid"]] + [q]
    if q["status"] == "rejected":
        CS.save(f, c, req.get("c"))
        continue
    if quota_out():
        if FREE:  # ขอแก้ที่ถูกเลื่อน: คืนสิทธิ์ไว้ก่อน รอบหน้าจะใช้สิทธิ์ใหม่
            for cl in c.get("clips", []):
                if cl.get("n") == FREE:
                    cl["rev"] = False
        defer(c, q, m.get("message", ""), "คิวหุ่นยนต์วันนี้เต็มแล้ว")
        CS.save(f, c, req.get("c"))
        STATE.write_text(json.dumps(st))
        git_save(f"portal: wait {i}")
        notify.send(f"⏳ งานลูกค้าเข้าคิวรอโควตา · {c['customer']}", "โควตา AI วันนี้หมด จะทำให้อัตโนมัติหลัง 15:00 น.", priority=2, tags="hourglass")
        continue
    q["status"] = "working"
    if not FREE:
        c["credits"] -= K
    CS.save(f, c, req.get("c"))
    STATE.write_text(json.dumps(st))
    git_save(f"portal: start {i}")
    notify.send(("✏️ ลูกค้าขอแก้คลิป · " if FREE else "🤖 ลูกค้าสั่งคลิป · ") + c["customer"], f"{topic[:120]}\nเครดิตเหลือ {c['credits']}", priority=3, tags="robot")
    page = json.load(open(ROOT / "pages.json", encoding="utf-8"))
    sty = STYLES[style]
    niche = next((p["niche"] for p in page if p["key"] == sty["base"]), "")
    left = re.findall(r"\[[^\]\n]{1,30}\]", topic)  # ช่องตัวอย่างที่ลูกค้ายังไม่ได้แก้ เช่น [ชื่อร้าน]
    clean = re.sub(r"\s*\[[^\]\n]{1,30}\]", "", topic).strip() if left else topic
    brief = f"{clean}\n\nสไตล์คลิปที่ลูกค้าเลือก: {sty['name']} — {sty['guide']}"
    if left:
        brief += "\n(ลูกค้ายังไม่ได้กรอกบางส่วน เช่น ชื่อร้านหรือราคา ห้ามแต่งชื่อร้าน ราคา หรือข้อมูลติดต่อขึ้นเอง ให้เล่าแบบกลางๆ)"
    # รูปสินค้าที่ลูกค้าแนบ (สูงสุด 10) -> เก็บชั่วคราวในเครื่องหุ่นยนต์เท่านั้น ไม่ขึ้น repo
    imgs = []
    for k, b in enumerate((req.get("img") or [])[:10]):
        try:
            raw = base64.b64decode(b)
            if len(raw) < 3_000_000 and raw[:3] in (b"\xff\xd8\xff", b"\x89PN"):
                ext = "png" if raw[:3] == b"\x89PN" else "jpg"
                p_ = ROOT / "output" / "cimg" / q["rid"] / f"{k}.{ext}"
                p_.parent.mkdir(parents=True, exist_ok=True)
                p_.write_bytes(raw)
                imgs.append(str(p_))
        except Exception:
            pass
    bl, bn = "", str((req.get("brand") or {}).get("name") or "").strip()[:60]
    chn = re.sub(r"[\x00-\x1f<>\\`$\"]", "", str((req.get("brand") or {}).get("ch") or "")).strip()[:30]  # ชื่อช่องบนหัวคลิป
    try:  # โลโก้ร้านลูกค้า (ใส่การ์ดท้ายคลิป) เก็บชั่วคราวเหมือนรูปสินค้า
        raw = base64.b64decode((req.get("brand") or {}).get("logo") or "")
        if 0 < len(raw) < 1_500_000 and raw[:3] in (b"\xff\xd8\xff", b"\x89PN"):
            p_ = ROOT / "output" / "cimg" / q["rid"] / "logo.png"
            p_.parent.mkdir(parents=True, exist_ok=True)
            p_.write_bytes(raw)
            bl = str(p_)
    except Exception:
        pass
    if bn or bl:
        brief += "\n(ระบบจะใส่โลโก้และชื่อร้านของลูกค้าไว้ท้ายคลิปให้เอง ฉากสุดท้ายให้ชวนติดต่อหรือสั่งซื้อ)"
    if ch.startswith("a:") and ch in CHARS:  # ตัวละครสัตว์/มาสคอต: บอกบทว่านักแสดงนำเป็นตัวอะไร
        brief += (f"\n(ตัวละครนำในคลิปคือ \"{CHARS[ch]['name']}\" — {CHARS[ch]['desc']} "
                  "ให้บทพูดและนิสัยเข้ากับตัวละครนี้ เช่น แมวพูดติดเหมียว ช้างใจดี ผีน้อยขี้กลัวแต่น่ารัก)")
    chx = ch
    if ch == "face":  # ตัวละครจากรูปหน้าลูกค้า (แปลงเป็นการ์ตูนมาจากหน้าเว็บแล้ว) เก็บชั่วคราว ลบหลังทำคลิป
        chx = ""
        try:
            raw = base64.b64decode(req.get("face") or "")
            if 0 < len(raw) < 1_000_000 and raw[:3] == b"\xff\xd8\xff":
                p_ = ROOT / "output" / "cimg" / q["rid"] / "face.jpg"
                p_.parent.mkdir(parents=True, exist_ok=True)
                p_.write_bytes(raw)
                chx = "face:" + str(p_)
        except Exception:
            pass
    if imgs:
        where = {"dense": "ฉากแรก ฉากสุดท้าย และเกือบทุกฉาก (ฉากเว้นฉาก)",
                 "steps": "กระจายตามลำดับรูปตลอดคลิป (รูปแรก = ก่อน, รูปท้าย = หลัง)"}.get(sty.get("imgmode"), "ฉากแรก ฉากสุดท้าย และทุก 3 ฉาก")
        brief += (f"\n\nลูกค้าแนบรูปสินค้าจริง {len(imgs)} รูป ระบบจะแทรกใน{where} "
                  "ให้บทในฉากเหล่านั้นพูดถึงตัวสินค้าโดยตรง")
    ser_env, ep_n = {}, 0
    if sr:
        se = (c.get("ser") or {}).get(sr, {"eps": []})
        old = next((x for x in se["eps"] if FREE and x.get("clip") == FREE), None)
        ep_n = old["n"] if old else len(se["eps"]) + 1
        prev = [x for x in se["eps"] if x["n"] < ep_n][-3:]
        brief += (f"\n\nนี่คือซีรีส์เรื่อง \"{sr}\" ตอนที่ {ep_n}"
                  + ("" if prev else " (ตอนแรก: แนะนำตัวละครหลักและปมของเรื่องให้ชัด)")
                  + "".join(f"\nเรื่องย่อ EP.{x['n']} \"{re.sub(r'^EP\.?\s*\d+\s*[:·-]?\s*', '', x.get('title', ''))}\": {x.get('t', '')[:160]}" for x in prev)
                  + ("\nให้เล่าต่อจากตอนก่อนหน้า ตัวละครชื่อเดิม นิสัยเดิม ห้ามเล่าซ้ำ" if prev else "")
                  + "\nเปิดด้วยฉากดึงคนดูทันที จบตอนแบบค้างคาให้อยากดูตอนต่อไป ประโยคสุดท้ายให้พูดว่า ติดตามตอนต่อไป"
                  + "\nชื่อคลิปให้ขึ้นต้นด้วย EP." + str(ep_n))
        ser_env = {"SERIES_TAG": f"EP.{ep_n} · {sr}", "END_TEXT": "ติดตามตอนต่อไป"}
        if not req.get("cn") and se.get("cn"):
            req = {**req, "cn": se["cn"]}
    n0 = len(c.get("clips", []))
    env = {**ser_env, **os.environ, "ORDER_ID": i, "ORDERS_DIR": "customers", "PAID": "1", "CUSTOMER": c["customer"], "BRIEF": brief,
           "COUNT": str(K), "PAGE_KEY": sty["base"], "NICHE": niche, "NOTIFY": "0", "TTS_VOICE": {"m": "th-TH-NiwatNeural", "f": "th-TH-PremwadeeNeural"}.get(q.get("voice", "")) or (CHARS[ch]["voice"] if ch in CHARS else
                         ("th-TH-PremwadeeNeural" if ch.endswith(":f") else "th-TH-NiwatNeural") if ch else sty.get("voice")) or "",
           "CAST_NAMES": ",".join(re.sub(r"[^\w\u0E00-\u0E7F .'-]", "", x).strip()[:14] for x in str(req.get("cn") or "").split(",")[:3] if x.strip())
                         or (CHARS[ch]["name"][:14] if ch.startswith("a:") and ch in CHARS else ""),
           "CHARACTER": chx, "CLIENT_IMAGES": ",".join(imgs), "BRAND_LOGO": bl, "BRAND_NAME": bn, "CHANNEL_NAME": chn,
           # สไตล์ขายของ -> คลิปโฆษณาสั้น 25-35 วิ · สไตล์เล่าเรื่อง/สาระ -> ยาวแบบเดิม
           **({} if style in ("review", "promo", "minimal", "mirror", "basket", "reno") else {"CLIENT_LONG": "1"}),
           **({"VIDEO_STYLE": "footage", "CHARACTER": chx or "none"} if q.get("vs") == "footage" else {}),
           "HORROR": "1" if style == "mystery" else "0",  # เรื่องลึกลับ: โทนหนังผี เสียงลม ภาพมืดขยับได้
           **({"CLIENT_IMAGES_MODE": sty["imgmode"]} if imgs and sty.get("imgmode") else {}),
           # โควตาฟรี: ใช้ AI รุ่น Lite เป็นหลัก (โควตาต่อวันมากกว่าหลายเท่า) + จำกัดการดูภาพ · เปิดจ่ายเงินแล้วตั้ง CLIENT_MODEL=- เพื่อกลับไปรุ่นเต็ม
           **({} if os.getenv("CLIENT_MODEL") == "-" else {"GEMINI_MODEL": os.getenv("CLIENT_MODEL") or "gemini-3.5-flash-lite",
                                                           "VISION_MAX": os.getenv("CLIENT_VISION_MAX") or "18"})}
    ok = subprocess.run([sys.executable, str(ROOT / "tools/client_clip.py")], env=env).returncode == 0
    c = CS.load(f)
    for x in c["queue"]:
        if x["rid"] == q["rid"]:
            x["status"] = "done" if ok and len(c["clips"]) > n0 else "failed"
            if x["status"] == "failed" and quota_out():  # โควตาหมดกลางงาน -> คืนเครดิต แล้วเข้าคิวทำใหม่หลังรีเซ็ต
                if not x.get("fix"):
                    c["credits"] += K
                else:
                    for cl in c["clips"]:
                        if cl.get("n") == x["fix"]:
                            cl["rev"] = False
                defer(c, x, m.get("message", ""), "โควตา AI วันนี้หมดระหว่างทำ")
                continue
            if x["status"] == "done":
                x["clip"] = c["clips"][-1].get("n")
                if sr:  # จำตอนนี้ไว้ให้ตอนต่อไปเล่าต่อ
                    se = c.setdefault("ser", {}).setdefault(sr, {"eps": []})
                    if req.get("cn") and not se.get("cn"):
                        se["cn"] = str(req["cn"])[:50]
                    se["eps"] = [e for e in se["eps"] if e["n"] != ep_n] + [
                        {"n": ep_n, "t": clean[:200], "title": c["clips"][-1].get("title", ""), "clip": x["clip"]}]
                    se["eps"] = sorted(se["eps"], key=lambda e: e["n"])[-30:]
                if x.get("fix"):
                    c["clips"][-1]["fixof"] = x["fix"]
            elif x.get("fix"):  # แก้ไม่สำเร็จ -> คืนสิทธิ์ขอแก้
                x["note"] = "แก้คลิปไม่สำเร็จ คืนสิทธิ์ขอแก้ให้แล้ว ลองใหม่ได้"
                for cl in c["clips"]:
                    if cl.get("n") == x["fix"]:
                        cl["rev"] = False
            else:
                x["note"] = "ทำไม่สำเร็จ คืนเครดิตให้แล้ว ลองสั่งใหม่ได้"
                c["credits"] += K
            made = len(c["clips"]) - n0
            if x["status"] == "done" and not x.get("fix") and made < K:  # ชุดทำได้ไม่ครบ -> คืนเครดิตส่วนที่ขาด
                c["credits"] += K - made
                x["note"] = f"ได้ {made} จาก {K} คลิป คืนเครดิต {K - made} แล้ว"
    CS.save(f, c, req.get("c"))
    git_save(f"portal: done {i}")  # บันทึกก่อน แล้วค่อยแจ้งลูกค้า (เปิดห้องมาจะเห็นคลิปทันที)
    st_done = next((x["status"] for x in c["queue"] if x["rid"] == q["rid"]), "failed")
    try:  # แจ้งเตือนเข้ามือถือลูกค้า (ถ้าลูกค้ากดรับแจ้งเตือนผ่านแอป ntfy) · ไม่มีข้อมูลส่วนตัวในข้อความ
        ctopic = "ssc-" + hashlib.sha256(("ntfy:" + CS.norm(req.get("c", ""))).encode()).hexdigest()[:20]
        requests.post("https://ntfy.sh", timeout=15, json={
            "topic": ctopic, "priority": 4, "tags": ["clapper"] if st_done == "done" else ["warning"],
            "title": {"done": "🎬 คลิปของคุณเสร็จแล้ว!", "waiting": "⏳ คิววันนี้เต็ม จะทำให้หลัง 15:00 น."}.get(st_done, "⚠️ ทำคลิปไม่สำเร็จ คืนเครดิตแล้ว"),
            "message": {"done": "แตะเพื่อเปิดห้องทำงาน ดูและดาวน์โหลดคลิปได้เลย",
                        "waiting": "ไม่ต้องสั่งใหม่ หุ่นยนต์ทำให้อัตโนมัติ ยังไม่หักเครดิต"}.get(st_done, "ลองสั่งใหม่ได้เลย"),
            "click": "https://otop121za-glitch.github.io/ai-reels-bot/docs/shop/app.html"})
    except Exception:
        pass
    jobs += 1
STATE.write_text(json.dumps(st))

print(f"✅ ทำไป {jobs} งาน", flush=True)
