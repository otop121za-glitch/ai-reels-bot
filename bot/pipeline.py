"""รวมทุกขั้นตอน: เทรนด์ -> บท -> เสียง -> ฟุตเทจ -> ตัดต่อ -> โพสต์ Reels"""
import os
import re
import json
import time
import traceback
from datetime import datetime
from pathlib import Path
from . import config, trends, script_gen, tts, footage, editor, facebook

HISTORY = config.BASE_DIR / ("history.json" if config.PAGE_KEY == "sara" else f"history/{config.PAGE_KEY}.json")
JOBS: dict[str, dict] = {}  # สถานะงานสำหรับหน้าเว็บ


def load_history() -> list[dict]:
    return json.loads(HISTORY.read_text("utf-8")) if HISTORY.exists() else []


def save_history(item: dict):
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    h = load_history()
    h.append(item)
    HISTORY.write_text(json.dumps(h, ensure_ascii=False, indent=2), "utf-8")


def _log(job: dict, msg: str):
    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    print(line, flush=True)
    job["log"].append(line)
    try:
        from . import live
        live.on_log(line)
    except Exception:
        pass


def produce_video(job: dict, sc: dict, work: Path, name: str) -> dict:
    """บท (dict มี title/scenes/caption/hashtags/highlights) -> คลิป .mp4 ตัดต่อแบบมืออาชีพ"""
    used, scene_files, narration, durs, timeline, t = set(), [], [], [], [], 0.0
    first_bg = None
    n = len(sc["scenes"])
    theme = [t.strip() for t in sc.get("theme", []) if str(t).strip()] if isinstance(sc.get("theme"), list) \
        else [t.strip() for t in str(sc.get("theme", "")).split(",") if t.strip()]
    tts.reset_voice()
    from . import drama
    cast = drama.normalize_cast(sc.get("cast")) if (config.VIDEO_STYLE == "drama" or (sc.get("cast") and config.VIDEO_STYLE != "footage")) else None
    editor.DRAMA = None
    if cast:
        _log(job, "🎭 นักแสดง: " + ", ".join(f"{c['name']}({'ช' if c['gender'] == 'male' else 'ญ'}·{c['accessory']})"
                                            for c in cast))
    spans = []
    # ขั้น 1: พากย์เสียงทุกฉากก่อน (เร็ว และต้องเรียงลำดับเพื่อล็อกเสียงตัวละคร) -> รู้ความยาวทุกฉาก
    plans = []

    def voice(i):
        s = sc["scenes"][i]
        raw = work / f"a{i}.mp3"
        if cast:
            v, pitch, rate = drama.voice_for(cast, s.get("speaker", ""))
            return tts.speak_as(tts.speakable(s), raw, v, pitch, rate, key=str(s.get("speaker", "narrator")))
        return tts.speak(tts.speakable(s), raw)

    # ฉากแรกพากย์ก่อนเพื่อล็อกเสียง ที่เหลือพากย์พร้อมกัน 4 ฉาก
    _log(job, f"🎙️ พากย์เสียง {n} ฉาก")
    spoken_all = [voice(0)] if n else []
    if n > 1:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1 if cast else max(1, int(os.getenv("TTS_WORKERS", "4")))) as ex:
            spoken_all += list(ex.map(voice, range(1, n)))
    for i, s in enumerate(sc["scenes"]):
        spoken = spoken_all[i]
        dur = round(spoken + (0.12 if i < n - 1 else 1.4), 3)  # พูดต่อเนื่อง, ท้ายคลิปเผื่อการ์ดปิด
        spans.append((t, t + spoken, str(s.get("speaker", "")).lower()))
        pad = work / f"a{i}.wav"
        editor.pad_audio(work / f"a{i}.mp3", dur, pad)
        lens = editor.plan_shots(dur)
        if i < n - 1:
            lens[-1] += editor.T  # เผื่อช่วงทรานซิชัน
        plans.append((i, s, lens))
        narration.append(pad)
        durs.append(dur)
        timeline.append({"text": s["text"], "start": t, "dur": dur})
        t += dur

    # ขั้น 2: หาภาพ + ทำช็อตของแต่ละฉากพร้อมกัน 2 ฉาก (เดิมทำทีละฉาก) -> เร็วขึ้นเกือบเท่าตัว
    # รูปสินค้าจริงของลูกค้า (ถ้าแนบมา): ใส่ในฉากแรก ฉากท้าย และทุก 3 ฉาก (ภาพลอยเด่น + พื้นหลังเบลอ)
    prod = [Path(x) for x in os.getenv("CLIENT_IMAGES", "").split(",") if x and Path(x).exists()]
    if prod and os.getenv("CLIENT_IMAGES_MODE") == "steps":  # ภาพหน้าจอสอนใช้: เรียงตามลำดับ กระจายทั้งคลิป
        m = min(len(prod), n)
        prod_at = {round(x * (n - 1) / max(1, m - 1)): prod[x] for x in range(m)}
    elif prod and os.getenv("CLIENT_IMAGES_MODE") == "dense":  # ขายของ/รีวิวชุด: รูปสินค้าจริงเกือบทุกฉาก (ฉากเว้นฉาก)
        prod_at = {k: prod[x % len(prod)] for x, k in enumerate(sorted({0, n - 1, *range(2, n - 1, 2)}))}
    else:
        prod_at = {k: prod[x % len(prod)] for x, k in enumerate(sorted({0, n - 1, *range(3, n - 1, 3)}))} if prod else {}
    if prod and len(prod) > len(prod_at) and os.getenv("CLIENT_IMAGES_MODE") != "steps":  # รูปเยอะ (สูงสุด 10) -> กระจายให้ได้ใช้ครบทุกรูป
        m = min(len(prod), n)
        prod_at = {round(x * (n - 1) / max(1, m - 1)): prod[x] for x in range(m)}

    def visuals(plan):
        i, s, lens = plan
        lens0 = list(lens)
        full = sum(lens)  # ความยาวฉากเต็ม (ต้องเท่าเดิมเสมอ ไม่งั้นทรานซิชันตอนรวมคลิปเพี้ยน)
        if i in prod_at:
            _log(job, f"🛍️ ฉาก {i + 1}: ใช้รูปสินค้าของลูกค้า")
            shot0 = work / f"shot{i}_p.mp4"
            editor.art_shot(prod_at[i], lens[0], i % 4, shot0)
            if len(lens) == 1:
                out = work / f"s{i}.mp4"
                editor.concat([shot0], out, work, f"scene{i}")
                editor.fit_length(out, full, work)
                return out, prod_at[i]
            lens = lens[1:]
        else:
            shot0 = None
        raw_kw = s.get("keywords") or sc.get("title", "nature")
        if isinstance(raw_kw, (list, tuple)):  # AI บางรุ่นส่งมาเป็นลิสต์ -> รวมเป็นข้อความ
            raw_kw = ",".join(str(x) for x in raw_kw)
        kws = [re.sub(r"[\[\]\"'{}]", "", k).strip() for k in str(raw_kw).split(",")]
        kws = [k for k in kws if k] or ["nature"]
        parts, first = ([shot0], prod_at[i]) if shot0 else ([], None)
        # ภาพตรงกับคำที่กำลังพูด: แบ่งบทของฉากตามเวลาของแต่ละช็อต -> ช็อตไหนก็ใช้ประโยคช่วงนั้นเลือกภาพ
        txt, tot, acc = str(s.get("text", "")), max(0.01, sum(lens) + (sum(lens0) - sum(lens) if shot0 else 0)), (lens0[0] if shot0 else 0.0)
        chunks = []
        for ln in lens:
            a, b = int(len(txt) * acc / tot), int(len(txt) * min(1.0, (acc + ln) / tot))
            a, b = max(0, a - 6), min(len(txt), b + 6)  # เผื่อคำคาบเกี่ยวช่วงต่อช็อต
            a = txt.rfind(" ", 0, a) + 1 if a > 0 else 0  # ตัดที่ช่องว่างระหว่างวลี ไม่ตัดกลางคำ
            sp = txt.find(" ", b)
            b = len(txt) if sp < 0 else sp
            chunks.append(txt[a:b].strip() or txt)
            acc += ln
        pname = (re.search(r"สินค้า\s*[:：]\s*([^\n,(]{2,40})", os.getenv("BRIEF", "")) or [None, ""])[1].strip()
        pkeys = [w for w in re.split(r"\s+", pname) if len(w) >= 2][:3]
        for j, ln in enumerate(lens):
            shot = work / f"shot{i}_{j}.mp4"
            if prod and pkeys and any(k in chunks[j] for k in pkeys):  # กำลังพูดถึงสินค้า -> โชว์รูปสินค้าจริงของลูกค้าเสมอ
                img = prod[(i + j) % len(prod)]
                _log(job, f"🛍️ ฉาก {i + 1} ช็อต {j + 1}: พูดถึง '{pname}' -> ใช้รูปสินค้าของลูกค้า")
                editor.art_shot(img, ln, (i + j) % 4, shot)
                first = first or img
                parts.append(shot)
                continue
            for attempt in range(3):  # ถ้า QA เจอภาพค้าง/ดำ เปลี่ยนฟุตเทจใหม่
                kw = kws[(j + attempt) % len(kws)]
                art = config.VIDEO_STYLE in ("animation", "drama")
                _log(job, f"🎞️ ฉาก {i + 1} ช็อต {j + 1}/{len(lens)}: {'ภาพการ์ตูน' if art else 'ฟุตเทจ'} '{kw}'"
                          + (f" (เปลี่ยนภาพ ครั้งที่ {attempt})" if attempt else ""))
                try:
                    clip = footage.get_clip(kw, ln, work / f"c{i}_{j}_{attempt}.{'jpg' if art else 'mp4'}", used, kws,
                                            theme, context=chunks[j], log=lambda m: _log(job, m), art=art)
                except footage.NoMatch:
                    # คลิปร้านลูกค้า: คลังภาพไม่มีภาพที่ตรงสินค้า -> ใช้รูปสินค้าของลูกค้า หรือการ์ดสินค้าแทนภาพมั่ว
                    img = prod[(i + j) % len(prod)] if prod else _product_card(work / f"card{i}_{j}.jpg", chunks[j])
                    _log(job, f"🛍️ ฉาก {i + 1} ช็อต {j + 1}: ไม่มีภาพในคลังที่ตรงสินค้า -> " + ("ใช้รูปสินค้าของลูกค้า" if prod else "ใช้การ์ดสินค้า"))
                    editor.art_shot(img, ln, (i + j) % 4, shot)
                    if j == 0 and first is None:
                        first = img
                    break
                if j == 0 and first is None:
                    first = clip
                if art:
                    editor.art_shot(clip, ln, (i + j) % 4, shot)
                    break  # ภาพนิ่ง + กล้องเคลื่อน: ไม่ต้องตรวจภาพค้าง
                if i == 0 and j == 0 and attempt == 0:
                    _log(job, f"📐 ฟุตเทจต้นฉบับ: {editor.probe_info(clip)}")
                editor.make_shot(clip, ln, (i + j) % 4, shot)
                issues = editor.qa_issues(shot)
                if not issues:
                    break
                _log(job, f"🔍 QA เจอ {', '.join(issues[:3])} -> เปลี่ยนฟุตเทจ")
            parts.append(shot)
        out = work / f"s{i}.mp4"
        editor.concat(parts, out, work, f"scene{i}")
        got = editor.fit_length(out, full, work)
        if abs(got - full) > 0.1:
            _log(job, f"⚠️ ฉาก {i + 1} ภาพยาว {got:.2f}/{full:.2f} วิ")
        return out, first

    from concurrent.futures import ThreadPoolExecutor
    workers = max(1, int(os.getenv("SCENE_WORKERS", "3")))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(visuals, plans))  # ผลเรียงตามลำดับฉากเสมอ
    scene_files = [r[0] for r in results]
    first_bg = results[0][1] if results else None

    _log(job, f"✂️ ตัดต่อรวม: ทรานซิชัน + ซับเด้ง + เสียงเอฟเฟกต์ (ยาว {t:.1f} วินาที)...")
    ass = work / "subs.ass"
    if cast:
        editor.DRAMA = {"cast": cast, "spans": spans, "lines": [str(x.get("speaker", "")).lower() for x in sc["scenes"]]}
    fx_times = editor.write_ass(timeline, sc.get("title", ""), t, ass, sc.get("highlights", []))
    final = config.OUTPUT_DIR / f"{name}.mp4"
    music = editor.pick_music(config.BASE_DIR / "music")
    mood = sc.get("music_mood", "chill")
    _log(job, f"🎵 เพลง: {Path(music).name if music else 'แต่งใหม่ อารมณ์ ' + mood} + เสียงเอฟเฟกต์")
    editor.assemble(scene_files, durs, narration, ass, final, work, music, mood, fx_times)
    cap = sc.get("caption", "").strip()
    tags = ["#" + str(h).strip().lstrip("#").replace(" ", "") for h in sc.get("hashtags", []) if str(h).strip()]
    tags = [h for h in dict.fromkeys(tags) if h not in cap]
    caption = (cap + ("\n\n" + " ".join(tags) if tags else "")).strip()
    try:
        editor.contact_sheet(final, config.OUTPUT_DIR / "preview.png", t)
        br = final.stat().st_size * 8 / max(t, 1) / 1e6
        _log(job, f"📊 บิตเรต {br:.1f} Mbps")
    except Exception as e:
        _log(job, f"⚠️ ทำภาพตัวอย่างไม่ได้: {e}")
    thumb, cover = None, None
    try:  # ภาพปกคลิปแบบเท่ๆ (ใช้เป็นปก Reels + โชว์ในหน้า Robot Studio)
        import subprocess
        bg = first_bg
        if bg is None or str(bg).endswith(".mp4"):
            bg = work / "cover_bg.jpg"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1.0", "-i", str(final), "-frames:v", "1",
                            str(bg)], check=True, timeout=60)
        cover = editor.make_cover(Path(bg), sc.get("title", ""), config.PAGE_KEY, config.PAGE_NAME,
                                  config.OUTPUT_DIR / f"{final.stem}-cover.jpg", work)
        _log(job, "🖼️ ทำภาพปกคลิปแล้ว")
    except Exception as e:
        _log(job, f"⚠️ ทำภาพปกไม่ได้: {e}")
        cover = None
    try:  # ภาพปกเล็ก ไว้โชว์ในหน้า Robot Studio (~20 KB)
        tdir = config.BASE_DIR / "docs" / "thumbs"
        tdir.mkdir(parents=True, exist_ok=True)
        tp = tdir / f"{config.PAGE_KEY}-{final.stem}.jpg"
        src = ["-i", str(cover)] if cover else ["-ss", "1.2", "-i", str(final)]
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-frames:v", "1",
                        "-vf", "scale=256:-2", "-q:v", "6", str(tp)], check=True, timeout=60)
        thumb = f"thumbs/{tp.name}"
    except Exception as e:
        _log(job, f"⚠️ ทำภาพปกเล็กไม่ได้: {e}")
    qa = [] if config.VIDEO_STYLE in ("animation", "drama") else editor.qa_issues(final, black=False)
    _log(job, "🧪 QA คลิปสุดท้าย: " + ("ผ่าน ไม่มีภาพค้าง" if not qa else "พบ " + ", ".join(qa[:5])))
    _log(job, f"✅ ได้คลิปแล้ว: {final.name} ({final.stat().st_size / 1e6:.1f} MB, {t:.1f} วินาที)")
    return {"title": sc.get("title"), "video": final.name, "path": str(final),
            "caption": caption, "duration": round(t, 1), "thumb": thumb, "cover": str(cover) if cover else None}


def run_job(job_id: str, topic: str | None = None, publish: bool | None = None):
    job = JOBS.setdefault(job_id, {"id": job_id, "status": "running", "log": [], "result": None})
    publish = config.AUTO_PUBLISH if publish is None else publish
    work = config.WORK_DIR / job_id
    work.mkdir(parents=True, exist_ok=True)
    try:
        # 1) หัวข้อ
        if topic:
            pick = {"topic": topic, "angle": "", "context": ""}
        else:
            _log(job, "กำลังค้นหาเทรนด์...")
            tr = trends.get_trends()
            if not tr:
                raise RuntimeError("ดึงเทรนด์ไม่ได้")
            pick = script_gen.pick_topic(tr, [h["topic"] for h in load_history()])
        _log(job, f"หัวข้อ: {pick['topic']}")

        # 2) บท
        _log(job, "AI กำลังเขียนบท...")
        sc = script_gen.write_script(pick["topic"], pick.get("angle", ""), pick.get("context", ""))
        (work / "script.json").write_text(json.dumps(sc, ensure_ascii=False, indent=2), "utf-8")
        _log(job, f"ได้บท {len(sc['scenes'])} ฉาก: {sc.get('title', '')}")

        res = produce_video(job, sc, work, job_id)
        final, caption, t = Path(res["path"]), res["caption"], res["duration"]
        result = {"topic": pick["topic"], "title": sc.get("title"), "video": final.name,
                  "caption": caption, "duration": t, "time": time.time()}

        # 6) โพสต์
        if publish:
            _log(job, "กำลังอัปโหลดลง Facebook Reels...")
            result["facebook"] = facebook.publish_reel(final, caption)
            _log(job, f"โพสต์แล้ว video_id={result['facebook']['video_id']}")
        else:
            _log(job, "ยังไม่โพสต์ (โหมดตรวจก่อน) — กดปุ่มโพสต์ในหน้าเว็บได้")

        save_history(result)
        job.update(status="done", result=result)
    except Exception as e:
        _log(job, f"ผิดพลาด: {e}")
        traceback.print_exc()
        job.update(status="error")
    return job


def publish_existing(video_name: str, caption: str) -> dict:
    path = config.OUTPUT_DIR / Path(video_name).name
    return facebook.publish_reel(path, caption)


def _product_card(out: Path, said: str = "") -> Path:
    """การ์ดสินค้า (ใช้แทนภาพจากคลังที่ไม่ตรงสินค้า): ชื่อสินค้า + ราคา จากรายละเอียดที่ลูกค้าพิมพ์"""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    brief = os.getenv("BRIEF", "")
    def field(*keys):
        for k in keys:
            m = re.search(k + r"\s*[:：]\s*([^\n]{1,60})", brief)
            if m:
                return m.group(1).strip()
        return ""
    name = field("สินค้า", "เมนู") or (said[:40] if said else "")
    price = field("ราคา/โปร", "ราคา", "โปร")
    shop = field("ร้าน") or (re.match(r"ร้าน([^:\n]{1,30})", brief.strip()) or [None, ""])[1]
    W, H = 1080, 1920
    im = Image.new("RGB", (W, H), (16, 18, 26))
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse((W * .5 - 620, H * .42 - 620, W * .5 + 620, H * .42 + 620), fill=(255, 212, 0, 70))
    im.paste(g.filter(ImageFilter.GaussianBlur(220)), (0, 0), g.filter(ImageFilter.GaussianBlur(220)))
    d = ImageDraw.Draw(im)
    fb = config.BASE_DIR / "web/fonts/Kanit-Bold.ttf"
    F = lambda n: ImageFont.truetype(str(fb), n)
    y = int(H * .30)
    if shop:
        d.text((W / 2, y), shop[:30], font=F(54), fill=(201, 205, 216), anchor="mm")
        y += 110
    words, lines, cur = (name or "สินค้าของร้าน").split(" "), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=F(110)) > W * .86:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    for ln in lines[:3]:
        d.text((W / 2, y), ln, font=F(110), fill=(255, 255, 255), anchor="mm")
        y += 140
    if price:
        y += 40
        tw = d.textlength(price[:30], font=F(72))
        d.rounded_rectangle((W / 2 - tw / 2 - 50, y - 64, W / 2 + tw / 2 + 50, y + 64), 64, fill=(255, 212, 0))
        d.text((W / 2, y), price[:30], font=F(72), fill=(16, 18, 26), anchor="mm")
    im.save(out, quality=92)
    return out
