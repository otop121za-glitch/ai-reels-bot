"""ค้นหาหัวข้อที่กำลังเป็นกระแส (ใช้แค่ 'หัวข้อ' ไม่ดาวน์โหลดคลิปของคนอื่น)"""
import xml.etree.ElementTree as ET
import requests
from . import config


def google_trends(geo: str = None, limit: int = 15) -> list[dict]:
    geo = geo or config.TREND_GEO
    url = f"https://trends.google.com/trending/rss?geo={geo}"
    r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    root = ET.fromstring(r.content)
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for item in root.iter("item"):
        title = item.findtext("title", "").strip()
        traffic = item.findtext("ht:approx_traffic", "", ns)
        news = [n.findtext("ht:news_item_title", "", ns) for n in item.findall("ht:news_item", ns)]
        out.append({"source": "google", "title": title, "traffic": traffic,
                    "context": " | ".join(x for x in news if x)[:500]})
        if len(out) >= limit:
            break
    return out


def youtube_trending(limit: int = 10) -> list[dict]:
    if not config.YOUTUBE_API_KEY:
        return []
    r = requests.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "snippet,statistics", "chart": "mostPopular",
                "regionCode": config.TREND_GEO, "maxResults": limit,
                "key": config.YOUTUBE_API_KEY},
        timeout=20,
    )
    r.raise_for_status()
    return [{"source": "youtube", "title": v["snippet"]["title"],
             "traffic": v.get("statistics", {}).get("viewCount", ""),
             "context": v["snippet"].get("description", "")[:300]}
            for v in r.json().get("items", [])]


def get_trends() -> list[dict]:
    trends = []
    for fn in (google_trends, youtube_trending):
        try:
            trends += fn()
        except Exception as e:  # แหล่งใดล่มก็ข้ามไป
            print(f"[trends] {fn.__name__} failed: {e}")
    return trends
