-- ============================================================
--  Than Akson Library (ห้องสมุดธารอักษร)  |  กลุ่ม Moonlight
--  IT234 Introduction to Database  |  SQLite 3
--  5 ตาราง: categories, authors, books, members, loans
-- ============================================================
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS loans;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS members;
DROP TABLE IF EXISTS authors;
DROP TABLE IF EXISTS categories;

-- 1) หมวดหมู่หนังสือ (ในเว็บเรียกว่า "ดินแดน" ตามธีมผจญภัย)
CREATE TABLE categories (
    category_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE,            -- ชื่อหมวดห้ามซ้ำ
    zone_name    TEXT    NOT NULL,                   -- ชื่อดินแดนในเกม
    description  TEXT,                               -- NULL ได้ (ไม่บังคับ)
    color        TEXT    NOT NULL DEFAULT '#0b5a42'  -- สีปกหนังสือของหมวดนี้
);

-- 2) ผู้แต่ง
CREATE TABLE authors (
    author_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    country     TEXT    NOT NULL,
    birth_year  INTEGER CHECK (birth_year IS NULL OR birth_year BETWEEN 1000 AND 2100),
    bio         TEXT                                  -- NULL ได้
);

-- 3) หนังสือ  (N:1 กับ authors และ categories)
CREATE TABLE books (
    book_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    isbn              TEXT    NOT NULL UNIQUE,
    title             TEXT    NOT NULL,
    author_id         INTEGER NOT NULL,
    category_id       INTEGER NOT NULL,
    publish_year      INTEGER CHECK (publish_year IS NULL OR publish_year BETWEEN 1400 AND 2100),
    total_copies      INTEGER NOT NULL DEFAULT 1 CHECK (total_copies >= 1),
    available_copies  INTEGER NOT NULL DEFAULT 1,
    shelf_code        TEXT,                           -- NULL ได้ (ยังไม่จัดชั้น)
    cover_url         TEXT,                           -- NULL ได้ (ลิงก์รูปปกที่แอดมินใส่เอง ถ้าว่างระบบสร้างปกให้)
    CHECK (available_copies >= 0 AND available_copies <= total_copies),
    FOREIGN KEY (author_id)   REFERENCES authors(author_id)       ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (category_id) REFERENCES categories(category_id)  ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 4) สมาชิก (นักศึกษา) และบัญชีผู้ใช้ (สมาชิกทั่วไป / แอดมิน)
CREATE TABLE members (
    member_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    student_code   TEXT NOT NULL UNIQUE,              -- ใช้เป็นชื่อผู้ใช้ตอนเข้าสู่ระบบ
    first_name     TEXT NOT NULL,
    last_name      TEXT NOT NULL,
    full_name      TEXT GENERATED ALWAYS AS (first_name || ' ' || last_name) VIRTUAL,  -- คำนวณจากชื่อ+นามสกุล
    faculty        TEXT NOT NULL,
    email          TEXT UNIQUE,                       -- NULL ได้ (UNIQUE ยอมให้ NULL หลายแถว)
    phone          TEXT,
    joined_date    TEXT NOT NULL DEFAULT (date('now')),
    status         TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended')),
    role           TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'admin')),
    password_hash  TEXT                               -- เก็บเฉพาะค่าแฮช NULL = ยังไม่เปิดให้ล็อกอิน
);

-- 5) รายการยืม-คืน  (ตารางเชื่อม M:N ระหว่าง members กับ books)
CREATE TABLE loans (
    loan_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id      INTEGER NOT NULL,
    member_id    INTEGER NOT NULL,
    loan_date    TEXT    NOT NULL,
    due_date     TEXT    NOT NULL,
    return_date  TEXT,                                -- NULL = ยังไม่คืน
    fine_amount  INTEGER NOT NULL DEFAULT 0 CHECK (fine_amount >= 0),
    note         TEXT,
    CHECK (due_date >= loan_date),
    CHECK (return_date IS NULL OR return_date >= loan_date),
    FOREIGN KEY (book_id)   REFERENCES books(book_id)     ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (member_id) REFERENCES members(member_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE INDEX idx_books_author    ON books(author_id);
CREATE INDEX idx_books_category  ON books(category_id);
CREATE INDEX idx_loans_book      ON loans(book_id);
CREATE INDEX idx_loans_member    ON loans(member_id);
