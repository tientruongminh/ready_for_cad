"""3D model from the same record: x from input to output axis, y along the shafts, z up. Writes STEP and GLB."""
from itertools import groupby
from math import acos, cos, pi, sin, tan
from unicodedata import normalize

import cadquery as cq

from .body import GAP, cover, seal_od

COLOR = {"case": (.45, .52, .60), "in_shaft": (.80, .56, .25), "shaft": (.35, .55, .78), "wheel": (.72, .74, .77), "brg_in": (.85, .85, .88), "brg_out": (.85, .85, .88),
         "caps": (.36, .42, .48), "bushing": (.65, .60, .45), "keys": (.75, .30, .22), "fasteners": (.25, .27, .30)}


def ring(r0, r1, y0, y1, x=0):
    """Hollow cylinder along y."""
    w = cq.Workplane("XZ", origin=(x, y1, 0)).circle(r1)
    return (w.circle(r0) if r0 else w).extrude(y1 - y0)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def rod(d, x, y, z0, z1):
    return cq.Workplane("XY", origin=(x, y, z0)).circle(d / 2).extrude(z1 - z0)


def gear(z, m, y0, y1, turn, play=0.06):
    """Involute spur gear, 20 degree pressure angle, tooth thinned by `play` mm at the pitch circle."""
    r, ra, rf, a = z * m / 2, z * m / 2 + m, z * m / 2 - 1.25 * m, pi / 9
    rb, inv = r * cos(a), tan(a) - a
    half = lambda q: pi / (2 * z) - play / (2 * r) + inv - (tan(acos(rb / q)) - acos(rb / q))
    start = max(rb * 1.0001, rf)
    flank = [start + (ra - start) * k / 5 for k in range(6)]
    P = lambda q, a: (q * cos(a), q * sin(a))
    w, step = None, 2 * pi / z
    for i in range(z):
        c, b = turn + step * i, half(start)
        if w is None:
            w = cq.Workplane("XZ", origin=(0, y1, 0)).moveTo(*P(rf, c - b))
        if rf < start:
            w = w.lineTo(*P(start, c - b))
        w = w.spline([P(q, c - half(q)) for q in flank[1:]], includeCurrent=True).threePointArc(P(ra, c), P(ra, c + half(ra)))
        w = w.spline([P(q, c + half(q)) for q in reversed(flank[:-1])], includeCurrent=True)
        if rf < start:
            w = w.lineTo(*P(rf, c + b))
        end = P(rf, c + step - b)
        w = w.threePointArc(P(rf, c + step / 2), end) if i < z - 1 else w.threePointArc(P(rf, c + step / 2), P(rf, turn - half(start))).close()
    return w.extrude(y1 - y0)


def slot(b, l, z0, z1):
    return cq.Workplane("XY", origin=(0, 0, z0)).slot2D(l, b, 90).extrude(z1 - z0)


def build(rec):
    """-> list of (part, name, solid)"""
    c, w, V = rec["case"], rec["wheel"], {k: v["value"] for k, v in rec["values"].items()}
    aw, i, wall, f, face, half, plate = c["aw"], c["inner"], c["wall"], c["flange"], c["face"], c["half"], c["plate"]
    out, sides = [], [("in_", 0, rec["input"], c["axial_in"], -1), ("", aw, rec, c["axial_out"], 1)]
    add = lambda part, name, s: out.append((part, name, s))

    # housing
    left, right, foot = i["x0"] - wall - c["rim"], i["x1"] + wall + c["rim"], -c["height"]
    walls = lambda z0, z1: box(left, right, -face, face, z0, z1)
    low = walls(-f, 0).union(box(i["x0"] - wall, i["x1"] + wall, -i["y"] - wall, i["y"] + wall, foot, 0)).union(walls(foot, foot + c["base"]))
    top = walls(0, f).union(_cover(c, wall, i["y"] + wall))
    for _, x, g, _, _ in sides:
        boss = ring(0, g["bearing"]["D"] / 2 + c["over"], -face, face, x)
        # clean=False: the boss can be almost tangent to the cover, and merging those faces fails
        low = low.union(boss.intersect(walls(foot, 0)), clean=False)
        top = top.union(boss.intersect(walls(0, -foot)), clean=False)
    low = low.cut(box(i["x0"], i["x1"], -i["y"], i["y"], i["bottom"], 0), clean=False)
    top = top.cut(_cover(c, 0, i["y"]), clean=False)
    bolt, k = c["bolt"], c["screw"]
    cut = [ring(0, g["bearing"]["D"] / 2, -face, face, x) for _, x, g, _, _ in sides]
    cut += [rod(bolt + 1, x, y, -f, f) for x, y in c["bolts"]]
    screws = [(x + q * cos(a), q * sin(a), s) for _, x, g, _, _ in sides for q in [(g["bearing"]["D"] + c["over"]) / 2] for a in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4) for s in (-1, 1)]
    pin = lambda x, z, s, r, y0, y1: ring(0, r, min(s * y0, s * y1), max(s * y0, s * y1), x).translate((0, 0, z))
    cut += [pin(x, z, s, k / 2, face - 13, face) for x, z, s in screws]
    zt, zd, ex = i["top"] + wall, i["bottom"] + 12, i["x1"] + wall
    along = lambda d, x0, x1: cq.Workplane("YZ", origin=(x0, 0, zd)).circle(d / 2).extrude(x1 - x0)
    cut += [rod(20, aw, 0, i["top"] - 5, zt), along(16, i["x1"], ex)]
    cut = cq.Workplane(obj=cq.Compound.makeCompound([s.val() for s in cut]))
    low, top = low.cut(cut, clean=False), top.cut(cut, clean=False)
    add("case", "Thân hộp dưới", low)
    add("case", "Nắp hộp trên", top)

    # shafts with keys, bearings, caps and seals
    for pre, x, g, axial, q in sides:
        sh, b = g["shaft"], g["bearing"]
        prof, ch = [(0, 0)], sh["chamfer"]
        for n, s in enumerate(sh["steps"]):
            r, x0, x1 = s["d"] / 2, s["x"], s["x"] + s["l"]
            if s["role"] == "in_pinion":
                r = V["df1"] / 2 - 1  # inside the gear body, so that no two surfaces coincide
            prof += [(r - ch, x0), (r, x0 + ch)] if n == 0 else [(r, x0)]
            prof += [(r, x1 - ch), (r - ch, x1)] if n == len(sh["steps"]) - 1 else [(r, x1)]
        s = cq.Workplane("XY").polyline([q for q, _ in groupby(prof + [(0, sh["length"])])]).close().revolve(360, (0, 0, 0), (0, 1, 0)).translate((0, -axial, 0))
        if pre:
            s = s.union(gear(V["z1"], V["m"], -V["b1"] / 2, V["b1"] / 2, 0))
        bars = []
        for key in sh["keys"]:
            mid, z = key["x"] + key["l"] / 2 - axial, key["depth"] - key["d"] / 2
            s = s.cut(slot(key["b"], key["l"], z, key["d"]).translate((0, mid, 0)))
            bars.append((key, slot(key["b"], key["l"], z, z + key["h"]).translate((0, mid, 0))))
        place = lambda o: (o.mirror("XZ") if q < 0 else o).translate((x, 0, 0))
        add(pre + "shaft", "Trục vào" if pre else "Trục ra", place(s))
        for key, o in bars:
            add("keys", f"Then {key['b']}x{key['h']}x{key['l']}", place(o))
        for e in (-1, 1):
            y = e * (half + b["B"] / 2)
            add("brg_in" if pre else "brg_out", f"Ổ bi {b['name']}", _bearing(b).translate((x, y, 0)))
        R, db = b["D"] / 2 + c["over"], sh["steps"][-2]["d"]
        so, b0, f1 = seal_od(db, b["D"]) / 2, half + b["B"], face + plate
        for e, hole in ((-q, 0), (q, so)):
            lid = ring(hole, R, face, f1, 0).union(ring(b["D"] / 2 - 5, b["D"] / 2, b0, face, 0))
            holes = [ring(0, k / 2 + .5, face, f1, px - x).translate((0, 0, pz)).val() for px, pz, sgn in screws if sgn == 1 and abs(px - x) < R]
            lid = lid.cut(cq.Workplane(obj=cq.Compound.makeCompound(holes)))
            add("caps", ("Nắp ổ thủng" if hole else "Nắp ổ kín") + f" Ø{b['D']}", (lid.mirror("XZ") if e < 0 else lid).translate((x, 0, 0)))
        add("caps", f"Phớt trục Ø{db}", (ring(db / 2, so, face, f1, 0).mirror("XZ") if q < 0 else ring(db / 2, so, face, f1, 0)).translate((x, 0, 0)))

    # wheel: a gap of the wheel faces the pinion tooth that points at it
    h, bw = w["hub_l"] / 2, w["b"] / 2
    g = gear(w["z"], w["m"], -bw, bw, pi + pi / w["z"])
    if w["rim"]:
        for e in (-1, 1):
            g = g.cut(ring(w["hub_d"] / 2, w["rim"] / 2, *sorted((e * w["web"] / 2, e * bw))))
        for n in range(w["holes"]):
            a = 2 * pi * n / w["holes"]
            g = g.cut(ring(0, w["hole_d"] / 2, -bw, bw, w["hole_pcd"] / 2 * cos(a)).translate((0, 0, w["hole_pcd"] / 2 * sin(a))))
    g = g.union(ring(0, w["hub_d"] / 2, -h, h)).cut(ring(0, w["bore"] / 2, -h, h)).cut(box(-w["key_b"] / 2, w["key_b"] / 2, -h, h, 0, w["depth"] - w["bore"] / 2))
    add("wheel", "Bánh răng lớn", g.translate((aw, 0, 0)))
    db = rec["shaft"]["steps"][-2]["d"]
    add("bushing", f"Bạc chặn Ø{db}", ring(db / 2, db / 2 + 5, h, h + GAP, aw))

    # fasteners
    hexa = lambda x, y, z0, z1: cq.Workplane("XY", origin=(x, y, z0)).polygon(6, 1.8 * bolt).extrude(z1 - z0)
    for x, y in c["bolts"]:
        add("fasteners", f"Bu lông M{bolt}", hexa(x, y, f, f + .7 * bolt).union(rod(bolt, x, y, -f, f)).union(hexa(x, y, -f - .8 * bolt, -f)))
    for x, z, s in screws:
        add("fasteners", f"Vít nắp ổ M{k}", pin(x, z, s, k / 2, face - 12, face + plate).union(pin(x, z, s, .8 * k, face + plate, face + plate + .7 * k)))
    add("fasteners", "Nút thông hơi M20", rod(20, aw, 0, i["top"], zt).union(rod(14, aw, 0, zt, zt + 6)).union(rod(24, aw, 0, zt + 6, zt + 18)))
    add("fasteners", "Nút tháo dầu M16", along(16, i["x1"], ex).union(along(22, ex, ex + 9)))
    return out


def _cover(c, off, y):
    r1, r2, t1, t2, m1, m2 = cover(c, off)
    p = cq.Workplane("XZ", origin=(0, y, 0)).moveTo(-r1, 0).threePointArc(m1, t1).lineTo(*t2).threePointArc(m2, (c["aw"] + r2, 0)).close()
    return p.extrude(2 * y)


def _bearing(b):
    d, D, B = b["d"] / 2, b["D"] / 2, b["B"] / 2
    h, mid, r = D - d, (D + d) / 2, 0.3 * (D - d)
    s = ring(d, d + .32 * h, -B, B).union(ring(D - .32 * h, D, -B, B))
    s = s.cut(cq.Workplane("XY").center(mid, 0).circle(r * 1.02).revolve(360, (-mid, 0, 0), (-mid, 1, 0)))
    n = int(pi * mid / (r * 1.25))
    balls = [cq.Workplane("XY").sphere(r).translate((mid * cos(2 * pi * k / n), 0, mid * sin(2 * pi * k / n))).val() for k in range(n)]
    return cq.Workplane(obj=cq.Compound.makeCompound([*s.solids().vals(), *balls]))


def plain(s):
    """Names without accents: STEP readers disagree on anything beyond ASCII."""
    s = s.replace("Đ", "D").replace("đ", "d").replace("Ø", "D")
    return "".join(c for c in normalize("NFD", s) if ord(c) < 128)


def write(rec, step, glb):
    """Names carry the part, so the page and the checker can trace a solid back to the record."""
    parts = build(rec)
    asm = cq.Assembly(name="hop-giam-toc")
    for n, (part, name, s) in enumerate(parts):
        asm.add(s, name=f"{n:03d}|{part}|{plain(name)}", color=cq.Color(*COLOR[part]))
    asm.export(str(step))
    asm.export(str(glb), tolerance=0.15, angularTolerance=0.3)
    return parts
