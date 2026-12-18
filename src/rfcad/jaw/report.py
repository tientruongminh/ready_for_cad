"""Calculation report (DOCX) for the jaw crusher, from the same record as the sheets and the model."""
from docx import Document
from docx.shared import Cm, Pt

from ..report import table
from ..sheet import fnum


def fmt(v):
    if isinstance(v, str):
        return v
    return str(v) if isinstance(v, int) else fnum(v, 0 if abs(v) >= 1000 else 2 if abs(v) >= 1 else 3)


ROLE = {"ecc": "Eccentric journal", "collar": "Shoulder", "main": "Main bearing journal", "neck": "Neck", "seat": "Wheel seat"}


def write(rec, images, path):
    doc = Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(12)
    for s in doc.sections:
        s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(2.5), Cm(2), Cm(2), Cm(2)
    doc.add_heading("Calculation report: single-toggle jaw crusher", 0)
    doc.add_heading("Brief", 1)
    doc.add_paragraph(rec["source"].strip())
    b = rec["brief"]
    doc.add_paragraph("Values used in the calculation:")
    table(doc, ["Input", "Value"], [["Largest feed lump", f"{fmt(b['feed_mm'])} mm"], ["Capacity", f"{fmt(b['capacity_tph'])} t/h"],
                                    ["Closed side setting", f"{fmt(b['css_mm'])} mm"], ["Bond work index", f"{fmt(b['wi_kwh_t'])} kWh/t"],
                                    ["Bearing life", f"{fmt(b['life_h'])} h"]])
    if rec.get("log"):
        doc.add_heading("Changes from the brief", 1)
        for i, c in enumerate(rec["log"], 1):
            doc.add_paragraph(f"{i}. Request: {c['text']}")
            table(doc, ["Change", "Before", "After"], c["changes"])
    for g in dict.fromkeys(v["group"] for v in rec["values"].values()):
        doc.add_heading(g, 1)
        table(doc, ["Quantity", "Value", "Method / source"],
              [[v["name"], f"{fmt(v['value'])} {v['unit']}".strip(), ("ASSUMED: " if v["assumed"] else "") + v["how"]] for v in rec["values"].values() if v["group"] == g])
    doc.add_heading("Eccentric shaft layout", 1)
    g = rec["geo"]
    table(doc, ["Shaft step", "Diameter", "Length"], [[ROLE[s["role"]], f"Ø{fmt(s['d'])}{s['fit']}", fnum(s["l"], 2)] for s in g["shaft"]])
    k = g["key"]
    doc.add_paragraph(f"Wheel seats: two keys {k['b']} × {k['h']} × {k['l']} at 180° on each seat, keyway depth {k['t1']} mm. "
                      f"The eccentric journal is offset {fnum(rec['kin']['e'], 2)} mm from the main axis.")
    doc.add_heading("Linkage over one turn", 1)
    doc.add_paragraph("Discharge gap and feed opening every 16° of crank angle, from the same four-bar the drawings and the 3D animation use.")
    table(doc, ["Crank angle", "Discharge gap", "Feed opening"], [[f"{fnum(a, 0)}°", fnum(gp, 1), fnum(tp, 1)] for a, gp, tp in rec["kin"]["curve"][::4]])
    doc.add_heading("Parts list", 1)
    table(doc, ["No.", "Description", "Quantity", "Material"], [[str(x["n"]), x["name"], str(x["qty"]), x["material"]] for x in rec["bom"]])
    doc.add_heading("Checks", 1)
    table(doc, ["Check", "Calculated", "Limit", "Result"],
          [[c["name"], f"{fmt(c['value'])} {c['unit']}".strip(), f"{c['sense']} {fmt(c['limit'])} {c['unit']}".strip(), "Pass" if c["ok"] else "Fail"] for c in rec["checks"]])
    doc.add_heading("Drawings", 1)
    for name, image in images.items():
        doc.add_paragraph(name)
        doc.add_picture(str(image), width=Cm(16.5))
    doc.add_heading("Limitations", 1)
    doc.add_paragraph("Throw, speed, capacity and power come from empirical relations (Gupta & Yan; Bond) with the assumptions marked ASSUMED. "
                      "Bearing, belt and key data are approximate catalogue values. Frame plates, cheeks and the motor base are proportioned by layout; "
                      "only the side-plate tension is checked. Welds, bolting, wear life of the liners and dynamic balance of the whole machine are not calculated. "
                      "An engineer must check every value against the standards and supplier catalogues and is responsible for signing.")
    doc.save(path)
