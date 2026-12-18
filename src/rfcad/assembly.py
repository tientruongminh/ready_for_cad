"""Assembly sheet: front view, plan at the split plane, side view, parts list. First angle projection."""
from math import atan2, cos, pi, sin, sqrt, tan

from .body import GAP, cover, seal_od
from .sheet import AXIS, HATCH, HIDDEN, PART, THIN, X0, Y0, Al, Sheet, new_doc, fnum
from .wheel import section

A1, A2 = (841, 594), (594, 420)
FORMATS = [(1, A2), (1, A1), (0.5, A2), (0.5, A1), (0.4, A1), (0.25, A1), (0.2, A1)]
ROW, NOTES = 7, 126


def draw(rec, path):
    c, size = rec["case"], rec["case"]["size"]
    bom = 40 + (len(rec["bom"]) + 1) * ROW
    for s, sheet in FORMATS:
        w, h = sheet[0] - 30, sheet[1] - 10
        upper, lower = size["height"] * s + 62, size["width"] * s + 45
        if size["length"] * s + 80 + NOTES + 180 <= w and (size["length"] + size["width"]) * s + 130 <= w and upper + max(lower, bom) <= h:
            break
    else:
        raise ValueError("the assembly drawing does not fit on A1 at 1:5")
    doc = new_doc(s, sheet)
    S = Sheet(doc, s, rec)
    left = c["inner"]["x0"] - c["wall"] - c["rim"]
    fx = X0 + 53 - left * s
    fy = S.top - 30 - (c["inner"]["top"] + c["wall"]) * s
    py = fy - c["height"] * s - 45 - (rec["shaft"]["length"] - c["axial_out"]) * s
    front(S, c, fx, fy, left)
    side(S, rec, fx + (size["length"] + left) * s + 60 + (rec["shaft"]["length"] - c["axial_out"]) * s, fy)
    plan(S, rec, fx, py, left)
    with S.part("sheet"):
        notes(S, rec, S.right - 180 - NOTES, Y0 + 125)
        x, y = S.right - 180, Y0 + bom
        S.table(x, y, (12, 92, 16, 60), [("No.", "Description", "Qty", "Material")] + [(str(b["n"]), b["name"], str(b["qty"]), b["material"]) for b in rec["bom"]], ROW)
        S.title("ASSEMBLY", "", None, 4)
    doc.saveas(path)
    return doc


def notes(S, rec, x, y):
    v, b = lambda k: rec["values"][k]["value"], rec["brief"]
    S.text("TECHNICAL DATA", (x, y), 4)
    S.table(x, y - 4, (72, 50), [("Output shaft power", f"{fnum(b['p_out_kw'])} kW"), ("Input shaft speed", f"{fnum(b['n_in_rpm'])} rpm"), ("Gear ratio", fnum(v("z2") / v("z1"), 2)),
                                 ("Output shaft torque", f"{fnum(v('t2') / 1000, 1)} N·m"), ("Module, numbers of teeth", f"m = {fnum(v('m'))}; {v('z1')}/{v('z2')}")], 6)
    S.text("TECHNICAL REQUIREMENTS", (x, y - 46), 4)
    for i, n in enumerate(("1. Clean all parts before assembly.", "2. Fit bearings hot, hard against the shaft shoulders.", "3. Seal the cover joint with sealant compound; no gasket.",
                           "4. Fill with oil until the wheel tooth roots are covered.", "5. Turn by hand: must run freely; then test-run at no load.")):
        S.text(n, (x, y - 53 - i * 5.5), 3)


def balloons(S, items, x, y0, y1):
    """Numbered leaders in one column, in the order of their targets so that they do not cross."""
    items = sorted(items, key=lambda i: i[2][1])
    step = (y1 - y0) / max(1, len(items) - 1)
    for k, (n, part, p) in enumerate(items):
        y = y0 + k * step
        with S.part(part):
            q = x + (8 if p[0] > x else 0)
            S.line(p, (q, y))
            S.line((x, y), (x + 8, y))
            S.text(str(n), (x + 4, y + 1), 5, Al.BOTTOM_CENTER)
            S.m.add_circle(p, 0.6, dxfattribs={"layer": THIN})


def number(rec, part, word=""):
    return next((b["n"], part) for b in rec["bom"] if b["part"] == part and word in b["name"])


def front(S, c, fx, fy, left):
    rec, s, aw, w, i = S.rec, S.s, c["aw"], c["wall"], c["inner"]
    P = lambda x, z: (fx + x * s, fy + z * s)
    right, foot, f = c["size"]["length"] + left, -c["height"], c["flange"]
    bi, bo = rec["input"]["bearing"], rec["bearing"]
    disks = [(0, bi["D"] / 2 + c["over"]), (aw, bo["D"] / 2 + c["over"])]

    def across(z, x0, x1):  # horizontal edge, hidden behind the bearing caps
        for x, r in disks:
            if abs(z) < r:
                h = sqrt(r * r - z * z)
                if x - h > x0:
                    S.line(P(x0, z), P(x - h, z), PART)
                x0 = max(x0, x + h)
        if x1 > x0:
            S.line(P(x0, z), P(x1, z), PART)
    with S.part("case"):
        for z in (-f, 0, f):
            across(z, left, right)
        for x in (left, right):
            S.line(P(x, -f), P(x, f), PART)
        for x in (i["x0"] - w, i["x1"] + w):
            S.line(P(x, -f), P(x, foot + c["base"]), PART)
        S.shape([P(left, foot), P(right, foot), P(right, foot + c["base"]), P(left, foot + c["base"])])
        r1, r2, t1, t2, _, _ = cover(c, w)
        z0 = lambda r: sqrt(r * r - f * f)
        a1, b1, b2, a2 = pi - atan2(f, z0(r1)), atan2(t1[1], t1[0]), atan2(t2[1], t2[0] - aw), atan2(f, z0(r2))
        S.m.add_lwpolyline([(*P(r1 * cos(a1), f), -tan((a1 - b1) / 4)), (*P(*t1), 0), (*P(*t2), -tan((b2 - a2) / 4)), (*P(aw + r2 * cos(a2), f), 0)], format="xyb", dxfattribs={"layer": PART})
        for x in (0, aw):
            R = r2 if x else r1
            S.line(P(x, foot if x else -R), P(x, R + 4 / s), AXIS)
        S.line(P(left - 5 / s, 0), P(right + 5 / s, 0), AXIS)
        y = fy + foot * s
        S.hdim(P(0, foot), P(aw, foot), y - 9)
        S.hdim(P(left, foot), P(right, foot), y - 17)
        S._dim(P(left, foot), P(left, 0), (fx + left * s - 11, fy), 90, "<>", None)
        S._dim(P(left, foot), P(aw, i["top"] + w), (fx + left * s - 20, fy), 90, "<>", None)
    with S.part("caps"):
        for (x, R), b in zip(disks, (bi, bo)):
            S.m.add_circle(P(x, 0), R * s, dxfattribs={"layer": PART})
    with S.part("in_coupling"):  # this end points at the viewer
        st = rec["input"]["shaft"]["steps"]
        for d in (st[4]["d"], st[5]["d"]):
            S.m.add_circle(P(0, 0), d / 2 * s, dxfattribs={"layer": PART})
    k, b = c["screw"], c["bolt"]
    with S.part("fasteners"):
        for (x, R), g in zip(disks, (bi, bo)):
            q = g["D"] / 2 + c["over"] / 2
            for a in range(4):
                u = pi / 4 + a * pi / 2
                S.m.add_circle(P(x + q * cos(u), q * sin(u)), 0.8 * k * s, dxfattribs={"layer": PART})
        for x in sorted({x for x, _ in c["bolts"]}):
            for z0_, z1 in ((f, f + 0.7 * b), (-f - 0.8 * b, -f)):
                S.shape([P(x - 0.9 * b, z0_), P(x + 0.9 * b, z0_), P(x + 0.9 * b, z1), P(x - 0.9 * b, z1)])
            S.line(P(x, f + b), P(x, -f - 1.1 * b), AXIS)
        top, zd = i["top"] + w, i["bottom"] + 12
        S.shape([P(aw - 7, top), P(aw + 7, top), P(aw + 7, top + 6), P(aw - 7, top + 6)])
        S.shape([P(aw - 12, top + 6), P(aw + 12, top + 6), P(aw + 12, top + 18), P(aw - 12, top + 18)])
        S.shape([P(i["x1"] + w, zd - 11), P(i["x1"] + w + 9, zd - 11), P(i["x1"] + w + 9, zd + 11), P(i["x1"] + w, zd + 11)])
    q = (bo["D"] / 2 + c["over"] / 2) * sqrt(0.5)
    balloons(S, [(*number(rec, "case", "Lower"), P(i["x1"] - 5, -f - 25)), (*number(rec, "case", "cover"), P(aw + (r2 - 4) * cos(0.6), (r2 - 4) * sin(0.6))),
                 (*number(rec, "fasteners", "screw"), P(aw + q, q)), (*number(rec, "fasteners", "Breather"), P(aw + 8, top + 12)),
                 (*number(rec, "fasteners", "drain"), P(i["x1"] + w + 6, zd))], fx + right * s + 14, fy + (foot + 20) * s, fy + (top + 8) * s)


def side(S, rec, sx, fy):
    """Seen from the input side end wall; the input shaft end points right."""
    c, s = rec["case"], S.s
    P = lambda y, z: (sx + y * s, fy + z * s)
    i, w, f, face = c["inner"], c["wall"], c["flange"], c["face"]
    b, foot, top = i["y"] + w, -c["height"], i["top"] + w
    R = max(rec["bearing"]["D"], rec["input"]["bearing"]["D"]) / 2 + c["over"]
    with S.part("case"):
        S.shape([P(-face, foot), P(face, foot), P(face, foot + c["base"]), P(-face, foot + c["base"])])
        S.shape([P(-face, -f), P(face, -f), P(face, f), P(-face, f)])
        S.line(P(-face, 0), P(face, 0), PART)
        for q in (-1, 1):
            S.line(P(q * b, foot + c["base"]), P(q * b, -R), PART)
            S.line(P(q * b, R), P(q * b, top), PART)
            for z0, z1 in ((f, R), (-f, -R)):
                S.m.add_lwpolyline([P(q * face, z0), P(q * face, z1), P(q * b, z1)], dxfattribs={"layer": PART})
        S.line(P(-b, top), P(b, top), PART)
        S.line(P(0, foot), P(0, top + 22), AXIS)
    with S.part("caps"):
        for q in (-1, 1):
            S.shape([P(q * face, -R), P(q * (face + c["plate"]), -R), P(q * (face + c["plate"]), R), P(q * face, R)])
    with S.part("fasteners"):
        S.shape([P(-7, top), P(7, top), P(7, top + 6), P(-7, top + 6)])
        S.shape([P(-12, top + 6), P(12, top + 6), P(12, top + 18), P(-12, top + 18)])
        for y in sorted({y for _, y in c["bolts"]}):
            for z0, z1 in ((f, f + 0.7 * c["bolt"]), (-f - 0.8 * c["bolt"], -f)):
                S.shape([P(y - 0.9 * c["bolt"], z0), P(y + 0.9 * c["bolt"], z0), P(y + 0.9 * c["bolt"], z1), P(y - 0.9 * c["bolt"], z1)])
    out = face + c["plate"]
    for sh, axial, q, pre in ((rec["shaft"], c["axial_out"], -1, ""), (rec["input"]["shaft"], c["axial_in"], 1, "in_")):
        for st in sh["steps"][-2:]:
            a, e = max(out, st["x"] - axial), st["x"] + st["l"] - axial
            with S.part(st["role"]):
                S.shape([P(q * a, -st["d"] / 2), P(q * e, -st["d"] / 2), P(q * e, st["d"] / 2), P(q * a, st["d"] / 2)])
    with S.part("sheet"):
        S.line(P(-(rec["shaft"]["length"] - c["axial_out"]) - 4 / s, 0), P(rec["input"]["shaft"]["length"] - c["axial_in"] + 4 / s, 0), AXIS)
    with S.part("case"):
        S.hdim(P(-face, foot), P(face, foot), fy + foot * s - 9)


def plan(S, rec, fx, py, left):
    """Cover taken off. Shafts and keys are seen whole, everything round them is cut at the split plane."""
    c, s, aw = rec["case"], S.s, rec["case"]["aw"]
    i, face, half = c["inner"], c["face"], c["half"]
    P = lambda x, y: (fx + x * s, py + y * s)
    right = c["size"]["length"] + left
    inp, out = rec["input"], rec
    sets = [(0, inp["shaft"], inp["bearing"], c["axial_in"], -1), (aw, out["shaft"], out["bearing"], c["axial_out"], 1)]
    with S.part("case"):
        S.shape([P(left, -face), P(right, -face), P(right, face), P(left, face)])
        for q in (-1, 1):
            x = i["x0"]
            for cx, _, b, _, _ in sets:
                S.line(P(x, q * i["y"]), P(cx - b["D"] / 2, q * i["y"]), PART)
                x = cx + b["D"] / 2
                for e in (-1, 1):
                    S.line(P(cx + e * b["D"] / 2, q * i["y"]), P(cx + e * b["D"] / 2, q * face), PART)
            S.line(P(x, q * i["y"]), P(i["x1"], q * i["y"]), PART)
        for x in (i["x0"], i["x1"]):
            S.line(P(x, -i["y"]), P(x, i["y"]), PART)
    with S.part("fasteners"):
        for x, y in c["bolts"]:
            for d in (c["bolt"], 1.8 * c["bolt"]):
                S.m.add_circle(P(x, y), d / 2 * s, dxfattribs={"layer": PART})
    w = rec["wheel"]
    with S.part("wheel"):
        for q in (-1, 1):
            for area in section(w):
                S.shape([P(aw + q * r, y) for y, r in area], hatch=(0, 0.7))
            lay = HIDDEN if q == -1 else PART  # the pinion tooth covers the wheel tooth in mesh
            S.shape([P(aw + q * r, y) for y, r in ((-w["b"] / 2, w["df"] / 2), (-w["b"] / 2, w["da"] / 2), (w["b"] / 2, w["da"] / 2), (w["b"] / 2, w["df"] / 2))], lay)
            S.line(P(aw + q * w["d"] / 2, -w["b"] / 2 - 3 / s), P(aw + q * w["d"] / 2, w["b"] / 2 + 3 / s), AXIS)
            if w["rim"]:
                for e in (-1, 1):
                    S.line(P(aw + q * (w["hole_pcd"] - w["hole_d"]) / 2, e * w["web"] / 2), P(aw + q * (w["hole_pcd"] + w["hole_d"]) / 2, e * w["web"] / 2), PART)
    marks = {}
    for (x, sh, b, axial, q), pre in zip(sets, ("in_", "")):
        Y = lambda v: q * (v - axial)
        steps = sh["steps"]
        for k, st in enumerate(steps):
            y0, y1, r, ch = Y(st["x"]), Y(st["x"] + st["l"]), st["d"] / 2, sh["chamfer"]
            pts = [(-r, y0), (-r, y1), (r, y1), (r, y0)]
            if k == 0:
                pts = [(-r + ch, y0), (-r, y0 + q * ch), (-r, y1), (r, y1), (r, y0 + q * ch), (r - ch, y0)]
            if k == len(steps) - 1:
                pts = [(-r, y0), (-r, y1 - q * ch), (-r + ch, y1), (r - ch, y1), (r, y1 - q * ch), (r, y0)]
            with S.part(st["role"]):
                S.shape([P(x + a, v) for a, v in pts])
        with S.part(pre + "shaft"):
            S.line(P(x, Y(0) - q * 4 / s), P(x, Y(sh["length"]) + q * 4 / s), AXIS)
        with S.part("keys"):
            for key in sh["keys"]:
                hb, a, e = key["b"] / 2, Y(key["x"] + key["b"] / 2), Y(key["x"] + key["l"] - key["b"] / 2)
                S.m.add_lwpolyline([(*P(x - hb, a), 0), (*P(x - hb, e), -q), (*P(x + hb, e), 0), (*P(x + hb, a), -q)], format="xyb", close=True, dxfattribs={"layer": PART})
                marks[pre + key["tag"]] = P(x, (a + e) / 2)
        with S.part("brg_in" if pre else "brg_out"):
            ring, ball, mid = (b["D"] - b["d"]) / 2, 0.3 * (b["D"] - b["d"]), (b["D"] + b["d"]) / 4
            for e in (-1, 1):
                for g in (-1, 1):
                    y0, y1 = g * half, g * (half + b["B"])
                    for r0, r1 in ((b["d"] / 2, b["d"] / 2 + 0.32 * ring), (b["D"] / 2 - 0.32 * ring, b["D"] / 2)):
                        S.shape([P(x + e * r0, y0), P(x + e * r1, y0), P(x + e * r1, y1), P(x + e * r0, y1)], hatch=(0, 0.35))
                    S.m.add_circle(P(x + e * mid, (y0 + y1) / 2), ball / 2 * s, dxfattribs={"layer": PART})
        db, R = steps[-2]["d"], b["D"] / 2 + c["over"]
        so = seal_od(db, b["D"]) / 2
        with S.part("caps"):
            lip, b0, f1 = b["D"] / 2 - 5, half + b["B"], face + c["plate"]
            S.shape([P(x + a, -q * v) for a, v in ((-R, face), (-R, f1), (R, f1), (R, face), (R - c["over"], face), (R - c["over"], b0), (lip, b0), (lip, face), (-lip, face), (-lip, b0), (-R + c["over"], b0), (-R + c["over"], face))], hatch=(90, 0.5))
            for e in (-1, 1):
                S.shape([P(x + e * a, q * v) for a, v in ((so, face), (so, f1), (R, f1), (R, face), (R - c["over"], face), (R - c["over"], b0), (lip, b0), (lip, face))], hatch=(90, 0.5))
                S.shape([P(x + e * a, q * v) for a, v in ((db / 2, face), (db / 2, f1), (so, f1), (so, face))])
                h = S.m.add_hatch(dxfattribs={"layer": HATCH})
                h.set_pattern_fill("ANSI37", scale=0.4)
                h.paths.add_polyline_path([P(x + e * a, q * v) for a, v in ((db / 2, face), (db / 2, f1), (so, f1), (so, face))], is_closed=True)
        marks[pre + "end"], marks[pre + "closed"] = P(x, Y(steps[-1]["x"] + steps[-1]["l"] * 0.2)), P(x - q * -R * 0.6, -q * (face + c["plate"] / 2))
        marks[pre + "open"], marks[pre + "seal"] = P(x + q * (so + 4), q * (face + c["plate"] / 2)), P(x + q * (db / 2 + so) / 2, q * (face + c["plate"] / 2))
        marks[pre + "brg"] = P(x + q * mid, -q * (half + b["B"] / 2) if not pre else q * (half + b["B"] / 2))
        # fits, narrow ones first, on the closed-cap side; the coupling end has its own
        lv, y = -q * (face + c["plate"]) * s + py, lambda n: -q * (8 + 8 * n)
        with S.part("brg_in" if pre else "brg_out"):
            S.hdim(P(x - b["d"] / 2, -q * b0), P(x + b["d"] / 2, -q * b0), lv + y(0), "%%c<>k6", below=not pre)
            S.hdim(P(x - b["D"] / 2, -q * b0), P(x + b["D"] / 2, -q * b0), lv + y(1 if pre else 2), "%%c<>H7", below=not pre)
        if not pre:
            with S.part("wheel"):
                S.hdim(P(x - w["bore"] / 2, -q * w["hub_l"] / 2), P(x + w["bore"] / 2, -q * w["hub_l"] / 2), lv + y(1), "%%c<>H7/k6", below=True)
        d = steps[-1]["d"] / 2
        with S.part(steps[-1]["role"]):
            e = Y(sh["length"] - sh["chamfer"])
            S.hdim(P(x - d, e), P(x + d, e), py + Y(sh["length"]) * s + q * 8, "%%c<>k6", below=q < 0)
    with S.part("bushing"):
        db, h0 = rec["shaft"]["steps"][-2]["d"] / 2, rec["shaft"]["hub"] / 2
        for e in (-1, 1):
            S.shape([P(aw + e * r, y) for r, y in ((db, h0), (db + 5, h0), (db + 5, h0 + GAP), (db, h0 + GAP))], hatch=(0, 0.35))
    with S.part("case"):
        y0, y1 = -(inp["shaft"]["length"] - c["axial_in"]), out["shaft"]["length"] - c["axial_out"]
        S._dim(P(-inp["shaft"]["steps"][-1]["d"] / 2 + 2, y0), P(aw - out["shaft"]["steps"][-1]["d"] / 2 + 2, y1), (fx + left * s - 44, py), 90, "<>", None)
    n = lambda *a: number(rec, *a)
    li = [(*n("in_shaft"), marks["in_end"]), (*n("brg_in"), marks["in_brg"]), (*n("caps", f"Blind bearing cap Ø{inp['bearing']['D']}"), marks["in_closed"]), (*n("caps", f"Through bearing cap Ø{inp['bearing']['D']}"), marks["in_open"]),
          (*n("caps", "seal"), marks["in_seal"]), (n("keys")[0] + 2, "keys", marks["in_B"])]
    ro = [(*n("shaft"), marks["end"]), (*n("wheel"), P(aw + w["df"] / 2 - 4, w["b"] * 0.3)), (*n("brg_out"), marks["brg"]), (n("caps")[0] + 2, "caps", marks["closed"]), (n("caps")[0] + 3, "caps", marks["open"]),
          (n("caps")[0] + 5, "caps", marks["seal"]), (*n("bushing"), P(aw + db + 2.5, h0 + GAP / 2)), (*n("keys"), marks["A"]), (n("keys")[0] + 1, "keys", marks["B"]), (*n("fasteners", "Bolt"), P(*c["bolts"][-2]))]
    a, b = py + (y0 + 10) * s, py + (y1 - 10) * s
    balloons(S, li, fx + left * s - 28, a, b - 10)
    balloons(S, ro, fx + right * s + 14, a, b)
