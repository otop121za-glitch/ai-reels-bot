"""อัปโหลดลง Facebook Page Reels ผ่าน Reels Publishing API (start -> upload -> finish)"""
import time
from pathlib import Path
import requests
from . import config


def _graph(path: str) -> str:
    return f"https://graph.facebook.com/{config.FB_API_VERSION}/{path}"


def page_token() -> str:
    """รับได้ทั้ง Page Token และ User Token (ระบบจะแลกเป็น Page Token ให้เอง)
    ไม่พิมพ์รหัสออก log เด็ดขาด"""
    tok = config.FB_PAGE_TOKEN
    r = requests.get(_graph("me"), params={"fields": "id", "access_token": tok}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"รหัส Facebook ใช้ไม่ได้: {r.json().get('error', {}).get('message', r.text)[:200]}")
    if r.json().get("id") == config.FB_PAGE_ID:
        return tok  # เป็น Page Token อยู่แล้ว
    r = requests.get(_graph(config.FB_PAGE_ID), params={"fields": "access_token",
                     "access_token": tok}, timeout=30)
    pt = r.json().get("access_token")
    err = r.json().get("error", {}).get("message", r.text)[:200]
    if not pt:  # เพจที่เพิ่มทีหลัง: ดึงจากรายการเพจของบัญชีแทน
        r = requests.get(_graph("me/accounts"), params={"fields": "id,access_token", "limit": 100,
                                                         "access_token": tok}, timeout=30)
        pt = next((x.get("access_token") for x in r.json().get("data", []) if x.get("id") == config.FB_PAGE_ID), None)
    if not pt:
        raise RuntimeError("แลก Page Token ไม่ได้: " + err)
    print("[facebook] ใช้ User Token -> แลกเป็น Page Token ของเพจแล้ว", flush=True)
    return pt


def check() -> dict:
    """เช็กการเชื่อมต่อเพจ (ไม่โพสต์อะไร)"""
    try:  # แสดงทุกเพจที่ token นี้เข้าถึงได้ (ไว้หา page id ของเพจใหม่) — ไม่แสดง token
        r = requests.get(_graph("me/accounts"), params={"fields": "name,id,tasks", "limit": 50,
                                                         "access_token": config.FB_PAGE_TOKEN}, timeout=30)
        for pg in r.json().get("data", []):
            print(f"📄 เพจที่เข้าถึงได้: {pg.get('name')} | id={pg.get('id')} | สิทธิ์={','.join(pg.get('tasks', []))}", flush=True)
        if "error" in r.json():
            print(f"[facebook] me/accounts: {r.json()['error'].get('message')}", flush=True)
    except Exception as e:
        print(f"[facebook] me/accounts: {e}", flush=True)
    try:  # อายุของ token (ไม่แสดงตัว token)
        d = requests.get(_graph("debug_token"), params={"input_token": config.FB_PAGE_TOKEN,
                                                        "access_token": config.FB_PAGE_TOKEN}, timeout=30).json().get("data", {})
        import datetime as _dt
        ex = d.get("expires_at", 0)
        print("🔑 token หมดอายุ:", "ไม่หมดอายุ" if ex == 0 else _dt.datetime.utcfromtimestamp(ex).strftime("%Y-%m-%d %H:%M UTC"),
              "| สิทธิ์ข้อมูลหมด:", _dt.datetime.utcfromtimestamp(d.get("data_access_expires_at", 0)).strftime("%Y-%m-%d"),
              flush=True)
    except Exception as e:
        print(f"[facebook] debug_token: {e}", flush=True)
    if not config.FB_PAGE_ID:
        return {"note": "ยังไม่มี page id"}
    tok = page_token()
    r = requests.get(_graph(config.FB_PAGE_ID), params={"fields": "name,id", "access_token": tok}, timeout=30)
    out = r.json()
    try:  # ทดสอบสิทธิ์โพสต์ Reels: เปิด session อัปโหลดเปล่าๆ (ไม่โพสต์อะไร)
        t = requests.post(_graph(f"{config.FB_PAGE_ID}/video_reels"),
                          json={"upload_phase": "start", "access_token": tok}, timeout=30).json()
        out["can_post_reels"] = bool(t.get("video_id"))
        if not t.get("video_id"):
            out["post_error"] = t.get("error", {}).get("message", "")[:300]
    except Exception as e:
        out["post_error"] = str(e)[:200]
    return out


def publish_reel(video: Path, description: str, state: str = "PUBLISHED", cover: str | None = None) -> dict:
    if not (config.FB_PAGE_ID and config.FB_PAGE_TOKEN):
        raise RuntimeError("ยังไม่ได้ตั้ง FB_PAGE_ID / FB_PAGE_TOKEN")
    token = page_token()

    # 1) เริ่ม session
    r = requests.post(_graph(f"{config.FB_PAGE_ID}/video_reels"),
                      json={"upload_phase": "start", "access_token": token}, timeout=30)
    r.raise_for_status()
    start = r.json()
    video_id = start["video_id"]
    upload_url = start.get("upload_url") or \
        f"https://rupload.facebook.com/video-upload/{config.FB_API_VERSION}/{video_id}"

    # 2) อัปโหลดไฟล์ไปที่ rupload.facebook.com
    size = video.stat().st_size
    with open(video, "rb") as f:
        r = requests.post(
            upload_url,
            headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
            data=f, timeout=600)
    r.raise_for_status()

    # 3) เผยแพร่
    r = requests.post(_graph(f"{config.FB_PAGE_ID}/video_reels"), params={
        "access_token": token, "video_id": video_id, "upload_phase": "finish",
        "video_state": state, "description": description}, timeout=60)
    r.raise_for_status()
    res = {"video_id": video_id, "finish": r.json(), "status": wait_status(video_id, token)}
    if cover and Path(cover).exists():
        res["thumbnail"] = set_thumbnail(video_id, Path(cover), token)
    return res


def set_thumbnail(video_id: str, img: Path, token: str) -> str:
    """ตั้งภาพปก Reels (ถ้า Facebook ไม่รับ ก็ไม่เป็นไร คลิปยังโพสต์ปกติ)"""
    for _ in range(3):
        try:
            with open(img, "rb") as f:
                r = requests.post(_graph(f"{video_id}/thumbnails"), data={"access_token": token, "is_preferred": "true"},
                                  files={"source": (img.name, f, "image/jpeg")}, timeout=60)
            if r.status_code == 200:
                print("[facebook] ตั้งภาพปกคลิปแล้ว", flush=True)
                return "ok"
            msg = r.json().get("error", {}).get("message", r.text[:120])
        except Exception as e:
            msg = str(e)
        print(f"[facebook] ตั้งภาพปกไม่ได้: {msg}", flush=True)
        time.sleep(10)
    return f"failed: {msg[:120]}"


def wait_status(video_id: str, token: str, tries: int = 20) -> dict:
    """เช็กสถานะประมวลผลวิดีโอ (ไม่บังคับ แต่ช่วยดูว่า error ไหม)"""
    st = {}
    for _ in range(tries):
        r = requests.get(_graph(video_id), params={"fields": "status",
                         "access_token": token}, timeout=30)
        st = r.json().get("status", {})
        if st.get("video_status") in ("ready", "error") or \
                st.get("publishing_phase", {}).get("status") == "complete":
            break
        time.sleep(6)
    return st


def recent_status(limit: int = 5) -> list:
    """สถานะ Reels ล่าสุดของเพจ (ไม่แสดงรหัส)"""
    tok = page_token()
    r = requests.get(_graph(f"{config.FB_PAGE_ID}/video_reels"), params={
        "fields": "id,description,created_time,permalink_url,status,published", "limit": limit,
        "access_token": tok}, timeout=30)
    return r.json().get("data", r.json())


def set_branding(profile: Path, cover: Path) -> dict:
    """ตั้งรูปโปรไฟล์ + ภาพปกของเพจ (ต้องมีสิทธิ์จัดการข้อมูลเพจ)"""
    tok, out = page_token(), {}
    with open(profile, "rb") as f:
        r = requests.post(_graph(f"{config.FB_PAGE_ID}/picture"), data={"access_token": tok},
                          files={"source": f}, timeout=120)
    out["profile"] = r.json()
    with open(cover, "rb") as f:
        r = requests.post(_graph(f"{config.FB_PAGE_ID}/photos"), data={"access_token": tok, "published": "false"},
                          files={"source": f}, timeout=120)
    ph = r.json()
    out["cover_upload"] = {k: ph.get(k) for k in ("id", "error") if k in ph}
    if ph.get("id"):
        r = requests.post(_graph(config.FB_PAGE_ID), data={"access_token": tok, "cover": ph["id"],
                          "offset_y": 50}, timeout=60)
        out["cover"] = r.json()
    return out
