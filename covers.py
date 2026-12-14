"""
covers.py  -  สร้างภาพปกหนังสือแบบนามธรรม (SVG) จากรหัสหนังสือและสีของหมวดหมู่
ภาพทั้งหมดสร้างขึ้นเองด้วยโค้ด จึงไม่มีลิขสิทธิ์ของสำนักพิมพ์เข้ามาเกี่ยวข้อง
(ไม่ใช่ปกจริงของหนังสือ ถ้าต้องการปกจริงให้แอดมินใส่ลิงก์รูปที่มีสิทธิ์ใช้งานในช่อง cover_url)
"""
import random


def _rgb(h):
    h = h.lstrip("#")
    if len(h) != 6:
        h = "0b5a42"
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(rgb, target, f):
    return "#%02x%02x%02x" % tuple(round(c + (t - c) * f) for c, t in zip(rgb, target))


def cover_svg(seed, base_hex):
    r = random.Random(seed * 7919 + 13)
    base = _rgb(base_hex)
    dark, light, mid = _mix(base, (0, 0, 0), .42), _mix(base, (255, 255, 255), .45), _mix(base, (0, 0, 0), .18)
    style = seed % 5
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 500" preserveAspectRatio="xMidYMid slice">'
         f'<rect width="400" height="500" fill="{base_hex}"/>']
    if style == 0:        # วงกลมซ้อนกัน
        cx, cy = r.randint(120, 300), r.randint(100, 260)
        for i in range(11):
            o.append(f'<circle cx="{cx}" cy="{cy}" r="{24 + i * 34}" fill="none" stroke="{light}" stroke-opacity=".3" stroke-width="2"/>')
        o.append(f'<circle cx="{cx}" cy="{cy}" r="{r.randint(40, 70)}" fill="{dark}" fill-opacity=".55"/>')
    elif style == 1:      # แถบเฉียง
        x = -200
        while x < 500:
            w = r.randint(18, 60)
            o.append(f'<rect x="{x}" y="-100" width="{w}" height="800" transform="rotate(24 200 250)" fill="{r.choice([dark, light, mid])}" fill-opacity="{r.uniform(.18, .5):.2f}"/>')
            x += w + r.randint(6, 30)
    elif style == 2:      # ซุ้มโค้งแบบสถาปัตยกรรม
        n, w = r.choice([3, 4]), 0
        w = 400 / n
        for i in range(n):
            h = r.randint(220, 400)
            o.append(f'<path d="M{i * w + 14} 500V{500 - h + w / 2 - 14}a{w / 2 - 14} {w / 2 - 14} 0 0 1 {w - 28} 0V500z" fill="{r.choice([dark, mid, light])}" fill-opacity="{r.uniform(.35, .7):.2f}"/>')
    elif style == 3:      # โมเสกสี่เหลี่ยม
        cols, rows = 8, 10
        for i in range(cols):
            for j in range(rows):
                if r.random() < .55:
                    o.append(f'<rect x="{i * 50}" y="{j * 50}" width="50" height="50" fill="{r.choice([dark, light])}" fill-opacity="{r.uniform(.12, .5):.2f}"/>')
    else:                 # คลื่น
        for i in range(9):
            y = 60 + i * 52
            a = r.randint(18, 50)
            o.append(f'<path d="M-20 {y}C80 {y - a} 140 {y + a} 220 {y}S340 {y - a} 420 {y}V520H-20z" fill="{r.choice([dark, light, mid])}" fill-opacity="{r.uniform(.12, .3):.2f}"/>')
    o.append('<rect width="14" height="500" fill="#000" fill-opacity=".18"/></svg>')
    return "".join(o)
