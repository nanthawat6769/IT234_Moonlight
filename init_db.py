"""
init_db.py  -  สร้างฐานข้อมูล database.db และเพิ่มข้อมูลจำลอง (Mock Data)
รันด้วยคำสั่ง:  python init_db.py

ข้อมูลที่เพิ่ม:  categories 10 | authors 25 | books 34 | members 21 (สมาชิก 20 + แอดมิน 1) | loans 40  = 130 records
"""
import os
import random
import sqlite3
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
FINE_PER_DAY = 5

# ---------------------------------------------------------------- categories
CATEGORIES = [
    # (name, zone_name, description, color)
    ("นิยายแฟนตาซีและไซไฟ", "ป่าเวทมนตร์",    "โลกจินตนาการ มังกร เวทมนตร์ และอนาคตอันไกลโพ้น", "#2e8b57"),
    ("นิยายสืบสวน",         "ตรอกปริศนา",      "ปมฆาตกรรมและเงื่อนงำที่รอให้ไขกระจ่าง",           "#5b4b8a"),
    ("วรรณกรรมไทย",         "ลานอักษรสยาม",    "งานเขียนไทยร่วมสมัยและวรรณกรรมคลาสสิก",           "#c0392b"),
    ("วิทยาศาสตร์",         "หอดูดาว",         "จักรวาล ฟิสิกส์ และความอัศจรรย์ของธรรมชาติ",      "#1f6fb2"),
    ("ประวัติศาสตร์",       "ลานจารึกโบราณ",   "เรื่องราวของมนุษยชาติตั้งแต่อดีตถึงปัจจุบัน",       "#a9742b"),
    ("พัฒนาตนเอง",          "สวนแห่งการเติบโต", "นิสัย การโฟกัส และการเรียนรู้ตลอดชีวิต",          "#e08e0b"),
    ("คอมพิวเตอร์",         "ห้องแล็บโค้ด",     "การเขียนโปรแกรมและวิศวกรรมซอฟต์แวร์",            "#0e8f8f"),
    ("ธุรกิจและการเงิน",    "ตลาดเงินทอง",     "การเงินส่วนบุคคลและการเริ่มต้นธุรกิจ",            "#7a8b1f"),
    ("วรรณกรรมเยาวชน",      "ลานนิทานยามเย็น", "นิทานและเรื่องเล่าสำหรับทุกวัย",                  "#d9577b"),
    ("ศิลปะและการออกแบบ",   "ห้องสีน้ำ",        "แรงบันดาลใจ งานออกแบบ และการมองโลกอย่างสร้างสรรค์", "#8e44ad"),
]

# ------------------------------------------------------------------- authors
AUTHORS = [
    # (name, country, birth_year, bio)   birth_year / bio เป็น NULL ได้
    ("J.R.R. Tolkien",            "อังกฤษ",        1892, "ผู้สร้างโลกมิดเดิลเอิร์ธ"),
    ("J.K. Rowling",              "อังกฤษ",        1965, "ผู้เขียนชุดแฮร์รี่ พอตเตอร์"),
    ("Haruki Murakami",           "ญี่ปุ่น",        1949, "นักเขียนนวนิยายแนวเหนือจริง"),
    ("George Orwell",             "อังกฤษ",        1903, "นักเขียนนิยายเชิงวิพากษ์สังคม"),
    ("Agatha Christie",           "อังกฤษ",        1890, "ราชินีแห่งนิยายสืบสวน"),
    ("ศรีบูรพา",                  "ไทย",           1905, "นามปากกาของ กุหลาบ สายประดิษฐ์"),
    ("ชาติ กอบจิตติ",             "ไทย",           1954, "นักเขียนรางวัลซีไรต์"),
    ("เสนีย์ เสาวพงศ์",           "ไทย",           None, None),
    ("ปราบดา หยุ่น",              "ไทย",           1973, "นักเขียนและศิลปินร่วมสมัย"),
    ("Stephen Hawking",           "อังกฤษ",        1942, "นักฟิสิกส์ทฤษฎี"),
    ("Carl Sagan",                "สหรัฐอเมริกา",   1934, "นักดาราศาสตร์และผู้เผยแพร่วิทยาศาสตร์"),
    ("Yuval Noah Harari",         "อิสราเอล",       1976, "นักประวัติศาสตร์"),
    ("James Clear",               "สหรัฐอเมริกา",   1986, None),
    ("Cal Newport",               "สหรัฐอเมริกา",   1982, None),
    ("Robert C. Martin",          "สหรัฐอเมริกา",   None, "ผู้เชี่ยวชาญด้านวิศวกรรมซอฟต์แวร์"),
    ("Eric Matthes",              "สหรัฐอเมริกา",   None, None),
    ("Al Sweigart",               "สหรัฐอเมริกา",   None, None),
    ("Robert T. Kiyosaki",        "สหรัฐอเมริกา",   1947, None),
    ("Eric Ries",                 "สหรัฐอเมริกา",   1978, None),
    ("Peter Thiel",               "สหรัฐอเมริกา",   1967, None),
    ("Antoine de Saint-Exupéry",  "ฝรั่งเศส",       1900, "นักเขียนและนักบิน"),
    ("Roald Dahl",                "อังกฤษ",        1916, "นักเขียนวรรณกรรมเยาวชน"),
    ("Austin Kleon",              "สหรัฐอเมริกา",   1983, None),
    ("Don Norman",                "สหรัฐอเมริกา",   1935, "ผู้บุกเบิกด้านการออกแบบเชิงประสบการณ์"),
    ("John Berger",               "อังกฤษ",        1926, "นักวิจารณ์ศิลปะ"),
]

# --------------------------------------------------------------------- books
# (title, author, category, year, total_copies, shelf_code)
BOOKS = [
    ("ฮอบบิท (The Hobbit)",                          "J.R.R. Tolkien",           "นิยายแฟนตาซีและไซไฟ", 1937, 4, "F-01"),
    ("The Fellowship of the Ring",                   "J.R.R. Tolkien",           "นิยายแฟนตาซีและไซไฟ", 1954, 3, "F-02"),
    ("แฮร์รี่ พอตเตอร์กับศิลาอาถรรพ์",                  "J.K. Rowling",             "นิยายแฟนตาซีและไซไฟ", 1997, 5, "F-03"),
    ("Kafka on the Shore",                           "Haruki Murakami",          "นิยายแฟนตาซีและไซไฟ", 2002, 2, "F-04"),
    ("1984",                                         "George Orwell",            "นิยายแฟนตาซีและไซไฟ", 1949, 3, "F-05"),
    ("Animal Farm",                                  "George Orwell",            "นิยายแฟนตาซีและไซไฟ", 1945, 2, None),
    ("Murder on the Orient Express",                 "Agatha Christie",          "นิยายสืบสวน",         1934, 3, "M-01"),
    ("The Mysterious Affair at Styles",              "Agatha Christie",          "นิยายสืบสวน",         1920, 2, "M-02"),
    ("And Then There Were None",                     "Agatha Christie",          "นิยายสืบสวน",         1939, 3, "M-03"),
    ("ข้างหลังภาพ",                                   "ศรีบูรพา",                  "วรรณกรรมไทย",         1937, 4, "T-01"),
    ("คำพิพากษา",                                     "ชาติ กอบจิตติ",             "วรรณกรรมไทย",         1981, 3, "T-02"),
    ("เวลา",                                          "ชาติ กอบจิตติ",             "วรรณกรรมไทย",         1993, 2, "T-03"),
    ("ปีศาจ",                                         "เสนีย์ เสาวพงศ์",           "วรรณกรรมไทย",         1957, 2, "T-04"),
    ("ความน่าจะเป็น",                                  "ปราบดา หยุ่น",              "วรรณกรรมไทย",         2002, 3, "T-05"),
    ("A Brief History of Time",                      "Stephen Hawking",          "วิทยาศาสตร์",         1988, 4, "S-01"),
    ("Cosmos",                                       "Carl Sagan",               "วิทยาศาสตร์",         1980, 3, "S-02"),
    ("Pale Blue Dot",                                "Carl Sagan",               "วิทยาศาสตร์",         1994, 2, "S-03"),
    ("Sapiens",                                      "Yuval Noah Harari",        "ประวัติศาสตร์",       2011, 6, "H-01"),
    ("Homo Deus",                                    "Yuval Noah Harari",        "ประวัติศาสตร์",       2015, 3, "H-02"),
    ("21 Lessons for the 21st Century",              "Yuval Noah Harari",        "ประวัติศาสตร์",       2018, 2, "H-03"),
    ("Atomic Habits",                                "James Clear",              "พัฒนาตนเอง",          2018, 6, "P-01"),
    ("Deep Work",                                    "Cal Newport",              "พัฒนาตนเอง",          2016, 3, "P-02"),
    ("Clean Code",                                   "Robert C. Martin",         "คอมพิวเตอร์",         2008, 4, "C-01"),
    ("Python Crash Course",                          "Eric Matthes",             "คอมพิวเตอร์",         2015, 5, "C-02"),
    ("Automate the Boring Stuff with Python",        "Al Sweigart",              "คอมพิวเตอร์",         2015, 4, "C-03"),
    ("Rich Dad Poor Dad",                            "Robert T. Kiyosaki",       "ธุรกิจและการเงิน",    1997, 4, "B-01"),
    ("The Lean Startup",                             "Eric Ries",                "ธุรกิจและการเงิน",    2011, 3, "B-02"),
    ("Zero to One",                                  "Peter Thiel",              "ธุรกิจและการเงิน",    2014, 2, "B-03"),
    ("เจ้าชายน้อย (The Little Prince)",                "Antoine de Saint-Exupéry", "วรรณกรรมเยาวชน",      1943, 5, "Y-01"),
    ("Matilda",                                      "Roald Dahl",               "วรรณกรรมเยาวชน",      1988, 3, "Y-02"),
    ("Charlie and the Chocolate Factory",            "Roald Dahl",               "วรรณกรรมเยาวชน",      1964, 3, "Y-03"),
    ("Steal Like an Artist",                         "Austin Kleon",             "ศิลปะและการออกแบบ",   2012, 3, "A-01"),
    ("The Design of Everyday Things",                "Don Norman",               "ศิลปะและการออกแบบ",   1988, 3, "A-02"),
    ("Ways of Seeing",                               "John Berger",              "ศิลปะและการออกแบบ",   1972, 2, None),
]

# ------------------------------------------------------------------- members
FACULTIES = ["เทคโนโลยีสารสนเทศ", "บริหารธุรกิจ", "วิศวกรรมศาสตร์", "ศิลปศาสตร์", "วิทยาศาสตร์"]
MEMBERS = [
    # (full_name, faculty_index, email?, phone?)
    ("นภัสสร ศรีสุข",       0, True,  "081-555-0101"),
    ("ธนกร วงศ์ไทย",        0, True,  "081-555-0102"),
    ("ปุณยวีร์ แก้วมณี",     1, True,  "081-555-0103"),
    ("พิมพ์ชนก รัตนากร",    2, True,  None),
    ("กฤตภาส สุขสวัสดิ์",    0, True,  "081-555-0105"),
    ("ชลธิชา มั่นคง",        3, True,  "081-555-0106"),
    ("อภิสิทธิ์ บุญเรือง",    2, True,  "081-555-0107"),
    ("ณัฐธิดา จันทร์เพ็ญ",   1, True,  "081-555-0108"),
    ("วรเมธ ทองดี",         4, True,  None),
    ("สุพิชชา ใจเย็น",       3, True,  "081-555-0110"),
    ("ภานุพงศ์ เจริญผล",     0, True,  "081-555-0111"),
    ("กมลชนก พูนทรัพย์",     1, False, "081-555-0112"),
    ("ธีรภัทร สายทอง",      2, True,  "081-555-0113"),
    ("ปวีณา ศรีวิไล",        4, True,  "081-555-0114"),
    ("รัชชานนท์ อินทร์แก้ว",  0, True,  "081-555-0115"),
    ("ศิริพร คงเจริญ",       3, True,  None),
    ("วีรภัทร ลิ้มสกุล",      1, True,  "081-555-0117"),
    ("อรวรรณ พึ่งบุญ",       4, True,  "081-555-0118"),
    ("ชยพล เกียรติกุล",      2, True,  "081-555-0119"),
    ("ฐิตารีย์ มีสุข",        0, True,  "081-555-0120"),
]
SUSPENDED_INDEX = 16  # สมาชิกคนที่ 17 ถูกระงับสิทธิ์ (ใช้ทดสอบเงื่อนไขการยืม)

TODAY = date(2026, 12, 12)

# บัญชีสำหรับทดสอบ (เปลี่ยนรหัสผ่านได้ที่หน้า "บัญชีของฉัน" หรือกำหนดผ่านตัวแปรแวดล้อม ADMIN_PASSWORD)
ADMIN_CODE = "admin"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@2569")
DEMO_CODE = "68130001"                 # สมาชิกตัวอย่างสำหรับทดลองล็อกอินแบบสมาชิกทั่วไป
DEMO_PASSWORD = "Member@2569"


def hash_pw(pw):
    return generate_password_hash(pw, method="pbkdf2:sha256")


def ensure_accounts(con):
    """สร้างบัญชีแอดมิน (ถ้ายังไม่มี) และตั้งรหัสผ่านให้สมาชิกตัวอย่าง"""
    if not con.execute("SELECT 1 FROM members WHERE role = 'admin'").fetchone():
        con.execute(
            "INSERT INTO members (student_code, first_name, last_name, faculty, role, password_hash)"
            " VALUES (?,?,?,?,?,?)", (ADMIN_CODE, "ผู้ดูแล", "ระบบ", "ห้องสมุด", "admin", hash_pw(ADMIN_PASSWORD)))
    con.execute("UPDATE members SET password_hash = ? WHERE student_code = ? AND password_hash IS NULL",
                (hash_pw(DEMO_PASSWORD), DEMO_CODE))


def build_loans(rng, n_books, n_members, copies):
    """สุ่มรายการยืม 40 รายการ: คืนแล้ว 28 + ยังไม่คืน 12 (เกินกำหนด 6)"""
    popular = {18: 4, 3: 3, 21: 3, 23: 2, 0: 2, 7: 2}   # book_id ที่คนยืมบ่อย (น้ำหนักเพิ่ม)
    weights = [popular.get(i + 1, 1) for i in range(n_books)]
    loans, active_pairs, active_per_book = [], set(), {}
    notes = [None, None, None, "อ่านเพื่อทำรายงาน", "ยืมต่อจากเพื่อน", "ใช้ประกอบการสอบ", None, None]

    def pick(active):
        for _ in range(200):
            b = rng.choices(range(1, n_books + 1), weights)[0]
            m = rng.choice([x for x in range(1, n_members + 1) if x != SUSPENDED_INDEX + 1])
            if active and ((b, m) in active_pairs or active_per_book.get(b, 0) >= copies[b - 1] - 1):
                continue
            return b, m
        raise RuntimeError("random pick failed")

    for _ in range(28):                      # คืนแล้ว
        b, m = pick(False)
        ld = date(2026, 8, 15) + timedelta(days=rng.randint(0, 96))
        due = ld + timedelta(days=14)
        rd = ld + timedelta(days=rng.randint(3, 21))
        fine = max(0, (rd - due).days) * FINE_PER_DAY
        loans.append((b, m, ld, due, rd, fine, rng.choice(notes)))

    for k in range(12):                      # ยังไม่คืน (6 เกินกำหนด + 6 ปกติ)
        b, m = pick(True)
        if k < 6:
            ld = date(2026, 10, 25) + timedelta(days=rng.randint(0, 29))
        else:
            ld = date(2026, 12, 1) + timedelta(days=rng.randint(0, 10))
        loans.append((b, m, ld, ld + timedelta(days=14), None, 0, rng.choice(notes)))
        active_pairs.add((b, m))
        active_per_book[b] = active_per_book.get(b, 0) + 1

    loans.sort(key=lambda r: r[2])
    return loans


def build(db_path=DB_PATH, verbose=False):
    if os.path.exists(db_path):
        os.remove(db_path)
    rng = random.Random(2569)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        con.executescript(f.read())

    con.executemany(
        "INSERT INTO categories (name, zone_name, description, color) VALUES (?,?,?,?)", CATEGORIES)
    con.executemany(
        "INSERT INTO authors (name, country, birth_year, bio) VALUES (?,?,?,?)", AUTHORS)

    cat_id = {n: i + 1 for i, (n, *_r) in enumerate(CATEGORIES)}
    auth_id = {n: i + 1 for i, (n, *_r) in enumerate(AUTHORS)}
    copies = []
    for i, (title, author, cat, year, total, shelf) in enumerate(BOOKS, start=1):
        isbn = f"978-616-{90000 + i * 7:05d}-{i % 10}"          # ISBN จำลอง
        con.execute(
            "INSERT INTO books (isbn, title, author_id, category_id, publish_year, total_copies,"
            " available_copies, shelf_code) VALUES (?,?,?,?,?,?,?,?)",
            (isbn, title, auth_id[author], cat_id[cat], year, total, total, shelf))
        copies.append(total)

    for i, (name, fac, has_email, phone) in enumerate(MEMBERS, start=1):
        first, _, last = name.partition(" ")
        code = f"6813{i:04d}"
        email = f"s{code}@student.example.ac.th" if has_email else None
        joined = (date(2026, 6, 1) + timedelta(days=rng.randint(0, 75))).isoformat()
        status = "suspended" if i - 1 == SUSPENDED_INDEX else "active"
        con.execute(
            "INSERT INTO members (student_code, first_name, last_name, faculty, email, phone, joined_date, status)"
            " VALUES (?,?,?,?,?,?,?,?)", (code, first, last, FACULTIES[fac], email, phone, joined, status))

    for b, m, ld, due, rd, fine, note in build_loans(rng, len(BOOKS), len(MEMBERS), copies):
        con.execute(
            "INSERT INTO loans (book_id, member_id, loan_date, due_date, return_date, fine_amount, note)"
            " VALUES (?,?,?,?,?,?,?)",
            (b, m, ld.isoformat(), due.isoformat(), rd.isoformat() if rd else None, fine, note))

    ensure_accounts(con)

    # ปรับจำนวนเล่มที่ว่างให้ตรงกับรายการที่ยังไม่คืน
    con.execute("""
        UPDATE books SET available_copies = total_copies - (
            SELECT COUNT(*) FROM loans l
            WHERE l.book_id = books.book_id AND l.return_date IS NULL)""")
    con.commit()

    if verbose:
        for t in ("categories", "authors", "books", "members", "loans"):
            n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            print(f"  {t:<11} {n:>3} records")
        total = sum(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("categories", "authors", "books", "members", "loans"))
        print(f"  {'รวม':<11} {total:>3} records")
    con.close()


if __name__ == "__main__":
    print("สร้าง database.db ...")
    build(verbose=True)
    print("เสร็จเรียบร้อย ✔")
