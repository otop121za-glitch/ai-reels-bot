"""ยกเลิก/ระงับลูกค้า (เช่น สลิปปลอม) ด้วยรหัสเข้าใช้"""
import json
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.customer_add import cid  # noqa: E402
from tools import custstore as CS  # noqa: E402
f = ROOT / "customers" / f"{cid(os.environ['CODE'])}.json"
if not f.exists():
    sys.exit("❌ ไม่พบรหัสนี้")
c = CS.load(f)
if os.getenv("ACTION", "revoke") == "verify":
    c["verified"], c["revoked"] = True, False
    print(f"✅ ยืนยันยอดเงินของ {c['customer']} แล้ว")
else:
    c["revoked"], c["credits"] = True, 0
    print(f"⛔ ระงับ {c['customer']} แล้ว")
CS.save(f, c, os.environ['CODE'])
