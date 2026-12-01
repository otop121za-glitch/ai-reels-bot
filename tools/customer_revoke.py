"""ยกเลิก/ระงับลูกค้า (เช่น สลิปปลอม) ด้วยรหัสเข้าใช้"""
import json
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.customer_add import cid  # noqa: E402
f = ROOT / "customers" / f"{cid(os.environ['CODE'])}.json"
if not f.exists():
    sys.exit("❌ ไม่พบรหัสนี้")
c = json.loads(f.read_text("utf-8"))
if os.getenv("ACTION", "revoke") == "verify":
    c["verified"], c["revoked"] = True, False
    print(f"✅ ยืนยันยอดเงินของ {c['customer']} แล้ว")
else:
    c["revoked"], c["credits"] = True, 0
    print(f"⛔ ระงับ {c['customer']} แล้ว")
f.write_text(json.dumps(c, ensure_ascii=False, indent=1), "utf-8")
