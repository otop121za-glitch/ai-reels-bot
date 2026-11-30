"""ดึงสถิติจริงจาก Facebook: ผู้ติดตามแต่ละเพจ + ยอดดู/การมีส่วนร่วมของแต่ละคลิป -> docs/stats.json (ไม่มีข้อมูลลับ)"""
import json, os, sys, time
from pathlib import Path
import requests
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import config, facebook  # noqa: E402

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
            tok = facebook.page_token()
            j = get(p["page_id"], tok, fields="followers_count,fan_count")
            info["followers"] = j.get("followers_count", j.get("fan_count"))
            j = get(f"{p['page_id']}/video_reels", tok, fields="id,created_time", limit=50)
            for v in j.get("data", []):
                info["reels"][v["id"]] = reel_stats(v["id"], tok, notes)
        except Exception as e:
            notes.add(str(e)[:160])
        tv = sum(r["views"] for r in info["reels"].values())
        info["total_views"] = tv
        info["engagement"] = sum(r["likes"] + r["comments"] + r["shares"] for r in info["reels"].values())
        info["est_thb"] = [round(tv / 1000 * RPM_USD[0] * THB, 2), round(tv / 1000 * RPM_USD[1] * THB, 2)]
        info["notes"] = sorted(notes)
        out["pages"][p["key"]] = info
        print(f"{p['name']}: ผู้ติดตาม {info['followers']} · {len(info['reels'])} คลิป · วิว {tv} · {sorted(notes)}", flush=True)
    (ROOT / "docs").mkdir(exist_ok=True)
    json.dump(out, open(ROOT / "docs" / "stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
