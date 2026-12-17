"""The check report as a Word file, and the same findings as a table for Sheets or Excel."""
import csv
import io

from docx import Document
from docx.shared import Mm, Pt


def _value(e):
    v = e.get("value")
    return "not read" if v is None else f"{v:g} {e.get('unit', '')}".strip() if isinstance(v, (int, float)) else str(v)


def _where(e):
    return e["source"] + (f" rev {e['rev']}" if e.get("rev") else "") + (f", page {e['page']}" if e.get("page") else "")


def table(findings):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "kind", "subject", "finding", "responsible engineer", "status", "decided by", "note", "evidence"])
    # a leading apostrophe stops a note such as "=HYPERLINK(...)" from running as a formula
    safe = lambda s: "'" + s if s[:1] in "=+-@\t\r" else s
    for f in findings:
        w.writerow([safe(str(x)) for x in (f["id"], f["kind"], f["subject"], f["message"], f["owner"], f["status"], f.get("by", ""), f.get("note", ""), "; ".join(f"{_where(e)}: {_value(e)}" for e in f["evidence"]))])
    return out.getvalue()


def word(project, docs, findings, checks, when):
    d = Document()
    s = d.sections[0]
    s.page_width, s.page_height, s.left_margin, s.right_margin = Mm(210), Mm(297), Mm(20), Mm(20)
    d.styles["Normal"].font.name, d.styles["Normal"].font.size = "Calibri", Pt(10)
    d.add_heading("Drawing check report", 0)
    n = {k: sum(f["status"] == k for f in findings) for k in ("open", "confirmed", "dismissed")}
    d.add_paragraph(f"{project}. {when}. Sample data, not for construction.")
    d.add_paragraph(f"{checks} checks on {len(docs)} current documents. {len(findings)} findings: {n['open']} open, {n['confirmed']} confirmed, {n['dismissed']} dismissed.")
    d.add_heading("Findings", 1)
    for f in findings:
        d.add_heading(f["subject"], 2)
        d.add_paragraph(f["message"])
        t = d.add_table(1, 2, style="Light Grid Accent 1")
        t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Source", "Value"
        for e in f["evidence"]:
            c = t.add_row().cells
            c[0].text, c[1].text = _where(e), _value(e)
        who = f" by {f['by']}" if f.get("by") else ""
        d.add_paragraph(f"Responsible: {f['owner']}. Status: {f['status']}{who}." + (f" Note: {f['note']}" if f.get("note") else ""))
    if not findings:
        d.add_paragraph("No differences found by these checks.")
    d.add_heading("Documents checked", 1)
    t = d.add_table(1, 4, style="Light Grid Accent 1")
    for c, h in zip(t.rows[0].cells, ("Number", "Title", "Rev", "Engineer")):
        c.text = h
    for x in docs.values():
        for c, v in zip(t.add_row().cells, (x["number"], x["title"], x["rev"], x["engineer"])):
            c.text = v
    d.add_paragraph()
    d.add_paragraph("The checks compare what the files say. They do not prove that the design is right. An engineer decides every finding.")
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()
