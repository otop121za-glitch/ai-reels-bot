import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
WORK_DIR = BASE_DIR / "work"
OUTPUT_DIR = BASE_DIR / "output"
WORK_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

ANTHROPIC_API_KEY = "".join(os.getenv("ANTHROPIC_API_KEY", "").split())  # ตัดช่องว่าง/ขึ้นบรรทัดที่ติดมาตอนวาง
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
GEMINI_API_KEY = "".join(os.getenv("GEMINI_API_KEY", "").split())  # ฟรีจาก aistudio.google.com
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "")
GOOGLE_SEARCH = os.getenv("GOOGLE_SEARCH", "false").lower() == "true"

PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
PIXABAY_API_KEY = "".join(os.getenv("PIXABAY_API_KEY", "").split())
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")  # optional: ใช้ดูหัวข้อเทรนด์เท่านั้น

FB_PAGE_ID = "".join(os.getenv("FB_PAGE_ID", "").split()) or "1543764435476089"  # เพจ สาระสะดุ้ง
FB_PAGE_TOKEN = "".join(os.getenv("FB_PAGE_TOKEN", "").split())
FB_API_VERSION = os.getenv("FB_API_VERSION", "v27.0")

TREND_GEO = os.getenv("TREND_GEO", "TH")
PAGE_NAME = os.getenv("PAGE_NAME", "") or "สาระสะดุ้ง"
PAGE_KEY = os.getenv("PAGE_KEY", "") or "sara"
CHARACTER = os.getenv("CHARACTER", "").strip()  # ตัวละครที่ลูกค้าเลือก: "sara" หรือ "สี:เครื่องประดับ" เช่น "pink:bow" (ว่าง = ตามเพจ)
NICHE = os.getenv("NICHE", "").strip()  # แนวเนื้อหาของเพจ (ว่าง = สาระทั่วไป)
TTS_VOICE = os.getenv("TTS_VOICE", "") or "th-TH-NiwatNeural"  # ผู้ชาย (ผู้หญิง: th-TH-PremwadeeNeural)
NARRATOR_MALE = "Niwat" in TTS_VOICE
POLITE = "ครับ/นะครับ" if NARRATOR_MALE else "ค่ะ/นะคะ"
POLITE_WRONG = "ค่ะ/คะ/นะคะ" if NARRATOR_MALE else "ครับ"
FONT_NAME = os.getenv("FONT_NAME", "Loma")  # Kanit วางวรรณยุกต์ซ้อนผิดบนเครื่องทำคลิป -> ใช้ Loma


def _font_ok(name: str) -> bool:
    import subprocess
    try:
        return name.lower() in subprocess.run(["fc-list", ":", "family"], capture_output=True,
                                              text=True, timeout=10).stdout.lower()
    except Exception:
        return True


if not _font_ok(FONT_NAME):  # ไม่มี Kanit -> ใช้ฟอนต์ไทยที่มีในเครื่อง
    FONT_NAME = "Loma"
BG_MUSIC = os.getenv("BG_MUSIC", "")  # path ไฟล์เพลงที่มีลิขสิทธิ์ใช้ได้ (optional)

AUTO_PUBLISH = os.getenv("AUTO_PUBLISH", "false").lower() == "true"
SCHEDULE_HOURS = [h.strip() for h in os.getenv("SCHEDULE_HOURS", "").split(",") if h.strip()]

WIDTH, HEIGHT, FPS = 1080, 1920, 30

MASCOT = os.getenv("MASCOT", "true").lower() != "false"  # ตัวละครผู้เล่าเรื่องในคลิป
VIDEO_STYLE = os.getenv("VIDEO_STYLE", "drama").strip().lower()  # animation = ภาพการ์ตูนขยับ, footage = วิดีโอจริง

# ปิดการโพสต์ Facebook ได้ (ตั้ง Variable FB_ENABLED=true เมื่อมีบัญชี/เพจใช้งานได้อีกครั้ง)
FB_ENABLED = os.getenv("FB_ENABLED", "true").lower() != "false"


HORROR_WORDS = ("ผี", "หลอน", "ลี้ลับ", "สยอง", "ขนลุก", "อาถรรพ์", "horror", "ghost")


def horror() -> bool:
    """โหมดเรื่องผี/ลี้ลับ: ช่องลี้ลับสะดุ้ง หรือหัวข้อ/งานลูกค้าที่เป็นเรื่องผี (อ่านค่าใหม่ทุกครั้ง เพราะ portal ทำหลายงานต่อกัน)"""
    if os.getenv("HORROR") in ("0", "1"):
        return os.getenv("HORROR") == "1"
    if os.getenv("PAGE_KEY", "") == "leelab" and not os.getenv("CLIENT_ORDER"):
        return True
    txt = " ".join(os.getenv(k, "") for k in ("BRIEF", "TOPIC", "NICHE", "CLIENT_STYLE"))
    return any(w in txt for w in HORROR_WORDS)
