"""ตัดต่อระดับมืออาชีพด้วย ffmpeg
- ตัดช็อตทุก ~3.5 วินาที, กล้องเคลื่อนไหว (ซูมเข้า/ออก, แพน), เกรดสีโทนภาพยนตร์ + vignette
- ทรานซิชันหลายแบบระหว่างฉาก + เสียง whoosh
- ซับเด้งทีละวลี (ไฮไลต์คำสำคัญสีเหลือง), ชื่อเรื่องเปิดคลิป, แถบความคืบหน้า, การ์ดปิดท้าย
- เพลงพื้นหลังลดเสียงอัตโนมัติเวลาพากย์ (ducking)
"""
import math
import random
import subprocess
import unicodedata
from pathlib import Path
from . import config, audio_fx

W, H, FPS = config.WIDTH, config.HEIGHT, config.FPS
T = 0.45  # ความยาวทรานซิชัน (วินาที)
SHOT_LEN = 3.5  # ความยาวช็อตเฉลี่ย
TRANSITIONS = ["smoothleft", "circleopen", "slideup", "fadeblack", "smoothright",
               "radial", "zoomin", "wipeleft", "smoothup", "dissolve", "hlslice", "slidedown"]
GRADE = ("eq=contrast=1.07:saturation=1.18:brightness=0.01:gamma=0.98,"
         "colorbalance=rs=0.03:gs=0.0:bs=-0.03:rh=-0.02:bh=0.03,"
         "unsharp=5:5:0.6,vignette=angle=PI/5")
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-profile:v", "high", "-level", "4.1", "-g", str(FPS * 2), "-bf", "2",
       "-maxrate", "12M", "-bufsize", "24M", "-fps_mode", "cfr"]


def run(cmd: list):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace")
    if p.returncode != 0:
        raise RuntimeError("ffmpeg error:\n" + p.stderr[-1800:])


# ---------------------------------------------------------------- ช็อต / ฉาก
def _motion(style: int, dur: float) -> str:
    """การเคลื่อนกล้องแบบนุ่ม ไม่สั่น (ใช้ scale eval=frame + crop)"""
    d = max(dur, 0.1)
    base = f"scale={int(W * 1.18)}:{int(H * 1.18)}:force_original_aspect_ratio=increase"
    if style == 0:  # ซูมเข้า
        return (f"{base},scale=w='iw*(1+0.10*t/{d})':h=-2:eval=frame,"
                f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2")
    if style == 1:  # ซูมออก
        return (f"{base},scale=w='iw*(1.10-0.10*t/{d})':h=-2:eval=frame,"
                f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2")
    if style == 2:  # แพนซ้าย -> ขวา
        return f"{base},crop={W}:{H}:x='(iw-{W})*t/{d}':y=(ih-{H})/2"
    return f"{base},crop={W}:{H}:x='(iw-{W})*(1-t/{d})':y=(ih-{H})/2"  # แพนขวา -> ซ้าย


def probe_dur(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, errors="replace")
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def vdur(path: Path) -> float:
    """ความยาวจริงของ 'ภาพ' (ไม่ใช่ความยาวไฟล์)"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                        "-show_entries", "stream=nb_read_packets,r_frame_rate", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, errors="replace")
    try:
        rate, n = r.stdout.strip().split(",")[:2]
        a, b = rate.split("/")
        return int(n) / (int(a) / int(b))
    except Exception:
        return probe_dur(path)


def fit_length(path: Path, want: float, work: Path):
    """บังคับให้ภาพยาวตรงตามต้องการ (เติมเฟรมสุดท้าย/ตัด) กันภาพหมดก่อนเสียง"""
    have = vdur(path)
    if abs(have - want) < 0.04:
        return have
    tmp = work / (path.stem + "_fit.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", path, "-an", "-vf",
         f"tpad=stop_mode=clone:stop_duration={max(want - have, 0) + 0.1:.3f},trim=0:{want:.3f},setpts=PTS-STARTPTS",
         *ENC, tmp])
    tmp.replace(path)
    return vdur(path)


def probe_info(path: Path) -> str:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,bit_rate,codec_name", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, errors="replace")
    return r.stdout.strip() + f" size={path.stat().st_size / 1e6:.1f}MB"


def make_shot(clip: Path, dur: float, style: int, out: Path):
    vf = f"{_motion(style, dur)},setsar=1,fps={FPS},{GRADE},format=yuv420p"
    total = probe_dur(clip)
    if total >= dur + 0.6:
        # เลือกช่วงกลางคลิปแบบสุ่ม (ช่วงต้น/ท้ายของสต็อกมักนิ่งหรือเฟด) ไม่ต้องวนซ้ำ
        lo, hi = min(0.5, total - dur - 0.1), max(total - dur - 0.4, 0.5)
        start = random.uniform(lo, max(lo, hi * 0.7))
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-i", clip,
             "-t", f"{dur:.3f}", "-an", "-vf", vf, *ENC, out])
    else:
        # คลิปสั้นกว่าช็อต: เล่นช้าลงเล็กน้อยแบบนุ่ม (ไม่วนกลับ = ไม่มีภาพกระโดด)
        k = min(dur / max(total - 0.2, 0.5), 1.6)
        run(["ffmpeg", "-y", "-v", "error", "-i", clip, "-t", f"{dur:.3f}", "-an",
             "-vf", f"setpts={k:.3f}*PTS,{vf},tpad=stop_mode=clone:stop_duration=1", *ENC, out])
    fit_length(out, dur, out.parent)


def art_shot(img: Path, dur: float, style: int, out: Path):
    """ภาพการ์ตูน -> ช็อตเคลื่อนไหว: พื้นหลังเบลอจากภาพเดียวกัน + ภาพหลักลอยเด่นมีเงา + กล้องซูม/แพนนุ่มๆ"""
    fw, fh = int(W * 0.9), int(H * 0.72)
    try:
        iw, ih = (int(x) for x in subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
             "-of", "csv=p=0:s=x", str(img)], capture_output=True, text=True).stdout.strip().split("x")[:2])
    except Exception:
        iw, ih = 1, 1
    if iw > ih * 1.15:  # ภาพแนวนอน: ขยายให้สูงขึ้นแล้วตัดข้างให้เต็มกรอบ (ไม่เล็กจิ๋วกลางจอ)
        fgs = f"scale=-2:{int(H * 0.5)},crop='min(iw,{fw})':ih"
    else:
        fgs = f"scale={fw}:{fh}:force_original_aspect_ratio=decrease"
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=38,"
          f"eq=brightness=-0.10:saturation=1.25[bg];"
          f"[0:v]{fgs},pad=iw+40:ih+40:20:20:color=black@0,"
          f"format=rgba[fg0];[fg0]split[fg][sh];"
          f"[sh]colorchannelmixer=rr=0:gg=0:bb=0:aa=0.55,gblur=sigma=16[shadow];"
          f"[bg][shadow]overlay=(W-w)/2+10:'(H-h)/2-50+30+10*sin(2*PI*t/3.2)'[b1];"
          f"[b1][fg]overlay=(W-w)/2:'(H-h)/2-50+14*sin(2*PI*t/3.2)':format=auto,format=yuv420p,"
          f"{_motion(style, dur)},setsar=1,fps={FPS},"
          f"eq=contrast=1.04:saturation=1.08,vignette=PI/6,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", img, "-t", f"{dur:.3f}",
         "-filter_complex", fc, "-map", "[v]", *ENC, out])


def qa_issues(path: Path, black: bool = True) -> list[str]:
    """ตรวจภาพค้าง (>0.8 วิ) และภาพดำ"""
    vf = "freezedetect=n=0.002:d=0.8" + (",blackdetect=d=0.3:pix_th=0.06" if black else "")
    p = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-an", "-vf", vf, "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace")
    out = []
    for line in p.stderr.splitlines():
        if "freeze_start" in line:
            out.append("ภาพค้าง@" + line.split("freeze_start:")[-1].strip()[:6])
        if "black_start" in line:
            out.append("ภาพดำ@" + line.split("black_start:")[1].split()[0][:6])
    return out


def concat(parts: list[Path], out: Path, work: Path, name: str):
    """ต่อช็อตด้วย concat filter (เข้ารหัสใหม่) — ชัวร์กว่า concat demuxer ที่อาจทิ้งช็อตเมื่อ timestamp ไม่ตรง"""
    if len(parts) == 1:
        run(["ffmpeg", "-y", "-v", "error", "-i", parts[0], "-c", "copy", out])
        return
    ins = []
    for p in parts:
        ins += ["-i", p]
    fc = "".join(f"[{k}:v]setpts=PTS-STARTPTS[v{k}];" for k in range(len(parts)))
    fc += "".join(f"[v{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[v]"
    run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", fc, "-map", "[v]", *ENC, out])


def plan_shots(dur: float) -> list[float]:
    n = max(1, round(dur / SHOT_LEN))
    return [dur / n] * n


# ---------------------------------------------------------------- เสียง
def pad_audio(src: Path, dur: float, out: Path):
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", f"apad,atrim=0:{dur:.3f}",
         "-ar", "44100", "-ac", "2", out])


def whoosh(out: Path):
    """เสียงวูบตอนเปลี่ยนฉาก สังเคราะห์เอง (ไม่ติดลิขสิทธิ์)"""
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=color=pink:d=0.6:a=0.5",
         "-af", "highpass=f=300,lowpass=f=4000,afade=t=in:d=0.35:curve=exp,"
                "afade=t=out:st=0.35:d=0.25,volume=0.35,aformat=channel_layouts=stereo",
         "-ar", "44100", out])


# ---------------------------------------------------------------- ซับ
TRAILING = set("ะาำิีึืุูๅ็่้๊๋์ั")


def _thai_words(text: str) -> list[str]:
    try:
        from pythainlp.tokenize import word_tokenize
        return [w for w in word_tokenize(text, engine="newmm") if w]
    except Exception:  # ไม่มี pythainlp: ตัดตามตัวอักษรแบบไม่แยกสระ/วรรณยุกต์
        out, cur = [], ""
        for ch in text:
            if cur and len(cur) >= 6 and ch not in TRAILING and not unicodedata.combining(ch) \
                    and cur[-1] not in "เแโใไ":
                out.append(cur)
                cur = ""
            cur += ch
        return out + ([cur] if cur else [])


def _chunks(text: str, max_len: int = 15) -> list[str]:
    """ตัดซับเป็นท่อนสั้น: ไม่ตัดกลางคำไทยเด็ดขาด (ใช้ตัวตัดคำ PyThaiNLP)"""
    pieces = []
    for phrase in text.split():
        if len(phrase) <= max_len + 4:
            pieces.append(phrase)
            continue
        cur = ""
        for w in _thai_words(phrase):  # วลียาว -> ตัดที่รอยต่อคำ
            if cur and len(cur) + len(w) > max_len:
                pieces.append(cur)
                cur = ""
            cur += w
        if cur:
            pieces.append(cur)
    out = []
    for p in pieces:  # รวมวลีสั้นๆ ให้เต็มบรรทัด
        if out and len(out[-1]) + len(p) + 1 <= max_len:
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def _ts(t: float) -> str:
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _esc(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def write_ass(scenes: list[dict], title: str, total: float, out: Path, highlights=()) -> dict:
    f = config.FONT_NAME
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{f},128,&H00FFFFFF,&H0000E6FF,&H00101010,&H90000000,1,0,0,0,100,100,0,0,1,10,5,2,50,50,520,1
Style: Title,{f},118,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,3,22,0,8,90,90,300,1
Style: Tag,{f},54,&H00101010,&H00FFFFFF,&H0000D7FF,&H00000000,1,0,0,0,100,100,2,0,3,14,0,8,90,90,215,1
Style: CTA,{f},84,&H00101010,&H00FFFFFF,&H0000D7FF,&H00000000,1,0,0,0,100,100,0,0,3,26,0,5,90,90,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    # ชื่อเรื่อง: สไลด์ลงจากด้านบน 3.2 วินาทีแรก
    if title:
        ev.append(f"Dialogue: 2,{_ts(0)},{_ts(3.2)},Tag,,0,0,0,,"
                  r"{\fad(150,250)\t(0,250,\fscx105\fscy105)\t(250,400,\fscx100\fscy100)}" + _esc(config.PAGE_NAME))
        ev.append(f"Dialogue: 2,{_ts(0.15)},{_ts(3.2)},Title,,0,0,0,,"
                  r"{\fad(200,300)\move(540,180,540,300,0,350)\3c&H202020&\4a&HFF&}" + _esc(title))
    # ซับเด้งทีละวลี
    hl = [h for h in highlights if h]
    ding_times = []
    for s in scenes:
        parts = _chunks(s["text"])
        total_chars = sum(len(p) for p in parts) or 1
        t = s["start"]
        for p in parts:
            d = s["dur"] * len(p) / total_chars
            txt = _esc(p)
            hit = False
            for h in hl:
                if h in txt:
                    hit = True
                    txt = txt.replace(h, r"{\c&H00E6FF&}" + h + r"{\c&HFFFFFF&}")
            if hit and (not ding_times or t - ding_times[-1] > 2.5) and t > 1.5:
                ding_times.append(t)
            pop = r"{\fscx82\fscy82\t(0,110,\fscx106\fscy106)\t(110,190,\fscx100\fscy100)}"
            ev.append(f"Dialogue: 1,{_ts(t)},{_ts(t + d - 0.02)},Sub,,0,0,0,,{pop}{txt}")
            t += d
    # การ์ดปิดท้าย
    cta = max(total - 2.6, total * 0.8)
    ev.append(f"Dialogue: 3,{_ts(cta)},{_ts(total)},CTA,,0,0,0,,"
              r"{\fad(200,0)\fscx60\fscy60\t(0,220,\fscx108\fscy108)\t(220,340,\fscx100\fscy100)}"
              "กดติดตาม\\N" + _esc(config.PAGE_NAME))
    out.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")
    return {"dings": ding_times[:7], "cta": cta}


# ---------------------------------------------------------------- ประกอบคลิป
def assemble(scene_files: list[Path], durs: list[float], narration: list[Path],
             ass: Path, out: Path, work: Path, music: str | None = None,
             mood: str = "chill", fx_times: dict | None = None, music_vol: float = 0.28) -> float:
    n = len(scene_files)
    total = sum(durs)
    starts = [sum(durs[:i]) for i in range(n)]

    # 1) ภาพ: xfade ต่อกันทุกฉาก
    inputs = []
    for f in scene_files:
        inputs += ["-i", f]
    chain, last = [], "[0:v]"
    for k in range(1, n):
        tr = TRANSITIONS[(k - 1) % len(TRANSITIONS)]
        lbl = f"[x{k}]"
        chain.append(f"{last}[{k}:v]xfade=transition={tr}:duration={T}:offset={starts[k]:.3f}{lbl}")
        last = lbl
    sub = ass.resolve().as_posix().replace(":", r"\:")
    tail = (f"drawbox=x=0:y=ih-14:w='iw*t/{total:.3f}':h=14:color=0xFFD400@0.95:t=fill,"
            f"subtitles='{sub}',format=yuv420p[v]")

    # 2) เสียง: พากย์ + เพลงที่แต่งเอง (ducking) + เสียงเอฟเฟกต์
    nar = work / "narration.wav"
    lst = work / "nar.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in narration))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c:a", "pcm_s16le", nar])

    def add_input(path, loop=False):
        nonlocal inputs
        inputs += (["-stream_loop", "-1"] if loop else []) + ["-i", path]
        return sum(1 for x in inputs if x == "-i") - 1

    # ตัวละครผู้เล่าเรื่อง (ปากขยับตามเสียง) วางมุมซ้าย เหนือซับไตเติล แล้วค่อยใส่ซับทับ
    mt = None
    if config.MASCOT:
        try:
            mt = mascot_track(nar, total, config.PAGE_KEY, work / "mascot.mov")
        except Exception as e:
            print(f"[mascot] ข้าม: {e}", flush=True)
    if mt:
        mi = add_input(mt)
        chain.append(f"[{mi}:v]format=rgba[mz];{last}[mz]overlay=x=24:y='770+10*sin(2*PI*t/1.8)':format=auto:eof_action=pass,{tail}")
    else:
        chain.append(f"{last}{tail}")
    ni = add_input(nar)
    a_parts = [f"[{ni}:a]volume=1.2,aformat=sample_rates=44100:channel_layouts=stereo[nar0]"]
    mix = []

    # เพลง: ใช้ไฟล์ใน music/ ถ้ามี ไม่งั้นแต่งใหม่
    if not (music and Path(music).exists()):
        music = work / "music.wav"
        info = audio_fx.compose(total + 0.5, music, mood)
        print(f"[music] แต่งเพลงใหม่: {info}", flush=True)
    mi = add_input(music, loop=True)
    a_parts.append(f"[{mi}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={music_vol},"
                   f"afade=t=in:d=0.8,afade=t=out:st={max(total - 2.2, 0):.2f}:d=2.2[mus]")
    a_parts.append("[nar0]asplit=2[nar][key]")
    a_parts.append("[mus][key]sidechaincompress=threshold=0.025:ratio=6:attack=15:release=350:makeup=1[duck]")
    mix += ["[nar]", "[duck]"]

    # เสียงเอฟเฟกต์: (ไฟล์, เวลา, ความดัง)
    fx_files = {"impact": audio_fx.sfx_impact, "whoosh": None, "ding": audio_fx.sfx_ding,
                "pop": audio_fx.sfx_pop, "riser": audio_fx.sfx_riser}
    events = [("impact", 0.0, 0.55)]
    events += [("whoosh", max(starts[k] - 0.3, 0), 0.9) for k in range(1, n)]
    events += [("ding", t, 0.22) for t in (fx_times or {}).get("dings", [])]
    if fx_times and fx_times.get("cta"):
        events += [("riser", max(fx_times["cta"] - 1.2, 0), 0.18), ("pop", fx_times["cta"], 0.5)]
    paths = {}
    for kind in {e[0] for e in events}:
        fp = work / f"sfx_{kind}.wav"
        whoosh(fp) if kind == "whoosh" else fx_files[kind](fp)
        paths[kind] = add_input(fp)
    by_kind: dict = {}
    for kind, at, g in events:
        by_kind.setdefault(kind, []).append((at, g))
    c = 0
    for kind, evs in by_kind.items():
        idx = paths[kind]
        labels = [f"[s{kind}{i}]" for i in range(len(evs))]
        a_parts.append(f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
                       f"asplit={len(evs)}" + "".join(labels) if len(evs) > 1 else
                       f"[{idx}:a]aformat=sample_rates=44100:channel_layouts=stereo{labels[0]}")
        for lab, (at, g) in zip(labels, evs):
            ms = int(at * 1000)
            a_parts.append(f"{lab}volume={g},adelay={ms}|{ms}[e{c}]")
            mix.append(f"[e{c}]")
            c += 1
    a_parts.append("".join(mix) + f"amix=inputs={len(mix)}:duration=first:normalize=0,"
                   "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,aformat=channel_layouts=stereo[a]")

    fc = ";".join(chain + a_parts)
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
           "-t", f"{total:.3f}", *ENC, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", out]
    run(cmd)
    got = vdur(out)
    print(f"[assemble] ภาพยาว {got:.2f}/{total:.2f} วินาที", flush=True)
    if got < total - 0.3:
        raise RuntimeError(f"ภาพสั้นกว่าเสียง ({got:.1f}/{total:.1f} วิ)")
    return total


def pick_music(music_dir: Path) -> str | None:
    """สุ่มเพลงจากโฟลเดอร์ music/ (ใส่ไฟล์ mp3 ที่มีสิทธิ์ใช้ เช่นจาก pixabay.com/music)"""
    if config.BG_MUSIC and Path(config.BG_MUSIC).exists():
        return config.BG_MUSIC
    files = [p for p in music_dir.glob("*") if p.suffix.lower() in (".mp3", ".m4a", ".wav", ".ogg")]
    return str(random.choice(files)) if files else None


def contact_sheet(video: Path, out: Path, total: float, n: int = 8):
    """ภาพตัวอย่าง n เฟรม (ไว้ตรวจคุณภาพโดยไม่ต้องโหลดคลิป)"""
    times = [total * (k + 0.5) / n for k in range(n)]
    ins = []
    for t in times:
        ins += ["-ss", f"{t:.2f}", "-i", str(video)]
    fc = "".join(f"[{k}:v]scale=270:-2,setsar=1[f{k}];" for k in range(n))
    fc += "".join(f"[f{k}]" for k in range(n)) + f"xstack=inputs={n}:layout=" + "|".join(
        f"{(k % 4) * 270}_{(k // 4) * 480}" for k in range(n)) + "[o]"
    p = subprocess.run(["ffmpeg", "-y", "-v", "warning", *ins, "-filter_complex", fc, "-map", "[o]",
                        "-frames:v", "1", "-update", "1", str(out)], capture_output=True, text=True, errors="replace")
    if not Path(out).exists():
        raise RuntimeError(f"preview not written (rc={p.returncode}): {p.stderr[-600:]}")


def mascot_track(narration_wav: Path, total: float, key: str, out: Path, size: int = 380) -> Path | None:
    """ตัวละครผู้เล่าเรื่อง: ปากขยับตามเสียงพากย์จริง (lip-sync จากความดังเสียง) + กะพริบตา -> วิดีโอโปร่งใส"""
    import random
    import wave
    import numpy as np
    base = config.BASE_DIR / "assets" / "mascots"
    if not (base / f"{key}_o0.png").exists():
        return None
    with wave.open(str(narration_wav)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    fps = config.FPS
    n = int(total * fps) + 1
    hop = sr / fps
    rms = np.array([np.sqrt(np.mean(a[int(i * hop):int((i + 1) * hop)] ** 2)) if int(i * hop) < len(a) else 0.0
                    for i in range(n)])
    ref = np.percentile(rms[rms > 0], 90) if (rms > 0).any() else 1.0
    lvl = rms / max(ref, 1e-6)
    mouth, hold = [], 0
    for v in lvl:
        m = 0 if v < 0.15 else (1 if v < 0.55 else 2)
        if mouth and m != mouth[-1] and hold < 2:  # กันปากกระพือถี่เกิน
            m = mouth[-1]
            hold += 1
        else:
            hold = 0 if (mouth and m != mouth[-1]) else hold + 1
        mouth.append(m)
    rnd = random.Random(7)
    eyes = ["o"] * n
    t = rnd.uniform(1.5, 3.0)
    while t * fps < n:
        for k in range(4):
            if int(t * fps) + k < n:
                eyes[int(t * fps) + k] = "c"
        t += rnd.uniform(2.5, 5.0)
    frames = [f"{e}{m}" for e, m in zip(eyes, mouth)]
    sprites = out.parent / f"mascot_{key}"
    sprites.mkdir(exist_ok=True)
    for s in {f for f in frames}:
        run(["ffmpeg", "-y", "-v", "error", "-i", base / f"{key}_{s}.png", "-vf", f"scale={size}:{size}",
             sprites / f"{s}.png"])
    lines, i = [], 0
    while i < n:  # รวมเฟรมที่เหมือนกันติดกัน -> รายการสั้นลง
        j = i
        while j + 1 < n and frames[j + 1] == frames[i]:
            j += 1
        lines.append(f"file '{(sprites / (frames[i] + '.png')).resolve()}'\nduration {(j - i + 1) / fps:.4f}\n")
        i = j + 1
    lines.append(f"file '{(sprites / (frames[-1] + '.png')).resolve()}'\n")
    lst = out.parent / "mascot.txt"
    lst.write_text("".join(lines))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-r", str(fps),
         "-c:v", "qtrle", "-pix_fmt", "argb", "-t", f"{total:.3f}", out])
    return out
