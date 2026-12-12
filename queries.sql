-- ตัวอย่างคำสั่ง SQL JOIN ที่ระบบใช้จริง (อยู่ใน app.py)

-- 1) รายการยืมล่าสุด: JOIN 5 ตาราง + คำนวณสถานะด้วย CASE
SELECT l.loan_id, b.title, a.name AS author, m.full_name, l.loan_date, l.due_date,
       CASE WHEN l.return_date IS NOT NULL THEN 'returned'
            WHEN l.due_date < date('now')  THEN 'overdue'
            ELSE 'borrowed' END AS status
FROM loans l
JOIN books b      ON b.book_id     = l.book_id
JOIN authors a    ON a.author_id   = b.author_id
JOIN categories c ON c.category_id = b.category_id
JOIN members m    ON m.member_id   = l.member_id
ORDER BY l.loan_date DESC LIMIT 6;

-- 2) หนังสือยอดนิยม: JOIN + LEFT JOIN + GROUP BY
SELECT b.title, a.name, COUNT(l.loan_id) AS times
FROM books b
JOIN authors a    ON a.author_id = b.author_id
LEFT JOIN loans l ON l.book_id   = b.book_id
GROUP BY b.book_id ORDER BY times DESC LIMIT 5;

-- 3) จำนวนการยืมแยกตามหมวดหมู่ (LEFT JOIN เพื่อให้หมวดที่ไม่มีคนยืมยังแสดง)
SELECT c.zone_name, COUNT(DISTINCT b.book_id) AS books, COUNT(l.loan_id) AS loans
FROM categories c
LEFT JOIN books b ON b.category_id = c.category_id
LEFT JOIN loans l ON l.book_id     = b.book_id
GROUP BY c.category_id ORDER BY loans DESC;

-- 4) รายการเกินกำหนดคืน
SELECT m.full_name, b.title, l.due_date
FROM loans l JOIN members m ON m.member_id = l.member_id JOIN books b ON b.book_id = l.book_id
WHERE l.return_date IS NULL AND l.due_date < date('now');

-- 5) ตรวจ Foreign Key ทั้งฐานข้อมูล (ต้องไม่มีแถวผลลัพธ์)
PRAGMA foreign_key_check;
