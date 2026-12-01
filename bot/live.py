"""รายงานสถานะสดให้หน้า Robot Studio (GitHub Pages) ผ่าน GitHub Issue ที่ติดป้าย live-status
หน้าเว็บอ่านด้วย api.github.com (repo สาธารณะ) — ห้ามใส่ข้อมูลลับในนี้เด็ดขาด"""
import json
import os
import re
import time
import requests

REPO = os.getenv("GITHUB_REPOSITORY", "")
TOKEN = os.getenv("GITHUB_TOKEN", "")
API = "https://api.github.com"
STAGES = [("📈", "🚀"), ("🔎", "📚"), ("📝", "↩️"), ("🔤",), ("🎙️",), ("🎞️", "👁️", "🔍"), ("✂️", "🎵", "🧪", "✅ ได้"),
          ("📤", "🎉", "⏸️")]
SCHEDULE = ["06:40", "11:40", "18:40"]
_S = {"num": None, "stage": -1, "last": 0.0, "log": [], "topic": "", "title": "", "started": 0, "off": False, "posted": False}
LABEL = "live-client" if os.getenv("CLIENT_ORDER") else "live-status"  # งานลูกค้ามีห้องหุ่นยนต์แยกของตัวเอง
_SECRETISH = re.compile(r"(EAA[A-Za-z0-9]{10,}|AIza[0-9A-Za-z_\-]{10,}|sk-ant-[\w\-]+|🔑.*)")


def _h():
    return {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}


def _issue() -> int | None:
    if _S["off"] or not (REPO and TOKEN):
        return None
    if _S["num"]:
        return _S["num"]
    try:
        r = requests.get(f"{API}/repos/{REPO}/issues", headers=_h(), timeout=15,
                         params={"labels": LABEL, "state": "open", "per_page": 1})
        items = r.json() if r.status_code == 200 else []
        if items:
            _S["num"] = items[0]["number"]
        else:
            r = requests.post(f"{API}/repos/{REPO}/issues", headers=_h(), timeout=15, json={
                "title": "🤖 Robot Studio — สถานะสด (อัปเดตอัตโนมัติ)" + (" · ห้องลูกค้า" if LABEL != "live-status" else ""), "labels": [LABEL],
                "body": "{}"})
            _S["num"] = r.json().get("number")
    except Exception as e:
        print(f"[live] ปิดการรายงานสด: {e}", flush=True)
        _S["off"] = True
    return _S["num"]


def _recent(n=6):
    try:
        from . import pipeline
        h = json.load(open(pipeline.HISTORY, encoding="utf-8"))
    except Exception:
        return []
    return [{"title": x.get("title"), "duration": x.get("duration"), "time": x.get("time"),
             "fb": bool(x.get("facebook"))} for x in h[-n:]][::-1]


def push(state: str, force: bool = False):
    num = _issue()
    if not num:
        return
    now = time.time()
    if not force and now - _S["last"] < 40:
        return
    _S["last"] = now
    data = {"state": state, "stage": _S["stage"], "topic": _S["topic"], "title": _S["title"],
            "log": _S["log"][-8:], "started": _S["started"], "updated": now, "schedule": SCHEDULE,
            "run": f"https://github.com/{REPO}/actions/runs/{os.getenv('GITHUB_RUN_ID', '')}",
            "recent": _recent(), "posted": _S["posted"], "page": os.getenv("PAGE_NAME", "สาระสะดุ้ง")}
    if os.getenv("CLIENT_ORDER"):  # งานลูกค้า: หุ่นยนต์ทำงานให้เห็น แต่ซ่อนหัวข้อ/รายละเอียดของลูกค้า
        data.update(topic="", title="", recent=[], page="", client=True, client_id=os.getenv("CLIENT_ORDER"),
                    log=[re.sub(r"\] (\S+).*", r"] \1 กำลังทำงานให้คุณ", x) for x in _S["log"][-8:]])
    body = "สถานะนี้อัปเดตอัตโนมัติให้หน้า Robot Studio ห้ามแก้ไข\n\n```json\n" + \
           json.dumps(data, ensure_ascii=False) + "\n```"
    try:
        requests.patch(f"{API}/repos/{REPO}/issues/{num}", headers=_h(), json={"body": body}, timeout=15)
    except Exception as e:
        print(f"[live] อัปเดตไม่ได้: {e}", flush=True)


def start():
    _S.update(stage=-1, log=[], topic="", title="", started=time.time(), posted=False)
    push("running", force=True)


def on_log(line: str):
    """เรียกทุกครั้งที่ agent เขียน log — แปลงเป็นขั้นตอนของหุ่นยนต์"""
    if _S["off"] or not TOKEN:
        return
    clean = _SECRETISH.sub("", line).strip()
    if "🔑" not in line and clean.split("] ", 1)[-1].strip() and not clean.endswith("]"):
        _S["log"].append(clean[:160])
    msg = line.split("] ", 1)[-1]
    if msg.startswith("🎉"):
        _S["posted"] = True
    m = re.match(r"📝 บท: (.+?) \(", msg)
    if m:
        _S["title"] = m.group(1)
    m = re.match(r"🚀 เริ่มงาน — หัวข้อที่เจ้าของเพจกำหนด: (.+?) \|", msg)
    if m:
        _S["topic"] = m.group(1)
    new = _S["stage"]
    for i, keys in enumerate(STAGES):
        if any(msg.startswith(k) for k in keys):
            new = i
            break
    changed = new > _S["stage"] or (new == 0 and _S["stage"] < 0)
    if new != _S["stage"] and (new > _S["stage"] or new <= 1):
        _S["stage"] = new
    push("running", force=changed)


def finish(ok: bool):
    if ok:
        _S["stage"] = 7
    push("done" if ok else "error", force=True)
