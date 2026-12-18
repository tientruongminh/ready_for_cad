"""Deterministic design of a single-stage spur gear reducer and its output shaft.

Everything downstream (sheet, report, check) reads the returned record; nothing recomputes.
"""
from math import cos, pi, radians, sin, sqrt, tan

from . import body, tables as t

BOOK = "Trinh Chat, Le Van Uyen, Calculation and Design of Mechanical Drive Systems (Vietnamese textbook)"
LIMITS = {"p_out_kw": (0.5, 30), "n_in_rpm": (500, 3000), "ratio": (2, 6), "life_h": (1000, 100000)}


# choices a designer may pin; everything else follows from the calculation
CHOICES = {
    "aw": ("Centre distance", "mm", t.CENTRE), "psi_ba": ("Face width ratio ψba", "", [0.25, 0.3, 0.315, 0.35, 0.4, 0.45, 0.5]),
    "d_coupling": ("Coupling seat diameter", "mm", t.DIAMETER), "l_coupling": ("Coupling seat length", "mm", list(range(30, 165, 5))),
    "d_gear": ("Wheel seat diameter", "mm", t.DIAMETER), "bearing": ("Output shaft bearing", "", list(t.BEARING)),
    "material": ("Shaft and gear material", "", list(t.MATERIAL)), "d_in_coupling": ("Input shaft coupling seat diameter", "mm", t.DIAMETER),
    "bearing_in": ("Input shaft bearing", "", list(t.BEARING)),
}

# drawing part -> name, calculated values and checks that belong to it
PARTS = {
    "shaft": ("Output shaft", ["n2", "t2", "d_min", "sigma_b", "span", "yg"], ["Output shaft deflection at wheel", "Output shaft slope at bearing", "Output shaft overload"]),
    "bearing_a": ("Bearing seat A", ["ra"], ["Bearing life L10h"]),
    "collar": ("Shoulder", [], []),
    "gear": ("Wheel seat", ["aw", "m", "z1", "z2", "bw", "d2", "ft", "fr", "mg"], ["Fatigue safety factor at wheel"]),
    "bearing_b": ("Bearing seat B", ["rb", "mb"], ["Fatigue safety factor at bearing B", "Bearing life L10h"]),
    "coupling": ("Coupling seat", ["t2", "tau_allow", "d_min", "dt", "fk"], ["Fatigue safety factor at coupling"]),
    "key_A": ("Keyway A (wheel)", ["t2"], ["Key crushing at wheel", "Key shear at wheel"]),
    "key_B": ("Keyway B (coupling)", ["t2"], ["Key crushing at coupling", "Key shear at coupling"]),
    "in_shaft": ("Input shaft", ["t1", "in_d_min", "sigma_b", "in_yg"], ["Input shaft deflection at pinion", "Input shaft slope at bearing", "Input shaft overload"]),
    "in_bearing_a": ("Input shaft: bearing seat, blind-cap end", ["in_ra"], ["Input shaft bearing life L10h"]),
    "in_collar_a": ("Input shaft: left shoulder", [], []),
    "in_pinion": ("Input shaft: integral pinion", ["m", "z1", "d1", "da1", "df1", "b1", "ft", "fr", "in_mg"], ["Contact stress σH", "Pinion bending stress σF1", "Fatigue safety factor at pinion"]),
    "in_collar_b": ("Input shaft: right shoulder", [], []),
    "in_bearing_b": ("Input shaft: bearing seat, coupling end", ["in_rb", "in_mb"], ["Fatigue safety factor at input shaft bearing", "Input shaft bearing life L10h"]),
    "in_coupling": ("Input shaft: coupling seat", ["t1", "in_dt", "in_fk"], ["Fatigue safety factor at input shaft coupling"]),
    "in_key_B": ("Input shaft: keyway", ["t1"], ["Key crushing at input shaft coupling", "Key shear at input shaft coupling"]),
    "wheel": ("Gear wheel", ["m", "z2", "d2", "da2", "df2", "bw", "hb2"], ["Contact stress σH", "Wheel bending stress σF2", "Contact overload", "Wheel bending overload"]),
    "brg_out": ("Output shaft bearings", ["ra", "rb"], ["Bearing life L10h"]),
    "brg_in": ("Input shaft bearings", ["in_ra", "in_rb"], ["Input shaft bearing life L10h"]),
    "case": ("Housing", ["wall", "height", "aw"], ["Clearance between bearing caps", "Clearance from bearing cap to coupling"]),
    "caps": ("Bearing caps and seals", [], ["Clearance between bearing caps"]),
    "bushing": ("Spacer", [], []),
    "keys": ("Keys", [], ["Key crushing at wheel", "Key crushing at coupling", "Key crushing at input shaft coupling"]),
    "fasteners": ("Fasteners", [], []),
    "sheet": ("Title block and technical requirements", [], []),
}


class DesignError(ValueError):
    pass


OVERLOAD = 2.2  # peak over rated torque at start-up, assumed


class Record(dict):
    def put(self, group, key, name, value, unit="", how="", assumed=False):
        self["values"][key] = {"group": group, "name": name, "value": value, "unit": unit, "how": how, "assumed": assumed}
        return value

    def check(self, name, value, limit, unit, at_most):
        self["checks"].append({"name": name, "value": value, "limit": limit, "unit": unit, "sense": "≤" if at_most else "≥",
                               "ok": value <= limit if at_most else value >= limit})


def design(brief, choices=None):
    b, pin = {}, {k: v for k, v in (choices or {}).items() if v is not None}
    for k, (lo, hi) in LIMITS.items():
        v = brief.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise DesignError(f"missing input: {k}")
        if not lo <= v <= hi:
            raise DesignError(f"{k} = {v} is outside the supported range {lo}…{hi}")
        b[k] = v
    for k, v in pin.items():
        if k not in CHOICES:
            raise DesignError(f"cannot be adjusted: {k}")
        if v not in CHOICES[k][2]:
            raise DesignError(f"{CHOICES[k][0]} = {v} is not in the supported series: {', '.join(map(str, CHOICES[k][2]))}")
    r = Record(brief=b, choices=pin, values={}, checks=[])
    try:
        _gears(r, b, pin)
        _shaft(r, b, pin)
        body.add(r, b, pin)
    except ValueError as e:
        raise DesignError(str(e)) from e
    failed = [c["name"] for c in r["checks"] if not c["ok"]]
    if failed:
        raise DesignError("strength checks failed: " + ", ".join(failed))
    r["parts"] = {k: {"name": n, "values": v, "checks": c} for k, (n, v, c) in PARTS.items()}
    return r


def _why(checks):
    """Failing checks as text, from (name, value, limit, unit, at_most) tuples."""
    num = lambda x: f"{x:.4g}"
    return "; ".join(f"{n} = {num(v)} {u}".rstrip() + f", required {'≤' if most else '≥'} {num(lim)} {u}".rstrip()
                     for n, v, lim, u, most in checks if (v > lim if most else v < lim))


def _gears(r, b, pin):
    g = "Kinematics"
    eta = r.put(g, "eta", "Overall efficiency η", 0.97 * 0.99**2, "", "0.97 (gear mesh) · 0.99² (two bearing pairs)", True)
    p2 = r.put(g, "p2", "Output shaft power P2", b["p_out_kw"], "kW", "brief")
    p1 = r.put(g, "p1", "Input shaft power P1", p2 / eta, "kW", "P2/η")
    t1 = r.put(g, "t1", "Input shaft torque T1", 9.55e6 * p1 / b["n_in_rpm"], "N·mm", "9.55·10⁶·P1/n1")

    r.put(g, "p_motor", "Minimum motor power", t.at_least(t.MOTOR, p1), "kW", "standard series ≥ P1")

    g = "Gears"
    r["material"] = pin.get("material", "45")
    mat = t.MATERIAL[r["material"]]
    steel = mat["name"] + ", quenched and tempered"
    hb1 = r.put(g, "hb1", "Pinion hardness", mat["hb"][0], "HB", steel, True)
    hb2 = r.put(g, "hb2", "Wheel hardness", mat["hb"][1], "HB", steel, True)
    sh = r.put(g, "sh_allow", "Allowable contact stress [σH]", (2 * hb2 + 70) / 1.1 * 0.95, "MPa", "(2HB2+70)/1.1 · ZR=0.95; KHL=1", True)
    sf = [r.put(g, f"sf_allow{i}", f"Allowable bending stress [σF{i}]", 1.8 * hb / 1.75, "MPa", f"1.8HB{i}/1.75; KFL=1", True) for i, hb in ((1, hb1), (2, hb2))]
    psi = r.put(g, "psi_ba", "Face width ratio ψba", pin.get("psi_ba", 0.4), "", "designer's choice" if "psi_ba" in pin else BOOK, "psi_ba" not in pin)
    khb = r.put(g, "khb", "Load distribution factor KHβ", 1.05, "", "gear symmetric between the bearings", True)
    kfb = r.put(g, "kfb", "Load distribution factor KFβ", 1.10, "", "gear symmetric between the bearings", True)
    u = b["ratio"]
    a_min = r.put(g, "aw_min", "Minimum centre distance", 49.5 * (u + 1) * (t1 * khb / (sh**2 * u * psi)) ** (1 / 3), "mm", "49.5(u+1)·∛(T1·KHβ/([σH]²·u·ψba))")

    why = ""
    for aw in [pin["aw"]] if "aw" in pin else [a for a in t.CENTRE if a >= a_min]:
        c = _gear_try(aw, u, t1, psi, khb, kfb, b["n_in_rpm"])
        why = "no suitable module and tooth numbers" if not c else _why(
            [("contact stress σH", c["sh"], sh, "MPa", True), ("bending stress σF1", c["sf1"], sf[0], "MPa", True), ("bending stress σF2", c["sf2"], sf[1], "MPa", True)])
        if not why:
            break
    else:
        raise DesignError(f"centre distance {pin['aw']} mm: {why}" if "aw" in pin else "no gear set passes the strength checks within the available centre distances")
    r.put(g, "aw", "Centre distance a_w", aw, "mm", "designer's choice" if "aw" in pin else "smallest standard value that passes")
    for key, name, unit, how in (
        ("m", "Module m", "mm", "standard series, (0.01…0.02)aw"), ("z1", "Number of teeth z1", "", "2aw/(m(u+1)), rounded"),
        ("z2", "Number of teeth z2", "", "2aw/m − z1"), ("u_real", "Actual ratio", "", "z2/z1"),
        ("bw", "Face width bw", "mm", "ψba·aw"), ("d1", "Pitch diameter d1", "mm", "m·z1"),
        ("d2", "Pitch diameter d2", "mm", "m·z2"), ("v", "Pitch line velocity v", "m/s", "π·d1·n1/60000"),
        ("g0", "Pitch deviation factor g0", "", "accuracy grade 8")):
        r.put(g, key, name, c[key], unit, how, key == "g0")
    r.check("Contact stress σH", c["sh"], sh, "MPa", True)
    r.check("Pinion bending stress σF1", c["sf1"], sf[0], "MPa", True)
    r.check("Wheel bending stress σF2", c["sf2"], sf[1], "MPa", True)
    kq = r.put("Overload", "kqt", "Start-up overload factor Kqt", OVERLOAD, "", "motor Tmax/T", True)
    r.put("Overload", "sy", "Yield strength σch", mat["sy"], "MPa", steel, True)
    r.check("Contact overload", c["sh"] * sqrt(kq), 2.8 * mat["sy"], "MPa", True)
    r.check("Pinion bending overload", c["sf1"] * kq, 0.8 * mat["sy"], "MPa", True)
    r.check("Wheel bending overload", c["sf2"] * kq, 0.8 * mat["sy"], "MPa", True)
    r.check("Ratio deviation", abs(c["u_real"] / u - 1) * 100, 4, "%", True)


def _gear_try(aw, u, t1, psi, khb, kfb, n1):
    for m in reversed([m for m in t.MODULE if 0.01 * aw <= m <= 0.02 * aw]):
        zs = 2 * aw / m
        if abs(zs - round(zs)) > 1e-9:
            continue
        zs = round(zs)
        z1 = round(zs / (u + 1))
        z2 = zs - z1
        ur = z2 / z1
        if z1 >= 18 and abs(ur / u - 1) <= 0.04:
            break
    else:
        return None
    bw, d1 = round(psi * aw), m * z1
    v = pi * d1 * n1 / 60000
    g0 = 56 if m <= 3.55 else 61
    eps = 1.88 - 3.2 * (1 / z1 + 1 / z2)
    khv = 1 + 0.006 * g0 * v * sqrt(aw / ur) * bw * d1 / (2 * t1 * khb)
    kfv = 1 + 0.016 * g0 * v * sqrt(aw / ur) * bw * d1 / (2 * t1 * kfb)
    sh = 274 * sqrt(2 / sin(radians(40))) * sqrt((4 - eps) / 3) * sqrt(2 * t1 * khb * khv * (ur + 1) / (bw * ur * d1**2))
    yf1, yf2 = 3.47 + 13.2 / z1, 3.47 + 13.2 / z2
    sf1 = 2 * t1 * kfb * kfv * yf1 / (eps * bw * d1 * m)
    return dict(m=m, z1=z1, z2=z2, u_real=ur, bw=bw, d1=d1, d2=m * z2, v=v, g0=g0, sh=sh, sf1=sf1, sf2=sf1 * yf2 / yf1)


def _shaft(r, b, pin):
    V = {k: v["value"] for k, v in r["values"].items()}
    g = "Output shaft"
    n2 = r.put(g, "n2", "Output shaft speed n2", b["n_in_rpm"] / V["u_real"], "rpm", "n1/actual u")
    t2 = r.put(g, "t2", "Output shaft torque T2", 9.55e6 * V["p2"] / n2, "N·mm", "9.55·10⁶·P2/n2")
    ft = r.put(g, "ft", "Tangential force Ft", 2 * t2 / V["d2"], "N", "2T2/d2")
    fr = r.put(g, "fr", "Radial force Fr", ft * tan(radians(20)), "N", "Ft·tan20°")
    dt = r.put(g, "dt", "Coupling pin circle Dt", next((D for T, D in t.COUPLING if t2 / 1000 <= T), None), "mm", "selected by torque", True)
    if dt is None:
        raise DesignError("output shaft torque exceeds the coupling table")
    fk = r.put(g, "fk", "Coupling force Fk", 0.25 * 2 * t2 / dt, "N", "0.25·2T2/Dt", True)
    mat = t.MATERIAL[r["material"]]
    tau = r.put(g, "tau_allow", "Allowable torsional stress [τ]", mat["tau"], "MPa", "preliminary sizing", True)
    d_min = r.put(g, "d_min", "Preliminary diameter", (t2 / (0.2 * tau)) ** (1 / 3), "mm", "∛(T2/(0.2[τ]))")
    r.put(g, "sigma_b", "Tensile strength σb", mat["sb"], "MPa", mat["name"] + ", quenched and tempered", True)

    start = t.DIAMETER.index(t.at_least(t.DIAMETER, d_min))
    why = []
    for de in [pin["d_coupling"]] if "d_coupling" in pin else t.DIAMETER[start:]:
        try:
            s = _shaft_try(de, V["bw"], t2, ft, fr, fk, n2, b["life_h"], pin, mat, V["m"])
            bad = _why(s["checks"])
        except ValueError as e:
            bad = str(e)
        if not bad:
            break
        why.append(f"with Ø{de} at the coupling: {bad}")
    else:
        raise DesignError("no output shaft layout meets the requirements" + (". Closest attempt, " + why[0] if pin else " within the available diameters"))
    for c in s["checks"]:
        r.check(*c)
    for k, (name, val, unit, how) in s["values"].items():
        r.put(g, k, name, val, unit, how)
    r["bearing"], r["shaft"] = s["bearing"], s["shaft"]


def reactions(xa, xg, xb, xc, ft, fr, fk):
    """Largest bearing loads and gear moment; the coupling force may act either way."""
    span, ra, rb, mg = xb - xa, [], [], []
    for sgn in (1, -1):
        rbt = (ft * (xg - xa) + sgn * fk * (xc - xa)) / span
        rat = ft + sgn * fk - rbt
        ra.append(sqrt(rat**2 + (fr / 2) ** 2))
        rb.append(sqrt(rbt**2 + (fr / 2) ** 2))
        mg.append(sqrt((rat * (xg - xa)) ** 2 + (fr / 2 * (xg - xa)) ** 2))
    return max(ra), max(rb), max(mg), fk * (xc - xb)


def deflection(steps, xa, xg, xb, xc, ft, fr, fk, n=1500):
    """Stepped shaft on two supports: worst deflection at the gear (mm) and worst slope at a bearing (rad)."""
    end, h = xc, (xc - xa) / n
    flex = []
    for i in range(n + 1):
        x = xa + i * h
        d = next(s.get("d_bend", s["d"]) for s in steps if x <= s["x"] + s["l"] + 1e-9)
        flex.append((x, 1 / (2.1e5 * pi * d**4 / 64)))

    def plane(p, q):  # p at the gear, q at the coupling
        rb = (p * (xg - xa) + q * (end - xa)) / (xb - xa)
        ra = p + q - rb
        slope, y, curve = 0.0, 0.0, []
        prev = 0.0
        for x, f in flex:
            m = ra * (x - xa) - p * max(0, x - xg) + rb * max(0, x - xb)
            new = slope + (prev + m * f) / 2 * h if curve else 0.0
            y += (slope + new) / 2 * h if curve else 0.0
            slope, prev = new, m * f
            curve.append((x, y, slope))
        at = lambda x: min(curve, key=lambda c: abs(c[0] - x))
        tilt = -at(xb)[1] / (xb - xa)
        return at(xg)[1] + tilt * (xg - xa), tilt, at(xb)[2] + tilt
    radial = plane(fr, 0)
    worst = [[sqrt(a * a + c * c) for a, c in zip(plane(ft, s * fk), radial)] for s in (1, -1)]
    return max(w[0] for w in worst), max(max(w[1:]) for w in worst)


def static(d, m, tq):
    return sqrt((32 * m / (pi * d**3)) ** 2 + 3 * (16 * tq / (pi * d**3)) ** 2)


def _shaft_try(de, bw, t2, ft, fr, fk, n2, life, pin, mat, module):
    db = t.BEARING[pin["bearing"]][0] if "bearing" in pin else 5 * -(-(de + 3) // 5)
    if db < de + 3:
        raise ValueError(f"bearing {pin['bearing']} has d = {db} mm; at least {de + 3} mm is needed to leave a shoulder")
    dg = pin.get("d_gear") or t.at_least(t.DIAMETER, db + 3)
    if dg < db + 3:
        raise ValueError(f"wheel seat Ø{dg} must be larger than the bearing seat Ø{db} by at least 3 mm")
    ds = dg + 10
    hub = 5 * -(-max(bw, 1.2 * dg) // 5)
    lm = pin.get("l_coupling") or 5 * -(-1.6 * de // 5)
    gap = 20
    names, l10 = [pin["bearing"]] if "bearing" in pin else [x for x, v in t.BEARING.items() if v[0] == db], 0
    for name in names:
        _, D, B, C = t.BEARING[name]
        if ds > D - 0.32 * (D - db):
            raise ValueError(f"shoulder Ø{ds} touches the outer ring of bearing {name} (D = {D} mm)")
        ends = [B + 2, gap, hub - 2, 2 + gap + B + 25, lm]
        xa, xg = 2 + B / 2, 2 + B + gap + hub / 2
        xb, xc = 2 * xg - xa, sum(ends) - lm / 2
        span = xb - xa
        ra, rb, mg, mb = reactions(xa, xg, xb, xc, ft, fr, fk)
        l10 = (C * 1000 / (1.3 * max(ra, rb))) ** 3 * 1e6 / (60 * n2)
        if l10 >= life:
            break
    else:
        raise ValueError(f"bearing {', '.join(names)} life is only {l10:.0f} h, {life:g} h required" if names else f"no bearing with d = {db} mm in the table")
    kg, kc = t.key_for(dg), t.key_for(de)
    lg, lc = t.at_most(t.KEY_LENGTH, hub - 8), t.at_most(t.KEY_LENGTH, lm - 8)
    checks = [
        ("Fatigue safety factor at wheel", safety(dg, mg, t2, kg, mat), 2.5, "", False),
        ("Fatigue safety factor at bearing B", safety(db, mb, t2, None, mat), 2.5, "", False),
        ("Fatigue safety factor at coupling", safety(de, fk * lm / 2, t2, kc, mat), 2.5, "", False),
        ("Bearing life L10h", l10, life, "h", False)]
    for where, d, (w, h, t1, _), L in (("wheel", dg, kg, lg), ("coupling", de, kc, lc)):
        checks.append((f"Key crushing at {where}", 2 * t2 / (d * (L - w) * (h - t1)), 100, "MPa", True))
        checks.append((f"Key shear at {where}", 2 * t2 / (d * (L - w) * w), 40, "MPa", True))
    roles = ["bearing_a", "collar", "gear", "bearing_b", "coupling"]
    dias = [db, ds, dg, db, de]
    steps, x = [], 0
    for role, d, L in zip(roles, dias, ends):
        steps.append({"role": role, "d": d, "x": x, "l": L, "tol": None if role == "collar" else {"fit": "k6", "dev": t.k6(d)}})
        x += L
    yg, slope = deflection(steps, xa, xg, xb, xc, ft, fr, fk)
    worst = max(static(dg, mg, t2), static(db, mb, t2), static(de, fk * lm / 2, t2)) * OVERLOAD
    checks += [("Output shaft deflection at wheel", yg, 0.01 * module, "mm", True), ("Output shaft slope at bearing", slope, 0.005, "rad", True),
               ("Output shaft overload", worst, 0.8 * mat["sy"], "MPa", True)]
    keys = []
    for tag, i, k, L in (("A", 2, kg, lg), ("B", 4, kc, lc)):
        st = steps[i]
        off = round((st["l"] - L) / 2)
        keys.append({"tag": tag, "step": i, "b": k[0], "h": k[1], "t1": k[2], "l": L, "x": st["x"] + off, "offset": off, "d": st["d"],
                     "b_dev": t.n9(k[0]), "depth": st["d"] - k[2], "depth_dev": (0, -0.1 if k[2] <= 4 else -0.2)})
    vol = sum(pi / 4 * s["d"] ** 2 * s["l"] for s in steps) - sum(k["b"] * k["t1"] * (k["l"] - k["b"] + pi / 4 * k["b"]) for k in keys)
    return {"checks": checks, "bearing": {"name": name, "d": db, "D": D, "B": B, "C_kN": C},
            "shaft": {"steps": steps, "keys": keys, "length": x, "chamfer": 2, "fillet": 1, "mass_kg": vol * 7.85e-6, "material": mat["name"], "hub": hub},
            "values": {"ra": ("Bearing A reaction (max)", ra, "N", "equilibrium in two planes, Fk either way"),
                       "rb": ("Bearing B reaction (max)", rb, "N", "equilibrium in two planes, Fk either way"),
                       "mg": ("Bending moment at wheel", mg, "N·mm", "resultant of two planes"),
                       "mb": ("Bending moment at bearing B", mb, "N·mm", "Fk·(xC − xB)"),
                       "span": ("Bearing span", span, "mm", "layout"),
                       "yg": ("Deflection at wheel", yg, "mm", "M/(EI) integrated step by step")}}


def safety(d, m, tq, key, mat, raiser="fit"):
    """Combined fatigue safety factor: bending reversed, torsion pulsating (one-way running)."""
    alloy = mat["sb"] > 800
    s1 = 0.35 * mat["sb"] + 100 if alloy else 0.436 * mat["sb"]
    t1 = 0.58 * s1
    w, w0 = pi * d**3 / 32, pi * d**3 / 16
    es, et = t.size_factor(d, alloy)
    if key:
        kb, _, kt, _ = key
        cut = kb * kt * (d - kt) ** 2 / (2 * d)
        w, w0 = w - cut, w0 - cut
        ks, kt_ = mat["key"][0] / es, mat["key"][1] / et
    elif raiser == "teeth":
        ks, kt_ = mat["teeth"][0] / es, mat["teeth"][1] / et
    else:
        ks, kt_ = mat["fit"]  # press-fitted bearing ring
    sa, ta = m / w, tq / (2 * w0)
    ss = s1 / ((ks + 0.1) * sa)
    st = t1 / ((kt_ + 0.1) * ta + 0.05 * ta)
    return ss * st / sqrt(ss**2 + st**2)
