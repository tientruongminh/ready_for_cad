"""Drawings of the sample project. `fault` is True for the issue that carries the planted mistakes."""
import cadquery as cq

from .paper import Paper, project
from .plant import BEARING_Y, CENTRE, UB, Z

PROJECT = "CV-204 TRANSFER CONVEYOR, HEAD END (SAMPLE)"
NOTE = "SAMPLE DATA, NOT FOR CONSTRUCTION"


def block(number, title, rev, date, scale, checked):
    return dict(project=PROJECT, title=title, number=number, rev=rev, date=date, scale=scale, drawn="SAMPLE", checked=checked, status=NOTE[:11] + " ONLY")


def ga(parts, geo, rows, folder, fault=False):
    s = 1 / 30
    p = Paper(folder / "204-G-001.pdf", s)
    # inner parts of the reducer are invisible from outside, so only its large solids are projected
    seen = [x for item, _, _, _, x in parts if item != "21" and (item != "13" or x.val().Volume() > 4e5)]
    comp = cq.Compound.makeCompound([x.val() for x in seen])
    views = {"FRONT": ((0, -1, 0), (1, 0, 0), (78, 48)), "END": ((1, 0, 0), (0, 1, 0), (205, 48)), "PLAN": ((0, 0, 1), (1, 0, 0), (78, 247)), "ISO": ((1, -1, .75), (1, 1, 0), (196, 195))}
    for name, (n, xd, (ox, oy)) in views.items():
        k = s * .8 if name == "ISO" else s
        for line in project(comp, n, xd):
            p.line([(ox + a * k, oy + b * k) for a, b in line], "THIN")
    fx, fy = 78, 48
    X, Yz = lambda v: fx + v * s, lambda v: fy + v * s
    ey = lambda v: 205 + v * s
    p.line([(fx - 62, fy), (fx + 30, fy)], "THIN")
    p.line([(ey(-2650), fy), (ey(800), fy)], "THIN")
    p.dim((X(geo["x0"]), fy), (X(geo["x1"]), fy), fy - 10)
    p.dim((X(0), fy), (X(0), Yz(Z)), X(-1800), True)
    p.dim((ey(-BEARING_Y), fy), (ey(BEARING_Y), fy), fy - 10)
    p.dim((ey(geo["far"]), fy), (ey(-BEARING_Y), fy), fy - 10)
    for t, x, y in (("FRONT VIEW 1:30", 66, 28), ("END VIEW 1:30", 172, 28), ("PLAN 1:30", 66, 154), ("ISOMETRIC, NOT TO SCALE", 174, 154)):
        p.text(t, x, y, 2.5, "centre", bold=True)
    for n, tip, at in ((1, (X(-120), 247 - 440 * s), (X(420) + 17, 247 - 480 * s)), (7, (X(420), Yz(800)), (X(800), Yz(900))), (8, (X(530), Yz(10)), (X(850), Yz(260))), (6, (X(-1200), Yz(2150)), (X(-1150), Yz(1650))),
                       (10, (ey(-1500), Yz(1030)), (ey(-1500), Yz(600))), (12, (ey(-1700), Yz(1900)), (ey(-1700), Yz(1500))), (14, (ey(-1900), Yz(2500)), (ey(-2300), Yz(2900))), (13, (ey(-1115), Yz(2500)), (ey(-1000), Yz(3000))),
                       (18, (X(700), Yz(2600)), (X(900), Yz(3050))), (20, (X(-1400), Yz(2660)), (X(-1500), Yz(3000)))):
        p.balloon(n, tip, at)
    bom = [(str(i), str(q), d, m, f"{w:.1f}" if w else "-", f"{w * q:.1f}" if w else "-") for i, q, d, m, w in rows]
    y = p.table(240, 287, [9, 9, 78, 34, 20, 20], [("ITEM", "QTY", "DESCRIPTION", "MATERIAL", "UNIT KG", "TOTAL KG"), *bom], 5, 1.9)
    p.text("TOTAL OF FABRICATED ITEMS", 331, y - 4, 2, "right")
    p.text(f"{sum((w or 0) * q for _, q, _, _, w in rows):.1f} KG", 409, y - 4, 2, "right", bold=True)
    p.note(240, y - 12, ["ALL DIMENSIONS IN MILLIMETRES. DO NOT SCALE.", "LEVELS ARE ABOVE TOP OF CONCRETE.", "ALL STEELWORK SURFACE TREATMENT: SYSTEM B, 320 MICRON TOTAL DRY FILM." if fault else "SURFACE TREATMENT TO 204-SP-001 SECTION 6.",
                             "HOLD-DOWN BOLTS TO BE TENSIONED TO 204-S-001.", NOTE])
    p.title(block("204-G-001", "HEAD END GENERAL ARRANGEMENT", "C", "2026-10-12", "1:30", "M. TRAN"),
            [("C", "2026-10-12", "DRIVE BASE ADDED, TIE BEAMS ADDED", "M. TRAN"), ("B", "2026-08-03", "PLUMMER BLOCKS CHANGED TO 110 BORE", "M. TRAN")],
            )
    refs = [("REFERENCE DRAWING", "AT REV"), ("204-M-010", "B" if fault else "C"), ("204-M-011", "B"), ("204-S-001", "B")]
    p.table(240, 126, [38, 20], refs, 5, 1.9)
    p.save(folder / "204-G-001.dxf")


def shaft(f, folder, fault=False):
    s = 1 / 6
    p = Paper(folder / "204-M-010.pdf", s)
    x, y = 60, 215
    names = []
    total = sum(l for _, _, l in f["shaft"])
    p.line([(x - 8, y), (x + total * s + 8, y)], "CENTRE")
    u, below = x, y - 34
    for i, (role, d, l) in enumerate(f["shaft"]):
        v = u + l * s
        p.rect(u, y - d * s / 2, v - u, d * s)
        p.dim((u, y - d * s / 2), (v, y - d * s / 2), below)
        p.text("ABCDE"[i], (u + v) / 2, y - 1.2, 3, "centre", bold=True)
        wrong = fault and i == 2
        mid = (u + v) / 2
        px = u + 40 if i == 3 else mid
        at = [x - 14, mid - 5, mid + 9, u + 37, v + 14][i]
        p.dim((px, y - d * s / 2), (px, y + d * s / 2), at, True, "Ø", pdf_text="Ø115" if wrong else None, role=role)
        names.append(("ABCDE"[i], role.upper(), f"Ø{115 if wrong else d}", f"{l:g}", {"bearing seat, drive side": "h7", "bearing seat, free side": "h7", "hub seat": "m6", "drive end": "m6"}.get(role, "-"), "0.8" if "bearing" in role or "seal" in role else "1.6"))
        u = v
    p.dim((x, y - 10), (u, y - 10), below - 10)
    p.text("HEAD SHAFT 1:6", x + total * s / 2, y - 56, 3, "centre", bold=True)
    p.table(20, 132, [12, 62, 22, 22, 16, 24], [("STEP", "LOCATION", "DIA", "LENGTH", "FIT", "RA MICRON"), *names], 6, 2.2)
    mass = sum(3.14159265 * d * d / 4 * l for _, d, l in f["shaft"]) * 7.85e-6
    p.note(20, 84, ["MATERIAL: AS 1444-4140, QUENCHED AND TEMPERED.", f"FINISHED MASS {mass:.1f} KG.", "FILLET RADIUS 2.5 AT ALL SHOULDERS UNLESS NOTED.", "ULTRASONIC TEST TO 204-QA-001 BEFORE FINAL MACHINING.", "REMOVE ALL BURRS AND SHARP EDGES.", NOTE])
    p.title(block("204-M-010", "HEAD SHAFT DETAIL", "C", "2026-10-05", "1:6", "L. PHAM"), [("C", "2026-10-05", "BEARING SEATS Ø110 WAS Ø115", "L. PHAM"), ("B", "2026-07-20", "HUB SEAT LENGTH REVISED", "L. PHAM")])
    p.save(folder / "204-M-010.dxf")


def pulley(f, folder, fault=False):
    s = 1 / 6
    p = Paper(folder / "204-M-011.pdf", s)
    cx, cy, r, t, half = 120, 190, f["shell_od"] / 2, f["shell_t"], f["face"] / 2
    hub = f["shaft"][3][1] / 2
    P = lambda a, b: (cx + a * s, cy + b * s)
    R = lambda a0, b0, a1, b1: p.line([P(a0, b0), P(a1, b0), P(a1, b1), P(a0, b1)], "OUTLINE", True)
    p.line([P(-half - 60, 0), P(half + 60, 0)], "CENTRE")
    for e in (-1, 1):
        R(-half, e * (r - t), half, e * r)
        for q in (-1, 1):
            R(q * (half - 40), e * (hub + 40), q * (half - 40 - f["disc_t"]), e * (r - t))
            R(q * (half - 10), e * hub, q * (half - 90), e * (hub + 40))
    ex = 285
    for rad, lay in ((r, "OUTLINE"), (r - t, "THIN"), (hub + 40, "OUTLINE"), (hub, "OUTLINE")):
        p.circle(ex, cy, rad * s, lay)
    p.line([(ex - r * s - 6, cy), (ex + r * s + 6, cy)], "CENTRE")
    p.line([(ex, cy - r * s - 6), (ex, cy + r * s + 6)], "CENTRE")
    p.dim(P(-half, -r), P(half, -r), cy - r * s - 12, role="face")
    p.dim(P(-half, -r), P(-half, r), cx - half * s - 14, True, "Ø", role="shell od")
    p.dim((ex + 0, cy - hub * s), (ex + 0, cy + hub * s), ex + r * s + 14, True, "Ø", role="bore")
    p.text("SECTION ON CENTRE LINE 1:6", cx, cy - 66, 3, "centre", bold=True)
    p.text("END VIEW 1:6", ex, cy - 66, 3, "centre", bold=True)
    p.note(20, 100, [f"SHELL Ø{f['shell_od']} x {t} THK. FACE WIDTH {f['face']:g}.", f"END DISCS {f['disc_t']} THK, FULL PENETRATION WELD TO SHELL AND HUB.", "ALL WELDS CATEGORY SP TO AS/NZS 1554.1.", "STATIC BALANCE AFTER LAGGING.", "LAGGING: 12 THK DIAMOND GROOVE RUBBER, 60 SHORE A.", NOTE])
    rev = "A" if fault else "B"
    p.title(block("204-M-011", "HEAD PULLEY FABRICATION", rev, "2026-09-14", "1:6", "L. PHAM"), [("B", "2026-09-14", "LAGGING ADDED", "L. PHAM"), ("A", "2026-06-30", "FIRST ISSUE", "L. PHAM")])
    p.save(folder / "204-M-011.dxf")


def base(f, folder, fault=False, rev="B"):
    s = 1 / 3
    p = Paper(folder / "204-S-001.pdf", s)
    w, t = f["plate_w"], 25 if fault else f["plate_t"]
    x, y = 60, 160
    p.rect(x, y, w * s, w * s)
    for a in (45, w - 45):
        for b in (45, w - 45):
            p.circle(x + a * s, y + b * s, (f["bolt_d"] + 4) / 2 * s)
            p.line([(x + a * s - 6, y + b * s), (x + a * s + 6, y + b * s)], "CENTRE")
            p.line([(x + a * s, y + b * s - 6), (x + a * s, y + b * s + 6)], "CENTRE")
    c = w / 2
    for e in (-1, 1):
        p.rect(x + (c - 76.5) * s, y + (c + e * 74.3 - 4.7) * s, 153 * s, 9.4 * s)
    p.rect(x + (c - 3.3) * s, y + (c - 69.6) * s, 6.6 * s, 139.2 * s)
    p.dim((x, y), (x + w * s, y), y - 20)
    p.dim((x + 45 * s, y), (x + (w - 45) * s, y), y - 11)
    p.dim((x, y), (x, y + w * s), x - 12, True)
    p.text("PLAN ON BASE PLATE 1:3", x + c * s, y - 30, 3, "centre", bold=True)
    sx, sy = 210, 190
    p.rect(sx, sy, w * s, t * s)
    p.rect(sx + (c - 76.5) * s, sy + t * s, 153 * s, 60)
    for a in (45, w - 45):
        u = sx + a * s
        p.rect(u - f["bolt_d"] / 2 * s, sy - 45, f["bolt_d"] * s, 45 + (t + 50) * s)
        p.rect(u - 5.6, sy + t * s, 11.2, 6)
    p.rect(sx - 8, sy - 10, w * s + 16, 10, "THIN")
    p.line([(sx - 20, sy - 10), (sx + w * s + 20, sy - 10)], "THIN")
    p.dim((sx + w * s, sy), (sx + w * s, sy + t * s), sx + w * s + 18, True, role="base plate")
    p.text("GROUT 30", sx + w * s + 10, sy - 6, 2.2)
    p.text("ELEVATION 1:3", sx + c * s, y - 30, 3, "centre", bold=True)
    p.note(20, 105, [f"BASE PLATE {t} THK, GRADE AS/NZS 3678-250. 6 OFF.", f"HOLD-DOWN BOLTS M{f['bolt_d']} GRADE 8.8, 4 PER PLATE, HOLES Ø{f['bolt_d'] + 4}.", "EMBEDMENT 180 MIN INTO CONCRETE.", "NON-SHRINK GROUT, 30 NOMINAL, 50 MPa AT 28 DAYS.",
                     "SNUG TIGHTEN, THEN TENSION TO 145 kN AFTER GROUT REACHES 35 MPa.", "FILLET WELD 8 CONTINUOUS, COLUMN TO PLATE.", NOTE])
    history = [("B", "2026-09-28", "PLATE THICKNESS REVISED" if fault or rev == "C" else "GROUT NOTE REVISED", "D. NGO"), ("A", "2026-07-02", "FIRST ISSUE", "D. NGO")]
    if rev == "C":
        history.insert(0, ("C", "2026-10-12", "PLATE THICKNESS CORRECTED", "D. NGO"))
    p.title(block("204-S-001", "BASE PLATE AND HOLD-DOWN DETAIL", rev, history[0][1], "1:3", "D. NGO"), history)
    p.save(folder / "204-S-001.dxf")


def vendor(f, folder, page):
    """Supplier sheet for the plummer block. Issued as a scan: an image with no text in it."""
    s = 1 / 4
    tmp = page.with_suffix(".src.pdf")
    p = Paper(tmp, s)
    x, y, bore = 150, 150, f["shaft"][2][1]
    p.rect(x - 190 * s, y - CENTRE * s, 380 * s, 45 * s)
    p.circle(x, y, 110 * s)
    p.circle(x, y, bore / 2 * s)
    p.line([(x - 60, y), (x + 60, y)], "CENTRE")
    p.line([(x, y - 45), (x, y + 40)], "CENTRE")
    p.dim((x - 190 * s, y - CENTRE * s), (x + 190 * s, y - CENTRE * s), y - 52)
    p.dim((x - 190 * s, y - CENTRE * s), (x - 190 * s, y), x - 70, True)
    p.table(250, 215, [60, 40], [("PARAMETER", "VALUE"), ("BLOCK TYPE", "PB-110 SPLIT"), ("SHAFT BORE", f"{bore} mm"), ("CENTRE HEIGHT", f"{CENTRE} mm"), ("BASE LENGTH", "380 mm"), ("BOLT SIZE", "2 x M24"), ("DYNAMIC RATING", "610 kN"), ("BLOCK MASS", "39 kg"), ("GREASE FILL", "0.9 kg")], 8, 3.2)
    p.note(30, 80, ["REGREASE EVERY 2000 RUNNING HOURS, 60 g EACH SIDE.", "MAXIMUM MISALIGNMENT 0.5 DEGREE."])
    p.title(dict(project="VENDOR DATA (SAMPLE)", title="SPLIT PLUMMER BLOCK PB-110", number="204-V-003", rev="2", date="2026-07-15", scale="1:4", drawn="VENDOR", checked="VENDOR", status="SAMPLE ONLY"), [("2", "2026-07-15", "GREASE FILL REVISED", "VENDOR")])
    p.save(tmp.with_suffix(".dxf"))
    import io
    import random

    import pymupdf
    from PIL import Image, ImageFilter
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    px = pymupdf.open(tmp)[0].get_pixmap(dpi=200, colorspace="gray")
    im = Image.frombytes("L", (px.width, px.height), px.samples).rotate(.5, fillcolor=255, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(.7))
    rnd = random.Random(4)
    dots = im.load()
    for _ in range(2500):
        dots[rnd.randrange(im.width), rnd.randrange(im.height)] = rnd.randrange(60, 200)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=62)
    c = canvas.Canvas(str(page), pagesize=(1190.55, 841.89))
    c.drawImage(ImageReader(io.BytesIO(buf.getvalue())), 0, 0, 1190.55, 841.89)
    c.save()
    tmp.unlink()
    tmp.with_suffix(".dxf").unlink()
