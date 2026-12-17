"""Written documents of the sample project: criteria, datasheet, specification, test plan and manual."""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .paper import fonts

INK = colors.HexColor("#1b2430")


def write(path, number, title, rev, date, project, body):
    """`body` is a list: "# heading", plain paragraph, list of rows (a table) or None (new page)."""
    fonts()
    text = ParagraphStyle("t", fontName="Desk", fontSize=9.5, leading=14, textColor=INK, spaceAfter=6)
    head = ParagraphStyle("h", parent=text, fontName="Desk-Bold", fontSize=12, leading=16, spaceBefore=8, spaceAfter=5)
    cell = ParagraphStyle("c", parent=text, fontSize=8.5, leading=11, spaceAfter=0)
    flow = []
    for b in body:
        if b is None:
            flow.append(PageBreak())
        elif isinstance(b, list):
            t = Table([[Paragraph(str(c), cell) for c in row] for row in b], colWidths=[w * mm for w in {4: (12, 58, 76, 28), 3: (50, 70, 54)}.get(len(b[0]), (87, 87))])
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#8a96a3")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6eaee")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            flow += [t, Spacer(1, 8)]
        else:
            flow.append(Paragraph(b.removeprefix("# "), head if b.startswith("# ") else text))

    def frame(c, d):
        c.setFillColor(INK)
        c.setFont("Desk-Bold", 13)
        c.drawString(18 * mm, 279 * mm, title)
        c.setFont("Desk", 8.5)
        c.drawString(18 * mm, 273.5 * mm, project)
        c.drawRightString(192 * mm, 279 * mm, f"Document No: {number}")
        c.drawRightString(192 * mm, 273.5 * mm, f"Revision: {rev}    Date: {date}")
        c.setLineWidth(.6)
        c.line(18 * mm, 270 * mm, 192 * mm, 270 * mm)
        c.drawString(18 * mm, 10 * mm, "SAMPLE DATA, NOT FOR CONSTRUCTION")
        c.drawRightString(192 * mm, 10 * mm, f"Page {d.page}")

    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=33 * mm, bottomMargin=18 * mm, title=title, author="Sample").build(flow, onFirstPage=frame, onLaterPages=frame)


def criteria(path, rev):
    new = rev == "2"
    write(path, "204-SP-001", "Mechanical Design Criteria", rev, "2026-09-02" if new else "2026-05-18", "CV-204 Transfer Conveyor (sample)", [
        "# 1 Scope", "This document sets the mechanical design criteria for the head end of transfer conveyor CV-204. It covers the head pulley, head shaft, bearings, drive and head chute. The tail end, take-up and belt cleaners are covered by other documents.",
        "# 2 Operating data", [["Parameter", "Value", "Remark"], ["Material", "Crushed iron ore, minus 50 mm", "Bulk density 2.2 t/m3"], ["Design capacity", "650 t/h" if new else "560 t/h", "Peak, wet basis"],
                              ["Belt width", "800 mm", ""], ["Belt speed", "3.2 m/s" if new else "2.8 m/s", "Nominal, bare shell diameter"], ["Operation", "24 hours per day", "7800 hours per year"], ["Ambient temperature", "0 to 50 degrees Celsius", "Outdoor, dusty"]],
        "# 3 Revision note", "Revision 2 raises design capacity from 560 t/h to 650 t/h and belt speed from 2.8 m/s to 3.2 m/s." if new else "First issue.",
        None, "# 4 Head shaft and bearings", "The head shaft shall be designed for a service life of 20 years. Shaft deflection at the hubs shall not exceed 0.08 degrees at peak load.",
        "Bearings shall have a calculated L10 life of not less than 60 000 hours at peak load." if new else "Bearings shall have a calculated L10 life of not less than 40 000 hours at peak load.",
        "The drive side bearing is fixed. The free side bearing shall allow 4 mm of axial movement for thermal growth.",
        "# 5 Drive", "The drive shall be a foot mounted motor and gear reducer on a common base. The reducer shall be rated for the absorbed power at peak load and a design life of 40 000 hours. The reducer shall be fitted with a breather with a desiccant cartridge.",
        "A holdback is required because the conveyor is inclined. The holdback shall be rated for at least 150 percent of the full load motor torque.",
        None, "# 6 Guards and access", "All couplings and rotating shafts shall be guarded. Guards shall be painted safety yellow and be removable only with a tool. Clear access of 900 mm shall be kept on the drive side.",
        "# 7 Head chute", "Chute plates shall be 10 mm thick and lined with 12 mm bolted wear liners in impact areas. The inspection door shall be at least 450 mm by 450 mm."])


def datasheet(path, record):
    r = json.loads(Path(record).read_text())
    out = r["shaft"]["steps"][-1]["d"]
    size = r["case"]["size"]
    write(path, "204-D-001", "Gear Reducer Datasheet", "B", "2026-09-20", "CV-204 Transfer Conveyor (sample)", [
        "# 1 Rating", [["Parameter", "Value"], ["Rated output power", f"{r['brief']['p_out_kw']:g} kW"], ["Input speed", "735 rpm"], ["Ratio", "6 to 1, single stage spur"], ["Output speed", "122.5 rpm"], ["Design life", "40 000 hours"], ["Centre distance", f"{r['case']['aw']:g} mm"]],
        "# 2 Dimensions", [["Parameter", "Value"], ["Overall length", f"{size['length']:g} mm"], ["Overall width", f"{size['width']:g} mm"], ["Overall height", f"{size['height']:g} mm"], ["Shaft centre height above feet", f"{r['case']['height']:g} mm"], ["Output shaft end", f"{out:g} mm diameter"]],
        None, "# 3 Lubrication", "Oil grade ISO VG 220 mineral gear oil. First oil change after 500 running hours, then every 4000 running hours or 12 months, whichever comes first.",
        "# 4 Items not supplied", "The holdback is not included in the reducer supply. The purchaser shall supply it separately."])


def all_papers(folder, reducer):
    f = Path(folder)
    criteria(f / "204-SP-001_rev1.pdf", "1")
    criteria(f / "204-SP-001.pdf", "2")
    datasheet(f / "204-D-001.pdf", Path(reducer) / "record.json")
    write(f / "204-SP-002.pdf", "204-SP-002", "Structural Steel and Surface Treatment Specification", "0", "2026-06-11", "CV-204 Transfer Conveyor (sample)", [
        "# 1 Materials", "Plate shall be AS/NZS 3678 grade 250. Hot rolled sections shall be AS/NZS 3679.1 grade 300. Mill certificates shall be supplied for all primary members.",
        "# 2 Welding", "Welding shall comply with AS/NZS 1554.1. Structural welds shall be category SP. Visual inspection shall cover 100 percent of welds. Magnetic particle inspection shall cover 10 percent of fillet welds.",
        None, "# 3 Surface treatment", "All structural steelwork shall be abrasive blasted to Sa 2.5 and coated as follows.",
        [["Coat", "Product type", "Dry film thickness"], ["Primer", "Zinc rich epoxy", "75 micron"], ["Intermediate", "High build epoxy", "125 micron"], ["Finish", "Polyurethane", "50 micron"], ["Total", "", "250 micron"]],
        "Finish colour is N35 light grey for structure and Y14 safety yellow for guards and handrails.",
        "# 4 Tolerances", "Column base levels shall be within 3 mm of the stated level. Columns shall be plumb within 1 in 500."])
    write(f / "204-QA-001.pdf", "204-QA-001", "Inspection and Test Plan", "1", "2026-08-25", "CV-204 Transfer Conveyor (sample)", [
        "# 1 Inspection points", [["No", "Activity", "Acceptance", "Point"], ["1", "Head shaft ultrasonic test", "No indication above 3 mm flat bottom hole", "Hold"], ["2", "Pulley static balance", "Grade G40", "Witness"], ["3", "Bearing seat diameter and finish", "h7 and Ra 0.8 micron", "Hold"],
                                  ["4", "Trial assembly of drive base", "Coupling alignment within 0.05 mm", "Witness"], ["5", "Coating thickness", "To 204-SP-002", "Review"]],
        "A hold point shall not be passed without written release by the client representative.",
        None, "# 2 No-load run", "The assembled drive shall run for 4 hours without load. Bearing temperature shall not rise more than 40 degrees Celsius above ambient. Vibration velocity shall not exceed 4.5 mm/s RMS.",
        "# 3 Records", "Test records shall be kept for 10 years."])
    write(f / "204-MN-001.pdf", "204-MN-001", "Maintenance Manual, Head End", "0", "2026-10-20", "CV-204 Transfer Conveyor (sample)", [
        "# 1 Safety", "Isolate and lock out the drive before removing any guard. Release belt tension before working on the head pulley.",
        "# 2 Routine tasks", [["Task", "Interval"], ["Check bearing temperature", "Weekly"], ["Regrease plummer blocks, 60 g each side", "Every 1500 running hours"], ["Check coupling alignment", "Every 6 months"], ["Check base bolts", "After 100 running hours, then yearly"]],
        None, "# 3 Replacing the head pulley", "Lift the pulley and shaft as one assembly. The lift mass of pulley, shaft and plummer blocks is approximately 430 kg. Use two slings rated for at least 1 tonne each.",
        "# 4 Spare parts", "Keep one plummer block, one set of seals and one coupling element set in store."])


def other_project(folder):
    write(Path(folder) / "310-SP-001.pdf", "310-SP-001", "Mechanical Design Criteria", "0", "2026-07-30", "SC-310 Screening Station (sample)", [
        "# 1 Operating data", [["Parameter", "Value"], ["Screen type", "Double deck inclined, 1800 mm by 4800 mm"], ["Design capacity", "420 t/h"], ["Feed conveyor belt speed", "1.9 m/s"], ["Operating frequency", "15.5 Hz"]],
        "# 2 Vibration isolation", "The screen shall be carried on steel coil springs. Dynamic load on each support shall not exceed 6.5 kN. Structure natural frequency shall be at least 2.5 times the operating frequency."])
