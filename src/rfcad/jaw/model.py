"""3D model of the jaw crusher from the record: x from the fixed jaw toward the rear, y along the eccentric shaft, z up.

Every solid is built from record["geo"], the same numbers the drawings use. The pose is crank angle 0; the page moves it.
"""
from math import cos, pi, sin

import cadquery as cq

from ..model import plain
from . import tables as t

COLOR = {"frame": (.30, .40, .50), "fixed_jaw": (.42, .40, .38), "swing_jaw": (.42, .40, .38), "cheeks": (.55, .50, .44), "pitman": (.86, .52, .12),
         "ecc_shaft": (.75, .78, .82), "brg_main": (.88, .88, .90), "brg_pitman": (.88, .88, .90), "housings": (.24, .30, .36), "flywheel": (.20, .22, .25),
         "sheave": (.20, .22, .25), "keys": (.75, .30, .22), "toggle": (.80, .20, .16), "toggle_block": (.60, .62, .66), "wedges": (.95, .74, .16),
         "tension": (.55, .70, .25), "motor": (.15, .42, .70), "pulley": (.20, .22, .25), "belts": (.08, .08, .09), "motor_base": (.36, .38, .40)}


def prism(poly, y0, y1):
    """Profile in the x-z plane, extruded over y0…y1."""
    return cq.Workplane("XZ", origin=(0, y1, 0)).polyline([tuple(p) for p in poly]).close().extrude(y1 - y0)


def ring(c, r0, r1, y0, y1):
    w = cq.Workplane("XZ", origin=(c[0], y1, c[1])).circle(r1)
    return (w.circle(r0) if r0 else w).extrude(y1 - y0)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def xrod(r, x0, x1, y, z, r0=0):
    w = cq.Workplane("YZ", origin=(x0, y, z)).circle(r)
    return (w.circle(r0) if r0 else w).extrude(x1 - x0)


def _hull_circles(c1, r1, c2, r2, n=144):
    from .calc import _hull
    pts = [(c[0] + r * cos(2 * pi * k / n), c[1] + r * sin(2 * pi * k / n)) for c, r in ((c1, r1), (c2, r2)) for k in range(n)]
    return _hull(pts)


def wheel(g, O, side, grooves):
    """Flywheel or sheave on the shaft side `side` (+1 sheave, −1 flywheel)."""
    y, R = side * g["y"], g["D"] / 2 + 6
    hub, rim = g["hub"], g["rim"]
    s = ring(O, R - g["tr"], R, y - rim / 2, y + rim / 2)
    s = s.union(ring(O, g["hub_r"], R - g["tr"] + 1, y - g["web"] / 2, y + g["web"] / 2))
    s = s.union(ring(O, g["bore"] / 2, g["hub_r"] + 1, y - hub / 2, y + hub / 2))
    n, d, rc = g["holes"]
    for k in range(n):
        a = 2 * pi * (k + .5) / n
        s = s.cut(ring((O[0] + rc * cos(a), O[1] + rc * sin(a)), 0, d / 2, y - g["web"], y + g["web"]))
    if grooves:
        for c in _grooves(g["grooves"], y):
            s = s.cut(ring(O, R - t.GROOVE["depth"], R + 1, c - t.GROOVE["width"] / 2, c + t.GROOVE["width"] / 2))
    return s


def _grooves(z, yc):
    p = t.GROOVE["pitch"]
    return [yc - (z - 1) * p / 2 + k * p for k in range(z)]


def build(rec):
    """-> list of (part, name, solid)"""
    g, k = rec["geo"], rec["kin"]
    O, E0 = k["O"], k["E0"]
    fy = g["frame_y"]
    yi, tp, W = fy["yi"], fy["tp"], fy["W"]
    yl = W / 2 - 5
    out = []
    add = lambda part, name, s: out.append((part, name, s))
    # frame
    nx0, nx1, nz0, nz1 = g["side_notch"]
    for s, nm in ((1, "Side plate, sheave side"), (-1, "Side plate, flywheel side")):
        y0, y1 = (yi, yi + tp) if s > 0 else (-yi - tp, -yi)
        p = prism(g["side"], y0, y1).cut(ring(O, 0, g["side_bore"][1], y0 - 1, y1 + 1)).cut(box(nx0, nx1, y0 - 1, y1 + 1, nz0 - 1, nz1))
        add("frame", nm, p)
    x0, x1, z0, z1 = g["front_wall"]
    add("frame", "Front wall", box(x0, x1, -yi, yi, z0, z1))
    x0, x1, z0, z1 = g["rear_wall"]
    rd = g["rod"]
    wall = box(x0, x1, -yi, yi, z0, z1)
    for s in (1, -1):
        wall = wall.cut(xrod(rd["d"] / 2 + 3, x0 - 1, x1 + 1, s * rd["y"], rd["z"]))
    add("frame", "Rear wall", wall)
    # jaws, cheeks, pitman
    add("fixed_jaw", "Fixed jaw liner", prism(g["fixed"], -yl, yl))
    add("swing_jaw", "Swing jaw liner", prism(g["swing"], -yl, yl))
    yc = W / 2
    for i, c in enumerate(g["cheeks"]):
        add("cheeks", f"Cheek plate {'lower' if i == 0 else 'upper'}, sheave side", prism(c, yc, yi))
        add("cheeks", f"Cheek plate {'lower' if i == 0 else 'upper'}, flywheel side", prism(c, -yi, -yc))
    c, rb = g["pitman_bore"]
    add("pitman", "Pitman", prism(g["pitman"], -yl, yl).cut(ring(c, 0, rb, -yl - 1, yl + 1)))
    # eccentric shaft
    steps, key = g["shaft"], g["key"]
    shaft = None
    for st in steps:
        for s in ((1,) if st["y0"] == 0 else (1, -1)):
            ya, yb = (st["y0"], st["y1"]) if s > 0 else (-st["y1"], -st["y0"])
            if st["y0"] == 0:
                ya = -st["y1"]
            cx = O[0] + st["off"]
            part = ring((cx, O[1]), 0, st["d"] / 2, ya, yb)
            shaft = part if shaft is None else shaft.union(part)
    seat = steps[-1]
    yk = (seat["y0"] + seat["y1"]) / 2
    keys = []
    for s in (1, -1):
        for up in (1, -1):
            zb = O[1] + up * (seat["d"] / 2 - key["t1"])
            ya, yb = s * yk - key["l"] / 2, s * yk + key["l"] / 2
            zz = (zb, zb + key["h"]) if up > 0 else (zb - key["h"], zb)
            shaft = shaft.cut(box(O[0] - key["b"] / 2, O[0] + key["b"] / 2, ya, yb, *((zb, zb + 2 * key["h"]) if up > 0 else (zb - 2 * key["h"], zb))))
            keys.append(box(O[0] - key["b"] / 2, O[0] + key["b"] / 2, ya, yb, *zz))
    add("ecc_shaft", "Eccentric shaft", shaft)
    # bearings and housings
    j = rec["values"]
    bm, bp = t.BEARING[j["bearing_main"]["value"]], t.BEARING[j["bearing_pitman"]["value"]]
    hs = g["housing"]
    for s, side in ((1, "sheave side"), (-1, "flywheel side")):
        y0, y1 = (yi, yi + bm[2]) if s > 0 else (-yi - bm[2], -yi)
        add("brg_main", f"Main bearing, {side}", ring(O, bm[0] / 2, bm[1] / 2, y0, y1))
        y0, y1 = (yl - bp[2], yl) if s > 0 else (-yl, -yl + bp[2])
        add("brg_pitman", f"Pitman bearing, {side}", ring(E0, bp[0] / 2, bp[1] / 2, y0, y1))
        ya, yb = sorted((s * hs["y0"], s * hs["y1"]))
        add("housings", f"Main bearing housing, {side}", ring(O, bm[1] / 2, hs["r"], ya, yb))
        ya, yb = sorted((s * hs["y1"], s * (hs["y1"] + hs["cap"])))
        add("housings", f"Bearing end cap, {side}", ring(O, (bm[0] - 10) / 2 + 2, hs["r"], ya, yb))
    # flywheel and sheave, each with two keyways in the hub
    wg = g["wheel"]
    for s, part, nm in ((-1, "flywheel", "Flywheel"), (1, "sheave", "Sheave")):
        w = wheel(wg, O, s, part == "sheave")
        for up in (1, -1):
            zb = O[1] + up * (wg["bore"] / 2 - key["t1"])
            ya, yb = s * yk - wg["hub"], s * yk + wg["hub"]
            zz = (zb, zb + key["h"] + 0.5) if up > 0 else (zb - key["h"] - 0.5, zb)
            w = w.cut(box(O[0] - key["b"] / 2, O[0] + key["b"] / 2, min(ya, yb), max(ya, yb), *zz))
        add(part, nm, w)
    for i, kk in enumerate(keys):
        add("keys", f"Key {i + 1}", kk)
    # toggle, block, wedges
    add("toggle", "Toggle plate", prism(g["toggle"], -yl, yl))
    add("toggle_block", "Toggle block", prism(g["toggle_block"], -yi + 1, yi - 1))
    for i, w in enumerate(g["wedges"]):
        add("wedges", f"Adjustment wedge {'lower' if i == 0 else 'upper'}", prism(w, -yi + 1, yi - 1))
    # tension rods and springs
    sp = g["spring"]
    nut = 1.2 * rd["d"]
    for s in (1, -1):
        y = s * rd["y"]
        add("tension", f"Tension rod, {'+' if s > 0 else '−'}y", xrod(rd["d"] / 2, rd["x0"], rd["end"], y, rd["z"]))
        add("tension", f"Tension spring, {'+' if s > 0 else '−'}y", spring(sp, y, rd["z"]))
        xw = sp["x0"] + sp["len"]
        add("tension", f"Spring washer, {'+' if s > 0 else '−'}y", xrod(sp["D"] / 2 + sp["d"] / 2 + 12, xw, xw + 12, y, rd["z"], rd["d"] / 2 + 1))
        add("tension", f"Nut, {'+' if s > 0 else '−'}y", cq.Workplane("YZ", origin=(xw + 12, y, rd["z"])).polygon(6, 1.7 * rd["d"]).circle(rd["d"] / 2).extrude(nut))
    # drive: motor pulley, belts, motor, slide base
    m, pl = g["motor"], g["pulley"]
    M = (m["x"], m["z"])
    yp = pl["y"]
    pul = ring(M, pl["bore"] / 2, pl["D"] / 2 + 6, yp - pl["w"] / 2, yp + pl["w"] / 2)
    for c in _grooves(wg["grooves"], yp):
        pul = pul.cut(ring(M, pl["D"] / 2 + 6 - t.GROOVE["depth"], pl["D"] / 2 + 7, c - t.GROOVE["width"] / 2, c + t.GROOVE["width"] / 2))
    add("pulley", "Motor pulley", pul)
    bw, bh = t.GROOVE["belt_w"], t.GROOVE["belt_h"]
    for i, c in enumerate(_grooves(wg["grooves"], yp)):
        outer = _hull_circles(O, wg["D"] / 2 + bh / 2, M, pl["D"] / 2 + bh / 2)
        inner = _hull_circles(O, wg["D"] / 2 - bh / 2, M, pl["D"] / 2 - bh / 2)
        add("belts", f"V-belt {i + 1}", prism(outer, c - bw / 2, c + bw / 2).cut(prism(inner, c - bw / 2 - 1, c + bw / 2 + 1)))
    yf = yp - pl["w"] / 2 - 40
    y0 = yf - m["len"]
    body = ring(M, 0, m["R"], y0, yf).union(ring(M, 0, m["d"] / 2, yf - 1, yp + pl["w"] / 2))
    body = body.union(box(M[0] - 0.8 * m["R"], M[0] + 0.8 * m["R"], y0 + 0.08 * m["len"], yf - 0.08 * m["len"], M[1] - m["H"], M[1] - 0.6 * m["R"]))
    body = body.union(box(M[0] - 0.35 * m["R"], M[0] + 0.35 * m["R"], y0 + 0.4 * m["len"], y0 + 0.7 * m["len"], M[1] + 0.9 * m["R"], M[1] + 1.25 * m["R"]))
    for f in range(8):  # cooling fins
        a = pi * (f + 0.5) / 8
        body = body.union(box(-0.012 * m["R"], 0.012 * m["R"], y0 + 0.05 * m["len"], yf - 0.05 * m["len"], 0, 0.1 * m["R"])
                          .translate((0, 0, m["R"] * 0.95)).rotate((0, 0, 0), (0, 1, 0), -90 + 180 * (f + 0.5) / 8 - 90).translate((M[0], 0, M[1])))
    add("motor", "Motor", body)
    zg = g["zg"]
    add("motor_base", "Motor slide base", box(M[0] - 1.3 * m["R"], M[0] + 1.3 * m["R"], y0 - 60, yf + 20, zg, zg + m["base_h"]))
    return out


def spring(sp, y, z):
    D, d, n, L = sp["D"], sp["d"], sp["n"], sp["len"]
    h = L - d - 1
    turns = n + 2
    helix = cq.Wire.makeHelix(pitch=h / turns, height=h, radius=D / 2, center=cq.Vector(sp["x0"] + d / 2 + 0.5, y, z), dir=cq.Vector(1, 0, 0))
    start, tan = helix.startPoint(), helix.tangentAt(0)
    prof = cq.Workplane(cq.Plane(origin=start, xDir=(start - cq.Vector(start.x, y, z)).normalized(), normal=tan)).circle(d / 2 * 0.97)
    return prof.sweep(cq.Workplane().add(helix), isFrenet=True)


def write(rec, step, glb):
    parts = build(rec)
    asm = cq.Assembly(name="jaw-crusher")
    for n, (part, name, s) in enumerate(parts):
        asm.add(s, name=f"{n:03d}|{part}|{plain(name)}", color=cq.Color(*COLOR[part]))
    asm.export(str(step))
    asm.export(str(glb), tolerance=0.4, angularTolerance=0.3)
    return parts
