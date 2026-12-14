"""รวมทุกขั้นตอน: เทรนด์ -> บท -> เสียง -> ฟุตเทจ -> ตัดต่อ -> โพสต์ Reels"""
import os
import re
import json
import time
import traceback
from datetime import datetime
from pathlib import Path
from . import config, trends, script_gen, tts, footage, editor, facebook, llm_gemini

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
    _POP["n"] = 0
    used, scene_files, narration, durs, timeline, t = set(), [], [], [], [], 0.0
    first_bg = None
    n = len(sc["scenes"])
    theme = [t.strip() for t in sc.get("theme", []) if str(t).strip()] if isinstance(sc.get("theme"), list) \
        else [t.strip() for t in str(sc.get("theme", "")).split(",") if t.strip()]
    for _s in sc.get("scenes", []):
        if isinstance(_s, dict) and isinstance(_s.get("text"), str):
            _s["text"] = _tidy_thai(_s["text"])
    HR = config.horror()
    editor.HORROR = HR
    if HR:  # ธีมภาพสำรองของเรื่องผี: มืด หมอก กลางคืน
        theme = list(dict.fromkeys([*theme, "dark forest night", "fog night", "full moon night", "old house night", "candle dark"]))
        if sc.get("music_mood") != "mystery":
            sc["music_mood"] = "mystery"
    tts.reset_voice()
    from . import drama
    cast = drama.normalize_cast(sc.get("cast")) if (config.VIDEO_STYLE == "drama" or (sc.get("cast") and config.VIDEO_STYLE != "footage")) else None
    if config.horror() and os.getenv("HORROR_CAST", "0") != "1":
        cast = None  # เรื่องผีแบบสมจริง: ไม่มีตัวการ์ตูน ผู้บรรยายคนเดียว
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
    if prod and os.getenv("CLIENT_ORDER") and os.getenv("CLIENT_IMAGES_MODE") != "steps" and os.getenv("PHOTO_MATCH", "1") != "0":
        # ให้ AI ดูรูปแล้วจับคู่กับคำพูดแต่ละฉาก (พูดถึงกุ้ง = เห็นกุ้ง) แทนการเรียงตามลำดับ
        try:
            mp = llm_gemini.match_photos([str(s.get("text", "")) for s in sc["scenes"]], prod)
        except Exception as e:
            mp = None
            _log(job, f"⚠️ จับคู่รูปกับบทไม่สำเร็จ: {e}")
        if mp and sum(1 for x in mp if x >= 0) >= max(2, len(prod_at) // 2):
            prod_at = {i: prod[x] for i, x in enumerate(mp) if x >= 0}
            _log(job, "🧠 AI ดูรูปแล้วจับคู่กับบท: " + " ".join(f"ฉาก{i + 1}=รูป{x + 1}" for i, x in enumerate(mp) if x >= 0))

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
            card = False
            if prod and pkeys and any(k in chunks[j] for k in pkeys):  # กำลังพูดถึงสินค้า -> โชว์รูปสินค้าจริงของลูกค้าเสมอ
                img = prod[(i + j) % len(prod)]
                _log(job, f"🛍️ ฉาก {i + 1} ช็อต {j + 1}: พูดถึง '{pname}' -> ใช้รูปสินค้าของลูกค้า")
                editor.art_shot(img, ln, (i + j) % 4, shot)
                first = first or img
                parts.append(shot)
                _price_pop(shot, chunks[j], work, job)
                continue
            for attempt in range(3):  # ถ้า QA เจอภาพค้าง/ดำ เปลี่ยนฟุตเทจใหม่
                kw = kws[(j + attempt) % len(kws)]
                art = config.VIDEO_STYLE in ("animation", "drama")
                if HR:  # เรื่องผี: ใช้วิดีโอจริงที่ขยับได้ + บังคับบรรยากาศมืด (ไม่ใช้ภาพการ์ตูนสดใส)
                    art = False
                    if not any(w in kw.lower() for w in ("night", "dark", "fog", "moon", "shadow", "candle", "mist")):
                        kw = f"{kw} night"
                _log(job, f"🎞️ ฉาก {i + 1} ช็อต {j + 1}/{len(lens)}: {'ภาพการ์ตูน' if art else 'ฟุตเทจ'} '{kw}'"
                          + (f" (เปลี่ยนภาพ ครั้งที่ {attempt})" if attempt else ""))
                try:
                    clip = footage.get_clip(kw, ln, work / f"c{i}_{j}_{attempt}.{'jpg' if art else 'mp4'}", used, kws,
                                            theme, context=chunks[j], log=lambda m: _log(job, m), art=art)
                except footage.NoMatch:
                    # คลิปร้านลูกค้า: คลังภาพไม่มีภาพที่ตรงสินค้า -> ใช้รูปสินค้าของลูกค้า หรือการ์ดสินค้าแทนภาพมั่ว
                    img = prod[(i + j) % len(prod)] if prod else _product_card(work / f"card{i}_{j}.jpg", chunks[j])
                    _log(job, f"🛍️ ฉาก {i + 1} ช็อต {j + 1}: ไม่มีภาพในคลังที่ตรงสินค้า -> " + ("ใช้รูปสินค้าของลูกค้า" if prod else "ใช้การ์ดสินค้า"))
                    if prod:
                        editor.art_shot(img, ln, (i + j) % 4, shot)
                    else:
                        editor.card_shot(img, ln, (i + j) % 2, shot)
                        card = True  # การ์ดมีราคาอยู่แล้ว ไม่ต้องเด้งป้ายซ้ำ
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
                if HR and not issues and attempt < 2:  # เรื่องผี: ภาพสว่างจ้า/สีสดเกินไป = ไม่หลอน เปลี่ยนภาพ
                    lum = editor.mean_luma(shot)
                    if lum is not None and lum > 0.42:
                        issues = [f"ภาพสว่างเกินสำหรับเรื่องผี ({lum:.0%})"]
                    elif lum is not None and lum < 0.06:
                        issues = [f"ภาพมืดจนมองไม่เห็นอะไร ({lum:.0%})"]
                if not issues:
                    break
                _log(job, f"🔍 QA เจอ {', '.join(issues[:3])} -> เปลี่ยนฟุตเทจ")
            parts.append(shot)
            if not card:
                _price_pop(shot, chunks[j], work, job)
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
    hl = list(sc.get("highlights", []) or [])
    pm = re.search(r"(?:ราคา/โปร|ราคา|โปร)\s*[:：]\s*([^\n]{1,60})", os.getenv("BRIEF", ""))
    if pm:  # คลิปร้านลูกค้า: ตัวเลขราคาเป็นคำไฮไลต์ -> มีเสียงกริ๊งตอนพูดราคา
        hl += [x for x in re.findall(r"\d{2,}", pm.group(1)) if x not in hl][:3]
    fx_times = editor.write_ass(timeline, sc.get("title", ""), t, ass, hl)
    editor.SCARE, editor.HFX = None, None
    try:
        from . import scare
        if scare.enabled():
            g = scare.pick(work)
            if g:
                st_ = [x["start"] for x in timeline]
                g.update(scare.plan(st_, [x["dur"] for x in timeline], t))
                g["sting"] = scare.stinger(work / "sting.wav", int(t * 1000) % 9973)
                from . import horror_fx
                sel = horror_fx.choose(int(t * 1000) % 100003)
                editor.HFX = sel
                g["amb"] = scare.ambience(t, g, work / "ghost_amb.wav", int(t * 100) % 997, sel)
                _log(job, "🎬 เอฟเฟกต์คลิปนี้: " + ", ".join(sel["v"] + sel["a"]))
                editor.SCARE = g
                _log(job, f"👻 ผีโผล่: แวบที่ {g['apparition']:.1f} วิ · ตุ้งแช่ที่ {g['jump']:.1f} วิ")
    except Exception as e:
        _log(job, f"⚠️ ข้ามฉากผีโผล่: {e}")
    editor.FX_TRACK, editor.SHAKES = None, []
    try:
        from . import fx
        editor.FX_TRACK = fx.track(timeline, t, work)
        editor.SHAKES = [e["t"] + 0.1 for e in fx.LAST_EVENTS
                         if e["type"] == "badge" and any(k in e["word"] for k in fx.STRONG)]
        if editor.FX_TRACK:
            _log(job, "✨ ใส่แอนิเมชัน: สติกเกอร์คำเด็ด อีโมจิลอย ไอเย็น/ประกาย การ์ดเมนู")
    except Exception as e:
        _log(job, f"⚠️ ข้ามแอนิเมชันประกอบ: {e}")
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
        ctext = str(sc.get("cover") or sc.get("title", "")).strip()
        if HR and editor.SCARE and editor.SCARE.get("face"):  # ปกผี: หน้าผีเต็มจอ
            cover = editor.horror_cover(Path(editor.SCARE["face"]), ctext, config.PAGE_NAME,
                                        config.OUTPUT_DIR / f"{final.stem}-cover.jpg", work)
        else:
            cover = editor.make_cover(Path(bg), ctext, config.PAGE_KEY, config.PAGE_NAME,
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


_CARD_N = [0]


_POP = {"n": 0}


def _price_pop(shot: Path, said: str, work: Path, job) -> None:
    """คลิปร้านลูกค้า: ช็อตที่พูดถึงราคา -> ป้ายราคาเด้งขึ้นกลางจอ (ไม่เกิน 2 ครั้งต่อคลิป)"""
    brief = os.getenv("BRIEF", "")
    m = re.search(r"(?:ราคา/โปร|ราคา|โปร)\s*[:：]\s*([^\n]{1,60})", brief)
    if not m or _POP["n"] >= 2 or not shot.exists():
        return
    price = m.group(1).strip()
    nums = set(re.findall(r"\d+", price))
    if not nums or not (nums & set(re.findall(r"\d+", said or ""))):
        return
    _POP["n"] += 1
    try:
        from PIL import Image, ImageDraw, ImageFont
        W = 1080
        fb = config.BASE_DIR / "web/fonts/Kanit-Bold.ttf"
        txt = price[:30]
        size = 92
        f = ImageFont.truetype(str(fb), size)
        d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        while d0.textlength(txt, font=f) > W * .78 and size > 44:
            size -= 6
            f = ImageFont.truetype(str(fb), size)
        tw = int(d0.textlength(txt, font=f))
        pw, ph = tw + 110, int(size * 1.9)
        im = Image.new("RGBA", (pw + 30, ph + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((18, 26, pw + 18, ph + 26), ph // 2, fill=(0, 0, 0, 120))  # เงา
        d.rounded_rectangle((8, 12, pw + 8, ph + 12), ph // 2, fill=(255, 212, 0, 255), outline=(20, 20, 20, 255), width=6)
        d.text((8 + pw / 2, 12 + ph / 2), txt, font=f, fill=(15, 15, 15), anchor="mm")
        pop = work / f"pop_{shot.stem}.png"
        im.save(pop)
        tmp = shot.with_name(shot.stem + "_pop.mp4")
        fc = ("[1:v]format=rgba,scale=w='iw*min(1,0.6+t*2)':h=-1:eval=frame,fade=in:st=0:d=0.15:alpha=1[p];"
              "[0:v][p]overlay=x=(W-w)/2:y=H*0.26-h/2:eval=frame:shortest=1:enable='gte(t,0.1)'[v]")
        editor.run(["ffmpeg", "-y", "-v", "error", "-i", shot, "-loop", "1", "-i", pop, "-filter_complex", fc,
                    "-map", "[v]", "-map", "0:a?", "-shortest", *editor.ENC, tmp])
        tmp.replace(shot)
        _log(job, f"💰 ป้ายราคาเด้ง: {txt}")
    except Exception as e:
        _log(job, f"⚠️ ป้ายราคาเด้งไม่ได้: {e}")


_TH = r"[\u0E00-\u0E7F]"


def _tidy_thai(text: str) -> str:
    """AI บางครั้งเว้นวรรคทุกคำ ("ป่า กล้วย มืด") -> ซับดูแปลก: ต่อคำไทยสั้นๆ ที่ถูกเว้นวรรคติดกันเป็น 3 คำขึ้นไป"""
    def join(m):
        return m.group(0).replace(" ", "")
    return re.sub(rf"(?:{_TH}{{1,8}} ){{2,}}{_TH}{{1,8}}(?!{_TH})", join, text)


def _product_card(out: Path, said: str = "") -> Path:
    """การ์ดสินค้า (ใช้แทนภาพจากคลังที่ไม่ตรงสินค้า) สลับ 4 แบบ/4 สี ไม่ให้ซ้ำซาก:
    ชื่อสินค้า+ราคา / โปรราคาใหญ่ / จุดเด่น / สั่งซื้อ-ติดต่อ — ข้อความทั้งหมดมาจากที่ลูกค้าพิมพ์"""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    k = _CARD_N[0]
    _CARD_N[0] += 1
    brief = os.getenv("BRIEF", "")
    def field(*keys):
        for kk in keys:
            m = re.search(kk + r"\s*[:：]\s*([^\n]{1,80})", brief)
            if m:
                return m.group(1).strip()
        return ""
    name = field("สินค้า", "เมนู") or (said[:40] if said else "สินค้าของร้าน")
    price = field("ราคา/โปร", "ราคา", "โปร")
    shop = field("ร้าน") or ((re.match(r"ร้าน([^:\n·]{1,30})", brief.strip()) or [None, ""])[1] or "").strip()
    point = field("จุดเด่น", "จุดขาย", "รายละเอียด")
    contact = field("สั่งซื้อ/ที่ตั้ง", "ติดต่อ", "LINE", "ไลน์", "โทร", "สั่งซื้อ")
    if not contact:
        m = re.search(r"((?:LINE|ไลน์|Line)\s*[:@]?\s*@?[\w.\-]+|0\d{1,2}[- ]?\d{3}[- ]?\d{3,4})", brief)
        contact = m.group(1) if m else ""
    pals = [((16, 18, 26), (255, 212, 0), (255, 255, 255)), ((60, 14, 22), (255, 120, 90), (255, 240, 230)),
            ((10, 40, 36), (80, 230, 170), (235, 255, 248)), ((22, 20, 60), (170, 140, 255), (245, 242, 255))]
    bg, acc, ink = pals[k % 4]
    W, H = 1080, 1920
    im = Image.new("RGB", (W, H), bg)
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    cx, cy = [(.5, .40), (.25, .30), (.78, .36), (.5, .28)][k % 4]
    gd.ellipse((W * cx - 600, H * cy - 600, W * cx + 600, H * cy + 600), fill=acc + (80,))
    for t in range(6):  # จุดแสงตกแต่ง
        x, y = (k * 197 + t * 331) % W, (k * 113 + t * 271) % int(H * .55) + 120
        gd.ellipse((x - 18, y - 18, x + 18, y + 18), fill=acc + (110,))
    g = g.filter(ImageFilter.GaussianBlur(160 if k % 2 == 0 else 120))
    im.paste(g, (0, 0), g)
    d = ImageDraw.Draw(im)
    fb = config.BASE_DIR / "web/fonts/Kanit-Bold.ttf"
    F = lambda n: ImageFont.truetype(str(fb), n)
    def wrap(text, size, maxw=W * .84):
        words, lines, cur = text.split(" "), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if cur and d.textlength(t, font=F(size)) > maxw:
                lines.append(cur)
                cur = w
            else:
                cur = t
        lines.append(cur)
        return lines[:3]
    def block(text, size, y, fill, gap=1.25):
        for ln in wrap(text, size):
            while d.textlength(ln, font=F(size)) > W * .9 and size > 40:
                size -= 6
            d.text((W / 2, y), ln, font=F(size), fill=fill, anchor="mm")
            y += int(size * gap)
        return y
    def pill(text, size, y, fill, tc):
        text = text[:34]
        tw = d.textlength(text, font=F(size))
        d.rounded_rectangle((W / 2 - tw / 2 - 48, y - size * .9, W / 2 + tw / 2 + 48, y + size * .9), int(size * .9), fill=fill)
        d.text((W / 2, y), text, font=F(size), fill=tc, anchor="mm")
        return y + int(size * 2.2)
    kind = k % 4
    if kind == 2 and not point:
        kind = 0
    if kind == 3 and not contact:
        kind = 1 if price else 0
    if kind == 1 and not price:
        kind = 0
    y = int(H * .27)
    d.rounded_rectangle((W / 2 - 60, y - 70, W / 2 + 60, y - 60), 5, fill=acc)
    if kind == 0:  # ชื่อสินค้า + ราคา
        if shop:
            y = block(shop[:30], 54, y + 10, tuple(int(c * .8) for c in ink))
        y = block(name, 112, y + 40, ink, 1.2)
        if price:
            pill(price, 70, y + 70, acc, bg)
    elif kind == 1:  # โปร/ราคา ตัวใหญ่
        y = block("โปรพิเศษ", 64, y + 10, acc)
        parts = [p.strip() for p in re.split(r"[·,|/]", price) if p.strip()][:3]
        for p_ in parts:
            y = pill(p_, 86, y + 70, acc if p_ is parts[0] else ink, bg) - 40
        block(name[:40], 56, y + 90, ink)
    elif kind == 2:  # จุดเด่น
        y = block("จุดเด่น", 64, y + 10, acc)
        y = block(point, 92, y + 50, ink, 1.25)
        block(name[:40], 52, y + 60, tuple(int(c * .75) for c in ink))
    else:  # สั่งซื้อ / ติดต่อ
        y = block("สั่งซื้อได้เลย", 104, y + 20, ink)
        y = pill(contact, 74, y + 70, acc, bg)
        if shop:
            block(shop[:30], 54, y + 10, tuple(int(c * .8) for c in ink))
    im.save(out, quality=92)
    return out
