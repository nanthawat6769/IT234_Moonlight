# Than Akson Library (ห้องสมุดธารอักษร)
โครงงาน Mini-Project รายวิชา IT234 Introduction to Database | กลุ่ม Moonlight
ระบบยืม-คืนหนังสือ Flask + SQLite (5 ตาราง: categories, authors, books, members, loans)

## บัญชีทดสอบ
| สิทธิ์ | ชื่อผู้ใช้ (รหัสนักศึกษา) | รหัสผ่าน |
|---|---|---|
| แอดมิน (แก้ไขได้ทุกอย่าง) | admin | Admin@2569 |
| สมาชิกทั่วไป (ดูและยืมได้) | 68130001 | Member@2569 |

ผู้เยี่ยมชมสมัครสมาชิกเองได้ที่ /register เปลี่ยนรหัสผ่านได้ที่หน้า "บัญชีของฉัน"
กำหนดรหัสแอดมินตอนสร้างฐานข้อมูลใหม่ได้ด้วยตัวแปรแวดล้อม `ADMIN_PASSWORD`

## วิธีรัน
```
pip install -r requirements.txt
python init_db.py     # (ไม่บังคับ) สร้าง database.db ใหม่ + ข้อมูลจำลอง 130 records
python app.py         # เปิด http://127.0.0.1:5000
```

## โครงสร้างโฟลเดอร์
```
app.py            Flask routes + SQL + ระบบล็อกอิน/สิทธิ์
covers.py         สร้างปกหนังสือ SVG (ไม่มีลิขสิทธิ์)
init_db.py        สร้างฐานข้อมูล + Mock data
schema.sql        CREATE TABLE ทั้ง 5 ตาราง
database.db       ไฟล์ SQLite (สร้างไว้ให้แล้ว)
queries.sql       ตัวอย่าง SQL JOIN
templates/        หน้า HTML (Jinja2)
static/           CSS + ฟอนต์
docs/             ER Diagram (png/svg/dbml)
```

## Deploy บน PythonAnywhere
1. สมัครบัญชีฟรี แล้วอัปโหลดโฟลเดอร์ทั้งหมด (หรือ git clone จาก GitHub)
2. แท็บ Web > Add a new web app > Flask > เลือก Python 3.10+
3. ตั้ง Source code เป็นโฟลเดอร์โปรเจกต์ และแก้ไฟล์ WSGI ให้ `from app import app as application`
4. กด Reload แล้วแชร์ลิงก์ `username.pythonanywhere.com`

## GitHub
ตั้งชื่อ repo เป็น `githubusername/IT234_Moonlight`

## หมายเหตุตอนอัปเดตเว็บที่ deploy แล้ว
`app.py` อัปเกรดฐานข้อมูลเวอร์ชันเก่าให้อัตโนมัติ (เพิ่มคอลัมน์ชื่อ/นามสกุล, role, password_hash, cover_url)
ถ้าต้องการให้ข้อมูลตรงกับชุดตัวอย่างล่าสุด ให้รัน `python init_db.py` (จะล้างข้อมูลที่เพิ่มไว้เอง)
