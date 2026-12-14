"""ดึงสถิติจริงจาก Facebook: ผู้ติดตามแต่ละเพจ + ยอดดู/การมีส่วนร่วมของแต่ละคลิป -> docs/stats.json (ไม่มีข้อมูลลับ)"""
import json, os, sys, time
from pathlib import Path
import requests
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import config, facebook, alerts, youtube  # noqa: E402

G = f"https://graph.facebook.com/{config.FB_API_VERSION}"
# ประมาณรายได้ Reels ต่อ 1,000 วิว (ครีเอเตอร์ใหม่ ผู้ชมไทย) — เป็นการประมาณคร่าวๆ เท่านั้น
RPM_USD = (0.02, 0.05)
THB = 35


def get(path, tok, **params):
    r = requests.get(f"{G}/{path}", params={"access_token": tok, **params}, timeout=30)
    j = r.json()
    if "error" in j:
        raise RuntimeError(j["error"].get("message", "error")[:160])
    return j


YT = {}  # page_key -> {"tok":..., "channel":{...}}


def yt_get(key, path, **params):
    c = YT.setdefault(key, {})
    if "tok" not in c:
        c["tok"] = youtube._access(key) if youtube.enabled(key) else None
        if c["tok"]:
            j = yt_get(key, "channels", part="snippet,statistics", mine="true")
            it = (j.get("items") or [{}])[0]
            sn, st = it.get("snippet", {}), it.get("statistics", {})
            c["channel"] = {"title": sn.get("title"), "subs": int(st.get("subscriberCount", 0) or 0),
                            "views": int(st.get("viewCount", 0) or 0), "videos": int(st.get("videoCount", 0) or 0),
                            "id": it.get("id"),
                            "url": f"https://www.youtube.com/{sn['customUrl']}" if sn.get("customUrl")
                            else f"https://www.youtube.com/channel/{it.get('id', '')}"}
    if not c["tok"]:
        return {}
    r = requests.get(f"https://www.googleapis.com/youtube/v3/{path}", params=params, timeout=30,
                     headers={"Authorization": f"Bearer {c['tok']}"})
    r.raise_for_status()
    return r.json()


def yt_page(p, info, notes):
    """ช่อง YouTube ของเพจนี้ + สถิติคลิป (นับรวมในยอดดู/การมีส่วนร่วม)"""
    try:
        yt_get(p["key"], "channels", part="id", mine="true")
        ch = YT.get(p["key"], {}).get("channel")
        if not ch:
            return
        info["youtube"] = ch
        if info.get("followers") is None:
            info["followers"] = ch["subs"]
        f = ROOT / ("history.json" if p["key"] == "sara" else f"history/{p['key']}.json")
        h = json.load(open(f, encoding="utf-8")) if f.exists() else []
        ids = [e["youtube"]["video_id"] for e in h if (e.get("youtube") or {}).get("video_id")][-50:]
        if not ids:
            return
        for v in yt_get(p["key"], "videos", part="statistics,status", id=",".join(ids)).get("items", []):
            s = v.get("statistics", {})
            info["reels"][v["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                                      "comments": int(s.get("commentCount", 0)), "shares": 0, "reach": 0,
                                      "privacy": v.get("status", {}).get("privacyStatus"), "yt": True}
    except Exception as e:
        notes.add(f"youtube: {str(e)[:120]}")


def reel_stats(vid, tok, notes):
    s = {}
    for metric in ("blue_reels_play_count", "fb_reels_total_plays", "post_impressions_unique",
                   "post_video_avg_time_watched", "post_video_social_actions", "post_video_likes_by_reaction_type"):
        try:  # ถามทีละตัว: ตัวไหนใช้ไม่ได้ก็ข้าม ไม่ทำให้ตัวอื่นพัง
            j = get(f"{vid}/video_insights", tok, metric=metric)
            for m in j.get("data", []):
                s[m["name"]] = (m.get("values") or [{}])[0].get("value")
        except Exception as e:
            notes.add(f"{metric}: {str(e)[:60]}")
    if not (s.get("blue_reels_play_count") or s.get("fb_reels_total_plays")):
        try:
            s["views_field"] = get(vid, tok, fields="views").get("views")
        except Exception:
            pass
    try:
        j = get(vid, tok, fields="likes.summary(true).limit(0),comments.summary(true).limit(0)")
        s["likes"] = j.get("likes", {}).get("summary", {}).get("total_count")
        s["comments"] = j.get("comments", {}).get("summary", {}).get("total_count")
    except Exception as e:
        notes.add(f"likes/comments: {e}")
    views = s.get("blue_reels_play_count") or s.get("fb_reels_total_plays") or s.get("views_field") or 0
    soc = s.get("post_video_social_actions") or {}
    reacts = s.get("post_video_likes_by_reaction_type") or {}
    likes = s.get("likes") if s.get("likes") is not None else (sum(reacts.values()) if isinstance(reacts, dict) else 0)
    shares = soc.get("SHARE", 0) if isinstance(soc, dict) else 0
    comments = s.get("comments") if s.get("comments") is not None else (soc.get("COMMENT", 0) if isinstance(soc, dict) else 0)
    reach = s.get("post_impressions_unique") or 0
    avg = s.get("post_video_avg_time_watched")
    return {"views": views or 0, "reach": reach, "likes": likes or 0, "comments": comments or 0, "shares": shares,
            "avg_watch_s": round(avg / 1000, 1) if isinstance(avg, (int, float)) and avg else None}


def main():
    pages = [p for p in json.load(open(ROOT / "pages.json", encoding="utf-8")) if p.get("enabled") and p.get("page_id")]
    out = {"updated": time.time(), "rpm_usd": RPM_USD, "thb_per_usd": THB, "pages": {}}
    for p in pages:
        config.FB_PAGE_ID = p["page_id"]
        notes = set()
        info = {"name": p["name"], "followers": None, "reels": {}}
        try:
            if not config.FB_ENABLED:
                raise RuntimeError("ปิดการเชื่อม Facebook ไว้ชั่วคราว")
            tok = facebook.page_token()
            j = get(p["page_id"], tok, fields="followers_count,fan_count")
            info["followers"] = j.get("followers_count", j.get("fan_count"))
            j = get(f"{p['page_id']}/video_reels", tok, fields="id,created_time", limit=50)
            for v in j.get("data", []):
                info["reels"][v["id"]] = reel_stats(v["id"], tok, notes)
        except Exception as e:
            notes.add(str(e)[:160])
        yt_page(p, info, notes)
        tv = sum(r["views"] for r in info["reels"].values())
        info["total_views"] = tv
        info["engagement"] = sum(r["likes"] + r["comments"] + r["shares"] for r in info["reels"].values())
        info["est_thb"] = [round(tv / 1000 * RPM_USD[0] * THB, 2), round(tv / 1000 * RPM_USD[1] * THB, 2)]
        info["notes"] = sorted(notes)
        out["pages"][p["key"]] = info
        print(f"{p['name']}: ผู้ติดตาม {info['followers']} · {len(info['reels'])} คลิป · วิว {tv} · {sorted(notes)}", flush=True)
    out["fb_enabled"] = config.FB_ENABLED
    watchdog(pages)
    (ROOT / "docs").mkdir(exist_ok=True)
    json.dump(out, open(ROOT / "docs" / "stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def watchdog(pages):
    """ตรวจสุขภาพระบบล่วงหน้า: token/สิทธิ์ใกล้หมด, เพจไม่มีคลิปใหม่นานผิดปกติ"""
    if not config.FB_ENABLED:
        print("🩺 ปิดการเชื่อม Facebook ไว้ — ข้ามการเช็ก token")
    run = f"https://github.com/{os.getenv('GITHUB_REPOSITORY', '')}/actions"
    try:
        if not config.FB_ENABLED:
            raise RuntimeError("skip")
        d = requests.get(f"{G}/debug_token", timeout=30, params={"input_token": config.FB_PAGE_TOKEN,
                                                                 "access_token": config.FB_PAGE_TOKEN}).json()
        if "error" in d or not d.get("data", {}).get("is_valid", False):
            msg = (d.get("error") or d.get("data", {}).get("error") or {}).get("message", "token ไม่ถูกต้อง")
            alerts.raise_alert("token", "ระบบ", msg, run)
        else:
            dd = d["data"]
            for k, label in (("expires_at", "token"), ("data_access_expires_at", "สิทธิ์อ่านข้อมูลเพจ")):
                ex = dd.get(k, 0)
                if ex and ex - time.time() < 14 * 86400:
                    days = max(0, int((ex - time.time()) / 86400))
                    alerts.raise_alert("token_soon", "ระบบ", f"{label} จะหมดในอีก {days} วัน", run)
            print(f"🩺 token ปกติ · สิทธิ์ข้อมูลเหลือ {int((dd.get('data_access_expires_at', 0) - time.time()) / 86400)} วัน")
    except Exception as e:
        print(f"[watchdog] เช็ก token ไม่ได้: {e}")
    for p in pages:
        f = ROOT / ("history.json" if p["key"] == "sara" else f"history/{p['key']}.json")
        try:
            h = json.load(open(f, encoding="utf-8"))
        except Exception:
            h = []
        last = max((e.get("time", 0) for e in h), default=0)
        nr = len(p.get("rounds", [0, 1, 2]))
        limit = 15 if nr >= 3 else 20 if nr == 2 else 30  # ชั่วโมง (rounds ว่าง = พักช่อง ไม่เตือน)
        if nr and last and time.time() - last > limit * 3600:
            alerts.raise_alert("stale", p["name"], f"คลิปล่าสุดเมื่อ {int((time.time() - last) / 3600)} ชั่วโมงก่อน", run)
        posted = [e for e in h[-3:] if e.get("facebook") or e.get("youtube")]
        if config.FB_ENABLED and len(h) >= 3 and not posted and h[-1].get("time", 0) > time.time() - 2 * 86400:
            alerts.raise_alert("post", p["name"], "3 คลิปล่าสุดไม่ได้ขึ้นเพจเลย", run)


if __name__ == "__main__":
    main()
