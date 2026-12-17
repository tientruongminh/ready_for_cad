"""Calculation report (DOCX) from the same record as the sheet."""
from docx import Document
from docx.shared import Cm, Pt

from .sheet import vn


def fmt(v):
    return str(v) if isinstance(v, int) else vn(v, 0 if abs(v) >= 1000 else 2 if abs(v) >= 1 else 3)


def table(doc, head, rows):
    t = doc.add_table(rows=1, cols=len(head), style="Light Grid Accent 1")
    for c, h in zip(t.rows[0].cells, head):
        c.text = h
    for r in rows:
        for c, v in zip(t.add_row().cells, r):
            c.text = v
    doc.add_paragraph()


ROLE = {"bearing_a": "Ngõng lắp ổ", "collar": "Vai trục", "gear": "Lắp bánh răng", "bearing_b": "Ngõng lắp ổ", "coupling": "Lắp khớp nối", "pinion": "Bánh răng liền trục", "collar_a": "Vai trục", "collar_b": "Vai trục"}


def structure(doc, r, pre=""):
    table(doc, ["Đoạn trục", "Đường kính", "Chiều dài"], [[ROLE[s["role"].removeprefix(pre)], f"Ø{fmt(s['d'])}" + (s["tol"]["fit"] if s["tol"] else ""), vn(s["l"], 2)] for s in r["shaft"]["steps"]])
    table(doc, ["Then", "b × h × l", "Chiều sâu rãnh t1"], [[k["tag"], f"{k['b']} × {k['h']} × {k['l']}", fmt(k["t1"])] for k in r["shaft"]["keys"]])
    br = r["bearing"]
    doc.add_paragraph(f"Ổ lăn: {br['name']} (d = {br['d']}, D = {br['D']}, B = {br['B']} mm, C = {fmt(br['C_kN'])} kN), hai ổ giống nhau.")


def write(rec, images, path):
    """`images`: sheet name -> picture of that sheet."""
    doc = Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(12)
    for s in doc.sections:
        s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(2.5), Cm(2), Cm(2), Cm(2)
    doc.add_heading("Thuyết minh tính toán: hộp giảm tốc một cấp bánh răng trụ", 0)
    doc.add_heading("Đề bài", 1)
    doc.add_paragraph(rec["source"].strip())
    b = rec["brief"]
    doc.add_paragraph("Trị số đang dùng để tính:")
    table(doc, ["Đầu vào", "Giá trị"], [["Công suất trục ra", f"{fmt(b['p_out_kw'])} kW"], ["Số vòng quay động cơ", f"{fmt(b['n_in_rpm'])} v/ph"],
                                         ["Tỉ số truyền", fmt(b["ratio"])], ["Tuổi thọ yêu cầu", f"{fmt(b['life_h'])} h"]])
    if rec.get("log"):
        doc.add_heading("Các thay đổi so với đề bài", 1)
        for i, c in enumerate(rec["log"], 1):
            doc.add_paragraph(f"{i}. Yêu cầu: {c['text']}")
            table(doc, ["Thay đổi", "Trước", "Sau"], c["changes"])
    for g in dict.fromkeys(v["group"] for v in rec["values"].values()):
        doc.add_heading(g, 1)
        table(doc, ["Đại lượng", "Giá trị", "Cách tính / nguồn"],
              [[v["name"], f"{fmt(v['value'])} {v['unit']}".strip(), ("GIẢ ĐỊNH: " if v["assumed"] else "") + v["how"]] for v in rec["values"].values() if v["group"] == g])
    doc.add_heading("Kết cấu trục vào", 1)
    structure(doc, rec["input"], "in_")
    doc.add_heading("Kết cấu trục ra", 1)
    structure(doc, rec)
    w, c = rec["wheel"], rec["case"]
    doc.add_heading("Kết cấu bánh răng lớn và vỏ hộp", 1)
    table(doc, ["Kích thước", "Giá trị"], [["Đường kính đỉnh răng", f"{fmt(w['da'])} mm"], ["Moay ơ", f"Ø{w['hub_d']} × {w['hub_l']} mm"],
                                           ["Đĩa", f"dày {w['web']} mm, {w['holes']} lỗ Ø{w['hole_d']}" if w["rim"] else "đặc, không khoét"], ["Khối lượng bánh răng lớn", f"{fmt(w['mass_kg'])} kg"],
                                           ["Thành hộp", f"{c['wall']} mm"], ["Bu lông ghép nắp", f"{len(c['bolts'])} × M{c['bolt']}"],
                                           ["Kích thước bao", " × ".join(vn(c["size"][k], 1) for k in ("length", "width", "height")) + " mm"]])
    doc.add_heading("Bảng kê chi tiết", 1)
    table(doc, ["STT", "Tên gọi", "Số lượng", "Vật liệu"], [[str(b["n"]), b["name"], str(b["qty"]), b["material"]] for b in rec["bom"]])
    doc.add_heading("Kiểm nghiệm", 1)
    table(doc, ["Nội dung", "Tính được", "Giới hạn", "Kết quả"],
          [[c["name"], f"{fmt(c['value'])} {c['unit']}".strip(), f"{c['sense']} {fmt(c['limit'])} {c['unit']}".strip(), "Đạt" if c["ok"] else "Không đạt"] for c in rec["checks"]])
    doc.add_heading("Bản vẽ", 1)
    for name, image in images.items():
        doc.add_paragraph(name)
        doc.add_picture(str(image), width=Cm(16.5))
    doc.add_heading("Giới hạn", 1)
    doc.add_paragraph("Các dòng ghi GIẢ ĐỊNH và mọi trị số tra bảng phải được kỹ sư đối chiếu với tiêu chuẩn và catalogue. "
                      "Dung sai hình học và độ nhám trên bản vẽ là trị số cố định, chưa chọn theo kích thước. Hệ số quá tải khi mở máy là giả định. Vỏ hộp, nắp ổ và bu lông lấy theo kết cấu, chưa tính bền. Chưa tính nhiệt và chọn dầu bôi trơn. Người thiết kế chịu trách nhiệm kiểm tra và ký.")
    doc.save(path)
