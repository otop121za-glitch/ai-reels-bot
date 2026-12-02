"""เข้ารหัสไฟล์ลูกค้าเดิมทั้งหมด (ครั้งเดียว · รันซ้ำได้ ไม่เสียหาย)"""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools import custstore as CS  # noqa: E402

if not CS.mk():
    sys.exit("❌ ไม่มีกุญแจร้าน")
n = 0
for f in sorted((ROOT / "customers").glob("*.json")):
    if f.name.startswith("_") or "enc" in json.loads(f.read_text("utf-8")):
        continue
    CS.save(f, CS.load(f))
    n += 1
print(f"🔒 เข้ารหัสแล้ว {n} บัญชี")
