"""เก็บข้อมูลลูกค้าแบบเข้ารหัส (PDPA) ใน customers/<id>.json

ไฟล์อยู่ใน repo สาธารณะ จึงแยกเป็น 2 ส่วน:
- ส่วนเปิด: เครดิต วันหมดอายุ สถานะงาน ลิงก์คลิป (ระบบต้องใช้ ไม่ระบุตัวตน)
- ส่วนลับ "enc": ชื่อ ช่องทางติดต่อ รายละเอียดงานที่ลูกค้าพิมพ์ ชื่อเพื่อนที่ชวน
  เข้ารหัส AES-256-GCM ด้วยกุญแจประจำลูกค้า (DK) ซึ่งถูกห่อไว้ 2 ชุด:
    ko = ห่อด้วยกุญแจร้าน (MK)  -> หุ่นยนต์ + หน้าหลังร้าน เปิดได้
    kc = ห่อด้วย SHA-256("ss-cust:" + รหัสลูกค้า) -> ลูกค้าเจ้าของรหัสเปิดได้คนเดียว
MK เก็บใน keys/mk.json ห่อด้วยกุญแจ RSA ของระบบ (ถอดได้เฉพาะในเครื่องหุ่นยนต์ที่มี YT_CLIENT_SECRET)
"""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(__file__).resolve().parent.parent
LOCK = "🔒"
_MK = {}
b64e = lambda b: base64.b64encode(b).decode()  # noqa: E731
b64d = base64.b64decode


def mk() -> bytes | None:
    """กุญแจร้าน: ถอดจาก keys/mk.json ด้วยกุญแจ RSA ของระบบ (ไม่มีความลับในโค้ด)"""
    if "k" not in _MK:
        _MK["k"] = None
        try:
            from bot import youtube
            priv = serialization.load_pem_private_key(youtube._fernet().decrypt((ROOT / "keys/req.pem.enc").read_bytes()), None)
            j = json.loads((ROOT / "keys/mk.json").read_text())
            _MK["k"] = priv.decrypt(b64d(j["k"]), padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        except Exception as e:
            print(f"[custstore] ไม่มีกุญแจร้าน ({type(e).__name__}) -> อ่าน/เขียนแบบไม่เข้ารหัส", flush=True)
    return _MK["k"]


def norm(code: str) -> str:
    return str(code or "").strip().upper().replace(" ", "")


def code_key(code: str) -> bytes:
    return hashlib.sha256(("ss-cust:" + norm(code)).encode()).digest()


def _wrap(key: bytes, data: bytes) -> dict:
    iv = os.urandom(12)
    return {"iv": b64e(iv), "d": b64e(AESGCM(key).encrypt(iv, data, None))}


def _unwrap(key: bytes, w: dict) -> bytes:
    return AESGCM(key).decrypt(b64d(w["iv"]), b64d(w["d"]), None)


def load(path: Path) -> dict:
    """อ่านไฟล์ลูกค้า -> dict เต็ม (ถอดส่วนลับแล้ว) · ไฟล์เก่าที่ยังไม่เข้ารหัสก็อ่านได้"""
    c = json.loads(Path(path).read_text("utf-8"))
    if "enc" not in c:
        return c
    key = mk()
    if not key:
        raise RuntimeError("ถอดข้อมูลลูกค้าไม่ได้: ไม่มีกุญแจร้าน")
    dk = _unwrap(key, c.pop("ko"))
    p = json.loads(_unwrap(dk, c.pop("enc")))
    c["_dk"], c["_kc"] = dk, c.pop("kc", None)
    c["customer"] = p.get("customer", "")
    if p.get("contact"):
        c["contact"] = p["contact"]
    qt = p.get("qt", {})
    for q in c.get("queue", []):
        q["topic"] = qt.get(q.get("rid"), q.get("topic", ""))
    for r, n in zip(c.get("referrals", []), p.get("rn", [])):
        r["name"] = n
    if p.get("msgs"):
        c["msgs"] = p["msgs"]
    if p.get("nt"):
        c["nt"] = p["nt"]
    if p.get("ser"):
        c["ser"] = p["ser"]
    if p.get("code"):
        c["code"] = p["code"]
    cap = p.get("cap", {})
    for cl in c.get("clips", []):
        if str(cl.get("n")) in cap:
            cl["caption"] = cap[str(cl.get("n"))]
    return c


def dump(c: dict, code: str | None = None) -> str:
    """dict เต็ม -> ข้อความไฟล์ (ส่วนลับเข้ารหัส) · ใส่ code ได้เมื่อรู้รหัสลูกค้า (เพิ่มกุญแจฝั่งลูกค้า)"""
    key = mk()
    c = copy.deepcopy(c)
    dk, kc = c.pop("_dk", None), c.pop("_kc", None)
    if not key:  # ไม่มีกุญแจ (เช่น รันในเครื่องทดสอบ) -> เขียนแบบเดิม (ไม่เก็บรหัสลูกค้าแบบอ่านออก)
        c.pop("code", None)
        return json.dumps(c, ensure_ascii=False, indent=1)
    dk = dk or os.urandom(32)
    p = {"customer": c.get("customer", ""), "qt": {}, "rn": [], "cap": {}}
    if c.get("contact"):
        p["contact"] = c.pop("contact")
    c["customer"] = LOCK
    for q in c.get("queue", []):
        if q.get("topic"):
            p["qt"][q.get("rid", "")] = q.pop("topic")
    for r in c.get("referrals", []):
        p["rn"].append(r.pop("name", ""))
    for cl in c.get("clips", []):
        if cl.get("caption"):
            p["cap"][str(cl.get("n"))] = cl.pop("caption")
    if c.get("msgs"):
        p["msgs"] = c.pop("msgs")[-60:]
        c["msgw"] = p["msgs"][-1].get("f") == "c"  # มีข้อความลูกค้ารอร้านตอบ (ไม่บอกเนื้อหา)
    else:
        c.pop("msgs", None)
    if c.get("nt"):
        p["nt"] = c.pop("nt")
    if c.get("ser"):  # ความจำซีรีส์ของลูกค้า (เรื่องย่อแต่ละตอน)
        p["ser"] = c.pop("ser")
    c.pop("ser", None)
    cc = norm(code) if code else c.pop("code", None)  # รหัสลูกค้า (เข้ารหัสไว้ ให้หลังร้านเปิดดูได้)
    c.pop("code", None)
    if cc:
        p["code"] = cc
    c["enc"] = _wrap(dk, json.dumps(p, ensure_ascii=False).encode())
    c["ko"] = _wrap(key, dk)
    if code:
        kc = _wrap(code_key(code), dk)
    if kc:
        c["kc"] = kc
    return json.dumps(c, ensure_ascii=False, indent=1)


def save(path: Path, c: dict, code: str | None = None):
    Path(path).write_text(dump(c, code), "utf-8")


INBOX = ROOT / "customers" / "_inbox.json"


def inbox_load() -> list:
    """ข้อความจากผู้ที่ยังไม่มีบัญชี (แชทบอท -> ส่งถึงร้าน) เข้ารหัสด้วยกุญแจร้านทั้งไฟล์"""
    if not INBOX.exists():
        return []
    j = json.loads(INBOX.read_text("utf-8"))
    key = mk()
    return json.loads(_unwrap(key, j["enc"])) if key and j.get("enc") else []


def inbox_save(items: list):
    key = mk()
    if not key:
        return
    INBOX.write_text(json.dumps({"enc": _wrap(key, json.dumps(items[-200:], ensure_ascii=False).encode())}), "utf-8")
