"""Deterministic design of a single-stage spur gear reducer and its output shaft.

Everything downstream (sheet, report, check) reads the returned record; nothing recomputes.
"""
from math import cos, pi, radians, sin, sqrt, tan

from . import body, tables as t

BOOK = "Trịnh Chất, Lê Văn Uyển, Tính toán thiết kế hệ dẫn động cơ khí"
LIMITS = {"p_out_kw": (0.5, 30), "n_in_rpm": (500, 3000), "ratio": (2, 6), "life_h": (1000, 100000)}


# choices a designer may pin; everything else follows from the calculation
CHOICES = {
    "aw": ("Khoảng cách trục", "mm", t.CENTRE), "psi_ba": ("Hệ số chiều rộng vành răng ψba", "", [0.25, 0.3, 0.315, 0.35, 0.4, 0.45, 0.5]),
    "d_coupling": ("Đường kính lắp khớp nối", "mm", t.DIAMETER), "l_coupling": ("Chiều dài đoạn lắp khớp nối", "mm", list(range(30, 165, 5))),
    "d_gear": ("Đường kính lắp bánh răng", "mm", t.DIAMETER), "bearing": ("Ổ lăn", "", list(t.BEARING)),
    "material": ("Vật liệu trục và bánh răng", "", list(t.MATERIAL)), "d_in_coupling": ("Đường kính trục vào lắp khớp nối", "mm", t.DIAMETER),
    "bearing_in": ("Ổ lăn trục vào", "", list(t.BEARING)),
}

# drawing part -> name, calculated values and checks that belong to it
PARTS = {
    "shaft": ("Trục ra", ["n2", "t2", "d_min", "sigma_b", "span", "yg"], ["Độ võng trục ra tại bánh răng", "Góc xoay trục ra tại ổ", "Quá tải trục ra"]),
    "bearing_a": ("Ngõng lắp ổ A", ["ra"], ["Tuổi thọ ổ lăn L10h"]),
    "collar": ("Vai trục", [], []),
    "gear": ("Đoạn lắp bánh răng", ["aw", "m", "z1", "z2", "bw", "d2", "ft", "fr", "mg"], ["Hệ số an toàn mỏi tại bánh răng"]),
    "bearing_b": ("Ngõng lắp ổ B", ["rb", "mb"], ["Hệ số an toàn mỏi tại ổ B", "Tuổi thọ ổ lăn L10h"]),
    "coupling": ("Đoạn lắp khớp nối", ["t2", "tau_allow", "d_min", "dt", "fk"], ["Hệ số an toàn mỏi tại khớp nối"]),
    "key_A": ("Rãnh then A (bánh răng)", ["t2"], ["Dập then tại bánh răng", "Cắt then tại bánh răng"]),
    "key_B": ("Rãnh then B (khớp nối)", ["t2"], ["Dập then tại khớp nối", "Cắt then tại khớp nối"]),
    "in_shaft": ("Trục vào", ["t1", "in_d_min", "sigma_b", "in_yg"], ["Độ võng trục vào tại bánh răng", "Góc xoay trục vào tại ổ", "Quá tải trục vào"]),
    "in_bearing_a": ("Trục vào: ngõng ổ kín", ["in_ra"], ["Tuổi thọ ổ trục vào L10h"]),
    "in_collar_a": ("Trục vào: vai trái", [], []),
    "in_pinion": ("Trục vào: bánh răng nhỏ liền trục", ["m", "z1", "d1", "da1", "df1", "b1", "ft", "fr", "in_mg"], ["Tiếp xúc σH", "Uốn bánh nhỏ σF1", "Hệ số an toàn mỏi tại bánh răng nhỏ"]),
    "in_collar_b": ("Trục vào: vai phải", [], []),
    "in_bearing_b": ("Trục vào: ngõng ổ phía khớp nối", ["in_rb", "in_mb"], ["Hệ số an toàn mỏi tại ổ trục vào", "Tuổi thọ ổ trục vào L10h"]),
    "in_coupling": ("Trục vào: đoạn lắp khớp nối", ["t1", "in_dt", "in_fk"], ["Hệ số an toàn mỏi tại khớp nối trục vào"]),
    "in_key_B": ("Trục vào: rãnh then", ["t1"], ["Dập then tại khớp nối trục vào", "Cắt then tại khớp nối trục vào"]),
    "wheel": ("Bánh răng lớn", ["m", "z2", "d2", "da2", "df2", "bw", "hb2"], ["Tiếp xúc σH", "Uốn bánh lớn σF2", "Quá tải tiếp xúc", "Quá tải uốn bánh lớn"]),
    "brg_out": ("Ổ lăn trục ra", ["ra", "rb"], ["Tuổi thọ ổ lăn L10h"]),
    "brg_in": ("Ổ lăn trục vào", ["in_ra", "in_rb"], ["Tuổi thọ ổ trục vào L10h"]),
    "case": ("Vỏ hộp", ["wall", "height", "aw"], ["Khe hở giữa hai nắp ổ", "Khe hở nắp ổ và khớp nối"]),
    "caps": ("Nắp ổ và phớt", [], ["Khe hở giữa hai nắp ổ"]),
    "bushing": ("Bạc chặn", [], []),
    "keys": ("Then", [], ["Dập then tại bánh răng", "Dập then tại khớp nối", "Dập then tại khớp nối trục vào"]),
    "fasteners": ("Bu lông, vít, nút", [], []),
    "sheet": ("Khung tên và yêu cầu kỹ thuật", [], []),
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
            raise DesignError(f"thiếu dữ liệu đầu vào: {k}")
        if not lo <= v <= hi:
            raise DesignError(f"{k} = {v} ngoài phạm vi hỗ trợ {lo}…{hi}")
        b[k] = v
    for k, v in pin.items():
        if k not in CHOICES:
            raise DesignError(f"không hỗ trợ chỉnh: {k}")
        if v not in CHOICES[k][2]:
            raise DesignError(f"{CHOICES[k][0]} = {v} không có trong dãy đang hỗ trợ: {', '.join(map(str, CHOICES[k][2]))}")
    r = Record(brief=b, choices=pin, values={}, checks=[])
    try:
        _gears(r, b, pin)
        _shaft(r, b, pin)
        body.add(r, b, pin)
    except ValueError as e:
        raise DesignError(str(e)) from e
    failed = [c["name"] for c in r["checks"] if not c["ok"]]
    if failed:
        raise DesignError("không đạt bền: " + ", ".join(failed))
    r["parts"] = {k: {"name": n, "values": v, "checks": c} for k, (n, v, c) in PARTS.items()}
    return r


def _why(checks):
    """Failing checks as text, from (name, value, limit, unit, at_most) tuples."""
    num = lambda x: f"{x:.4g}".replace(".", ",")
    return "; ".join(f"{n} = {num(v)} {u}".rstrip() + f", cần {'≤' if most else '≥'} {num(lim)} {u}".rstrip()
                     for n, v, lim, u, most in checks if (v > lim if most else v < lim))


def _gears(r, b, pin):
    g = "Động học"
    eta = r.put(g, "eta", "Hiệu suất chung η", 0.97 * 0.99**2, "", "0,97 (bánh răng) · 0,99² (hai cặp ổ lăn)", True)
    p2 = r.put(g, "p2", "Công suất trục ra P2", b["p_out_kw"], "kW", "đề bài")
    p1 = r.put(g, "p1", "Công suất trục vào P1", p2 / eta, "kW", "P2/η")
    t1 = r.put(g, "t1", "Mô men trục vào T1", 9.55e6 * p1 / b["n_in_rpm"], "N·mm", "9,55·10⁶·P1/n1")

    r.put(g, "p_motor", "Công suất động cơ tối thiểu", t.at_least(t.MOTOR, p1), "kW", "dãy tiêu chuẩn ≥ P1")

    g = "Bánh răng"
    r["material"] = pin.get("material", "45")
    mat = t.MATERIAL[r["material"]]
    steel = mat["name"].lower().replace("40x", "40X") + " tôi cải thiện"
    hb1 = r.put(g, "hb1", "Độ rắn bánh nhỏ", mat["hb"][0], "HB", steel, True)
    hb2 = r.put(g, "hb2", "Độ rắn bánh lớn", mat["hb"][1], "HB", steel, True)
    sh = r.put(g, "sh_allow", "Ứng suất tiếp xúc cho phép [σH]", (2 * hb2 + 70) / 1.1 * 0.95, "MPa", "(2HB2+70)/1,1 · ZR=0,95; KHL=1", True)
    sf = [r.put(g, f"sf_allow{i}", f"Ứng suất uốn cho phép [σF{i}]", 1.8 * hb / 1.75, "MPa", f"1,8HB{i}/1,75; KFL=1", True) for i, hb in ((1, hb1), (2, hb2))]
    psi = r.put(g, "psi_ba", "Hệ số chiều rộng ψba", pin.get("psi_ba", 0.4), "", "người thiết kế chọn" if "psi_ba" in pin else BOOK, "psi_ba" not in pin)
    khb = r.put(g, "khb", "Hệ số tập trung tải KHβ", 1.05, "", "bánh răng đối xứng giữa hai ổ", True)
    kfb = r.put(g, "kfb", "Hệ số tập trung tải KFβ", 1.10, "", "bánh răng đối xứng giữa hai ổ", True)
    u = b["ratio"]
    a_min = r.put(g, "aw_min", "Khoảng cách trục tối thiểu", 49.5 * (u + 1) * (t1 * khb / (sh**2 * u * psi)) ** (1 / 3), "mm", "49,5(u+1)·∛(T1·KHβ/([σH]²·u·ψba))")

    why = ""
    for aw in [pin["aw"]] if "aw" in pin else [a for a in t.CENTRE if a >= a_min]:
        c = _gear_try(aw, u, t1, psi, khb, kfb, b["n_in_rpm"])
        why = "không chọn được mô đun và số răng phù hợp" if not c else _why(
            [("tiếp xúc σH", c["sh"], sh, "MPa", True), ("uốn σF1", c["sf1"], sf[0], "MPa", True), ("uốn σF2", c["sf2"], sf[1], "MPa", True)])
        if not why:
            break
    else:
        raise DesignError(f"khoảng cách trục {pin['aw']} mm: {why}" if "aw" in pin else "không tìm được bộ bánh răng đạt bền trong dãy khoảng cách trục đang có")
    r.put(g, "aw", "Khoảng cách trục aw", aw, "mm", "người thiết kế chọn" if "aw" in pin else "nhỏ nhất trong dãy tiêu chuẩn đạt bền")
    for key, name, unit, how in (
        ("m", "Mô đun m", "mm", "dãy tiêu chuẩn, (0,01…0,02)aw"), ("z1", "Số răng z1", "", "làm tròn 2aw/(m(u+1))"),
        ("z2", "Số răng z2", "", "2aw/m − z1"), ("u_real", "Tỉ số truyền thực", "", "z2/z1"),
        ("bw", "Chiều rộng vành răng bw", "mm", "ψba·aw"), ("d1", "Đường kính vòng chia d1", "mm", "m·z1"),
        ("d2", "Đường kính vòng chia d2", "mm", "m·z2"), ("v", "Vận tốc vòng v", "m/s", "π·d1·n1/60000"),
        ("g0", "Hệ số sai lệch bước răng g0", "", "cấp chính xác 8")):
        r.put(g, key, name, c[key], unit, how, key == "g0")
    r.check("Tiếp xúc σH", c["sh"], sh, "MPa", True)
    r.check("Uốn bánh nhỏ σF1", c["sf1"], sf[0], "MPa", True)
    r.check("Uốn bánh lớn σF2", c["sf2"], sf[1], "MPa", True)
    kq = r.put("Quá tải", "kqt", "Hệ số quá tải khi mở máy Kqt", OVERLOAD, "", "Tmax/T của động cơ", True)
    r.put("Quá tải", "sy", "Giới hạn chảy σch", mat["sy"], "MPa", steel, True)
    r.check("Quá tải tiếp xúc", c["sh"] * sqrt(kq), 2.8 * mat["sy"], "MPa", True)
    r.check("Quá tải uốn bánh nhỏ", c["sf1"] * kq, 0.8 * mat["sy"], "MPa", True)
    r.check("Quá tải uốn bánh lớn", c["sf2"] * kq, 0.8 * mat["sy"], "MPa", True)
    r.check("Sai lệch tỉ số truyền", abs(c["u_real"] / u - 1) * 100, 4, "%", True)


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
    g = "Trục ra"
    n2 = r.put(g, "n2", "Số vòng quay trục ra n2", b["n_in_rpm"] / V["u_real"], "v/ph", "n1/u thực")
    t2 = r.put(g, "t2", "Mô men trục ra T2", 9.55e6 * V["p2"] / n2, "N·mm", "9,55·10⁶·P2/n2")
    ft = r.put(g, "ft", "Lực vòng Ft", 2 * t2 / V["d2"], "N", "2T2/d2")
    fr = r.put(g, "fr", "Lực hướng tâm Fr", ft * tan(radians(20)), "N", "Ft·tan20°")
    dt = r.put(g, "dt", "Vòng tròn chốt khớp nối Dt", next((D for T, D in t.COUPLING if t2 / 1000 <= T), None), "mm", "chọn theo mô men", True)
    if dt is None:
        raise DesignError("mô men trục ra vượt bảng khớp nối đang có")
    fk = r.put(g, "fk", "Lực khớp nối Fk", 0.25 * 2 * t2 / dt, "N", "0,25·2T2/Dt", True)
    mat = t.MATERIAL[r["material"]]
    tau = r.put(g, "tau_allow", "Ứng suất xoắn cho phép [τ]", mat["tau"], "MPa", "tính sơ bộ", True)
    d_min = r.put(g, "d_min", "Đường kính sơ bộ", (t2 / (0.2 * tau)) ** (1 / 3), "mm", "∛(T2/(0,2[τ]))")
    r.put(g, "sigma_b", "Giới hạn bền σb", mat["sb"], "MPa", mat["name"] + " tôi cải thiện", True)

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
        why.append(f"với Ø{de} tại khớp nối: {bad}")
    else:
        raise DesignError("không tìm được kết cấu trục đạt yêu cầu" + (". Thử gần nhất, " + why[0] if pin else " trong dãy đường kính đang có"))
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
        raise ValueError(f"ổ {pin['bearing']} có d = {db} mm, cần từ {de + 3} mm để có vai trục")
    dg = pin.get("d_gear") or t.at_least(t.DIAMETER, db + 3)
    if dg < db + 3:
        raise ValueError(f"đoạn lắp bánh răng Ø{dg} phải lớn hơn ngõng ổ Ø{db} ít nhất 3 mm")
    ds = dg + 10
    hub = 5 * -(-max(bw, 1.2 * dg) // 5)
    lm = pin.get("l_coupling") or 5 * -(-1.6 * de // 5)
    gap = 20
    names, l10 = [pin["bearing"]] if "bearing" in pin else [x for x, v in t.BEARING.items() if v[0] == db], 0
    for name in names:
        _, D, B, C = t.BEARING[name]
        if ds > D - 0.32 * (D - db):
            raise ValueError(f"vai trục Ø{ds} chạm vòng ngoài của ổ {name} (D = {D} mm)")
        ends = [B + 2, gap, hub - 2, 2 + gap + B + 25, lm]
        xa, xg = 2 + B / 2, 2 + B + gap + hub / 2
        xb, xc = 2 * xg - xa, sum(ends) - lm / 2
        span = xb - xa
        ra, rb, mg, mb = reactions(xa, xg, xb, xc, ft, fr, fk)
        l10 = (C * 1000 / (1.3 * max(ra, rb))) ** 3 * 1e6 / (60 * n2)
        if l10 >= life:
            break
    else:
        raise ValueError(f"tuổi thọ ổ {', '.join(names)} chỉ {l10:.0f} h, cần {life:g} h" if names else f"không có ổ lăn d = {db} mm trong bảng")
    kg, kc = t.key_for(dg), t.key_for(de)
    lg, lc = t.at_most(t.KEY_LENGTH, hub - 8), t.at_most(t.KEY_LENGTH, lm - 8)
    checks = [
        ("Hệ số an toàn mỏi tại bánh răng", safety(dg, mg, t2, kg, mat), 2.5, "", False),
        ("Hệ số an toàn mỏi tại ổ B", safety(db, mb, t2, None, mat), 2.5, "", False),
        ("Hệ số an toàn mỏi tại khớp nối", safety(de, fk * lm / 2, t2, kc, mat), 2.5, "", False),
        ("Tuổi thọ ổ lăn L10h", l10, life, "h", False)]
    for where, d, (w, h, t1, _), L in (("bánh răng", dg, kg, lg), ("khớp nối", de, kc, lc)):
        checks.append((f"Dập then tại {where}", 2 * t2 / (d * (L - w) * (h - t1)), 100, "MPa", True))
        checks.append((f"Cắt then tại {where}", 2 * t2 / (d * (L - w) * w), 40, "MPa", True))
    roles = ["bearing_a", "collar", "gear", "bearing_b", "coupling"]
    dias = [db, ds, dg, db, de]
    steps, x = [], 0
    for role, d, L in zip(roles, dias, ends):
        steps.append({"role": role, "d": d, "x": x, "l": L, "tol": None if role == "collar" else {"fit": "k6", "dev": t.k6(d)}})
        x += L
    yg, slope = deflection(steps, xa, xg, xb, xc, ft, fr, fk)
    worst = max(static(dg, mg, t2), static(db, mb, t2), static(de, fk * lm / 2, t2)) * OVERLOAD
    checks += [("Độ võng trục ra tại bánh răng", yg, 0.01 * module, "mm", True), ("Góc xoay trục ra tại ổ", slope, 0.005, "rad", True),
               ("Quá tải trục ra", worst, 0.8 * mat["sy"], "MPa", True)]
    keys = []
    for tag, i, k, L in (("A", 2, kg, lg), ("B", 4, kc, lc)):
        st = steps[i]
        off = round((st["l"] - L) / 2)
        keys.append({"tag": tag, "step": i, "b": k[0], "h": k[1], "t1": k[2], "l": L, "x": st["x"] + off, "offset": off, "d": st["d"],
                     "b_dev": t.n9(k[0]), "depth": st["d"] - k[2], "depth_dev": (0, -0.1 if k[2] <= 4 else -0.2)})
    vol = sum(pi / 4 * s["d"] ** 2 * s["l"] for s in steps) - sum(k["b"] * k["t1"] * (k["l"] - k["b"] + pi / 4 * k["b"]) for k in keys)
    return {"checks": checks, "bearing": {"name": name, "d": db, "D": D, "B": B, "C_kN": C},
            "shaft": {"steps": steps, "keys": keys, "length": x, "chamfer": 2, "fillet": 1, "mass_kg": vol * 7.85e-6, "material": mat["name"], "hub": hub},
            "values": {"ra": ("Phản lực ổ A (lớn nhất)", ra, "N", "cân bằng hai mặt phẳng, hai chiều Fk"),
                       "rb": ("Phản lực ổ B (lớn nhất)", rb, "N", "cân bằng hai mặt phẳng, hai chiều Fk"),
                       "mg": ("Mô men uốn tại bánh răng", mg, "N·mm", "tổng hợp hai mặt phẳng"),
                       "mb": ("Mô men uốn tại ổ B", mb, "N·mm", "Fk·(xC − xB)"),
                       "span": ("Khoảng cách hai ổ", span, "mm", "kết cấu"),
                       "yg": ("Độ võng tại bánh răng", yg, "mm", "tích phân M/(EI) theo từng đoạn trục")}}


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
