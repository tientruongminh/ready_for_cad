"""Calculation report (DOCX) from the same record as the sheet."""
from docx import Document
from docx.shared import Cm, Pt

from .sheet import fnum


def fmt(v):
    return str(v) if isinstance(v, int) else fnum(v, 0 if abs(v) >= 1000 else 2 if abs(v) >= 1 else 3)


def table(doc, head, rows):
    t = doc.add_table(rows=1, cols=len(head), style="Light Grid Accent 1")
    for c, h in zip(t.rows[0].cells, head):
        c.text = h
    for r in rows:
        for c, v in zip(t.add_row().cells, r):
            c.text = v
    doc.add_paragraph()


ROLE = {"bearing_a": "Bearing seat", "collar": "Shoulder", "gear": "Wheel seat", "bearing_b": "Bearing seat", "coupling": "Coupling seat", "pinion": "Integral pinion", "collar_a": "Shoulder", "collar_b": "Shoulder"}


def structure(doc, r, pre=""):
    table(doc, ["Shaft step", "Diameter", "Length"], [[ROLE[s["role"].removeprefix(pre)], f"Ø{fmt(s['d'])}" + (s["tol"]["fit"] if s["tol"] else ""), fnum(s["l"], 2)] for s in r["shaft"]["steps"]])
    table(doc, ["Key", "b × h × l", "Keyway depth t1"], [[k["tag"], f"{k['b']} × {k['h']} × {k['l']}", fmt(k["t1"])] for k in r["shaft"]["keys"]])
    br = r["bearing"]
    doc.add_paragraph(f"Bearings: {br['name']} (d = {br['d']}, D = {br['D']}, B = {br['B']} mm, C = {fmt(br['C_kN'])} kN), two identical bearings.")


def write(rec, images, path):
    """`images`: sheet name -> picture of that sheet."""
    doc = Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(12)
    for s in doc.sections:
        s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(2.5), Cm(2), Cm(2), Cm(2)
    doc.add_heading("Calculation report: single-stage spur gear reducer", 0)
    doc.add_heading("Brief", 1)
    doc.add_paragraph(rec["source"].strip())
    b = rec["brief"]
    doc.add_paragraph("Values used in the calculation:")
    table(doc, ["Input", "Value"], [["Output shaft power", f"{fmt(b['p_out_kw'])} kW"], ["Motor speed", f"{fmt(b['n_in_rpm'])} rpm"],
                                         ["Gear ratio", fmt(b["ratio"])], ["Required life", f"{fmt(b['life_h'])} h"]])
    if rec.get("log"):
        doc.add_heading("Changes from the brief", 1)
        for i, c in enumerate(rec["log"], 1):
            doc.add_paragraph(f"{i}. Request: {c['text']}")
            table(doc, ["Change", "Before", "After"], c["changes"])
    for g in dict.fromkeys(v["group"] for v in rec["values"].values()):
        doc.add_heading(g, 1)
        table(doc, ["Quantity", "Value", "Method / source"],
              [[v["name"], f"{fmt(v['value'])} {v['unit']}".strip(), ("ASSUMED: " if v["assumed"] else "") + v["how"]] for v in rec["values"].values() if v["group"] == g])
    doc.add_heading("Input shaft layout", 1)
    structure(doc, rec["input"], "in_")
    doc.add_heading("Output shaft layout", 1)
    structure(doc, rec)
    w, c = rec["wheel"], rec["case"]
    doc.add_heading("Gear wheel and housing", 1)
    table(doc, ["Item", "Value"], [["Tip diameter", f"{fmt(w['da'])} mm"], ["Hub", f"Ø{w['hub_d']} × {w['hub_l']} mm"],
                                           ["Web", f"{w['web']} mm thick, {w['holes']} holes Ø{w['hole_d']}" if w["rim"] else "solid disc, not lightened"], ["Gear wheel mass", f"{fmt(w['mass_kg'])} kg"],
                                           ["Housing wall", f"{c['wall']} mm"], ["Cover bolts", f"{len(c['bolts'])} × M{c['bolt']}"],
                                           ["Overall size", " × ".join(fnum(c["size"][k], 1) for k in ("length", "width", "height")) + " mm"]])
    doc.add_heading("Parts list", 1)
    table(doc, ["No.", "Description", "Quantity", "Material"], [[str(b["n"]), b["name"], str(b["qty"]), b["material"]] for b in rec["bom"]])
    doc.add_heading("Checks", 1)
    table(doc, ["Check", "Calculated", "Limit", "Result"],
          [[c["name"], f"{fmt(c['value'])} {c['unit']}".strip(), f"{c['sense']} {fmt(c['limit'])} {c['unit']}".strip(), "Pass" if c["ok"] else "Fail"] for c in rec["checks"]])
    doc.add_heading("Drawings", 1)
    for name, image in images.items():
        doc.add_paragraph(name)
        doc.add_picture(str(image), width=Cm(16.5))
    doc.add_heading("Limitations", 1)
    doc.add_paragraph("Rows marked ASSUMED and every value taken from a table must be checked by an engineer against the standards and catalogues. "
                      "Geometric tolerances and surface roughness on the drawings are fixed values, not selected by size. The start-up overload factor is assumed. "
                      "The housing, bearing caps and bolts are proportioned by layout, not strength-checked. Thermal rating and lubricant selection are not calculated. "
                      "The designer is responsible for checking and signing.")
    doc.save(path)
