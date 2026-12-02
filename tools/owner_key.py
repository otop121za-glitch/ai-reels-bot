"""ส่งกุญแจร้านให้หน้าหลังร้านอย่างปลอดภัย: หน้าหลังร้านสร้างกุญแจ RSA ในเบราว์เซอร์ ส่งมาแค่ "กุญแจสาธารณะ"
-> ห่อกุญแจร้านด้วยกุญแจนั้น -> keys/owner/<hash>.json (เปิดได้เฉพาะเบราว์เซอร์ที่ถือกุญแจลับคู่กัน)"""
import base64
import hashlib
import json
import os
import sys
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools import custstore as CS  # noqa: E402

pub_b64 = os.environ["PUB"].strip()
pub = serialization.load_der_public_key(base64.b64decode(pub_b64))
key = CS.mk()
if not key:
    sys.exit("❌ ไม่มีกุญแจร้าน")
h = hashlib.sha256(pub_b64.encode()).hexdigest()[:16]
out = ROOT / "keys" / "owner" / f"{h}.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"k": base64.b64encode(pub.encrypt(key, padding.OAEP(
    mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))).decode()}))
print(f"✅ ส่งกุญแจให้หลังร้านแล้ว ({h})")
