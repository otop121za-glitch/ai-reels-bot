"""รวมทุกขั้นตอน: เทรนด์ -> บท -> เสียง -> ฟุตเทจ -> ตัดต่อ -> โพสต์ Reels"""
import json
import time
import traceback
from datetime import datetime
from pathlib import Path
from . import config, trends, script_gen, tts, footage, editor, facebook

HISTORY = config.BASE_DIR / "history.json"
JOBS: dict[str, dict] = {}  # สถานะงานสำหรับหน้าเว็บ


def load_history() -> list[dict]:
    return json.loads(HISTORY.read_text("utf-8")) if HISTORY.exists() else []


def save_history(item: dict):
    h = load_history()
    h.append(item)
    HISTORY.write_text(json.dumps(h, ensure_ascii=False, indent=2), "utf-8")


def _log(job: dict, msg: str):
    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    print(line, flush=True)
    job["log"].append(line)


def produce_video(job: dict, sc: dict, work: Path, name: str) -> dict:
    """บท (dict มี title/scenes/caption/hashtags) -> ไฟล์คลิป .mp4 พร้อมโพสต์"""
    used, scene_files, timeline, t = set(), [], [], 0.0
    for i, s in enumerate(sc["scenes"]):
        _log(job, f"🎙️ ฉาก {i + 1}/{len(sc['scenes'])}: พากย์เสียง + หาฟุตเทจ '{s.get('keywords', '')}'")
        audio = work / f"a{i}.mp3"
        dur = tts.speak(s["text"], audio) + 0.25
        clip = footage.get_clip(s.get("keywords") or sc.get("title", "nature"), dur,
                                work / f"c{i}.mp4", used)
        out = work / f"s{i}.mp4"
        editor.make_scene(clip, audio, dur, out)
        scene_files.append(out)
        timeline.append({"text": s["text"], "start": t, "dur": dur})
        t += dur
    _log(job, f"✂️ กำลังตัดต่อรวมคลิป (ยาว {t:.1f} วินาที)...")
    ass = work / "subs.ass"
    editor.write_ass(timeline, ass)
    editor.write_title(sc.get("title", ""), t, ass)
    final = config.OUTPUT_DIR / f"{name}.mp4"
    editor.assemble(scene_files, ass, final, work)
    caption = f"{sc.get('caption', '')}\n\n{' '.join(sc.get('hashtags', []))}".strip()
    _log(job, f"✅ ได้คลิปแล้ว: {final.name} ({final.stat().st_size / 1e6:.1f} MB)")
    return {"title": sc.get("title"), "video": final.name, "path": str(final),
            "caption": caption, "duration": round(t, 1)}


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

        # 3-4) เสียง + ฟุตเทจ + ฉาก
        used, scene_files, timeline, t = set(), [], [], 0.0
        for i, s in enumerate(sc["scenes"]):
            _log(job, f"ฉาก {i + 1}: พากย์เสียง + หาฟุตเทจ '{s.get('keywords', '')}'")
            audio = work / f"a{i}.mp3"
            dur = tts.speak(s["text"], audio) + 0.25
            clip = footage.get_clip(s.get("keywords") or pick["topic"], dur, work / f"c{i}.mp4", used)
            out = work / f"s{i}.mp4"
            editor.make_scene(clip, audio, dur, out)
            scene_files.append(out)
            timeline.append({"text": s["text"], "start": t, "dur": dur})
            t += dur

        # 5) ซับ + รวมคลิป
        _log(job, f"กำลังตัดต่อ (ยาว {t:.1f} วินาที)...")
        ass = work / "subs.ass"
        editor.write_ass(timeline, ass)
        editor.write_title(sc.get("title", ""), t, ass)
        final = config.OUTPUT_DIR / f"{job_id}.mp4"
        editor.assemble(scene_files, ass, final, work)
        _log(job, f"ตัดต่อเสร็จ: {final.name}")

        caption = f"{sc.get('caption', '')}\n\n{' '.join(sc.get('hashtags', []))}".strip()
        result = {"topic": pick["topic"], "title": sc.get("title"), "video": final.name,
                  "caption": caption, "duration": round(t, 1), "time": time.time()}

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
