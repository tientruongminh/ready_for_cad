"""Jaw crusher sheets from the record: eccentric shaft, flywheel and sheave, kinematics, general arrangement."""
from math import atan2, cos, degrees, hypot, pi, sin

from ezdxf.enums import MTextLineAlignment
from ..sheet import AXIS, DIM, HATCH, HIDDEN, PART, THIN, X0, Y0, Al, Sheet, fnum, new_doc
from . import kin
from . import tables as t

MACHINE = "Single-toggle jaw crusher"
A1, A2 = (841, 594), (594, 420)
SCALES = [0.5, 0.25, 0.2, 0.125, 0.1, 0.05, 0.04, 0.025, 0.02, 0.0125, 0.01]
SHEETS = {"shaft": "Eccentric shaft", "wheel": "Flywheel and sheave", "kinematics": "Kinematics", "arrangement": "General arrangement"}


def fit_scale(need_w, need_h, room_w, room_h):
    for s in SCALES:
        if need_w * s <= room_w and need_h * s <= room_h:
            return s
    raise ValueError("the drawing does not fit at 1:100")


class S2(Sheet):
    def dim(self, p1, p2, base, angle, text="<>", dev=None):
        d = self.m.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle="ISO", text=text,
                                  override={"dimgap": 1.5} if dev else None, dxfattribs={"layer": DIM})
        if dev:
            d.set_tolerance(dev[0], -dev[1], hfactor=0.6, align=MTextLineAlignment.MIDDLE, dec=3)
        d.render()

    def adim(self, p1, p2, dist, text="<>"):
        d = self.m.add_aligned_dim(p1=p1, p2=p2, distance=dist, dimstyle="ISO", text=text, dxfattribs={"layer": DIM})
        d.render()

    def poly(self, pts, layer=PART, close=True):
        self.m.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})

    def circle(self, c, r, layer=PART):
        self.m.add_circle(c, r, dxfattribs={"layer": layer})

    def cross(self, c, r):
        self.line((c[0] - r, c[1]), (c[0] + r, c[1]), AXIS)
        self.line((c[0], c[1] - r), (c[0], c[1] + r), AXIS)

    def rect(self, x0, y0, x1, y1, layer=PART, hatch=None):
        self.shape([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, hatch)

    def head(self, txt, at):
        with self.part("sheet"):
            self.text(txt, at, 5, Al.BOTTOM_CENTER)

    def notes(self, x, y, lines):
        self.text("TECHNICAL REQUIREMENTS", (x, y), 5)
        for i, n in enumerate(lines):
            self.text(n, (x, y - 8 - i * 6), 3)


# 1. eccentric shaft --------------------------------------------------------------------------
def shaft(rec, path):
    g = rec["geo"]
    steps, key = g["shaft"], g["key"]
    end = steps[-1]["y1"]
    big = max(s["d"] / 2 + s["off"] for s in steps)
    # the end view and its heading sit at the right of the sheet: the side view stops short of them
    s = fit_scale(2 * end + 60, 4 * big + 200, A2[0] - 70 - 190, A2[1] - 120)
    doc = new_doc(s, A2)
    S = S2(doc, s, rec)
    ox = X0 + 25 - (-end) * s
    oy = A2[1] - 5 - 110 - big * s
    P = lambda y, z: (ox + y * s, oy + z * s)
    # the whole shaft, mirrored about y = 0; the eccentric is turned into the plane of the drawing
    full = [dict(x, y0=-x["y1"], y1=x["y1"]) if x["role"] == "ecc" else x for x in steps]
    full = [x for x in full[::-1] if x["role"] != "ecc"]
    full = [dict(x, y0=-x["y1"], y1=-x["y0"]) for x in full] + [dict(steps[0], y0=-steps[0]["y1"])] + steps[1:]
    top = [(x["y0"], x["y1"], x["off"] + x["d"] / 2) for x in full]
    low = [(x["y0"], x["y1"], x["off"] - x["d"] / 2) for x in full]
    out = []
    for y0, y1, z in top:
        out += [P(y0, z), P(y1, z)]
    for y0, y1, z in low[::-1]:
        out += [P(y1, z), P(y0, z)]
    with S.part("ecc_shaft"):
        S.poly(out)
        for a, b in zip(full, full[1:]):
            y = a["y1"]
            S.line(P(y, max(a["off"] + a["d"] / 2, b["off"] + b["d"] / 2)), P(y, min(a["off"] - a["d"] / 2, b["off"] - b["d"] / 2)), PART)
        S.line(P(-end - 8, 0), P(end + 8, 0), AXIS)
        e = steps[0]["off"]
        S.line(P(-steps[0]["y1"] - 8, e), P(steps[0]["y1"] + 8, e), AXIS)
    with S.part("keys"):
        for sg in (-1, 1):
            yk = sg * (steps[-1]["y0"] + steps[-1]["y1"]) / 2
            a, b = P(yk - key["l"] / 2, -key["b"] / 2), P(yk + key["l"] / 2, key["b"] / 2)
            r = key["b"] / 2 * s
            S.m.add_lwpolyline([(a[0] + r, a[1], 0, 0, 0), (b[0] - r, a[1], 0, 0, 1), (b[0] - r, b[1], 0, 0, 0), (a[0] + r, b[1], 0, 0, 1)],
                               format="xyseb", close=True, dxfattribs={"layer": PART})
    # dimensions: diameters with fits, step lengths along the +y half, overall length
    base_up = oy + big * s + 12
    with S.part("ecc_shaft"):
        for i, x in enumerate(steps):
            yc = (x["y0"] + x["y1"]) / 2 if x["role"] != "ecc" else -steps[0]["y1"] * 0.55
            if x["role"] == "seat":
                yc = x["y1"] - 8
            S.dim(P(yc, x["off"] - x["d"] / 2), P(yc, x["off"] + x["d"] / 2), P(yc, 0), 90, "%%c<>" + x["fit"], x["dev"])
        lo = oy - big * s - 14
        S.dim(P(-steps[0]["y1"], 0), P(steps[0]["y1"], 0), (0, lo), 0)
        for x in steps[1:]:
            S.dim(P(x["y0"], 0), P(x["y1"], 0), (0, lo - (12 if x["role"] in ("main", "seat") else 0)), 0)
        S.dim(P(-end, 0), P(end, 0), (0, lo - 26), 0)
    with S.part("keys"):
        yk = (steps[-1]["y0"] + steps[-1]["y1"]) / 2
        S.dim(P(yk - key["l"] / 2, key["b"] / 2), P(yk + key["l"] / 2, key["b"] / 2), (0, base_up), 0)
        S.dim(P(-yk + key["l"] / 2 + 4, -key["b"] / 2), P(-yk + key["l"] / 2 + 4, key["b"] / 2), P(-yk - key["l"] / 2 - 14, 0), 90)
    # end view from the sheave side: main journal, eccentric and seat with both keyways
    c = (S.right - 110, Y0 + 75 + big * s)
    E = (c[0] + steps[0]["off"] * s, c[1])
    with S.part("ecc_shaft"):
        S.head("END VIEW (FROM THE SHEAVE SIDE)", (c[0], c[1] + big * s + 12))
        S.circle(E, steps[0]["d"] / 2 * s)
        S.circle(c, steps[2]["d"] / 2 * s, HIDDEN)
        S.cross(c, steps[0]["d"] / 2 * s + 6)
        S.cross(E, 6)
        S.dim(c, E, (c[0], c[1] - steps[0]["d"] / 2 * s - 10), 0)
    with S.part("keys"):
        rs, b, t1 = steps[-1]["d"] / 2 * s, key["b"] / 2 * s, key["t1"] * s
        y = (rs * rs - b * b) ** 0.5
        pts = [(c[0] + b, c[1] + y), (c[0] + b, c[1] + rs - t1), (c[0] - b, c[1] + rs - t1), (c[0] - b, c[1] + y)]
        S.m.add_lwpolyline([(*pts[3], 0, 0, 0), (*pts[0], 0, 0, 0)], dxfattribs={"layer": PART})
        S.poly(pts, PART, False)
        S.poly([(c[0] + b, c[1] - y), (c[0] + b, c[1] - rs + t1), (c[0] - b, c[1] - rs + t1), (c[0] - b, c[1] - y)], PART, False)
        S.m.add_arc(c, rs, degrees(atan2(y, b)), 180 - degrees(atan2(y, b)), dxfattribs={"layer": PART})
        S.m.add_arc(c, rs, 180 + degrees(atan2(y, b)), 360 - degrees(atan2(y, b)), dxfattribs={"layer": PART})
        S.dim((c[0] + b, c[1] + rs - t1), (c[0] + b, c[1] + rs), (c[0] + rs + 10, c[1]), 90)
    with S.part("sheet"):
        m = t.MATERIAL["shaft"]
        S.notes(X0 + 8, Y0 + 92, (
            f"1. Material: {m['name']}; ultrasonic test of the forging before machining.",
            "2. Untoleranced dimensions: ±IT14/2. Journals Ra 0.8, other surfaces Ra 3.2.",
            "3. Fillet radius at every shoulder R5 minimum, polished; no tool marks.",
            "4. Eccentric and main journals concentric to within 0.03 mm of their own axes.",
            "5. Two keyways 180° apart on each wheel seat."))
        S.title("ECCENTRIC SHAFT", m["name"].split(",")[0], rec["values"]["m_shaft"]["value"], 1, MACHINE)
    doc.saveas(path)
    return doc


# 2. flywheel and sheave ----------------------------------------------------------------------
def _section(w):
    """Upper half profile of the sheave in (axial, radius), grooves cut; the flywheel is the same without grooves."""
    R, tr, rim, web, hub, hr, bore = w["D"] / 2 + 6, w["tr"], w["rim"], w["web"], w["hub"], w["hub_r"], w["bore"] / 2
    return [(-hub / 2, bore), (-hub / 2, hr), (-web / 2, hr), (-web / 2, R - tr), (-rim / 2, R - tr), (-rim / 2, R),
            (rim / 2, R), (rim / 2, R - tr), (web / 2, R - tr), (web / 2, hr), (hub / 2, hr), (hub / 2, bore)]


def _grooves(w):
    p = t.GROOVE["pitch"]
    return [-(w["grooves"] - 1) * p / 2 + k * p for k in range(w["grooves"])]


def wheel(rec, path):
    w, key = rec["geo"]["wheel"], rec["geo"]["key"]
    R = w["D"] / 2 + 6
    # height: the views sit 48 mm under the top edge, their lowest dimensions 26 mm under the wheel, above the notes block (Y0 + 98)
    s = fit_scale(2 * R + max(w["rim"], w["hub"]) + 300, 2 * R, A2[0] - 120, A2[1] - 5 - 48 - 26 - (Y0 + 98))
    doc = new_doc(s, A2)
    S = S2(doc, s, rec)
    cy = S.top - 48 - R * s
    # section A-A of the sheave: both halves, grooves, keyways in the bore
    sx = X0 + 55 + max(w["rim"], w["hub"]) / 2 * s
    P = lambda a, r: (sx + a * s, cy + r * s)
    gd, gw = t.GROOVE["depth"], t.GROOVE["width"]
    kd = key["h"] + 0.5 - key["t1"]
    with S.part("sheave"):
        S.head("SECTION A-A, SHEAVE", (sx, cy + R * s + 24))
        for sg in (1, -1):
            pr = _section(w)
            top = []
            for a, r in pr:
                top.append((a, r))
            # grooves notched into the rim top
            rim = [p for p in top if abs(p[1] - R) < 1e-9]
            i = top.index(rim[0])
            notch = []
            for g in _grooves(w):
                notch += [(g - gw / 2, R), (g - gw / 2, R - gd), (g + gw / 2, R - gd), (g + gw / 2, R)]
            top = top[:i + 1] + notch + top[i + 1:]
            top[0] = (top[0][0], w["bore"] / 2 + kd)
            top[-1] = (top[-1][0], w["bore"] / 2 + kd)
            pts = [P(a, sg * r) for a, r in top]
            S.shape(pts, PART, (45 if sg > 0 else 45, 0.9))
        S.line(P(-w["hub"] / 2 - 8, 0), P(w["hub"] / 2 + 8, 0), AXIS)
        for g in _grooves(w):
            S.line(P(g, R + 4), P(g, R - gd - 4), AXIS)
    with S.part("sheave"):
        g0, g1 = _grooves(w)[-2:]
        S.dim(P(g0, R), P(g1, R), (0, cy + R * s + 18), 0)
        S.dim(P(-w["rim"] / 2, -R), P(w["rim"] / 2, -R), (0, cy - R * s - 10), 0)
    with S.part("flywheel"):
        S.dim(P(-w["hub"] / 2, -w["hub_r"]), P(w["hub"] / 2, -w["hub_r"]), (0, cy - R * s - 22), 0)
        S.dim(P(-w["web"] / 2, R - w["tr"] - 20), P(w["web"] / 2, R - w["tr"] - 20), (0, cy + (R - w["tr"] - 20) * s), 0)
        x = sx - max(w["rim"], w["hub"]) / 2 * s
        S.dim(P(-w["rim"] / 2, -R), P(-w["rim"] / 2, R), (x - 30, cy), 90, "%%c<>")
        S.dim(P(-w["rim"] / 2, -(R - w["tr"])), P(-w["rim"] / 2, R - w["tr"]), (x - 18, cy), 90, "%%c<>")
        S.dim(P(-w["hub"] / 2, -w["hub_r"]), P(-w["hub"] / 2, w["hub_r"]), (x - 6, cy), 90, "%%c<>")
        S.dim(P(w["hub"] / 2, -w["bore"] / 2), P(w["hub"] / 2, w["bore"] / 2), (sx + max(w["rim"], w["hub"]) / 2 * s + 16, cy), 90, "%%c<>H7", w["bore_dev"])
    # front view of the flywheel: rim, web holes, hub, bore with two keyways
    fx = S.right - 30 - R * s
    F = lambda a, r: (fx + a * s, cy + r * s)
    n, hd, rc = w["holes"]
    with S.part("flywheel"):
        S.head("FLYWHEEL", (fx, cy + R * s + 8))
        S.circle((fx, cy), R * s)
        S.circle((fx, cy), (R - w["tr"]) * s)
        S.circle((fx, cy), w["hub_r"] * s)
        S.circle((fx, cy), w["bore"] / 2 * s)
        S.circle((fx, cy), rc * s, AXIS)
        S.cross((fx, cy), (R + 8) * s)
        for k in range(n):
            a = 2 * pi * (k + .5) / n
            S.circle(F(rc * cos(a), rc * sin(a)), hd / 2 * s)
        S.dim(F(-rc, 0), F(rc, 0), (0, cy - rc * s - 14), 0, "%%c<>")
        a = 2 * pi * 0.5 / n
        c = F(rc * cos(a), rc * sin(a))
        S.dim((c[0] - hd / 2 * s, c[1]), (c[0] + hd / 2 * s, c[1]), (0, c[1] + hd / 2 * s + 8), 0, "%%c<>")
    with S.part("sheet"):
        m = t.MATERIAL["flywheel"]
        v = rec["values"]
        S.notes(X0 + 8, Y0 + 92, (
            f"1. Material: {m['name']}. Flywheel {fnum(v['m_flywheel']['value'], 1)} kg, sheave {fnum(v['m_sheave']['value'], 1)} kg.",
            f"2. Sheave: {w['grooves']} SPC grooves, pitch diameter {w['D']} mm (ISO 4183); grooves shown square, form to the standard.",
            "3. Balance each wheel to G 6.3 (ISO 21940-11) after machining.",
            f"4. Bore H7 with two keyways {key['b']} wide at 180°, to suit the shaft seat.",
            "5. Untoleranced dimensions: ±IT15/2 cast, ±IT14/2 machined."))
        S.title("FLYWHEEL", m["name"].split(",")[0], v["m_flywheel"]["value"], 2, MACHINE)
    doc.saveas(path)
    return doc


# 3. kinematics -------------------------------------------------------------------------------
def poses(rec):
    k = rec["kin"]
    L = kin.linkage(k["O"], k["e"], k["B"], k["lt"], k["E0"], k["T0"])
    sw = kin.sweep(L, k["face"][0], k["face"][1])
    lo = min(sw, key=lambda q: q["gap"])
    hi = max(sw, key=lambda q: q["gap"])
    return L, sw, lo, hi


def kinematics(rec, path):
    g, k = rec["geo"], rec["kin"]
    L, sw, lo, hi = poses(rec)
    H = rec["values"]["height"]["value"]
    pts = g["fixed"] + g["pitman"] + [k["B"]]
    xs = [p[0] for p in pts] + [k["O"][0] + k["e"] + 60]
    zs = [min(p[1] for p in pts) - 70, max(p[1] for p in pts) + k["e"] + 20]
    s = fit_scale(max(xs) - min(xs) + 120, zs[1] - zs[0] + 60, 300, A2[1] - 70)
    doc = new_doc(s, A2)
    S = S2(doc, s, rec)
    ox = X0 + 45 - min(xs) * s
    oy = S.top - 18 - zs[1] * s
    P = lambda p: (ox + p[0] * s, oy + p[1] * s)
    with S.part("fixed_jaw"):
        S.shape([P(p) for p in g["fixed"]], PART, (45, 0.8))
    with S.part("swing_jaw"):
        for q, layer in ((lo, PART), (hi, HIDDEN)):
            S.poly([P(kin.move(L, p, q["E"], q["phi"])) for p in g["swing"]], layer)
    with S.part("pitman"):
        for q, layer in ((lo, PART), (hi, HIDDEN)):
            S.line(P(q["E"]), P(q["T"]), AXIS)
            S.poly([P(kin.move(L, p, q["E"], q["phi"])) for p in g["pitman"]], layer)
            for c in (q["E"], q["T"]):
                S.circle(P(c), 1.6, layer)
    with S.part("toggle"):
        for q, layer in ((lo, PART), (hi, HIDDEN)):
            S.line(P(q["T"]), P(k["B"]), layer)
        S.circle(P(k["B"]), 1.6)
    with S.part("ecc_shaft"):
        S.circle(P(k["O"]), k["e"] * s, THIN)
        S.cross(P(k["O"]), k["e"] * s + 6)
        S.line(P(k["O"]), P(lo["E"]), PART)
    with S.part("frame"):
        for c in (k["O"], k["B"]):
            x, y = P(c)
            S.poly([(x, y), (x - 4, y - 7), (x + 4, y - 7)], THIN)
            for i in range(5):
                S.line((x - 5 + 2.5 * i, y - 7), (x - 7 + 2.5 * i, y - 10))
    # paths of the bottom and top of the swing face over one turn
    with S.part("swing_jaw"):
        for p in k["face"]:
            S.poly([P(kin.move(L, p, q["E"], q["phi"])) for q in sw[::3]], THIN)
    # dimensions
    f0lo = kin.move(L, k["face"][0], lo["E"], lo["phi"])
    f0hi = kin.move(L, k["face"][0], hi["E"], hi["phi"])
    with S.part("swing_jaw"):
        S.dim(P((0, 0)), P(f0lo), (0, oy - 14), 0)
        S.dim(P((0, 0)), P(f0hi), (0, oy - 26), 0)
    with S.part("fixed_jaw"):
        x = ox + min(p[0] for p in g["fixed"]) * s - 10
        S.dim(P((0, 0)), P((0, H)), (x, oy), 90)
    with S.part("pitman"):
        S.adim(P(lo["E"]), P(lo["T"]), 14)
    with S.part("toggle"):
        S.adim(P(lo["T"]), P(k["B"]), -12)
    # gap over one turn of the shaft
    cx, cw, ch = S.right - 205, 185, 70
    chart(S, cx, S.top - 30 - ch, cw, ch, sw, "gap", "Discharge gap (mm) over one turn")
    chart(S, cx, S.top - 60 - 2 * ch, cw, ch, sw, "top", "Feed opening (mm) over one turn")
    with S.part("sheet"):
        v = rec["values"]
        S.notes(cx - 10, Y0 + 100, (
            f"1. Four-bar: crank e = {fnum(k['e'], 2)} mm, pitman, toggle {k['lt']} mm.",
            f"2. Shaft {fnum(k['n'], 1)} rpm; closed pose solid, open pose dashed.",
            f"3. Throw at discharge {fnum(hi['gap'] - lo['gap'], 2)} mm, at the feed {v['throw_top']['value']} mm.",
            f"4. Largest nip angle over the cycle {v['nip']['value']}°.",
            "5. Thin closed curves: paths of the face ends."))
        S.title("KINEMATICS", "Linkage layout", None, 3, MACHINE)
    doc.saveas(path)
    return doc


def chart(S, x, y, w, h, sw, key, name):
    v = [q[key] for q in sw]
    lo, hi = min(v), max(v)
    pad = (hi - lo) * 0.15 or 1
    lo, hi = lo - pad, hi + pad
    Y = lambda q: y + (q - lo) / (hi - lo) * h
    with S.part("swing_jaw" if key == "gap" else "sheet"):
        S.rect(x, y, x + w, y + h, THIN)
        S.text(name, (x, y + h + 3), 3.5)
        for a in range(0, 361, 90):
            S.line((x + a / 360 * w, y), (x + a / 360 * w, y - 1.5))
            S.text(f"{a}°", (x + a / 360 * w, y - 3), 2.5, Al.TOP_CENTER)
        for q in (min(v), max(v)):
            S.line((x, Y(q)), (x + w, Y(q)), HIDDEN)
            S.text(fnum(q, 1), (x + w + 2, Y(q)), 2.5, Al.MIDDLE_LEFT)
        S.poly([(x + degrees(q["th"]) / 360 * w, Y(q[key])) for q in sw], PART, False)


# 4. general arrangement ----------------------------------------------------------------------
def arrangement(rec, path):
    g, k = rec["geo"], rec["kin"]
    size, x0, zg = g["size"], g["x0"], g["zg"]
    L, W, Hh = size["length"], size["width"], size["height"]
    bom_h = (len(rec["bom"]) + 1) * 7
    s = fit_scale(L + W + 700, Hh + W + 900, A1[0] - 30 - 190, A1[1] - 10)
    doc = new_doc(s, A1)
    S = S2(doc, s, rec)
    ox = X0 + 30 - x0 * s
    oy = S.top - 28 - (zg + Hh) * s
    P = lambda x, z: (ox + x * s, oy + z * s)
    Pp = lambda p: P(*p)
    O, E0, B = k["O"], k["E0"], k["B"]
    m, w, pl = g["motor"], g["wheel"], g["pulley"]
    M = (m["x"], m["z"])
    R = w["D"] / 2 + 6
    S.head("SECTION AT THE CENTRE PLANE", P(x0 + L / 2, zg + Hh + 4))
    with S.part("frame"):
        S.poly([Pp(p) for p in g["side"]], THIN)
        S.circle(Pp(O), g["side_bore"][1] * s, THIN)
        for wall in (g["front_wall"], g["rear_wall"]):
            a, b, c, d = wall
            S.rect(*P(a, c), *P(b, d), PART, (45, 1.2))
        a, b, c, d = g["side_notch"]
        S.rect(*P(a, c), *P(b, d), THIN)
    with S.part("cheeks"):
        for c in g["cheeks"]:
            S.poly([Pp(p) for p in c], THIN)
    with S.part("fixed_jaw"):
        S.shape([Pp(p) for p in g["fixed"]], PART, (135, 0.8))
    with S.part("swing_jaw"):
        S.shape([Pp(p) for p in g["swing"]], PART, (135, 0.8))
    with S.part("pitman"):
        S.shape([Pp(p) for p in g["pitman"]], PART, (45, 1.6))
    with S.part("brg_pitman"):
        b = t.BEARING[rec["values"]["bearing_pitman"]["value"]]
        S.circle(Pp(E0), b[1] / 2 * s)
        S.circle(Pp(E0), b[0] / 2 * s)
    with S.part("ecc_shaft"):
        S.cross(Pp(E0), 8)
        S.cross(Pp(O), (R + 10) * s)
    with S.part("housings"):
        S.circle(Pp(O), g["housing"]["r"] * s, THIN)
    with S.part("flywheel"):
        for r in (R, R - w["tr"], w["hub_r"]):
            S.circle(Pp(O), r * s, THIN)
    with S.part("toggle"):
        S.shape([Pp(p) for p in g["toggle"]], PART, (0, 0.6))
    with S.part("toggle_block"):
        S.shape([Pp(p) for p in g["toggle_block"]], PART, (90, 0.8))
    with S.part("wedges"):
        for q in g["wedges"]:
            S.shape([Pp(p) for p in q], PART, (45, 0.6))
    rd, sp = g["rod"], g["spring"]
    with S.part("tension"):
        S.rect(*P(rd["x0"], rd["z"] - rd["d"] / 2), *P(rd["end"], rd["z"] + rd["d"] / 2), THIN)
        x1 = sp["x0"] + sp["len"]
        S.rect(*P(sp["x0"], rd["z"] - sp["D"] / 2 - sp["d"] / 2), *P(x1, rd["z"] + sp["D"] / 2 + sp["d"] / 2))
        turns = sp["n"] + 2
        for i in range(turns):
            a = sp["x0"] + (i + 0.5) * sp["len"] / turns
            S.line(P(a - sp["len"] / turns / 2, rd["z"] - sp["D"] / 2), P(a + sp["len"] / turns / 2, rd["z"] + sp["D"] / 2))
        S.rect(*P(x1, rd["z"] - sp["D"] / 2 - sp["d"] / 2 - 12), *P(x1 + 12, rd["z"] + sp["D"] / 2 + sp["d"] / 2 + 12))
    with S.part("motor"):
        S.circle(Pp(M), m["R"] * s)
        S.circle(Pp(M), m["d"] / 2 * s, THIN)
        S.cross(Pp(M), (m["R"] + 10) * s)
        S.rect(*P(M[0] - 0.8 * m["R"], M[1] - m["H"]), *P(M[0] + 0.8 * m["R"], M[1] - 0.6 * m["R"]), THIN)
    with S.part("motor_base"):
        S.rect(*P(M[0] - 1.3 * m["R"], zg), *P(M[0] + 1.3 * m["R"], zg + m["base_h"]))
    with S.part("pulley"):
        S.circle(Pp(M), (pl["D"] / 2 + 6) * s, THIN)
    with S.part("belts"):
        d = hypot(M[0] - O[0], M[1] - O[1])
        a0 = atan2(M[1] - O[1], M[0] - O[0])
        c = __import__("math").acos((w["D"] - pl["D"]) / 2 / d)
        for sg in (1, -1):
            n = (cos(a0 + sg * c), sin(a0 + sg * c))
            S.line(P(O[0] + w["D"] / 2 * n[0], O[1] + w["D"] / 2 * n[1]), P(M[0] + pl["D"] / 2 * n[0], M[1] + pl["D"] / 2 * n[1]), THIN)
    # elevation dimensions
    with S.part("frame"):
        S.dim(P(x0, zg), P(x0 + L, zg), (0, oy + zg * s - 14), 0)
        S.dim(P(x0, zg), P(x0, zg + Hh), (ox + x0 * s - 12, 0), 90)
    with S.part("belts"):
        S.adim(Pp(O), Pp(M), 10)
    # plan view
    py = oy + zg * s - 40 - W / 2 * s
    Q = lambda x, y: (ox + x * s, py + y * s)
    fy = g["frame_y"]
    yi, tp = fy["yi"], fy["tp"]
    S.head("PLAN", Q(x0 + L / 2, W / 2 + 6))
    sxs = [p[0] for p in g["side"]]
    with S.part("frame"):
        for sg in (1, -1):
            S.rect(*Q(min(sxs), sg * yi), *Q(max(sxs), sg * (yi + tp)), PART)
        for wall in (g["front_wall"], g["rear_wall"]):
            S.rect(*Q(wall[0], -yi), *Q(wall[1], yi), THIN)
        S.line(Q(x0 - 6, 0), Q(x0 + L + 6, 0), AXIS)
    with S.part("ecc_shaft"):
        for st in g["shaft"]:
            for sg in (1, -1):
                ya, yb = (st["y0"], st["y1"]) if sg > 0 else (-st["y1"], -st["y0"])
                if st["role"] == "ecc" and sg < 0:
                    continue
                if st["role"] == "ecc":
                    ya = -st["y1"]
                cx = O[0] + st["off"]
                S.rect(*Q(cx - st["d"] / 2, ya), *Q(cx + st["d"] / 2, yb), THIN if st["role"] == "ecc" else PART)
    for part, sg in (("flywheel", -1), ("sheave", 1)):
        with S.part(part):
            S.rect(*Q(O[0] - R, sg * w["y"] - w["rim"] / 2), *Q(O[0] + R, sg * w["y"] + w["rim"] / 2), PART)
            S.rect(*Q(O[0] - w["hub_r"], sg * w["y"] - w["hub"] / 2), *Q(O[0] + w["hub_r"], sg * w["y"] + w["hub"] / 2), THIN)
    with S.part("pitman"):
        xs = [p[0] for p in g["pitman"]]
        yl = fy["W"] / 2 - 5
        S.rect(*Q(min(xs), -yl), *Q(max(xs), yl), HIDDEN)
    with S.part("tension"):
        for sg in (1, -1):
            S.rect(*Q(rd["x0"], sg * rd["y"] - rd["d"] / 2), *Q(rd["end"], sg * rd["y"] + rd["d"] / 2), THIN)
            S.rect(*Q(sp["x0"], sg * rd["y"] - sp["D"] / 2 - sp["d"] / 2), *Q(sp["x0"] + sp["len"], sg * rd["y"] + sp["D"] / 2 + sp["d"] / 2), PART)
    yp = pl["y"]
    yf_m = yp - pl["w"] / 2 - 40
    with S.part("motor"):
        S.rect(*Q(M[0] - m["R"], yf_m - m["len"]), *Q(M[0] + m["R"], yf_m), PART)
        S.rect(*Q(M[0] - m["d"] / 2, yf_m), *Q(M[0] + m["d"] / 2, yp - pl["w"] / 2), THIN)
    with S.part("motor_base"):
        S.rect(*Q(M[0] - 1.3 * m["R"], yf_m - m["len"] - 60), *Q(M[0] + 1.3 * m["R"], yf_m + 20), THIN)
    with S.part("pulley"):
        S.rect(*Q(M[0] - pl["D"] / 2 - 6, yp - pl["w"] / 2), *Q(M[0] + pl["D"] / 2 + 6, yp + pl["w"] / 2), PART)
    with S.part("belts"):
        for yy in (yp - pl["w"] / 2 + t.GROOVE["edge"], yp + pl["w"] / 2 - t.GROOVE["edge"]):
            S.line(Q(O[0] + R, yy), Q(M[0] - pl["D"] / 2 - 6, yy), THIN)
    with S.part("frame"):
        S.dim(Q(x0, -W / 2), Q(x0, W / 2), (ox + x0 * s - 12, 0), 90)
        xa = g["front_wall"][1] + 40
        S.dim(Q(xa, -yi), Q(xa, yi), (ox + xa * s, 0), 90)
    with S.part("sheet"):
        x, y = S.right - 180, Y0 + 40 + bom_h
        S.table(x, y, (12, 66, 12, 90), [("No.", "Description", "Qty", "Material")] + [(str(b["n"]), b["name"], str(b["qty"]), b["material"]) for b in rec["bom"]], 7)
        v = rec["values"]
        S.notes(x, y + 60, (
            f"1. Gape {v['gape']['value']} × width {v['width']['value']} mm; CSS {v['css_range']['value']} mm by wedges.",
            f"2. Shaft {v['n']['value']} rpm, motor {v['motor_kw']['value']} kW, {v['belts']['value']} SPC belts.",
            f"3. Main bearings {v['bearing_main']['value']}, pitman bearings {v['bearing_pitman']['value']}.",
            "4. Toggle plate is the overload fuse: replace, never weld.",
            "5. Machine weight: see the calculation report."))
        S.title("ASSEMBLY", "", None, 4, MACHINE)
    doc.saveas(path)
    return doc


DRAW = {"shaft": shaft, "wheel": wheel, "kinematics": kinematics, "arrangement": arrangement}
