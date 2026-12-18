"""Input shaft with its integral pinion, the wheel blank, the housing and the parts list."""
from math import atan2, ceil, cos, pi, sin, sqrt

from . import tables as t

GAP = 20  # pinion/hub face to bearing face, as on the output shaft


def add(r, b, pin):
    _input(r, b, pin)
    _wheel(r)
    _case(r)
    _bom(r)


def _input(r, b, pin):
    from .calc import OVERLOAD, DesignError, _why, deflection, reactions, safety, static
    V = {k: v["value"] for k, v in r["values"].items()}
    mat, m, t1, n1 = t.MATERIAL[r["material"]], V["m"], V["t1"], b["n_in_rpm"]
    g = "Input shaft"
    da = r.put(g, "da1", "Pinion tip diameter da1", V["d1"] + 2 * m, "mm", "d1 + 2m")
    df = r.put(g, "df1", "Pinion root diameter df1", V["d1"] - 2.5 * m, "mm", "d1 − 2.5m")
    b1 = r.put(g, "b1", "Pinion face width b1", V["bw"] + 5, "mm", "bw + 5")
    dt = r.put(g, "in_dt", "Input coupling pin circle", next(D for T, D in t.COUPLING if t1 / 1000 <= T), "mm", "selected by torque", True)
    fk = r.put(g, "in_fk", "Input coupling force", 0.25 * 2 * t1 / dt, "N", "0.25·2T1/Dt", True)
    d_min = r.put(g, "in_d_min", "Input shaft preliminary diameter", (t1 / (0.2 * mat["tau"])) ** (1 / 3), "mm", "∛(T1/(0.2[τ]))")
    ft, fr, hub, b_out = V["ft"], V["fr"], r["shaft"]["hub"], r["bearing"]["B"]

    def attempt(de):
        db = t.BEARING[pin["bearing_in"]][0] if "bearing_in" in pin else max(25, 5 * -(-(de + 3) // 5))
        if db < de + 3:
            raise ValueError(f"bearing {pin['bearing_in']} has d = {db} mm; at least {de + 3} mm is needed to leave a shoulder")
        ds = min(db + 7, int(df))
        if ds < db + 3:
            raise ValueError(f"pinion root diameter Ø{df:g} is not large enough above the bearing seat Ø{db}")
        lm = max(25, 5 * -(-1.6 * de // 5))
        names, l10 = [pin["bearing_in"]] if "bearing_in" in pin else [x for x, v in t.BEARING.items() if v[0] == db], 0
        for name in names:
            _, D, B, C = t.BEARING[name]
            side = hub / 2 + GAP - b1 / 2
            ends = [B + 2, side, b1, side, max(B, b_out) + 25, lm]
            xa, xg = 2 + B / 2, 2 + B + side + b1 / 2
            xb, xc = 2 * xg - xa, sum(ends) - lm / 2
            ra, rb, mg, mb = reactions(xa, xg, xb, xc, ft, fr, fk)
            l10 = (C * 1000 / (1.3 * max(ra, rb))) ** 3 * 1e6 / (60 * n1)
            if l10 >= b["life_h"]:
                break
        else:
            raise ValueError(f"bearing {', '.join(names)} life is only {l10:.0f} h, {b['life_h']:g} h required" if names else f"no bearing with d = {db} mm in the table")
        steps, x = [], 0
        for role, d, L in zip(("in_bearing_a", "in_collar_a", "in_pinion", "in_collar_b", "in_bearing_b", "in_coupling"), (db, ds, da, ds, db, de), ends):
            tol = None if "collar" in role else {"fit": "h8", "dev": t.h8(d)} if role == "in_pinion" else {"fit": "k6", "dev": t.k6(d)}
            steps.append({"role": role, "d": d, "x": x, "l": L, "tol": tol} | ({"d_bend": df} if role == "in_pinion" else {}))
            x += L
        k = t.key_for(de)
        lk = t.at_most(t.KEY_LENGTH, lm - 7)
        yg, slope = deflection(steps, xa, xg, xb, xc, ft, fr, fk)
        checks = [("Fatigue safety factor at pinion", safety(df, mg, t1, None, mat, "teeth"), 2.5, "", False),
                  ("Fatigue safety factor at input shaft bearing", safety(db, mb, t1, None, mat), 2.5, "", False),
                  ("Fatigue safety factor at input shaft coupling", safety(de, fk * lm / 2, t1, k, mat), 2.5, "", False),
                  ("Input shaft bearing life L10h", l10, b["life_h"], "h", False),
                  ("Key crushing at input shaft coupling", 2 * t1 / (de * (lk - k[0]) * (k[1] - k[2])), 100, "MPa", True),
                  ("Key shear at input shaft coupling", 2 * t1 / (de * (lk - k[0]) * k[0]), 40, "MPa", True),
                  ("Input shaft deflection at pinion", yg, 0.01 * m, "mm", True), ("Input shaft slope at bearing", slope, 0.005, "rad", True),
                  ("Input shaft overload", OVERLOAD * max(static(df, mg, t1), static(db, mb, t1), static(de, fk * lm / 2, t1)), 0.8 * mat["sy"], "MPa", True)]
        off = round((lm - lk) / 2)
        key = {"tag": "B", "step": 5, "b": k[0], "h": k[1], "t1": k[2], "l": lk, "x": steps[5]["x"] + off, "offset": off, "d": de,
               "b_dev": t.n9(k[0]), "depth": de - k[2], "depth_dev": (0, -0.1 if k[2] <= 4 else -0.2)}
        vol = sum(pi / 4 * (V["d1"] if s["role"] == "in_pinion" else s["d"]) ** 2 * s["l"] for s in steps) - k[0] * k[2] * (lk - k[0] + pi / 4 * k[0])
        return {"checks": checks, "bearing": {"name": name, "d": db, "D": D, "B": B, "C_kN": C},
                "shaft": {"steps": steps, "keys": [key], "length": x, "chamfer": 2, "fillet": 1, "mass_kg": vol * 7.85e-6, "material": mat["name"]},
                "values": {"in_ra": ("Input shaft reaction, blind-cap bearing", ra, "N", "as for the output shaft"), "in_rb": ("Input shaft reaction, coupling-end bearing", rb, "N", "as for the output shaft"),
                           "in_mg": ("Bending moment at pinion", mg, "N·mm", "resultant of two planes"), "in_mb": ("Bending moment at input shaft bearing", mb, "N·mm", "Fk·(xC − xB)"),
                           "in_yg": ("Deflection at pinion", yg, "mm", "M/(EI) integrated step by step")}}

    why = []
    for de in [pin["d_in_coupling"]] if "d_in_coupling" in pin else [d for d in t.DIAMETER if d >= d_min - 1e-9]:
        try:
            s = attempt(de)
            bad = _why(s["checks"])
        except ValueError as e:
            bad = str(e)
        if not bad:
            break
        why.append(f"with Ø{de} at the coupling: {bad}")
    else:
        raise DesignError("no input shaft layout meets the requirements. Closest attempt, " + (why[0] if why else "no diameter in the series"))
    for c in s["checks"]:
        r.check(*c)
    for k, (name, val, unit, how) in s["values"].items():
        r.put(g, k, name, val, unit, how)
    r["input"] = {"bearing": s["bearing"], "shaft": s["shaft"]}


def _wheel(r):
    V = {k: v["value"] for k, v in r["values"].items()}
    g, m, key = "Gear wheel", V["m"], r["shaft"]["keys"][0]
    da = r.put(g, "da2", "Wheel tip diameter da2", V["d2"] + 2 * m, "mm", "d2 + 2m")
    df = r.put(g, "df2", "Wheel root diameter df2", V["d2"] - 2.5 * m, "mm", "d2 − 2.5m")
    bore, hub = key["d"], r["shaft"]["hub"]
    hd = 5 * ceil(1.6 * bore / 5)
    rim = 5 * int((df - 2 * max(10, 3 * m)) / 5)
    web = max(10, round(0.3 * V["bw"]))
    if rim - hd < 40:  # too small to lighten: plain disc
        rim = web = 0
    t2 = t.key_for(bore)[3]
    r["wheel"] = {"z": V["z2"], "m": m, "d": V["d2"], "da": da, "df": df, "b": V["bw"], "bore": bore, "bore_dev": t.h7_hole(bore), "da_dev": t.h8(da),
                  "hub_d": hd, "hub_l": hub, "rim": rim, "web": web, "holes": 6 if rim else 0, "hole_d": 5 * int((rim - hd) / 2 * 0.6 / 5) if rim else 0,
                  "hole_pcd": (rim + hd) / 2 if rim else 0, "chamfer": 2, "key_b": key["b"], "key_dev": t.js9(key["b"]), "key_t2": t2,
                  "depth": round(bore + t2, 1), "depth_dev": (0.2 if key["t1"] > 4 else 0.1, 0), "material": r["shaft"]["material"]}
    disc = lambda d, L: pi / 4 * d**2 * L
    vol = disc(V["d2"], V["bw"]) + disc(hd, hub - V["bw"]) - disc(bore, hub) - key["b"] * t2 * hub
    if rim:
        vol -= (V["bw"] - web) * pi / 4 * (rim**2 - hd**2) + 6 * disc(r["wheel"]["hole_d"], web)
    r["wheel"]["mass_kg"] = vol * 7.85e-6
    if hd > df - 2 * 2.5 * m:
        raise ValueError(f"hub Ø{hd} is too large for the wheel root diameter Ø{df:g}")


def _case(r):
    from .calc import DesignError
    V = {k: v["value"] for k, v in r["values"].items()}
    g, aw, bo, bi = "Housing", V["aw"], r["bearing"], r["input"]["bearing"]
    wall = r.put(g, "wall", "Housing wall thickness δ", max(8, ceil(0.03 * aw + 3)), "mm", "0.03aw + 3, minimum 8")
    over = min(18, int((aw - (bo["D"] + bi["D"]) / 2 - 2) / 2))
    r.check("Clearance between bearing caps", aw - (bo["D"] + bi["D"]) / 2 - 2 * over, 2, "mm", False)
    if over < 12:
        raise DesignError(f"centre distance {aw} mm leaves no room for the bearing caps Ø{bo['D']} and Ø{bi['D']}")
    half = r["shaft"]["hub"] / 2 + GAP  # bearing inner faces
    bolt = 10 if aw <= 125 else 12 if aw <= 200 else 16 if aw <= 315 else 20
    # the nuts between the output boss and the end wall need this much flange outside the side wall
    nut = wall - GAP / 2 + 1.9 * bolt + 1
    face, plate = half + max(bo["B"], bi["B"]) + 5, 8
    if half + nut > face and nut <= bo["B"] + 12:
        face = half + min(ceil(nut), bo["B"] + 12)
    r.check("Clearance from bearing cap to coupling", half + bo["B"] + 25 - face - plate, 5, "mm", False)
    inner = {"y": half - GAP / 2, "x0": -(max(V["da1"], bi["D"]) / 2 + 10), "x1": aw + V["da2"] / 2 + 10, "top": V["da2"] / 2 + 10, "bottom": -(V["da2"] / 2 + 30)}
    base = 15
    h = r.put(g, "height", "Shaft centre height", ceil(-inner["bottom"] + wall + base), "mm", "wheel tip radius + 30 to sump floor + wall + base")
    r["case"] = {"aw": aw, "wall": wall, "inner": inner, "half": half, "face": face, "plate": plate, "over": over, "base": base, "height": h, "bolt": bolt,
                 "flange": bolt + 4, "rim": 2 * bolt + 8, "screw": 6 if over < 16 else 8, "seal": 8}
    r["case"]["bolts"] = _bolts(r)
    xg = lambda sh, i: sh["steps"][i]["x"] + sh["steps"][i]["l"] / 2
    so, si = r["shaft"], r["input"]["shaft"]
    c = r["case"]
    c["axial_in"], c["axial_out"] = xg(si, 2), 2 + bo["B"] + GAP + so["hub"] / 2  # shaft end to gear centre
    ends = wall + c["rim"]
    c["size"] = {"length": inner["x1"] - inner["x0"] + 2 * ends, "width": si["length"] - c["axial_in"] + so["length"] - c["axial_out"], "height": h + inner["top"] + wall}


def cover(c, off=0):
    """Profile above the split plane: two circles and their common tangent. -> (r1, r2, tangent points, middle of each arc)."""
    aw, r1, r2 = c["aw"], off - c["inner"]["x0"], c["inner"]["x1"] - c["aw"] + off
    nx = (r1 - r2) / aw
    n = atan2(sqrt(1 - nx * nx), nx)
    at = lambda x, r, a: (x + r * cos(a), r * sin(a))
    return r1, r2, at(0, r1, n), at(aw, r2, n), at(0, r1, (n + pi) / 2), at(aw, r2, n / 2)


def seal_od(shaft_d, D):
    return min(shaft_d + 20, D - 10)


def _bolts(r):
    """Positions (across, axial) of the joint bolts: on the flange corners, clear of both bearing bosses."""
    c, i = r["case"], r["case"]["inner"]
    w = c["wall"] + c["rim"] / 2
    ys = (c["bolt"] - c["face"], c["face"] - c["bolt"])  # nut clears the side wall
    xs = [i["x0"] - w, i["x1"] + w]
    ends = [(-1, r["input"]["bearing"]["D"] / 2), (1, r["bearing"]["D"] / 2)]
    free0, free1 = c["aw"] + ends[1][1] + c["over"], i["x1"]
    if free1 - free0 > 2.5 * c["bolt"] and c["face"] - 1.9 * c["bolt"] >= i["y"] + c["wall"]:  # room beside the boss and outside the side wall
        xs.insert(1, (free0 + free1) / 2)
    return [[x, y] for x in xs for y in ys]


def _bom(r):
    bo, bi, w, c = r["bearing"], r["input"]["bearing"], r["wheel"], r["case"]
    s1, s2 = (x["steps"][-2]["d"] for x in (r["input"]["shaft"], r["shaft"]))
    ka, kb = r["shaft"]["keys"]
    kc = r["input"]["shaft"]["keys"][0]
    steel = r["shaft"]["material"]
    L = c["flange"] * 2 + 1.5 * c["bolt"]
    rows = [("case", "Lower housing", 1, "Grey cast iron"), ("case", "Housing cover", 1, "Grey cast iron"), ("in_shaft", f"Input shaft, z = {r['values']['z1']['value']}", 1, steel),
            ("shaft", "Output shaft", 1, steel), ("wheel", f"Gear wheel, z = {w['z']}", 1, steel), ("brg_in", f"Ball bearing {bi['name']}", 2, ""), ("brg_out", f"Ball bearing {bo['name']}", 2, ""),
            ("caps", f"Blind bearing cap Ø{bi['D']}", 1, "Grey cast iron"), ("caps", f"Through bearing cap Ø{bi['D']}", 1, "Grey cast iron"), ("caps", f"Blind bearing cap Ø{bo['D']}", 1, "Grey cast iron"),
            ("caps", f"Through bearing cap Ø{bo['D']}", 1, "Grey cast iron"), ("caps", f"Shaft seal Ø{s1}", 1, "Rubber"), ("caps", f"Shaft seal Ø{s2}", 1, "Rubber"),
            ("bushing", f"Spacer Ø{s2}", 1, "Steel"), ("keys", f"Key {ka['b']}×{ka['h']}×{ka['l']}", 1, "C45 steel"), ("keys", f"Key {kb['b']}×{kb['h']}×{kb['l']}", 1, "C45 steel"),
            ("keys", f"Key {kc['b']}×{kc['h']}×{kc['l']}", 1, "C45 steel"), ("fasteners", f"Bolt M{c['bolt']}×{5 * ceil(L / 5)}", len(c["bolts"]), "Steel"),
            ("fasteners", f"Bearing cap screw M{c['screw']}×20", 16, "Steel"), ("fasteners", "Breather M20", 1, "Steel"), ("fasteners", "Oil drain plug M16", 1, "Steel")]
    r["bom"] = [{"n": i, "part": p, "name": n, "qty": q, "material": m} for i, (p, n, q, m) in enumerate(rows, 1)]
