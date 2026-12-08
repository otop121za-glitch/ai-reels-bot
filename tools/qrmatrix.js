// ใช้ตัวเข้ารหัส QR ตัวเดียวกับหน้าเว็บ (docs/shop/qr.js) -> พิมพ์ตาราง 0/1 เป็น JSON (ให้ Python วาดเอง ไม่ต้องลงไลบรารีเพิ่ม)
global.window = {};
require(require('path').join(__dirname, '..', 'docs', 'shop', 'qr.js'));
const { QRCode, ECL } = window.QRCodeLib;
const q = new QRCode(-1, ECL.M); q.addData(process.argv[2] || ''); q.make();
const n = q.getModuleCount(), m = [];
for (let r = 0; r < n; r++) { let row = ''; for (let c = 0; c < n; c++) row += q.isDark(r, c) ? '1' : '0'; m.push(row); }
process.stdout.write(JSON.stringify(m));
