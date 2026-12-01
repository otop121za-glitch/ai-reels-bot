"""สร้างกุญแจเข้ารหัสคำสั่งจากหน้าลูกค้า (ทำครั้งเดียว)
กุญแจสาธารณะ -> docs/shop/req_pub.json (หน้าเว็บใช้เข้ารหัส) · กุญแจลับ -> keys/req.pem.enc (เข้ารหัสด้วย YT_CLIENT_SECRET)"""
import base64
import json
import sys
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import youtube  # noqa: E402

if (ROOT / "keys/req.pem.enc").exists() and "--force" not in sys.argv:
    sys.exit("มีกุญแจอยู่แล้ว (ใช้ --force เพื่อสร้างใหม่)")
k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
(ROOT / "keys").mkdir(exist_ok=True)
(ROOT / "keys/req.pem.enc").write_bytes(youtube._fernet().encrypt(pem))
n = k.public_key().public_numbers()
b = lambda i: base64.urlsafe_b64encode(i.to_bytes((i.bit_length() + 7) // 8, "big")).decode().rstrip("=")
(ROOT / "docs/shop/req_pub.json").write_text(json.dumps({"kty": "RSA", "n": b(n.n), "e": b(n.e), "alg": "RSA-OAEP-256", "ext": True}))
print("✅ สร้างกุญแจแล้ว")
