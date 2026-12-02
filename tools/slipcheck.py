"""ตรวจสลิปโอนเงินอัตโนมัติ (เทียบกับฐานข้อมูลธนาคารผ่านผู้ให้บริการตรวจสลิป)

ตั้งค่าใน GitHub Secrets อย่างใดอย่างหนึ่ง (ไม่ใส่ในโค้ด):
  SLIPOK_API_KEY + SLIPOK_BRANCH   -> https://slipok.com
  EASYSLIP_API_KEY                 -> https://easyslip.com
ถ้าไม่ได้ตั้ง = คืน ok=None (ระบบทำงานแบบเดิม: เปิดเครดิตก่อน เจ้าของเช็กเอง)

ผลตรวจ: {"ok": True/False/None, "why": "...", "ref": transRef, "amount": float}
  True  = สลิปจริง ยอดตรง โอนเข้าบัญชีร้าน ไม่เคยใช้มาก่อน
  False = ปลอม/ซ้ำ/ยอดไม่ตรง/โอนผิดบัญชี -> ไม่ให้เครดิต
  None  = ตรวจไม่ได้ตอนนี้ (บริการล่ม โควตาหมด รูปไม่ชัด) -> ให้เจ้าของเช็กเอง
"""
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone

import requests

RECEIVER_LAST4 = os.getenv("SLIP_RECEIVER_LAST4", "2620")  # 4 ตัวท้ายพร้อมเพย์/บัญชีร้าน
MAX_AGE_H = float(os.getenv("SLIP_MAX_AGE_H", "48"))
TH = timezone(timedelta(hours=7))


def enabled() -> bool:
    return bool((os.getenv("SLIPOK_API_KEY") and os.getenv("SLIPOK_BRANCH")) or os.getenv("EASYSLIP_API_KEY"))


def _receiver_ok(receiver) -> bool | None:
    """เลขบัญชี/พร้อมเพย์ปลายทางบนสลิป (มักถูกปิดบางหลัก เช่น xxx-xxx-2620) ต้องลงท้ายด้วยเลขร้าน"""
    toks = [re.sub(r"[^0-9xX*]", "", t) for t in re.findall(r"[0-9xX*][0-9xX*\- ]{5,}[0-9]", json.dumps(receiver or {}))]
    toks = [t for t in toks if sum(ch.isdigit() for ch in t) >= 3]
    if not toks:
        return None  # สลิปไม่บอกเลขปลายทาง -> ตัดสินจากส่วนนี้ไม่ได้
    return any(t.endswith(RECEIVER_LAST4) for t in toks)


def _when(s) -> float | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=TH)).timestamp()
    except ValueError:
        return None


def _judge(ref, amount, receiver, when, expect: float, used: set) -> dict:
    out = {"ref": ref, "amount": amount}
    if not ref:
        return {**out, "ok": None, "why": "อ่านเลขอ้างอิงสลิปไม่ได้"}
    if ref in used:
        return {**out, "ok": False, "why": "สลิปนี้เคยใช้แล้ว"}
    if amount is not None and abs(float(amount) - float(expect)) > 0.009:
        return {**out, "ok": False, "why": f"ยอดในสลิป {amount:g} บาท ไม่ตรงกับ {expect:g} บาท"}
    if _receiver_ok(receiver) is False:
        return {**out, "ok": False, "why": "ไม่ได้โอนเข้าบัญชีของร้าน"}
    if when and time.time() - when > MAX_AGE_H * 3600:
        return {**out, "ok": False, "why": "สลิปเก่าเกินไป"}
    return {**out, "ok": True, "why": "สลิปถูกต้อง"}


def _slipok(img: bytes, expect: float, used: set) -> dict:
    r = requests.post(f"https://api.slipok.com/api/line/apikey/{os.environ['SLIPOK_BRANCH']}",
                      headers={"x-authorization": os.environ["SLIPOK_API_KEY"]},
                      files={"files": ("slip.jpg", img, "image/jpeg")},
                      data={"log": "true", "amount": f"{expect:g}"}, timeout=40)
    try:
        j = r.json()
    except ValueError:
        return {"ok": None, "why": f"บริการตรวจสลิปตอบผิดปกติ (HTTP {r.status_code})"}
    d = j.get("data") or {}
    if r.ok and j.get("success") and d.get("success", True):
        when = _when(d.get("transTimestamp")) or _when(f"{d.get('transDate', '')[:4]}-{d.get('transDate', '')[4:6]}-"
                                                         f"{d.get('transDate', '')[6:8]}T{d.get('transTime', '')}" if d.get("transDate") else None)
        return _judge(d.get("transRef"), d.get("amount"), d.get("receiver"), when, expect, used)
    code = j.get("code") or d.get("code")
    msg = str(j.get("message") or d.get("message") or "")[:120]
    bad = {1012: "สลิปนี้เคยใช้แล้ว", 1013: "ยอดในสลิปไม่ตรงกับแพ็กที่ซื้อ", 1014: "ไม่ได้โอนเข้าบัญชีของร้าน"}
    if code in bad:
        return {"ok": False, "why": bad[code], "ref": d.get("transRef")}
    return {"ok": None, "why": f"ตรวจอัตโนมัติไม่ได้ ({code or r.status_code}: {msg})"}


def _easyslip(img: bytes, expect: float, used: set) -> dict:
    r = requests.post("https://developer.easyslip.com/api/v1/verify",
                      headers={"Authorization": f"Bearer {os.environ['EASYSLIP_API_KEY']}"},
                      files={"file": ("slip.jpg", img, "image/jpeg")}, data={"checkDuplicate": "true"}, timeout=40)
    try:
        j = r.json()
    except ValueError:
        return {"ok": None, "why": f"บริการตรวจสลิปตอบผิดปกติ (HTTP {r.status_code})"}
    if j.get("status") == 200:
        d = j.get("data") or {}
        amt = (d.get("amount") or {}).get("amount") if isinstance(d.get("amount"), dict) else d.get("amount")
        return _judge(d.get("transRef"), amt, d.get("receiver"), _when(d.get("date")), expect, used)
    msg = str(j.get("message") or "")
    if msg == "duplicate_slip":
        return {"ok": False, "why": "สลิปนี้เคยใช้แล้ว"}
    if msg == "slip_not_found":
        return {"ok": False, "why": "ไม่พบรายการโอนนี้ในระบบธนาคาร (สลิปอาจไม่ถูกต้อง)"}
    return {"ok": None, "why": f"ตรวจอัตโนมัติไม่ได้ ({msg or r.status_code})"}


def check(img: bytes | None, expect: float, used: set) -> dict:
    if not enabled():
        return {"ok": None, "why": "ยังไม่ได้เปิดระบบตรวจสลิปอัตโนมัติ"}
    if not img:
        return {"ok": None, "why": "ไม่มีรูปสลิปแนบมา"}
    try:
        if os.getenv("SLIPOK_API_KEY") and os.getenv("SLIPOK_BRANCH"):
            return _slipok(img, expect, used)
        return _easyslip(img, expect, used)
    except requests.RequestException as e:
        return {"ok": None, "why": f"ต่อบริการตรวจสลิปไม่ได้ ({type(e).__name__})"}
