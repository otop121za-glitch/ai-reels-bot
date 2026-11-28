# 🎬 AI Reels Bot — ทำคลิปสาระลง Facebook Reels อัตโนมัติ

```
เทรนด์ (Google Trends TH / YouTube) → AI เลือกหัวข้อ + เขียนบท (Claude)
→ เสียงพากย์ไทย (Edge TTS) → ฟุตเทจถูกลิขสิทธิ์ (Pexels)
→ ตัดต่อ 9:16 + ซูม + ซับไทย + เพลง (ffmpeg) → โพสต์ Reels (Graph API)
```

## 1. ติดตั้ง
ต้องมี Python 3.10+ และ ffmpeg (มี libass)

```bash
# Ubuntu / VPS
sudo apt install ffmpeg fonts-thai-tlwg
# Mac
brew install ffmpeg

cd ai-reels-bot
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env    # แล้วกรอกคีย์
python app.py           # เปิด http://localhost:8000
```

## 2. คีย์ที่ต้องใช้
| คีย์ | เอาจากไหน | ค่าใช้จ่าย |
|---|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com | จ่ายตามใช้ (ไม่กี่บาทต่อคลิป) |
| `PEXELS_API_KEY` | pexels.com/api | ฟรี |
| `FB_PAGE_ID`, `FB_PAGE_TOKEN` | ดูข้อ 3 | ฟรี |
| `YOUTUBE_API_KEY` | Google Cloud Console (ไม่บังคับ) | ฟรี |

## 3. ขอ Facebook Page Token
1. ไปที่ developers.facebook.com → **Create App** (ประเภท Business)
2. เปิด **Graph API Explorer** → เลือกแอป → ขอสิทธิ์
   `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `publish_video`
3. กด **Generate Access Token** → แล้วเรียก `me/accounts` จะได้ `id` (= FB_PAGE_ID) และ `access_token` ของเพจ
4. แปลงเป็น token อายุยาว (Access Token Debugger → Extend) ไม่งั้นจะหมดอายุใน 1-2 ชม.

> ⚠️ Reels API โพสต์ได้เฉพาะ **Facebook Page** (ไม่ใช่โปรไฟล์ส่วนตัว) และจำกัด 30 โพสต์ / 24 ชม.

## 4. การใช้งาน
- **หน้าเว็บ**: ดูเทรนด์ → กด "ใช้" หรือเว้นว่างให้ AI เลือก → กด "เริ่มทำคลิป" → ดูพรีวิว แก้แคปชัน → กด "โพสต์ลง Reels"
- **อัตโนมัติ 100%**: ตั้ง `SCHEDULE_HOURS=09:00,18:30` และ `AUTO_PUBLISH=true` แล้วรัน `python app.py` ทิ้งไว้บน VPS
  (แนะนำให้ใช้ `false` ช่วงแรกเพื่อตรวจคุณภาพก่อน)

ไฟล์ที่ได้อยู่ใน `output/` ไฟล์ระหว่างทำอยู่ใน `work/` (ลบได้)

## 5. ทำไมไม่ดาวน์โหลดคลิปไวรัลของคนอื่นมาลง
ระบบนี้ใช้เทรนด์แค่เป็น **หัวข้อ** แล้วสร้างคลิปใหม่จากฟุตเทจ Pexels ที่อนุญาตให้ใช้ฟรี
การรีอัปคลิปของคนอื่น Facebook จะจับด้วย Rights Manager → โดนลบ / ปิดการสร้างรายได้ / เพจโดนแบน
ต้นฉบับแบบนี้จึงเพจโตได้ยาวกว่า และเข้าเงื่อนไขสร้างรายได้

## 6. ปรับแต่ง
- สไตล์บท/ความยาว → `bot/script_gen.py` (ตัวแปร `SYSTEM`)
- ฟอนต์/ขนาด/สีซับ → `bot/editor.py` (`write_ass`)
- เสียง → `TTS_VOICE` ใน `.env`
- Meta แนะนำให้ติดป้ายเนื้อหาที่ทำด้วย AI — ติ๊ก "AI info" ในโพสต์ได้ถ้าต้องการ

## 7. ปัญหาที่พบบ่อย
- **ซับเป็นสี่เหลี่ยม** → ยังไม่มีฟอนต์ไทย: ติดตั้ง `fonts-thai-tlwg` หรือเปลี่ยน `FONT_NAME`
- **FB error 200/10** → token ไม่มีสิทธิ์ `publish_video` หรือไม่ใช่ Page token
- **ดึงเทรนด์ไม่ได้** → Google เปลี่ยน RSS ชั่วคราว ใส่หัวข้อเองไปก่อน หรือเพิ่ม `YOUTUBE_API_KEY`

## 8. 🤖 AI Agent + ดูการทำงานสดจากมือถือ
ค่าเริ่มต้นใช้โหมด agent (`bot/agent.py`): Claude คิดเองทีละขั้น ดูเทรนด์ → ค้นเว็บเช็กข้อเท็จจริง → เขียนบท → สั่งตัดต่อ → ตรวจความยาว (แก้เองถ้าไม่ผ่าน) → โพสต์

ดูสด: แอป GitHub / เว็บ → repo → **Actions** → กดงานที่มีจุดเหลืองหมุน → **make-reel** → ขั้น "🤖 AI Agent ทำคลิป"
จะเห็นบรรทัด 💭 คิด / 🔎 ค้นเว็บ / 🛠️ ใช้เครื่องมือ / 🎙️ พากย์ / ✂️ ตัดต่อ / 🎉 โพสต์ แบบเรียลไทม์
งานเสร็จแล้วหน้า **Summary** จะสรุปบท แหล่งข้อมูล และลิงก์ดาวน์โหลดคลิป

ใช้โหมดเดิม (ไม่ใช่ agent): `python cli.py --simple`
