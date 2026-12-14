"""
Than Akson Library (ห้องสมุดธารอักษร)  -  กลุ่ม Moonlight
IT234 Introduction to Database  |  Flask + SQLite

รันระบบ:
    pip install -r requirements.txt
    python init_db.py      # (ไม่บังคับ) สร้างฐานข้อมูลใหม่พร้อมข้อมูลจำลอง
    python app.py          # เปิด http://127.0.0.1:5000

บัญชีทดสอบ:  แอดมิน  admin / Admin@2569   |   สมาชิก  68130001 / Member@2569
"""
import difflib
import functools
import os
import random
import re
import secrets
import sqlite3
from datetime import date, timedelta

from flask import (Flask, Response, abort, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash

import covers
import init_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

LOAN_DAYS = 14          # ระยะเวลายืมมาตรฐาน (วัน)
FINE_PER_DAY = 5        # ค่าปรับเกินกำหนด (บาท/วัน)
FACULTIES = ["เทคโนโลยีสารสนเทศ", "บริหารธุรกิจ", "วิศวกรรมศาสตร์", "ศิลปศาสตร์", "วิทยาศาสตร์"]


def load_secret_key():
    """ใช้ SECRET_KEY จากตัวแปรแวดล้อม ถ้าไม่มีให้สุ่มสร้างแล้วเก็บในไฟล์ .secret_key (ไม่ขึ้น GitHub)"""
    env = os.environ.get("SECRET_KEY")
    if env:
        return env
    path = os.path.join(BASE_DIR, ".secret_key")
    if os.path.exists(path):
        with open(path, encoding="utf8") as f:
            return f.read().strip()
    key = secrets.token_hex(32)
    try:
        with open(path, "w", encoding="utf8") as f:
            f.write(key)
    except OSError:
        pass
    return key


app = Flask(__name__)
app.secret_key = load_secret_key()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=timedelta(hours=8))


# =====================================================================
#  Database helpers + การอัปเกรดฐานข้อมูลเวอร์ชันเก่าอัตโนมัติ
# =====================================================================
def ensure_schema():
    """ถ้า database.db เป็นเวอร์ชันเก่า (ยังไม่มี first_name/role/password_hash/cover_url) ให้เพิ่มคอลัมน์ให้เอง"""
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = OFF")
    mcols = {r[1] for r in con.execute("PRAGMA table_xinfo(members)")}
    bcols = {r[1] for r in con.execute("PRAGMA table_info(books)")}
    if "cover_url" not in bcols:
        con.execute("ALTER TABLE books ADD COLUMN cover_url TEXT")
    if "first_name" not in mcols:
        con.execute("ALTER TABLE members ADD COLUMN first_name TEXT NOT NULL DEFAULT ''")
        con.execute("ALTER TABLE members ADD COLUMN last_name TEXT NOT NULL DEFAULT ''")
        for mid, name in con.execute("SELECT member_id, full_name FROM members").fetchall():
            first, _, last = (name or "").partition(" ")
            con.execute("UPDATE members SET first_name = ?, last_name = ? WHERE member_id = ?", (first, last, mid))
        con.execute("ALTER TABLE members DROP COLUMN full_name")
        con.execute("ALTER TABLE members ADD COLUMN full_name TEXT GENERATED ALWAYS AS (first_name || ' ' || last_name) VIRTUAL")
    if "role" not in mcols:
        con.execute("ALTER TABLE members ADD COLUMN role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('member','admin'))")
    if "password_hash" not in mcols:
        con.execute("ALTER TABLE members ADD COLUMN password_hash TEXT")
    init_db.ensure_accounts(con)
    con.commit()
    con.close()


if not os.path.exists(DB_PATH):          # ถ้ายังไม่มีไฟล์ฐานข้อมูล ให้สร้างอัตโนมัติ
    init_db.build(DB_PATH)
else:
    ensure_schema()


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")      # เปิดการตรวจ Foreign Key ทุกครั้ง
    return g.db


@app.teardown_appcontext
def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    return (rows[0] if rows else None) if one else rows


def today():
    return date.today().isoformat()


def friendly_error(exc):
    """แปลง error ของ SQLite เป็นข้อความที่ผู้ใช้เข้าใจ"""
    msg = str(exc)
    if "UNIQUE" in msg:
        return "ข้อมูลซ้ำกับที่มีอยู่แล้ว (ค่า UNIQUE เช่น ISBN, รหัสนักศึกษา, อีเมล หรือชื่อ)"
    if "FOREIGN KEY" in msg:
        return "ลบหรือบันทึกไม่ได้ เพราะข้อมูลนี้ยังถูกอ้างอิงอยู่ในตารางอื่น (Foreign Key)"
    if "CHECK" in msg:
        return "ค่าที่กรอกไม่อยู่ในเงื่อนไขที่กำหนด (CHECK constraint) กรุณาตรวจสอบอีกครั้ง"
    if "NOT NULL" in msg:
        return "กรุณากรอกข้อมูลที่จำเป็นให้ครบ"
    return "เกิดข้อผิดพลาดกับฐานข้อมูล: " + msg


def to_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def clean(value):
    """ช่องว่าง -> None เพื่อเก็บเป็น NULL ในฐานข้อมูล"""
    value = (value or "").strip()
    return value or None


def clean_url(value):
    """รับเฉพาะลิงก์ http(s) หรือ path ภายในเว็บ"""
    value = clean(value)
    if value and not re.match(r"^(https?://|/)", value):
        return None
    return value


def level_info(reads):
    """คำนวณเลเวลนักอ่านจากจำนวนครั้งที่ยืม"""
    level = 1 + reads
    if level >= 6:
        title = "ปราชญ์ธารอักษร"
    elif level >= 4:
        title = "จอมคลังหนังสือ"
    elif level >= 2:
        title = "นักเดินทางอักษร"
    else:
        title = "นักอ่านหน้าใหม่"
    return {"level": level, "xp": reads * 50, "title": title}


TH_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


@app.template_filter("thdate")
def thdate(value):
    """แปลงวันที่ ISO (2026-12-12) เป็นรูปแบบไทย (12 ธ.ค. 2569)"""
    if not value:
        return "-"
    d = date.fromisoformat(value)
    return f"{d.day} {TH_MONTHS[d.month - 1]} {d.year + 543}"


def cover_src(book_id, cover_url=None):
    """ที่อยู่รูปปก: ใช้ลิงก์ที่แอดมินใส่ ถ้าไม่มีใช้ปกที่ระบบสร้าง"""
    return cover_url or url_for("cover_art", book_id=book_id)


app.jinja_env.globals["cover_src"] = cover_src      # ให้ macro ใน _macros.html เรียกใช้ได้


# =====================================================================
#  ระบบผู้ใช้: ล็อกอิน / สิทธิ์ (guest, member, admin)
# =====================================================================
@app.before_request
def load_user():
    g.user = None
    uid = session.get("uid")
    if uid:
        user = query("SELECT member_id, student_code, first_name, last_name, full_name, role, status"
                     " FROM members WHERE member_id = ?", (uid,), one=True)
        if user and user["status"] == "active":
            g.user = user
        else:
            session.clear()


def is_admin():
    return bool(g.user and g.user["role"] == "admin")


def login_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if not g.user:
            flash("กรุณาเข้าสู่ระบบก่อนใช้งานส่วนนี้", "err")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return view(*a, **kw)
    return wrapped


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*a, **kw):
        if not g.user:
            flash("กรุณาเข้าสู่ระบบด้วยบัญชีแอดมิน", "err")
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        if not is_admin():
            abort(403)
        return view(*a, **kw)
    return wrapped


@app.context_processor
def inject_globals():
    nav = None
    try:
        nav = query("""SELECT (SELECT COUNT(*) FROM books)                              AS books,
                              (SELECT COUNT(*) FROM loans WHERE return_date IS NULL)   AS borrowed,
                              (SELECT COUNT(*) FROM members WHERE role = 'member')     AS members""", one=True)
    except sqlite3.Error:
        pass
    return {"me": g.get("user"), "is_admin": is_admin(), "nav_n": nav, "cover_src": cover_src,
            "level_info": level_info, "LOAN_DAYS": LOAN_DAYS, "FINE_PER_DAY": FINE_PER_DAY}


def safe_next(target):
    return target if target and target.startswith("/") and not target.startswith("//") else url_for("index")


@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403, title="ไม่มีสิทธิ์เข้าถึง",
                           text="ส่วนนี้สำหรับแอดมินเท่านั้น สมาชิกทั่วไปดูและยืมหนังสือได้"), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, title="ไม่พบหน้านี้",
                           text="ลิงก์อาจผิด หรือข้อมูลถูกลบไปแล้ว"), 404


# ---------------------------------------------------------------- login / register
@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))
    nxt = request.values.get("next", "")
    if request.method == "POST":
        code = request.form.get("student_code", "").strip()
        user = query("SELECT * FROM members WHERE student_code = ?", (code,), one=True)
        if not user or not user["password_hash"] or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            flash("รหัสนักศึกษาหรือรหัสผ่านไม่ถูกต้อง", "err")
        elif user["status"] != "active":
            flash("บัญชีนี้ถูกระงับสิทธิ์ กรุณาติดต่อแอดมิน", "err")
        else:
            session.clear()
            session["uid"] = user["member_id"]
            session.permanent = True
            flash(f"ยินดีต้อนรับ {user['full_name']}", "ok")
            return redirect(safe_next(nxt))
    return render_template("login.html", next=nxt)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("ออกจากระบบแล้ว", "ok")
    return redirect(url_for("index"))


def validate_password(pw, pw2):
    if len(pw) < 8:
        return "รหัสผ่านต้องยาวอย่างน้อย 8 ตัวอักษร"
    if pw != pw2:
        return "รหัสผ่านและช่องยืนยันไม่ตรงกัน"
    return None


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("index"))
    form = {}
    if request.method == "POST":
        f = request.form
        form = {"student_code": f.get("student_code", "").strip(), "first_name": f.get("first_name", "").strip(),
                "last_name": f.get("last_name", "").strip(), "faculty": f.get("faculty", "").strip(),
                "email": clean(f.get("email")), "phone": clean(f.get("phone"))}
        err = None
        if not all([form["student_code"], form["first_name"], form["last_name"], form["faculty"]]):
            err = "กรุณากรอกรหัสนักศึกษา ชื่อ นามสกุล และคณะให้ครบ"
        elif not re.fullmatch(r"[A-Za-z0-9]{4,20}", form["student_code"]):
            err = "รหัสนักศึกษาใช้ได้เฉพาะตัวอักษรอังกฤษและตัวเลข 4-20 ตัว"
        elif form["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", form["email"]):
            err = "รูปแบบอีเมลไม่ถูกต้อง"
        else:
            err = validate_password(f.get("password", ""), f.get("password2", ""))
        if err:
            flash(err, "err")
        else:
            try:
                db = get_db()
                with db:
                    cur = db.execute(
                        "INSERT INTO members (student_code, first_name, last_name, faculty, email, phone, joined_date,"
                        " role, password_hash) VALUES (?,?,?,?,?,?,?,'member',?)",
                        (form["student_code"], form["first_name"], form["last_name"], form["faculty"], form["email"],
                         form["phone"], today(), init_db.hash_pw(f["password"])))
                session.clear()
                session["uid"] = cur.lastrowid
                session.permanent = True
                flash("สมัครสมาชิกสำเร็จ ยินดีต้อนรับสู่ห้องสมุดธารอักษร", "ok")
                return redirect(url_for("index"))
            except sqlite3.IntegrityError as e:
                flash(friendly_error(e), "err")
    return render_template("register.html", form=form, faculties=FACULTIES)


@app.route("/account", methods=["GET", "POST"])
@login_required
def account():
    if request.method == "POST":
        row = query("SELECT password_hash FROM members WHERE member_id = ?", (g.user["member_id"],), one=True)
        f = request.form
        err = None
        if not row["password_hash"] or not check_password_hash(row["password_hash"], f.get("old_password", "")):
            err = "รหัสผ่านเดิมไม่ถูกต้อง"
        else:
            err = validate_password(f.get("password", ""), f.get("password2", ""))
        if err:
            flash(err, "err")
        else:
            db = get_db()
            with db:
                db.execute("UPDATE members SET password_hash = ? WHERE member_id = ?",
                           (init_db.hash_pw(f["password"]), g.user["member_id"]))
            flash("เปลี่ยนรหัสผ่านเรียบร้อยแล้ว", "ok")
            return redirect(url_for("account"))
    me = query("SELECT * FROM members WHERE member_id = ?", (g.user["member_id"],), one=True)
    mine = query(LOAN_SELECT + " WHERE l.member_id = :mid ORDER BY l.loan_date DESC LIMIT 5",
                 {"today": today(), "mid": g.user["member_id"]})
    reads = query("SELECT COUNT(*) AS n FROM loans WHERE member_id = ?", (g.user["member_id"],), one=True)["n"]
    return render_template("account.html", user=me, mine=mine, reads=reads)


# SQL กลางที่ใช้ซ้ำ: JOIN 5 ตาราง (loans + books + authors + categories + members) พร้อมคำนวณสถานะ
LOAN_SELECT = """
    SELECT l.loan_id, l.loan_date, l.due_date, l.return_date, l.fine_amount, l.note,
           b.book_id, b.title, b.cover_url, c.color,
           a.name AS author_name,
           m.member_id, m.full_name, m.student_code,
           CASE WHEN l.return_date IS NOT NULL THEN 'returned'
                WHEN l.due_date < :today       THEN 'overdue'
                ELSE 'borrowed' END AS status
    FROM loans l
    JOIN books b      ON b.book_id     = l.book_id
    JOIN authors a    ON a.author_id   = b.author_id
    JOIN categories c ON c.category_id = b.category_id
    JOIN members m    ON m.member_id   = l.member_id
"""


# =====================================================================
#  Dashboard
# =====================================================================
@app.route("/")
def index():
    t = today()
    stats = query("""
        SELECT (SELECT COUNT(*) FROM books)                                         AS titles,
               (SELECT COALESCE(SUM(total_copies), 0) FROM books)                   AS copies,
               (SELECT COUNT(*) FROM members WHERE role = 'member' AND status = 'active') AS members,
               (SELECT COUNT(*) FROM loans)                                         AS total_loans,
               (SELECT COUNT(*) FROM loans WHERE return_date IS NULL)               AS borrowed,
               (SELECT COUNT(*) FROM loans WHERE return_date IS NULL AND due_date < ?) AS overdue
    """, (t,), one=True)

    # JOIN + GROUP BY: จำนวนการยืมแยกตามหมวดหมู่ (LEFT JOIN เพื่อให้หมวดที่ยังไม่มีคนยืมก็แสดง)
    zones = query("""
        SELECT c.category_id, c.name, c.zone_name, c.color,
               COUNT(DISTINCT b.book_id) AS books,
               COUNT(l.loan_id)          AS loans
        FROM categories c
        LEFT JOIN books b ON b.category_id = c.category_id
        LEFT JOIN loans l ON l.book_id     = b.book_id
        GROUP BY c.category_id
        ORDER BY loans DESC, c.name
    """)

    # JOIN 3 ตาราง + GROUP BY: หนังสือยอดนิยม
    top_books = query("""
        SELECT b.book_id, b.title, b.cover_url, b.available_copies, b.total_copies, c.color, c.zone_name,
               a.name AS author_name, COUNT(l.loan_id) AS times
        FROM books b
        JOIN authors a    ON a.author_id   = b.author_id
        JOIN categories c ON c.category_id = b.category_id
        LEFT JOIN loans l ON l.book_id     = b.book_id
        GROUP BY b.book_id
        ORDER BY times DESC, b.title
        LIMIT 12
    """)

    readers = overdue = recent = mine = []
    if g.user:      # ข้อมูลที่มีชื่อสมาชิก แสดงเฉพาะผู้ที่ล็อกอินแล้ว
        readers = query("""
            SELECT m.member_id, m.full_name, m.faculty, COUNT(l.loan_id) AS reads
            FROM members m
            LEFT JOIN loans l ON l.member_id = m.member_id
            WHERE m.role = 'member'
            GROUP BY m.member_id
            ORDER BY reads DESC, m.full_name
            LIMIT 5
        """)
        mine = query(LOAN_SELECT + " WHERE l.member_id = :mid AND l.return_date IS NULL ORDER BY l.due_date",
                     {"today": t, "mid": g.user["member_id"]})
    if is_admin():  # ข้อมูลบริหารจัดการ เฉพาะแอดมิน
        recent = query(LOAN_SELECT + " ORDER BY l.loan_date DESC, l.loan_id DESC LIMIT 6", {"today": t})
        overdue = query(LOAN_SELECT + " WHERE l.return_date IS NULL AND l.due_date < :today"
                        " ORDER BY l.due_date LIMIT 5", {"today": t})
    max_loans = max([z["loans"] for z in zones] + [1])

    # ควิซหน้าแรก: สุ่มหนังสือ 1 เล่ม (JOIN authors) แล้วสุ่มผู้แต่งอื่นอีก 3 คนมาเป็นตัวลวง
    pick = query("""
        SELECT b.title, b.available_copies, b.total_copies, a.author_id, a.name
        FROM books b JOIN authors a ON a.author_id = b.author_id
        ORDER BY RANDOM() LIMIT 1""", one=True)
    quiz = None
    if pick:
        others = query("SELECT name FROM authors WHERE author_id != ? ORDER BY RANDOM() LIMIT 3",
                       (pick["author_id"],))
        options = [o["name"] for o in others] + [pick["name"]]
        random.shuffle(options)
        quiz = {"title": pick["title"], "options": options, "answer": options.index(pick["name"]),
                "avail": pick["available_copies"], "total": pick["total_copies"]}
    return render_template("index.html", stats=stats, zones=zones, top_books=top_books, readers=readers,
                           recent=recent, overdue=overdue, mine=mine, max_loans=max_loans, quiz=quiz)


# =====================================================================
#  ปกหนังสือ (SVG ที่สร้างเอง) และค้นหาแบบทันที
# =====================================================================
@app.route("/cover/<int:book_id>.svg")
def cover_art(book_id):
    row = query("SELECT c.color FROM books b JOIN categories c ON c.category_id = b.category_id"
                " WHERE b.book_id = ?", (book_id,), one=True) or abort(404)
    resp = Response(covers.cover_svg(book_id, row["color"]), mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


BOOK_SELECT = """
    SELECT b.*, a.name AS author_name, c.name AS category_name, c.zone_name, c.color
    FROM books b
    JOIN authors a    ON a.author_id   = b.author_id
    JOIN categories c ON c.category_id = b.category_id
"""


def similar_books(q, limit=8):
    """ค้นหาแบบตรงตัว (LIKE) ก่อน แล้วเติมด้วยชื่อที่ 'คล้ายกัน' (เผื่อพิมพ์ผิด) โดยใช้ difflib"""
    like = f"%{q}%"
    rows = list(query(BOOK_SELECT + " WHERE b.title LIKE ? OR a.name LIKE ? OR b.isbn LIKE ?"
                      " ORDER BY b.title LIMIT ?", (like, like, like, limit)))
    seen = {r["book_id"] for r in rows}
    if len(rows) < limit:
        ql = q.lower()
        scored = []
        for r in query(BOOK_SELECT):
            if r["book_id"] in seen:
                continue
            title, author = r["title"].lower(), r["author_name"].lower()
            words = re.split(r"[\s\-:(),]+", title + " " + author)
            score = max([difflib.SequenceMatcher(None, ql, x).ratio() for x in (title, author, *words) if x])
            if score >= 0.55:
                scored.append((score, r))
        scored.sort(key=lambda s: -s[0])
        rows += [r for _s, r in scored[: limit - len(rows)]]
    return rows


@app.route("/api/search")
def api_search():
    q = request.args.get("q", "").strip()
    if len(q) < 1:
        return jsonify([])
    return jsonify([{"id": r["book_id"], "title": r["title"], "author": r["author_name"], "zone": r["zone_name"],
                     "color": r["color"], "avail": r["available_copies"], "total": r["total_copies"],
                     "cover": cover_src(r["book_id"], r["cover_url"])} for r in similar_books(q)])


# =====================================================================
#  Books  (CRUD: ดูได้ทุกคน / เพิ่ม-แก้-ลบ เฉพาะแอดมิน)
# =====================================================================
@app.route("/books")
def books():
    q = request.args.get("q", "").strip()
    cat = to_int(request.args.get("category"))
    only_free = request.args.get("free") == "1"
    sql, args = BOOK_SELECT + " WHERE 1=1", []
    if q:
        sql += " AND (b.title LIKE ? OR a.name LIKE ? OR b.isbn LIKE ?)"
        args += [f"%{q}%"] * 3
    if cat:
        sql += " AND b.category_id = ?"
        args.append(cat)
    if only_free:
        sql += " AND b.available_copies > 0"        # กรองเฉพาะเล่มที่ยังว่างให้ยืม
    sql += " ORDER BY c.name, b.title"
    rows = query(sql, args)
    note = None
    if q and not rows:        # ไม่พบตรงตัว: แสดงรายการที่ชื่อใกล้เคียง
        rows = [r for r in similar_books(q, 12)
                if (not cat or r["category_id"] == cat) and (not only_free or r["available_copies"] > 0)]
        note = f"ไม่พบ “{q}” ตรงตัว แสดงรายการที่ใกล้เคียง" if rows else None
    return render_template("books.html", books=rows, note=note,
                           categories=query("SELECT * FROM categories ORDER BY name"),
                           q=q, cat=cat, only_free=only_free)


def book_form_data():
    f = request.form
    return {
        "isbn": f.get("isbn", "").strip(),
        "title": f.get("title", "").strip(),
        "author_id": to_int(f.get("author_id")),
        "category_id": to_int(f.get("category_id")),
        "publish_year": to_int(f.get("publish_year")),
        "total_copies": to_int(f.get("total_copies"), 0),
        "shelf_code": clean(f.get("shelf_code")),
        "cover_url": clean_url(f.get("cover_url")),
    }


def book_lookups():
    return dict(authors=query("SELECT author_id, name FROM authors ORDER BY name"),
                categories=query("SELECT category_id, name, zone_name FROM categories ORDER BY name"))


@app.route("/books/new", methods=["GET", "POST"])
@admin_required
def book_new():
    data = {"total_copies": 1}
    if request.method == "POST":
        data = book_form_data()
        if not data["isbn"] or not data["title"] or not data["author_id"] or not data["category_id"]:
            flash("กรุณากรอก ISBN ชื่อหนังสือ ผู้แต่ง และหมวดหมู่ให้ครบ", "err")
        else:
            try:
                db = get_db()
                with db:
                    db.execute(
                        "INSERT INTO books (isbn, title, author_id, category_id, publish_year,"
                        " total_copies, available_copies, shelf_code, cover_url) VALUES (?,?,?,?,?,?,?,?,?)",
                        (data["isbn"], data["title"], data["author_id"], data["category_id"],
                         data["publish_year"], data["total_copies"], data["total_copies"],
                         data["shelf_code"], data["cover_url"]))
                flash(f"เพิ่มหนังสือ “{data['title']}” เรียบร้อยแล้ว", "ok")
                return redirect(url_for("books"))
            except sqlite3.IntegrityError as e:
                flash(friendly_error(e), "err")
    return render_template("book_form.html", book=data, mode="new", **book_lookups())


@app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@admin_required
def book_edit(book_id):
    book = query("SELECT * FROM books WHERE book_id = ?", (book_id,), one=True) or abort(404)
    active = query("SELECT COUNT(*) AS n FROM loans WHERE book_id = ? AND return_date IS NULL",
                   (book_id,), one=True)["n"]
    if request.method == "POST":
        data = book_form_data()
        if data["total_copies"] < max(active, 1):
            flash(f"จำนวนเล่มทั้งหมดต้องไม่น้อยกว่าเล่มที่กำลังถูกยืม ({active} เล่ม)", "err")
        else:
            try:
                db = get_db()
                with db:
                    # available_copies = เล่มทั้งหมด - เล่มที่ยังไม่คืน (คำนวณใหม่เพื่อให้ข้อมูลสอดคล้องเสมอ)
                    db.execute(
                        "UPDATE books SET isbn=?, title=?, author_id=?, category_id=?, publish_year=?,"
                        " total_copies=?, available_copies=?, shelf_code=?, cover_url=? WHERE book_id=?",
                        (data["isbn"], data["title"], data["author_id"], data["category_id"],
                         data["publish_year"], data["total_copies"], data["total_copies"] - active,
                         data["shelf_code"], data["cover_url"], book_id))
                flash("แก้ไขข้อมูลหนังสือเรียบร้อยแล้ว", "ok")
                return redirect(url_for("books"))
            except sqlite3.IntegrityError as e:
                flash(friendly_error(e), "err")
        book = {**dict(book), **data}
    return render_template("book_form.html", book=book, mode="edit", active=active, **book_lookups())


@app.route("/books/<int:book_id>/delete", methods=["POST"])
@admin_required
def book_delete(book_id):
    book = query("SELECT title FROM books WHERE book_id = ?", (book_id,), one=True) or abort(404)
    try:
        db = get_db()
        with db:
            db.execute("DELETE FROM books WHERE book_id = ?", (book_id,))
        flash(f"ลบหนังสือ “{book['title']}” แล้ว", "ok")
    except sqlite3.IntegrityError:
        flash(f"ลบ “{book['title']}” ไม่ได้ เพราะมีประวัติการยืมอ้างอิงอยู่ (Foreign Key ป้องกันข้อมูลเสียหาย)", "err")
    return redirect(url_for("books"))


# =====================================================================
#  Members  (เฉพาะแอดมิน ยกเว้นดูโปรไฟล์ของตัวเอง)
# =====================================================================
@app.route("/members")
@admin_required
def members():
    q = request.args.get("q", "").strip()
    sql = """
        SELECT m.*, COUNT(l.loan_id) AS reads,
               SUM(CASE WHEN l.return_date IS NULL THEN 1 ELSE 0 END) AS holding
        FROM members m
        LEFT JOIN loans l ON l.member_id = m.member_id
    """
    args = []
    if q:
        sql += " WHERE m.full_name LIKE ? OR m.student_code LIKE ? OR m.faculty LIKE ?"
        args = [f"%{q}%"] * 3
    sql += " GROUP BY m.member_id ORDER BY m.role DESC, m.student_code"
    return render_template("members.html", members=query(sql, args), q=q)


def member_form_data():
    f = request.form
    return {
        "student_code": f.get("student_code", "").strip(),
        "first_name": f.get("first_name", "").strip(),
        "last_name": f.get("last_name", "").strip(),
        "faculty": f.get("faculty", "").strip(),
        "email": clean(f.get("email")),
        "phone": clean(f.get("phone")),
        "status": f.get("status", "active"),
        "role": f.get("role", "member") if f.get("role") in ("member", "admin") else "member",
    }


def last_admin(member_id):
    n = query("SELECT COUNT(*) AS n FROM members WHERE role = 'admin' AND member_id != ?", (member_id,), one=True)["n"]
    return n == 0


@app.route("/members/new", methods=["GET", "POST"])
@admin_required
def member_new():
    data = {"status": "active", "role": "member"}
    if request.method == "POST":
        data = member_form_data()
        pw = request.form.get("password", "")
        if not data["student_code"] or not data["first_name"] or not data["last_name"] or not data["faculty"]:
            flash("กรุณากรอกรหัสนักศึกษา ชื่อ นามสกุล และคณะให้ครบ", "err")
        elif pw and len(pw) < 8:
            flash("รหัสผ่านต้องยาวอย่างน้อย 8 ตัวอักษร (หรือเว้นว่างไว้ถ้ายังไม่เปิดให้ล็อกอิน)", "err")
        else:
            try:
                db = get_db()
                with db:
                    db.execute(
                        "INSERT INTO members (student_code, first_name, last_name, faculty, email, phone, joined_date,"
                        " status, role, password_hash) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (data["student_code"], data["first_name"], data["last_name"], data["faculty"], data["email"],
                         data["phone"], today(), data["status"], data["role"], init_db.hash_pw(pw) if pw else None))
                flash(f"ต้อนรับ {data['first_name']} {data['last_name']} เข้าสู่ห้องสมุดแล้ว", "ok")
                return redirect(url_for("members"))
            except sqlite3.IntegrityError as e:
                flash(friendly_error(e), "err")
    return render_template("member_form.html", member=data, mode="new", faculties=FACULTIES)


@app.route("/members/<int:member_id>/edit", methods=["GET", "POST"])
@admin_required
def member_edit(member_id):
    member = query("SELECT * FROM members WHERE member_id = ?", (member_id,), one=True) or abort(404)
    if request.method == "POST":
        data = member_form_data()
        pw = request.form.get("password", "")
        if member["role"] == "admin" and (data["role"] != "admin" or data["status"] != "active") and last_admin(member_id):
            flash("ต้องมีแอดมินที่ใช้งานอยู่อย่างน้อย 1 คน", "err")
        elif pw and len(pw) < 8:
            flash("รหัสผ่านใหม่ต้องยาวอย่างน้อย 8 ตัวอักษร", "err")
        else:
            try:
                db = get_db()
                with db:
                    db.execute(
                        "UPDATE members SET student_code=?, first_name=?, last_name=?, faculty=?, email=?, phone=?,"
                        " status=?, role=? WHERE member_id=?",
                        (data["student_code"], data["first_name"], data["last_name"], data["faculty"], data["email"],
                         data["phone"], data["status"], data["role"], member_id))
                    if pw:
                        db.execute("UPDATE members SET password_hash = ? WHERE member_id = ?",
                                   (init_db.hash_pw(pw), member_id))
                flash("แก้ไขข้อมูลสมาชิกเรียบร้อยแล้ว", "ok")
                return redirect(url_for("members"))
            except sqlite3.IntegrityError as e:
                flash(friendly_error(e), "err")
        member = {**dict(member), **data}
    return render_template("member_form.html", member=member, mode="edit", faculties=FACULTIES)


@app.route("/members/<int:member_id>/delete", methods=["POST"])
@admin_required
def member_delete(member_id):
    m = query("SELECT full_name, role FROM members WHERE member_id = ?", (member_id,), one=True) or abort(404)
    if m["role"] == "admin" or member_id == g.user["member_id"]:
        flash("ลบบัญชีแอดมินไม่ได้ (ต้องเปลี่ยนสิทธิ์เป็นสมาชิกก่อน)", "err")
        return redirect(url_for("members"))
    try:
        db = get_db()
        with db:
            db.execute("DELETE FROM members WHERE member_id = ?", (member_id,))
        flash(f"ลบสมาชิก {m['full_name']} แล้ว", "ok")
    except sqlite3.IntegrityError:
        flash(f"ลบ {m['full_name']} ไม่ได้ เพราะมีประวัติการยืมอยู่ (แนะนำให้เปลี่ยนสถานะเป็น “ระงับสิทธิ์” แทน)", "err")
    return redirect(url_for("members"))


@app.route("/members/<int:member_id>")
@login_required
def member_detail(member_id):
    if not is_admin() and member_id != g.user["member_id"]:
        abort(403)
    member = query("SELECT * FROM members WHERE member_id = ?", (member_id,), one=True) or abort(404)
    history = query(LOAN_SELECT + " WHERE l.member_id = :mid ORDER BY l.loan_date DESC",
                    {"today": today(), "mid": member_id})
    return render_template("member_detail.html", member=member, history=history)


# =====================================================================
#  Loans  (สมาชิก: ยืม + ดูรายการของตัวเอง / แอดมิน: ทุกอย่าง)
# =====================================================================
@app.route("/loans")
@login_required
def loans():
    status = request.args.get("status", "all")
    mid = None if is_admin() else g.user["member_id"]      # สมาชิกทั่วไปเห็นเฉพาะรายการของตัวเอง
    conds, args = [], {"today": today(), "mid": mid}
    if mid:
        conds.append("member_id = :mid")
    if status in ("borrowed", "overdue", "returned"):
        conds.append("status = :status")
        args["status"] = status
    sql = "SELECT * FROM (" + LOAN_SELECT + ")" + (" WHERE " + " AND ".join(conds) if conds else "")
    sql += " ORDER BY loan_date DESC, loan_id DESC"
    counts = query("""
        SELECT COUNT(*) AS total,
               SUM(return_date IS NULL AND due_date >= :today) AS borrowed,
               SUM(return_date IS NULL AND due_date <  :today) AS overdue,
               SUM(return_date IS NOT NULL)                    AS returned
        FROM loans WHERE (:mid IS NULL OR member_id = :mid)""", {"today": today(), "mid": mid}, one=True)
    return render_template("loans.html", loans=query(sql, args), status=status, counts=counts)


@app.route("/loans/new", methods=["GET", "POST"])
@login_required
def loan_new():
    admin = is_admin()
    pre_book = to_int(request.args.get("book_id"))
    form = {"book_id": pre_book, "member_id": to_int(request.args.get("member_id")),
            "due_date": (date.today() + timedelta(days=LOAN_DAYS)).isoformat(), "note": ""}
    if request.method == "POST":
        form = {"book_id": to_int(request.form.get("book_id")),
                "member_id": to_int(request.form.get("member_id")) if admin else g.user["member_id"],
                "due_date": request.form.get("due_date", "") if admin else form["due_date"],
                "note": request.form.get("note", "")}
        member = query("SELECT status, role FROM members WHERE member_id = ?", (form["member_id"],), one=True)
        book = query("SELECT available_copies, title FROM books WHERE book_id = ?", (form["book_id"],), one=True)
        dup = query("SELECT 1 FROM loans WHERE book_id = ? AND member_id = ? AND return_date IS NULL",
                    (form["book_id"], form["member_id"]), one=True)
        if not member or not book:
            flash("กรุณาเลือกหนังสือและสมาชิก", "err")
        elif member["status"] != "active" or member["role"] != "member":
            flash("บัญชีนี้ไม่สามารถยืมหนังสือได้ (ถูกระงับสิทธิ์หรือไม่ใช่สมาชิก)", "err")
        elif book["available_copies"] < 1:
            flash(f"“{book['title']}” ถูกยืมครบทุกเล่มแล้ว", "err")
        elif dup:
            flash(f"ยืม “{book['title']}” อยู่แล้ว ยังไม่ได้คืนเล่มเดิม", "err")
        elif form["due_date"] < today():
            flash("วันครบกำหนดต้องไม่ใช่วันที่ผ่านมาแล้ว", "err")
        else:
            try:
                db = get_db()
                with db:   # transaction: เพิ่มรายการยืม + ลดจำนวนเล่มว่าง ต้องสำเร็จทั้งคู่
                    db.execute(
                        "INSERT INTO loans (book_id, member_id, loan_date, due_date, note) VALUES (?,?,?,?,?)",
                        (form["book_id"], form["member_id"], today(), form["due_date"], clean(form["note"])))
                    db.execute("UPDATE books SET available_copies = available_copies - 1 WHERE book_id = ?",
                               (form["book_id"],))
                flash(f"บันทึกการยืม “{book['title']}” เรียบร้อยแล้ว", "ok")
                return redirect(url_for("loans"))
            except sqlite3.IntegrityError as e:
                flash(friendly_error(e), "err")
    avail_books = query(BOOK_SELECT + " WHERE b.available_copies > 0 OR b.book_id = ? ORDER BY b.title",
                        (form["book_id"] or 0,))
    active_members = query("SELECT member_id, student_code, full_name FROM members"
                           " WHERE status = 'active' AND role = 'member' ORDER BY full_name") if admin else []
    return render_template("loan_form.html", form=form, books=avail_books, members=active_members, admin=admin)


@app.route("/loans/<int:loan_id>/return", methods=["POST"])
@admin_required
def loan_return(loan_id):
    loan = query("SELECT * FROM loans WHERE loan_id = ?", (loan_id,), one=True) or abort(404)
    if loan["return_date"]:
        flash("รายการนี้คืนหนังสือไปแล้ว", "err")
        return redirect(url_for("loans"))
    late_days = max(0, (date.today() - date.fromisoformat(loan["due_date"])).days)
    fine = late_days * FINE_PER_DAY
    db = get_db()
    with db:
        db.execute("UPDATE loans SET return_date = ?, fine_amount = ? WHERE loan_id = ?",
                   (today(), fine, loan_id))
        db.execute("UPDATE books SET available_copies = available_copies + 1 WHERE book_id = ?",
                   (loan["book_id"],))
    flash("รับคืนหนังสือเรียบร้อยแล้ว" + (f" • ค่าปรับ {fine} บาท ({late_days} วัน)" if fine else ""), "ok")
    return redirect(request.referrer or url_for("loans"))


@app.route("/loans/<int:loan_id>/edit", methods=["GET", "POST"])
@admin_required
def loan_edit(loan_id):
    loan = query(LOAN_SELECT + " WHERE l.loan_id = :id", {"today": today(), "id": loan_id}, one=True) or abort(404)
    if request.method == "POST":
        due = request.form.get("due_date", "")
        try:
            db = get_db()
            with db:
                db.execute("UPDATE loans SET due_date = ?, note = ? WHERE loan_id = ?",
                           (due, clean(request.form.get("note")), loan_id))
            flash("แก้ไขรายการยืมเรียบร้อยแล้ว", "ok")
            return redirect(url_for("loans"))
        except sqlite3.IntegrityError as e:
            flash(friendly_error(e), "err")
    return render_template("loan_edit.html", loan=loan)


@app.route("/loans/<int:loan_id>/delete", methods=["POST"])
@admin_required
def loan_delete(loan_id):
    loan = query("SELECT * FROM loans WHERE loan_id = ?", (loan_id,), one=True) or abort(404)
    db = get_db()
    with db:
        db.execute("DELETE FROM loans WHERE loan_id = ?", (loan_id,))
        if loan["return_date"] is None:     # ถ้ายังไม่คืน ให้คืนเล่มกลับเข้าสต็อก
            db.execute("UPDATE books SET available_copies = available_copies + 1 WHERE book_id = ?",
                       (loan["book_id"],))
    flash("ลบรายการยืมแล้ว", "ok")
    return redirect(url_for("loans"))


# =====================================================================
#  Authors & Categories  (ดูได้ทุกคน / จัดการเฉพาะแอดมิน)
# =====================================================================
SIMPLE = {
    "authors": {
        "pk": "author_id", "title": "ผู้แต่ง", "child": "books",
        "fields": [("name", "ชื่อผู้แต่ง", "text", True), ("country", "ประเทศ", "text", True),
                   ("birth_year", "ปีเกิด (ค.ศ.)", "number", False), ("bio", "ประวัติย่อ", "textarea", False)],
        "list_sql": """SELECT a.*, COUNT(b.book_id) AS n FROM authors a
                       LEFT JOIN books b ON b.author_id = a.author_id GROUP BY a.author_id ORDER BY a.name""",
    },
    "categories": {
        "pk": "category_id", "title": "หมวดหมู่", "child": "books",
        "fields": [("name", "ชื่อหมวดหมู่", "text", True), ("zone_name", "ชื่อโซน", "text", True),
                   ("description", "คำอธิบาย", "textarea", False), ("color", "สีปกหนังสือ", "color", True)],
        "list_sql": """SELECT c.*, COUNT(b.book_id) AS n FROM categories c
                       LEFT JOIN books b ON b.category_id = c.category_id GROUP BY c.category_id ORDER BY c.name""",
    },
}


def simple_cfg(table):
    return SIMPLE.get(table) or abort(404)


@app.route("/<any(authors,categories):table>")
def simple_list(table):
    cfg = simple_cfg(table)
    return render_template("simple_list.html", table=table, cfg=cfg, rows=query(cfg["list_sql"]))


def simple_values(cfg):
    vals = {}
    for key, _label, kind, _req in cfg["fields"]:
        raw = request.form.get(key, "")
        vals[key] = to_int(raw) if kind == "number" else clean(raw)
    return vals


@app.route("/<any(authors,categories):table>/new", methods=["GET", "POST"])
@admin_required
def simple_new(table):
    cfg = simple_cfg(table)
    row = {"color": "#0b5a42"}
    if request.method == "POST":
        row = simple_values(cfg)
        if any(req and not row[k] for k, _l, _t, req in cfg["fields"]):
            flash("กรุณากรอกข้อมูลที่มีเครื่องหมาย * ให้ครบ", "err")
        else:
            try:
                db = get_db()
                with db:
                    cols = ", ".join(row)
                    db.execute(f"INSERT INTO {table} ({cols}) VALUES ({', '.join('?' * len(row))})",
                               list(row.values()))
                flash(f"เพิ่ม{cfg['title']}เรียบร้อยแล้ว", "ok")
                return redirect(url_for("simple_list", table=table))
            except sqlite3.IntegrityError as e:
                flash(friendly_error(e), "err")
    return render_template("simple_form.html", table=table, cfg=cfg, row=row, mode="new")


@app.route("/<any(authors,categories):table>/<int:item_id>/edit", methods=["GET", "POST"])
@admin_required
def simple_edit(table, item_id):
    cfg = simple_cfg(table)
    row = query(f"SELECT * FROM {table} WHERE {cfg['pk']} = ?", (item_id,), one=True) or abort(404)
    if request.method == "POST":
        vals = simple_values(cfg)
        try:
            db = get_db()
            with db:
                sets = ", ".join(f"{k} = ?" for k in vals)
                db.execute(f"UPDATE {table} SET {sets} WHERE {cfg['pk']} = ?", [*vals.values(), item_id])
            flash(f"แก้ไข{cfg['title']}เรียบร้อยแล้ว", "ok")
            return redirect(url_for("simple_list", table=table))
        except sqlite3.IntegrityError as e:
            flash(friendly_error(e), "err")
        row = {**dict(row), **vals}
    return render_template("simple_form.html", table=table, cfg=cfg, row=row, mode="edit")


@app.route("/<any(authors,categories):table>/<int:item_id>/delete", methods=["POST"])
@admin_required
def simple_delete(table, item_id):
    cfg = simple_cfg(table)
    try:
        db = get_db()
        with db:
            db.execute(f"DELETE FROM {table} WHERE {cfg['pk']} = ?", (item_id,))
        flash(f"ลบ{cfg['title']}แล้ว", "ok")
    except sqlite3.IntegrityError:
        flash(f"ลบ{cfg['title']}ไม่ได้ เพราะยังมีหนังสืออ้างอิงอยู่ (ต้องย้ายหรือลบหนังสือก่อน)", "err")
    return redirect(url_for("simple_list", table=table))


if __name__ == "__main__":
    app.run(debug=True)
