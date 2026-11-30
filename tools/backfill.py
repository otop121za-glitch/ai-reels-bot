"""เติมภาพปก + ไฟล์คลิปให้คลิปเก่าในประวัติ (ดึงจาก Artifacts ที่ GitHub เก็บไว้ 14 วัน) — รันใน Actions"""
import io, json, os, subprocess, sys, zipfile
from pathlib import Path
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import media  # noqa: E402

REPO, TOKEN = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
H = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}
ROOT = Path(__file__).resolve().parent.parent
pages = json.load(open(ROOT / "pages.json", encoding="utf-8"))
hist_files = {p["key"]: ROOT / ("history.json" if p["key"] == "sara" else f"history/{p['key']}.json") for p in pages}
hists = {k: json.load(open(f, encoding="utf-8")) for k, f in hist_files.items() if f.exists()}
need = {e["video"]: (k, e) for k, h in hists.items() for e in h
        if e.get("video") and (not e.get("thumb") or not e.get("media"))}
print(f"คลิปที่ต้องเติม: {len(need)}")
tmp = ROOT / "output" / "bf"
tmp.mkdir(parents=True, exist_ok=True)
page = 1
while need:
    r = requests.get(f"https://api.github.com/repos/{REPO}/actions/artifacts", headers=H,
                     params={"per_page": 100, "page": page}, timeout=30).json()
    arts = r.get("artifacts", [])
    if not arts:
        break
    for a in arts:
        if a.get("expired") or not a["name"].startswith("reel-"):
            continue
        z = requests.get(a["archive_download_url"], headers=H, timeout=300)
        if z.status_code != 200:
            continue
        with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
            for n in zf.namelist():
                if n not in need:
                    continue
                key, e = need.pop(n)
                mp4 = tmp / n
                mp4.write_bytes(zf.read(n))
                if not e.get("thumb"):
                    tp = ROOT / "docs" / "thumbs" / f"{key}-{mp4.stem}.jpg"
                    tp.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1.2", "-i", str(mp4), "-frames:v", "1",
                                    "-vf", "scale=256:-2", "-q:v", "6", str(tp)], check=False)
                    if tp.exists():
                        e["thumb"] = f"thumbs/{tp.name}"
                if not e.get("media"):
                    url = media.upload(mp4, f"{key}-{n}")
                    if url:
                        e["media"] = url
                print(f"✅ {key}: {e.get('title')} thumb={bool(e.get('thumb'))} media={bool(e.get('media'))}", flush=True)
                mp4.unlink()
    page += 1
for k, h in hists.items():
    json.dump(h, open(hist_files[k], "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"ไม่พบไฟล์ (เก่าเกิน 14 วัน): {list(need)}")
