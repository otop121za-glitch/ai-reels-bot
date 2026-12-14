"""ตัดต่อระดับมืออาชีพด้วย ffmpeg
- ตัดช็อตทุก ~3.5 วินาที, กล้องเคลื่อนไหว (ซูมเข้า/ออก, แพน), เกรดสีโทนภาพยนตร์ + vignette
- ทรานซิชันหลายแบบระหว่างฉาก + เสียง whoosh
- ซับเด้งทีละวลี (ไฮไลต์คำสำคัญสีเหลือง), ชื่อเรื่องเปิดคลิป, แถบความคืบหน้า, การ์ดปิดท้าย
- เพลงพื้นหลังลดเสียงอัตโนมัติเวลาพากย์ (ducking)
"""
import math
import os
import random
import re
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


def mean_luma(clip: Path) -> float | None:
    """ความสว่างเฉลี่ย 0-1 (สุ่ม 3 จุดในคลิป) ใช้คัดภาพสว่างจ้าออกจากคลิปเรื่องผี"""
    try:
        d = vdur(clip)
        vals = []
        for f in (0.2, 0.5, 0.8):
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{d * f:.2f}", "-i", str(clip), "-frames:v", "1",
                                "-vf", "scale=64:-2,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=30)
            if r.stdout:
                vals.append(sum(r.stdout) / len(r.stdout) / 255)
        return sum(vals) / len(vals) if vals else None
    except Exception:
        return None


def _is_client_photo(img) -> bool:
    if not os.getenv("CLIENT_ORDER") or os.getenv("CLIENT_IMAGES_MODE") == "steps" or os.getenv("PHOTO_MOTION", "1") == "0":
        return False
    return str(img) in [x.strip() for x in os.getenv("CLIENT_IMAGES", "").split(",") if x.strip()]


_REMBG: dict = {}


def _parallax(img: Path, d: float, out: Path) -> bool:
    """ภาพ 3 มิติ: ตัดสินค้าออกจากพื้นหลัง (rembg) แล้วให้ฉากหน้า-ฉากหลังเลื่อนคนละทาง มีเงา
    ไม่มี rembg / ตัดไม่ดี -> คืน False ให้ใช้แบบเอียงแทน"""
    if os.getenv("PARALLAX", "1") == "0" or _REMBG.get("off"):
        return False
    try:
        from PIL import Image, ImageOps, ImageFilter
        from rembg import remove, new_session
        if "s" not in _REMBG:
            _REMBG["s"] = new_session(os.getenv("REMBG_MODEL", "u2netp"))
        im = ImageOps.exif_transpose(Image.open(img)).convert("RGB")
        sc = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * sc + 0.5), int(im.height * sc + 0.5)), Image.LANCZOS)
        l, t = (im.width - W) // 2, (im.height - H) // 2
        im = im.crop((l, t, l + W, t + H))
        fg = remove(im, session=_REMBG["s"])
        a = fg.getchannel("A")
        cov = sum(1 for v in a.resize((64, 112)).getdata() if v > 128) / (64 * 112)
        if not 0.08 <= cov <= 0.75:  # ตัดได้น้อย/มากเกินไป = ไม่เหมาะ
            print(f"[parallax] ข้าม (พื้นที่วัตถุ {cov:.0%})", flush=True)
            return False
        a = a.filter(ImageFilter.GaussianBlur(1.2))
        fg.putalpha(a)
        sh = Image.new("RGBA", fg.size, (0, 0, 0, 0))
        sh.putalpha(a.point(lambda v: int(v * 0.55)).filter(ImageFilter.GaussianBlur(18)))
        sh.alpha_composite(fg, (0, 0))  # เงานุ่มใต้สินค้า
        bgp, fgp = out.with_suffix(".bg.jpg"), out.with_suffix(".fg.png")
        im.save(bgp, quality=92)
        sh.save(fgp)
        fc = (f"[0:v]scale={int(W * 1.18)}:-2,gblur=sigma=5,eq=brightness=-0.06:saturation=1.05,"
              f"crop={W}:{H}:x='(iw-{W})*(0.15+0.7*t/{d})':y='(ih-{H})/2'[bg];"
              f"[1:v]format=rgba,scale=w='trunc({W}*(1.06+0.07*t/{d})/2)*2':h=-2:eval=frame[fg];"
              f"[bg][fg]overlay=x='(W-w)/2-28*t/{d}+14':y='(H-h)/2-10*t/{d}':format=auto,"
              f"setsar=1,fps={FPS},eq=contrast=1.05:saturation=1.12,vignette=PI/6,format=yuv420p[v]")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", bgp,
             "-loop", "1", "-framerate", str(FPS), "-i", fgp, "-t", f"{d:.3f}",
             "-filter_complex", fc, "-map", "[v]", *ENC, out])
        _with_sweep(out)
        print("[parallax] ภาพ 3 มิติ: " + Path(img).name, flush=True)
        return True
    except ImportError:
        _REMBG["off"] = True
        return False
    except Exception as e:
        print(f"[parallax] ใช้แบบเอียงแทน: {e}", flush=True)
        return False


def product_shot(img: Path, dur: float, style: int, out: Path):
    """รูปสินค้าจริงของลูกค้า -> เต็มจอ + กล้องขยับชัดๆ (ฟรี ไม่ใช้ AI เปลี่ยนภาพ ของในรูปตรงของจริง 100%)
    0 ซูมพุ่งเข้า  1 แพนไล่  2 เอียงแบบ 3 มิติ  3 เริ่มกว้างแล้วซูมไปจุดเด่น"""
    d = max(dur, 0.3)
    cover = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    e = f"(1-exp(-t*3.2/{d}))"  # ease-out
    if style == 0:
        z = f"(1+0.20*(1-exp(-t*6))+0.05*t/{d})"
        mv = f"scale=w='trunc(iw*{z}/2)*2':h=-2:eval=frame,crop={W}:{H}:(iw-{W})/2:'(ih-{H})*0.55'"
    elif style == 1:
        mv = (f"scale={int(W * 1.24)}:-2,crop={W}:{H}:x='(iw-{W})*{e}':y='(ih-{H})/2'")
    elif style == 2 and _parallax(img, d, out):
        return
    elif style == 2:
        a = f"(0.05*sin(2*PI*t/{d * 1.1:.3f})-0.02)"
        mv = (f"scale={int(W * 1.22)}:-2,rotate=a='{a}':ow={int(W * 1.22)}:oh=ih:c=black,"
              f"scale=w='trunc(iw*(1+0.06*t/{d})/2)*2':h=-2:eval=frame,crop={W}:{H}:(iw-{W})/2:(ih-{H})/2")
    else:
        z = f"(1+0.42*{e})"
        mv = f"scale=w='trunc(iw*{z}/2)*2':h=-2:eval=frame,crop={W}:{H}:'(iw-{W})*0.5':'(ih-{H})*0.62'"
    fc = (f"[0:v]{cover},{mv},setsar=1,fps={FPS},eq=contrast=1.05:saturation=1.12,vignette=PI/6,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", img, "-t", f"{dur:.3f}",
         "-filter_complex", fc, "-map", "[v]", *ENC, out])
    _with_sweep(out)


def art_shot(img: Path, dur: float, style: int, out: Path):
    """ภาพการ์ตูน -> ช็อตเคลื่อนไหว: พื้นหลังเบลอจากภาพเดียวกัน + ภาพหลักลอยเด่นมีเงา + กล้องซูม/แพนนุ่มๆ"""
    if _is_client_photo(img):
        try:
            return product_shot(img, dur, style, out)
        except Exception as e:
            print(f"[product_shot] ใช้แบบกรอบแทน: {e}", flush=True)
    fw, fh = int(W * 0.9), int(H * 0.56)
    try:
        iw, ih = (int(x) for x in subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
             "-of", "csv=p=0:s=x", str(img)], capture_output=True, text=True).stdout.strip().split("x")[:2])
    except Exception:
        iw, ih = 1, 1
    if iw > ih * 1.15:  # ภาพแนวนอน: ขยายให้สูงขึ้นแล้วตัดข้างให้เต็มกรอบ (ไม่เล็กจิ๋วกลางจอ)
        fgs = f"scale=-2:{int(H * 0.42)},crop='min(iw,{fw})':ih"
    else:
        fgs = f"scale={fw}:{fh}:force_original_aspect_ratio=decrease"
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=38,"
          f"eq=brightness=-0.10:saturation=1.25[bg];"
          f"[0:v]{fgs},pad=iw+40:ih+40:20:20:color=black@0,"
          f"format=rgba[fg0];[fg0]split[fg][sh];"
          f"[sh]colorchannelmixer=rr=0:gg=0:bb=0:aa=0.55,gblur=sigma=16[shadow];"
          f"[bg][shadow]overlay=(W-w)/2+10:'(H-h)/2-260+30+10*sin(2*PI*t/3.2)'[b1];"
          f"[b1][fg]overlay=(W-w)/2:'(H-h)/2-260+14*sin(2*PI*t/3.2)':format=auto,format=yuv420p,"
          f"{_motion(style, dur)},setsar=1,fps={FPS},"
          f"eq=contrast=1.04:saturation=1.08,vignette=PI/6,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", img, "-t", f"{dur:.3f}",
         "-filter_complex", fc, "-map", "[v]", *ENC, out])
    _with_sweep(out)


_SWEEP: dict = {}


def _sweep_png() -> Path:
    """แถบแสงเฉียงโปร่งๆ สำหรับเอฟเฟกต์แสงกวาด (ทำครั้งเดียวต่อรอบ)"""
    if _SWEEP.get("p") and Path(_SWEEP["p"]).exists():
        return Path(_SWEEP["p"])
    import numpy as np
    from PIL import Image
    bw = int(W * 0.9)
    ys, xs = np.mgrid[0:H, 0:bw].astype(np.float32)
    cx = bw / 2 + (ys - H / 2) * 0.32  # แถบเฉียง
    dist = np.abs(xs - cx) / (W * 0.11)
    a = (np.clip(1 - dist, 0, 1) ** 1.8 * 90).astype(np.uint8)
    rgba = np.dstack([np.full_like(a, 255), np.full_like(a, 250), np.full_like(a, 228), a])
    im = Image.fromarray(rgba, "RGBA")
    p = Path(os.getenv("TMPDIR", "/tmp")) / f"sweep_{os.getpid()}.png"
    im.save(p)
    _SWEEP["p"] = str(p)
    return p


def _with_sweep(out: Path, start: float = 0.35, dur: float = 0.9):
    """คลิปร้านลูกค้า: แสงกวาดผ่านภาพ 1 ครั้ง (ดูแพงแบบโฆษณา)"""
    if not os.getenv("CLIENT_ORDER") or not out.exists():
        return
    try:
        sw = _sweep_png()
        tmp = out.with_name(out.stem + "_sw.mp4")
        x = f"-w+(W+w)*min(1\\,max(0\\,(t-{start})/{dur}))"
        run(["ffmpeg", "-y", "-v", "error", "-i", out, "-loop", "1", "-i", sw, "-filter_complex",
             f"[0:v][1:v]overlay=x='{x}':y=0:shortest=1:format=auto,format=yuv420p[v]", "-map", "[v]", *ENC, tmp])
        tmp.replace(out)
    except Exception as e:
        print(f"[sweep] ข้าม: {e}", flush=True)


def card_shot(img: Path, dur: float, style: int, out: Path):
    """การ์ดสินค้าเต็มจอ + ซูมเข้า/ออกช้าๆ (ไม่ย่อเป็นกรอบเล็ก ไม่แพนจนตัวหนังสือตกขอบ)"""
    d = max(dur, 0.1)
    z = f"1.0+0.06*t/{d}" if style % 2 == 0 else f"1.06-0.06*t/{d}"
    fc = (f"[0:v]scale={W}:{H},scale=w='iw*({z})':h=-2:eval=frame,crop={W}:{H}:(iw-{W})/2:(ih-{H})/2,"
          f"setsar=1,fps={FPS},format=yuv420p[v]")
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-i", img, "-t", f"{dur:.3f}",
         "-filter_complex", fc, "-map", "[v]", *ENC, out])
    _with_sweep(out, 0.5, 1.0)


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


def _karaoke(p: str, d: float, hl=()) -> str:
    """ซับแบบคาราโอเกะ: คำที่กำลังพูดค่อยๆ เปลี่ยนเป็นสีเหลือง (ตามเวลาโดยประมาณจากความยาวคำ) · คำไฮไลต์ยังเด่นเหมือนเดิม"""
    if os.getenv("KARAOKE", "1") != "1" or not p.strip():
        txt = _esc(p)
        for h in hl:
            txt = txt.replace(h, r"{\c&H00E6FF&}" + h + r"{\c&HFFFFFF&}")
        return txt
    try:
        from pythainlp.tokenize import word_tokenize
        words = [w for w in word_tokenize(p, keep_whitespace=True) if w]
    except Exception:
        words = re.findall(r"\S+\s*|\s+", p) or [p]
    total = sum(len(w) for w in words) or 1
    lead = 0.12  # เริ่มเปลี่ยนสีหลังซับเด้งขึ้นเล็กน้อย
    out = [(r"{\1c&H3C3CE6&\2c&HF0F0F0&}" if HORROR else r"{\1c&H00E6FF&\2c&HFFFFFF&}") + r"{\k" + str(int(lead * 100)) + "}"]
    span = max(0.1, d - lead - 0.05)
    for w in words:
        cs = max(1, int(round(span * len(w) / total * 100)))
        out.append(r"{\kf" + str(cs) + "}" + _esc(w))
    return "".join(out)


def _ts(t: float) -> str:
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _esc(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


HFX: dict | None = None  # เอฟเฟกต์คลิปผีที่สุ่มได้ (bot/horror_fx.py)
SCARE: dict | None = None  # ผีโผล่ {"face","body","apparition","jump","sting"} (bot/scare.py)
HORROR = False  # โหมดเรื่องผี: โทนมืด อมเขียวฟ้า เม็ดฟิล์ม ซับจางเข้า สีแดง เสียงลม
FX_TRACK: Path | None = None
SHAKES: list = []  # เวลาที่ภาพสั่น (คำแรง เช่น เผ็ด! หม่าล่า!)  # แอนิเมชันประกอบ (bot/fx.py) ซ้อนก่อนซับ
DRAMA: dict | None = None  # ตั้งโดย pipeline เมื่อเป็นละคร: {"cast", "spans", "lines"}


def write_ass(scenes: list[dict], title: str, total: float, out: Path, highlights=()) -> dict:
    f = config.FONT_NAME
    sub_mv = 640
    lay = None
    if DRAMA:
        from . import drama
        lay = drama.layout(DRAMA["cast"], W, H)
        sub_mv = H - lay["sub_bottom"]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{f},120,&H00FFFFFF,&H0000E6FF,&H00101010,&H90000000,1,0,0,0,100,100,0,0,1,10,5,2,90,90,{sub_mv},1
Style: Name,{f},60,&H00FFFFFF,&H00FFFFFF,&H00202020,&H00000000,1,0,0,0,100,100,1,0,3,12,0,2,10,10,10,1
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
                  r"{\fad(150,250)\t(0,250,\fscx105\fscy105)\t(250,400,\fscx100\fscy100)}" + _esc(os.getenv("SERIES_TAG") or config.PAGE_NAME))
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
            hit = any(h in txt for h in hl)
            if hit and (not ding_times or t - ding_times[-1] > 2.5) and t > 1.5:
                ding_times.append(t)
            pop = (r"{\fad(220,140)\blur1.2\3c&H101010&}" if HORROR else
                   r"{\fscx82\fscy82\t(0,110,\fscx106\fscy106)\t(110,190,\fscx100\fscy100)}")
            ev.append(f"Dialogue: 1,{_ts(t)},{_ts(t + d - 0.02)},Sub,,0,0,0,,{pop}{_karaoke(p, d, hl)}")
            t += d
    # ละคร: ป้ายชื่อเหนือหัวคนที่กำลังพูด (สีตามตัวละคร)
    if DRAMA and lay:
        cols = {"white": "&H00C08A3F&", "gold": "&H003A8AC8&", "cream": "&H001B53E2&", "blue": "&H00FF7B3F&",
                "pink": "&H008A5CFF&", "green": "&H0064B72F&", "dark": "&H004040E0&"}
        names = {c["id"]: c for c in DRAMA["cast"]}
        for (st, en, sp) in DRAMA["spans"]:
            c = names.get(sp)
            if not c or en - st < 0.3:
                continue
            x, y = lay["tags"][c["id"]]
            ev.append(f"Dialogue: 2,{_ts(st)},{_ts(en)},Name,,0,0,0,,"
                      rf"{{\pos({x},{y})\3c{cols.get(c['palette'], '&H00303030&')}\fad(120,120)}}" + _esc(c["name"]))
    # การ์ดปิดท้าย
    cta = max(total - 2.6, total * 0.8)
    ev.append(f"Dialogue: 3,{_ts(cta)},{_ts(total)},CTA,,0,0,0,,"
              r"{\fad(200,0)\fscx60\fscy60\t(0,220,\fscx108\fscy108)\t(220,340,\fscx100\fscy100)}"
              + (_esc(os.getenv("END_TEXT")) + "\\N" if os.getenv("END_TEXT") else "กดติดตาม\\N") + _esc(config.PAGE_NAME))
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
    if os.getenv("CLIENT_ORDER") and not HORROR and os.getenv("BEAT_PULSE", "1") != "0":
        # ซูมกระแทกทุกครั้งที่เปลี่ยนฉาก + ภาพสั่นตอนพูดคำแรง (แบบคลิป TikTok)
        zp = "+".join(f"0.06*between(t,{a:.2f},{a + 0.28:.2f})*(1-(t-{a:.2f})/0.28)" for a in starts[1:][:20]) or "0"
        sh = "+".join(f"between(t,{b:.2f},{b + 0.4:.2f})*(1-(t-{b:.2f})/0.4)" for b in SHAKES[:6]) or "0"
        chain.append(f"{last}scale=w='trunc(iw*(1.05+{zp})/2)*2':h=-2:eval=frame,"
                     f"crop={W}:{H}:x='(iw-{W})/2+({sh})*16*sin(t*75)':y='(ih-{H})/2+({sh})*10*cos(t*63)',setsar=1[bp]")
        last = "[bp]"
    if HORROR and SCARE:
        sc_ = SCARE
        if sc_.get("body"):  # ผีแวบ: เงาจางๆ ซ้อนฉาก กะพริบไม่ถึง 1 วิ
            ta = sc_["apparition"]
            inputs += ["-loop", "1", "-t", f"{total:.2f}", "-i", sc_["body"]]
            bi = sum(1 for x in inputs if x == "-i") - 1
            chain.append(f"[{bi}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},hue=s=0.15,"
                         f"eq=contrast=1.4:brightness=0.02,fps={FPS},format=yuv420p,setsar=1[gb];"
                         f"{last}format=yuv420p,setsar=1[gbase];"
                         f"[gbase][gb]blend=c0_mode=screen:c0_opacity=0.6:c1_expr=A:c2_expr=A:shortest=1:"
                         f"enable='between(t,{ta:.2f},{ta + 0.35:.2f})+between(t,{ta + 0.7:.2f},{ta + 1.0:.2f})'[gbo]")
            last = "[gbo]"
        if sc_.get("face"):  # ตุ้งแช่: หน้าผีเต็มจอ ซูมพุ่ง กะพริบ แล้วดับมืด
            tj = sc_["jump"]
            inputs += ["-loop", "1", "-t", f"{total:.2f}", "-i", sc_["face"]]
            fi = sum(1 for x in inputs if x == "-i") - 1
            z = f"(1.0+0.45*min(1,max(0,(t-{tj:.2f})/0.45)))"
            chain.append(f"[{fi}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                         f"scale=w='trunc({W}*{z}/2)*2':h=-2:eval=frame,crop={W}:{H},"
                         f"hue=s=0.35,eq=contrast=1.35:brightness=-0.02,colorbalance=gs=0.05:bs=0.03,setsar=1[gf];"
                         f"{last}[gf]overlay=0:0:enable='between(t,{tj:.2f},{tj + 0.8:.2f})',"
                         f"drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,{tj + 0.8:.2f},{tj + 0.95:.2f})'[gfo]")
            last = "[gfo]"
    if HORROR and SCARE and HFX and HFX.get("v"):
        try:
            from . import horror_fx
            import subprocess as _sp
            _font = _sp.run(["fc-match", "-f", "%{file}", "Kanit:extrabold"], capture_output=True, text=True).stdout
            hf = horror_fx.video_filters(HFX, W, H, total, SCARE.get("jump", total * 0.75),
                                         SCARE.get("apparition", total * 0.4), starts, _font if "Kanit" in _font else "")
            if hf:
                chain.append(f"{last}{','.join(hf)},setsar=1[hfx]")
                last = "[hfx]"
        except Exception as e:
            print(f"[horror_fx] ข้าม: {e}", flush=True)
    if FX_TRACK and Path(FX_TRACK).exists():
        inputs += ["-i", FX_TRACK]
        chain.append(f"[{n}:v]scale={W}:{H}:flags=bicubic,format=rgba[fxz];{last}[fxz]overlay=0:0:format=auto:eof_action=pass[fxo]")
        last = "[fxo]"
    sub = ass.resolve().as_posix().replace(":", r"\:")
    grade = ("eq=contrast=1.05:saturation=1.08,colorbalance=rm=0.03:gm=0.01:bm=-0.03,"  # โทนอุ่นแบบโฆษณา ทุกฉากเป็นชุดเดียวกัน
             "vignette=PI/5.5,noise=alls=4:allf=t,")
    if HORROR:  # หนังผี: มืดลง สีจืด อมเขียวฟ้า ขอบมืดหนัก เม็ดฟิล์ม + ไฟกะพริบเบาๆ
        grade = ("eq=contrast=1.10:brightness='-0.035+0.02*sin(t*7)*sin(t*2.3)':saturation=0.55:eval=frame,"
                 "colorbalance=rs=-0.06:gs=0.02:bs=0.09:rm=-0.04:gm=0.03:bm=0.05,"
                 "vignette=PI/3.4,noise=alls=10:allf=t,")
    tail = (grade + f"drawbox=x=0:y=ih-14:w='iw*t/{total:.3f}':h=14:color=0xFFD400@0.95:t=fill,"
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
    if DRAMA:
        try:
            from . import drama
            mt = drama.cast_track(nar, total, DRAMA["cast"], DRAMA["spans"], work / "cast.mov", W)
            mi = add_input(mt)
            y0 = drama.layout(DRAMA["cast"], W, H)["y0"]
            chain.append(f"[{mi}:v]format=rgba[mz];{last}[mz]overlay=x=0:y={y0}:format=auto:eof_action=pass,{tail}")
        except Exception as e:
            print(f"[drama] ทำนักแสดงไม่ได้: {e}", flush=True)
            chain.append(f"{last}{tail}")
    elif config.MASCOT and not HORROR:  # เรื่องผีเน้นสมจริง: ไม่ใส่ตัวการ์ตูน
        try:
            mt = mascot_track(nar, total, config.PAGE_KEY, work / "mascot.mov", size=540)
        except Exception as e:
            print(f"[mascot] ข้าม: {e}", flush=True)
    if DRAMA:
        pass
    elif mt:
        mi = add_input(mt)
        if os.getenv("CLIENT_ORDER"):  # คลิปขายของ: พรีเซนเตอร์ตัวเล็กมุมขวาล่าง ไม่บังสินค้า
            chain.append(f"[{mi}:v]format=rgba,scale=520:-1[mz];{last}[mz]overlay=x=W-w+20:y=H-h-40:format=auto:eof_action=pass,{tail}")
        else:
            chain.append(f"[{mi}:v]format=rgba[mz];{last}[mz]overlay=x=-40:y=H-h-130:format=auto:eof_action=pass,{tail}")
    else:
        chain.append(f"{last}{tail}")
    ni = add_input(nar)
    _echo = ",aecho=0.8:0.6:70|140:0.22|0.12" if (HORROR and HFX and "voice_echo" in HFX.get("a", [])) else ""
    a_parts = [f"[{ni}:a]volume=1.2,aformat=sample_rates=44100:channel_layouts=stereo{_echo}[nar0]"]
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

    if HORROR:  # เสียงลมหวีดเบาๆ ตลอดคลิป (แต่งจากสัญญาณรบกวน ไม่ใช้ไฟล์มีลิขสิทธิ์)
        inputs += ["-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.6:duration={total + 1:.2f}:seed=7"]
        wi = sum(1 for x in inputs if x == "-i") - 1
        a_parts.append(f"[{wi}:a]aformat=sample_rates=44100:channel_layouts=stereo,lowpass=f=650,highpass=f=90,"
                       f"volume='0.10+0.08*sin(2*PI*t/6.5)*sin(2*PI*t/2.7)':eval=frame,"
                       f"afade=t=in:d=1.5,afade=t=out:st={max(total - 2, 0):.2f}:d=2[wind]")
        mix.append("[wind]")
    if HORROR and SCARE and SCARE.get("amb"):  # เสียงผี: โดรน หญิงฮัม ประตูเอี๊ยด กระซิบ หัวใจเต้น
        inputs += ["-i", SCARE["amb"]]
        ai_ = sum(1 for x in inputs if x == "-i") - 1
        a_parts.append(f"[{ai_}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.55[ghostamb]")
        mix.append("[ghostamb]")
    if HORROR and SCARE and SCARE.get("sting") and SCARE.get("face"):
        inputs += ["-i", SCARE["sting"]]
        si = sum(1 for x in inputs if x == "-i") - 1
        ms = int(SCARE["jump"] * 1000)
        a_parts.append(f"[{si}:a]aformat=sample_rates=44100:channel_layouts=stereo,adelay={ms}|{ms},volume=1.1[sting]")
        mix.append("[sting]")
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


def _face_src(path: str):
    """ตัวละครจากรูปหน้าลูกค้า (แปลงเป็นการ์ตูนมาแล้วจากหน้าเว็บ): ใส่หน้าแทนจอหน้าหุ่นยนต์ พูดแล้วคางขยับ"""
    import numpy as np
    from PIL import Image, ImageOps
    if not Path(path).exists():
        return None
    base = config.BASE_DIR / "assets" / "cast"
    head = np.array(Image.open(base / "white_head_c0.png").convert("RGBA")).astype(int)
    lum = head[..., 0] * .3 + head[..., 1] * .59 + head[..., 2] * .11
    dark = (lum < 70) & (head[..., 3] > 200)
    ys, xs = np.where(dark)
    x0, y0, x1, y1 = xs.min() - 6, ys.min() - 6, xs.max() + 6, ys.max() + 6
    mk = np.zeros(dark.shape, np.uint8)
    for y in range(y0, y1 + 1):  # เติมเต็มพื้นที่จอทีละแถว (รวมตาที่อยู่ในจอ)
        row = np.where(dark[min(max(y, ys.min()), ys.max())])[0]
        if len(row):
            mk[y, max(row.min() - 6, 0):row.max() + 7] = 255
    mask = Image.fromarray(mk, "L")
    w, h = x1 - x0 + 1, y1 - y0 + 1
    from PIL import ImageFilter
    src = Image.open(path).convert("RGB")
    face = ImageOps.fit(src, (w, h)).filter(ImageFilter.GaussianBlur(18))  # พื้นหลังจอ = สีจากรูปเบลอ
    fs = int(h * 1.18)  # ทั้งหน้า (หน้าผาก-คาง) อยู่ในจอ ปากไม่โดนตัด
    face.paste(src.resize((fs, fs)), ((w - fs) // 2, int(-h * 0.10)))

    def jaw(m):  # ปากอ้า: ยืดครึ่งล่างของหน้าลงเล็กน้อยตามระดับเสียง
        if not m:
            return face
        cut = int(h * 0.56)
        low = face.crop((0, cut, w, h)).resize((w, int((h - cut) * (1 + 0.07 * m))))
        out = face.copy()
        out.paste(low, (0, cut))
        return out
    faces = {m: jaw(m) for m in range(3)}

    def ld(name):
        im = Image.open(base / f"white_{name}.png").convert("RGBA")
        if name.startswith("head_"):
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            layer.paste(faces[int(name[-1]) if name[-1].isdigit() else 0], (x0, y0))
            im.paste(layer, (0, 0), mask)
        return im
    return ld


def _custom_src(spec: str):
    """ตัวละครที่ลูกค้าสร้างเอง: "c:<สีหลัก>:<สีรอง>:<เครื่องประดับ+...>:<m|f>" (ย้อมสีแบบเดียวกับ docs/shop/charmaker.js)"""
    import re
    import numpy as np
    from PIL import Image
    f = (spec.split(":") + [""] * 5)[1:5]
    main, acc2, accs = f[0], f[1], [a for a in f[2].split("+") if a and a != "none"]
    ok = lambda h: bool(re.fullmatch(r"[0-9a-fA-F]{6}", h or ""))
    pal = main if main in ("gold", "dark") else "white"
    base = config.BASE_DIR / "assets" / "cast"
    M = np.array([int(main[i:i + 2], 16) for i in (0, 2, 4)], float) if ok(main) else None
    A = acc2 if ok(acc2) else (main if ok(main) else "")
    acc_imgs = [Image.open(base / f"acc_{a}.png").convert("RGBA") for a in accs if (base / f"acc_{a}.png").exists()]

    def hsv(rgb):
        r, g, b = rgb[..., 0] / 255, rgb[..., 1] / 255, rgb[..., 2] / 255
        mx, mn = np.max(rgb / 255, -1), np.min(rgb / 255, -1)
        d = mx - mn
        h = np.zeros_like(mx)
        nz = d > 0
        rr = nz & (mx == r)
        gg = nz & (mx == g) & ~rr
        bb = nz & ~rr & ~gg
        h[rr] = ((g - b)[rr] / d[rr]) % 6
        h[gg] = (b - r)[gg] / d[gg] + 2
        h[bb] = (r - g)[bb] / d[bb] + 4
        return (h * 60) % 360, np.where(mx > 0, d / np.maximum(mx, 1e-9), 0), mx

    def rgb_from(h, s, v):
        c = v * s
        x = c * (1 - np.abs((h / 60) % 2 - 1))
        m = v - c
        z = np.zeros_like(h)
        k = (h // 60).astype(int) % 6
        r = np.choose(k, [c, x, z, z, x, c])
        g = np.choose(k, [x, c, c, x, z, z])
        b = np.choose(k, [z, z, x, c, c, x])
        return np.stack([r + m, g + m, b + m], -1) * 255

    def tint(im):
        a = np.asarray(im).astype(float)
        rgb, al = a[..., :3], a[..., 3]
        h, s, v = hsv(rgb)
        out = rgb.copy()
        if A:
            ah, as_, _ = hsv(np.array([[int(A[i:i + 2], 16) for i in (0, 2, 4)]], float))
            sel = (s > 0.35) & (v > 0.3) & (al > 0)
            out[sel] = rgb_from(np.full(sel.sum(), ah[0]), np.full(sel.sum(), float(np.clip(as_[0] * .95, .55, 1))), v[sel])
        if M is not None:
            L = M + (255 - M) * 0.22
            sel = ~((s > 0.35) & (v > 0.3)) & (al > 0)
            out[sel] = rgb[sel] * 0.12 + (rgb[sel] * L / 255) * 0.88
        a[..., :3] = np.clip(out, 0, 255)
        return Image.fromarray(a.astype("uint8"), "RGBA")

    def ld(name):
        im = tint(Image.open(base / f"{pal}_{name}.png").convert("RGBA"))
        if name.startswith("head_"):
            for x in acc_imgs:
                im.alpha_composite(x)
        return im
    return ld


def _mascot_src(key: str):
    """คืนฟังก์ชันโหลดชิ้นส่วนตัวละคร (ขนาด 512 ดั้งเดิม) หรือ None
    key = "sara"/"adeet"/"kin" (assets/mascots2) หรือ "สี:เครื่องประดับ" เช่น "pink:bow" (assets/cast + หมวก/โบว์ทับหัว)"""
    from PIL import Image
    key = config.CHARACTER or key
    if key.startswith("face:"):
        return _face_src(key[5:])
    if key.startswith("c:"):
        return _custom_src(key)
    if key.startswith("a:"):  # ตัวละครสัตว์/มาสคอต 30 ตัว (+ เครื่องประดับ เช่น "a:cat:crown")
        base = config.BASE_DIR / "assets" / "animals"
        k, acc = (key[2:].split(":", 1) + [""])[:2]
        if not k.isalnum() or not (base / f"{k}_body.png").exists():
            return None
        ap = config.BASE_DIR / "assets" / "cast" / f"acc_{acc}.png"
        accim = Image.open(ap).convert("RGBA") if acc and acc.replace("_", "").isalnum() and ap.exists() else None

        def ld_a(name):
            im = Image.open(base / f"{k}_{name}.png").convert("RGBA")
            if accim is not None and name.startswith("head_"):
                im.alpha_composite(accim)
            return im
        return ld_a
    if ":" in key:
        pal, acc = (key.split(":", 1) + ["none"])[:2]
        base = config.BASE_DIR / "assets" / "cast"
        if not (base / f"{pal}_body.png").exists():
            return None
        accim = Image.open(base / f"acc_{acc}.png").convert("RGBA") if (base / f"acc_{acc}.png").exists() else None

        def ld(name):
            im = Image.open(base / f"{pal}_{name}.png").convert("RGBA")
            if accim is not None and name.startswith("head_"):
                im.alpha_composite(accim)
            return im
        return ld
    base = config.BASE_DIR / "assets" / "mascots2"
    if not (base / f"{key}_body.png").exists():
        return None
    return lambda name: Image.open(base / f"{key}_{name}.png").convert("RGBA")


def mascot_track(narration_wav: Path, total: float, key: str, out: Path, size: int = 380) -> Path | None:
    """ตัวละครผู้เล่าเรื่องแบบมีแขน-มือ: ปากขยับตามเสียงจริง กะพริบตา ยกมือ/กางมือ/ชี้ ตามจังหวะพูด พักแขนตอนเงียบ
    ประกอบภาพทีละเฟรมจากชิ้นส่วน (หัว/ตัว/แขน) แล้วส่งเข้า ffmpeg เป็นวิดีโอโปร่งใส"""
    import math
    import wave
    import numpy as np
    from PIL import Image
    src = _mascot_src(key)
    if src is None:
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
    talk = np.convolve(lvl, np.ones(12) / 12, mode="same") > 0.22  # กำลังพูดอยู่ (เฉลี่ย ~0.4 วิ)

    k = size / 512 * 0.5  # ชิ้นส่วน 512px -> ผืนผ้าใบ size*... (ตัวละครกินพื้นที่ ~ครึ่งล่างของกรอบ)
    S = size

    def load(name, scale):
        im = src(name)
        return im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)

    sc = size / 512 * 1.0
    heads = {f"{e}{m}": load(f"head_{e}{m}", sc) for e in "oc" for m in "012"}
    body = load("body", sc)
    arm = load("arm", sc)
    L = heads["o0"].width  # ขนาดชิ้นส่วนหลังย่อ
    ox, oy = (S - L) // 2, S - L + int(L * 0.04)  # วางตัวละครชิดล่างกลางกรอบ (เผื่อที่ให้แขนกาง)
    sh_r = (ox + int(346 * sc), oy + int(428 * sc))  # ไหล่ขวา(จอ)
    sh_l = (ox + int(166 * sc), oy + int(428 * sc))
    piv = arm.width // 2

    # ปาก
    mouth, hold = [], 0
    for v in lvl:
        m = 0 if v < 0.15 else (1 if v < 0.55 else 2)
        if mouth and m != mouth[-1] and hold < 2:
            m, hold = mouth[-1], hold + 1
        else:
            hold = 0
        mouth.append(m)
    rnd = random.Random(11)
    blink = np.zeros(n, bool)
    t = rnd.uniform(1.5, 3.0)
    while t * fps < n:
        blink[int(t * fps):int(t * fps) + 4] = True
        t += rnd.uniform(2.5, 5.0)
    # ท่าทางแขน (องศา: ขวา + = กางออก, ซ้าย - = กางออก)
    poses = [(80, -14), (55, -55), (140, -12), (16, -78), (100, -35), (30, -110)]
    rest = (10, -10)
    cur = list(rest)
    tgt = list(rest)
    next_change = 0
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{S}x{S}",
                             "-r", str(fps), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb", str(out)],
                            stdin=subprocess.PIPE)
    for i in range(n):
        tt = i / fps
        if talk[i]:
            if i >= next_change:
                tgt = list(rnd.choice(poses))
                next_change = i + int(rnd.uniform(0.7, 1.6) * fps)
        else:
            tgt = list(rest)
            next_change = i
        for j in (0, 1):  # เคลื่อนแบบนุ่ม (ease)
            cur[j] += (tgt[j] - cur[j]) * 0.16
        wig = 6 * math.sin(tt * 7.5) if talk[i] else 0  # มือไหวเล็กน้อยตอนพูด
        ar, al = cur[0] + (wig if cur[0] > 30 else 0), cur[1] - (wig if cur[1] < -30 else 0)
        bob = int(3 * math.sin(tt * 2 * math.pi / 1.8))
        nod = int(-4 * abs(math.sin(tt * 9))) if talk[i] else 0
        fr = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        for ang, (px, py) in ((ar, sh_r), (al, sh_l)):
            ra = arm.rotate(ang, resample=Image.BICUBIC)
            fr.alpha_composite(ra, (px - piv, py - piv + bob))
        fr.alpha_composite(body, (ox, oy + bob))
        hk = ("c" if blink[i] else "o") + str(mouth[i])
        fr.alpha_composite(heads[hk], (ox, oy + bob + nod))
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ทำวิดีโอตัวละครไม่สำเร็จ")
    return out


def mascot_pose(key: str, out: Path, arms=(158, -158), mouth: int = 2, size: int = 720) -> Path | None:
    """ภาพนิ่งตัวละครท่าเดียว (ค่าเริ่มต้น = ยกสองมือตกใจ อ้าปาก) สำหรับภาพปก"""
    from PIL import Image
    src = _mascot_src(key)
    if src is None:
        return None
    sc = size / 512 * 0.8

    def load(name):
        im = src(name)
        return im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
    head, body, arm = load(f"head_o{mouth}"), load("body"), load("arm")
    L = head.width
    ox, oy = (size - L) // 2, size - L
    fr = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    piv = arm.width // 2
    for ang, (sx, sy) in ((arms[0], (346, 428)), (arms[1], (166, 428))):
        fr.alpha_composite(arm.rotate(ang, resample=Image.BICUBIC),
                           (ox + int(sx * sc) - piv, oy + int(sy * sc) - piv))
    fr.alpha_composite(body, (ox, oy))
    fr.alpha_composite(head, (ox, oy))
    fr.save(out)
    return out


def horror_cover(bg: Path, text: str, page: str, out: Path, work: Path, ep: str = "") -> Path:
    """ปกคลิปผี 1080x1920: หน้าผีเต็มจอ มืด เม็ดฟิล์ม + ชื่อเรื่องตัวใหญ่ขาว-แดง + ป้าย "อย่าดูคนเดียว" """
    def vis(x):
        return sum(1 for ch in x if not unicodedata.combining(ch))

    def wrap(limit):
        out_, cur = [], ""
        for wd in _thai_words(text.strip()):
            if cur.strip() and vis(cur + wd) > limit:
                out_.append(cur.strip())
                cur = ""
            cur += wd
        return out_ + ([cur.strip()] if cur.strip() else [])
    for limit, fs in ((6, 210), (7, 185), (9, 155), (12, 125)):
        lines = wrap(limit)
        if len(lines) <= 3:
            break
    body = "\\N".join(("{\\c&H2020E8&}" if i == len(lines) - 1 else "{\\c&HFFFFFF&}") + _esc(x) for i, x in enumerate(lines))
    f = config.FONT_NAME
    ass = work / "hcover.ass"
    ass.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Big,{f},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,14,12,2,60,60,300,1
Style: Kick,{f},62,&H00FFFFFF,&H00FFFFFF,&H001818C8,&H00000000,1,0,0,0,100,100,2,0,3,16,0,2,60,60,{300 + fs * len(lines) + 40},1
Style: Tag,{f},46,&H00D0D0D0,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,2,0,1,4,0,8,60,60,110,1
Style: Ep,{f},64,&H00101010,&H00FFFFFF,&H00FFFFFF,&H00000000,1,0,0,0,100,100,0,0,3,14,0,9,60,60,230,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 2,0:00:00.00,0:00:09.00,Big,,0,0,0,,{{\\blur1}}{body}
Dialogue: 2,0:00:00.00,0:00:09.00,Kick,,0,0,0,,⚠ อย่าดูคนเดียว
Dialogue: 2,0:00:00.00,0:00:09.00,Tag,,0,0,0,,{_esc(page)}
""" + (f"Dialogue: 2,0:00:00.00,0:00:09.00,Ep,,0,0,0,,{_esc(ep)}\n" if ep else ""), "utf-8")
    sub = ass.resolve().as_posix().replace(":", r"\:")
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},hue=s=0.35,"
          f"eq=contrast=1.2:brightness=0.0:gamma=1.15,colorbalance=gs=0.04:bs=0.06,vignette=PI/3.5,noise=alls=10:allf=t,"
          f"subtitles='{sub}',format=yuvj420p[v]")
    run(["ffmpeg", "-y", "-v", "error", "-i", bg, "-filter_complex", fc, "-map", "[v]", "-frames:v", "1", "-q:v", "3", out])
    return out


def make_cover(bg: Path, title: str, key: str, page: str, out: Path, work: Path) -> Path:
    """ภาพปกคลิป 1080x1920: ภาพเรื่องเด่นด้านบน + ชื่อเรื่องตัวใหญ่สีเหลือง/ขาว + หุ่นยนต์ท่าตกใจ + ป้ายชื่อเพจ"""
    import numpy as np
    from PIL import Image
    grad = work / "cover_grad.png"
    a = np.zeros((H, W, 4), np.uint8)
    ramp = np.clip((np.arange(H) - H * 0.42) / (H * 0.38), 0, 1) ** 1.2
    a[..., 3] = (ramp[:, None] * 235).astype(np.uint8)
    Image.fromarray(a, "RGBA").save(grad)
    if DRAMA:
        from . import drama
        pose = drama.pose_image(DRAMA["cast"], work / "cover_pose.png")
    else:
        pose = mascot_pose(key, work / "cover_pose.png")
    # ชื่อเรื่อง: ตัดคำไทยเป็น 2-3 บรรทัด บรรทัดแรกเหลือง ที่เหลือขาว
    def vis(x):  # นับเฉพาะตัวที่กินที่ (ไม่นับสระบน/ล่าง วรรณยุกต์)
        return sum(1 for ch in x if not unicodedata.combining(ch))

    def wrap(limit):
        out, cur = [], ""
        for wd in _thai_words(title.strip()):
            if cur.strip() and vis(cur + wd) > limit:
                out.append(cur.strip())
                cur = ""
            cur += wd
        return out + ([cur.strip()] if cur.strip() else [])
    for limit, fs in ((7, 190), (8, 170), (10, 145), (13, 120)):  # ใหญ่ที่สุดที่ไม่เกิน 3 บรรทัด
        lines = wrap(limit)
        if len(lines) <= 3:
            break
    body = "\\N".join(("{\\c&H00D7FF&}" if i == 0 else "{\\c&HFFFFFF&}") + _esc(x) for i, x in enumerate(lines))
    f = config.FONT_NAME
    ass = work / "cover.ass"
    ass.write_text(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Big,{f},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,3,1,16,10,7,60,60,{900 if DRAMA else 1120},1
Style: Tag,{f},56,&H00101010,&H00FFFFFF,&H0000D7FF,&H00000000,1,0,0,0,100,100,2,0,3,16,0,7,60,60,90,1
Style: Kick,{f},70,&H00FFFFFF,&H00FFFFFF,&H001B53E2,&H00000000,1,0,0,0,100,100,0,0,3,18,0,7,60,60,{790 if DRAMA else 1010},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 2,0:00:00.00,0:00:09.00,Big,,0,0,0,,{{\\frz3}}{body}
Dialogue: 2,0:00:00.00,0:00:09.00,Tag,,0,0,0,,{_esc(page)}
Dialogue: 2,0:00:00.00,0:00:09.00,Kick,,0,0,0,,{{\\frz3}}รู้หรือยัง?
""", "utf-8")
    sub = ass.resolve().as_posix().replace(":", r"\:")
    ins = ["-loop", "1", "-i", bg, "-i", grad]
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=30,"
          f"eq=brightness=-0.12:saturation=1.3[bg];"
          f"[0:v]scale={int(W * 0.9)}:{int(H * (0.32 if DRAMA else 0.43))}:force_original_aspect_ratio=decrease,"
          f"pad=iw+16:ih+16:8:8:color=white[fg];"
          f"[bg][fg]overlay=(W-w)/2:150[b1];[b1][1:v]overlay=0:0[b2]")
    last = "[b2]"
    if pose:
        ins += ["-i", pose]
        fc += (f";[2:v]scale=920:-1[m];{last}[m]overlay=(W-w)/2:H-h-10[b3]" if DRAMA else
               f";[2:v]scale=640:-1[m];{last}[m]overlay=W-w+40:H-h-20[b3]")
        last = "[b3]"
    fc += f";{last}subtitles='{sub}',format=yuvj420p[v]"
    run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", fc, "-map", "[v]", "-frames:v", "1",
         "-q:v", "3", out])
    return out
