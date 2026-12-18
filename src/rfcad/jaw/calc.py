"""Deterministic design of a single-toggle jaw crusher.

One record drives the drawings, the report, the 3D model and its motion. Empirical rules are labelled as such:
the result is a first layout for an engineer to check, not a certified design.
"""
from math import atan2, ceil, cos, degrees, exp, hypot, pi, radians, sin, sqrt, tan

from ..calc import DesignError, Record
from . import kin, tables as t

BOOK = "Gupta & Yan, Mineral Processing Design and Operations (2016), ch. 4; Bond (1961); SKF and ISO 4184 catalogue data (approximate)"
LIMITS = {"feed_mm": (250, 720), "capacity_tph": (40, 600), "css_mm": (40, 250), "wi_kwh_t": (8, 25), "life_h": (10000, 100000)}
RHO_BULK = 1.6  # t/m³, assumed bulk density of the crushed product

CHOICES = {
    "gape": ("Feed opening (gape)", "mm", t.GAPE), "width": ("Jaw width", "mm", t.WIDTH),
    "nip_deg": ("Nip angle", "°", [18, 19, 20, 21, 22, 23]), "motor_kw": ("Motor", "kW", list(t.MOTOR)),
    "flywheel_d": ("Flywheel and sheave diameter", "mm", t.SHEAVE), "pulley_d": ("Motor pulley diameter", "mm", list(t.SPC)),
    "bearing_main": ("Main bearing", "", list(t.BEARING)), "bearing_pitman": ("Pitman bearing", "", list(t.BEARING)),
}

# part -> name, values and checks that belong to it; the page shows these when a part is clicked
PARTS = {
    "frame": ("Frame: side plates, front and rear walls", ["gape", "width", "tp", "f_peak", "sigma_side", "size_l", "size_w", "size_h"], ["Side plate tension at peak load"]),
    "fixed_jaw": ("Fixed jaw liner", ["gape", "height", "nip", "tooth_pitch", "liner_t", "m_fixed"], ["Feed fits the opening", "Nip angle over the cycle"]),
    "swing_jaw": ("Swing jaw liner", ["css", "oss", "throw", "height", "tooth_pitch", "liner_t", "m_swing"], ["Throw at discharge", "Capacity at the set CSS"]),
    "cheeks": ("Cheek plates", ["height", "cheek_t"], []),
    "pitman": ("Pitman (swing jaw stock)", ["ecc", "lp", "f_ecc", "m_pitman"], ["Throw at discharge", "Nip angle over the cycle"]),
    "ecc_shaft": ("Eccentric shaft", ["ecc", "n", "torque", "d_ecc", "d_main", "d_fw", "m_center", "m_overhang", "m_shaft"],
                  ["Shaft fatigue safety at the eccentric", "Shaft fatigue safety at the flywheel seat", "Shaft stays elastic when the toggle breaks", "Eccentric journal covers the main journal"]),
    "brg_main": ("Main bearings", ["bearing_main", "r_main", "n"], ["Main bearing life L10h"]),
    "brg_pitman": ("Pitman bearings", ["bearing_pitman", "r_pitman", "n"], ["Pitman bearing life L10h", "Eccentric journal covers the main journal"]),
    "housings": ("Main bearing housings and caps", ["bearing_main"], []),
    "flywheel": ("Flywheel", ["flywheel_d", "inertia", "rim_w", "m_flywheel", "rim_speed"], ["Flywheel inertia", "Flywheel rim speed"]),
    "sheave": ("Sheave (grooved flywheel)", ["flywheel_d", "belts", "ratio", "m_sheave", "rim_speed"], ["Flywheel inertia", "Flywheel rim speed"]),
    "toggle": ("Toggle plate (overload fuse)", ["toggle_l", "toggle_t", "f_toggle", "f_break"], ["Toggle plate stress at peak load", "Shaft stays elastic when the toggle breaks"]),
    "toggle_block": ("Toggle block", ["toggle_l"], []),
    "wedges": ("CSS adjustment wedges", ["css", "css_range", "wedge_travel"], []),
    "tension": ("Tension rods and springs", ["rod_d", "spring_d", "spring_wire", "spring_n", "f_spring"], ["Tension spring shear stress", "Tension spring does not go solid", "Tension rod stress"]),
    "motor": ("Motor", ["power", "motor_kw", "w_bond"], ["Motor covers the crushing power"]),
    "pulley": ("Motor pulley", ["pulley_d", "belt_v"], ["Belt speed"]),
    "belts": ("V-belts", ["belts", "belt_len", "centre", "wrap"], ["Belt capacity", "Belt speed", "Wrap angle on the motor pulley"]),
    "motor_base": ("Motor slide base", ["centre"], []),
    "keys": ("Keys", ["torque", "p_key"], ["Key crushing at the sheave"]),
    "sheet": ("Title block and notes", [], []),
}


def design(brief, choices=None, strict=True):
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
    r = Record(brief=b, choices=pin, values={}, checks=[], machine="jaw")
    try:
        _chamber(r, b, pin)
        _drive(r, b, pin)
        _linkage(r, b, pin)
        _forces(r, b, pin)
        _shaft(r, b, pin)
        _flywheels(r, b, pin)
        _tension(r, b, pin)
        _layout(r, b, pin)
    except ValueError as e:
        raise DesignError(str(e)) from e
    failed = [c["name"] for c in r["checks"] if not c["ok"]]
    if failed and strict:
        raise DesignError("checks failed: " + ", ".join(failed))
    r["parts"] = {k: {"name": n, "values": v, "checks": c} for k, (n, v, c) in PARTS.items()}
    return r


def _v(r, k):
    return r["values"][k]["value"]


# ---------------------------------------------------------------- chamber, capacity, power

def _chamber(r, b, pin):
    F, Q, css = b["feed_mm"], b["capacity_tph"], b["css_mm"]
    G = pin.get("gape") or t.at_least(t.GAPE, F / 0.8)
    r.put("Chamber", "gape", "Feed opening (gape)", G, "mm", "smallest series size with feed ≤ 0.8 × gape" if "gape" not in pin else "pinned")
    r.check("Feed fits the opening", F / G, 0.85, "× gape", True)
    gm = G / 1000
    s = r.put("Chamber", "throw", "Throw at discharge", round(50.2 * gm ** 0.85), "mm", "s = 0.0502·G^0.85 m (Gupta & Yan, empirical)", True)
    n_set = 5 * round(280 * exp(-0.212 * gm ** 3) / 5)
    r.put("Chamber", "n_target", "Target eccentric speed", n_set, "rpm", "n = 280·exp(−0.212·G³), G in m (Gupta & Yan, empirical)", True)
    nip = pin.get("nip_deg", 21)
    r.put("Chamber", "nip_set", "Design nip angle", nip, "°", "chosen; 18…23° keeps rock from slipping up" if "nip_deg" not in pin else "pinned")
    H = 10 * ceil((G - css - s / 2) / tan(radians(nip)) / 10)
    r.put("Chamber", "height", "Chamber depth", H, "mm", "H = (gape − CSS − s/2) / tan(nip), rounded up to 10")
    if css >= G / 3:
        raise ValueError(f"CSS {css} mm is too wide for a {G} mm gape (keep CSS below a third of the gape)")
    r.put("Chamber", "css", "Closed side setting (CSS)", css, "mm", "brief")
    r.put("Chamber", "oss", "Open side setting (OSS)", css + s, "mm", "CSS + throw")
    slab = lambda W: RHO_BULK * W / 1000 * (css + s / 2) / 1000 * s / 1000 / tan(radians(nip)) * 60 * n_set
    W_need = Q / slab(1000) * 1000
    W = pin.get("width") or t.at_least(t.WIDTH, max(1.1 * W_need, 1.3 * G))
    r.put("Chamber", "width", "Jaw width", W, "mm", "≥ 1.1 × width for the capacity and ≥ 1.3 × gape, series" if "width" not in pin else "pinned")
    cap = r.put("Chamber", "capacity", "Capacity at the set CSS", round(slab(W), 1), "t/h",
                f"Q = ρ·W·(CSS + s/2)·s / tan(nip) · 60n, ρ = {RHO_BULK} t/m³ bulk (assumed, discharge-slab model)", True)
    r.check("Capacity at the set CSS", cap, Q, "t/h", False)
    f80, p80 = 0.7 * F * 1000, 0.72 * (css + s) * 1000
    w = r.put("Power", "w_bond", "Specific energy", round(10 * b["wi_kwh_t"] * (1 / sqrt(p80) - 1 / sqrt(f80)), 4), "kWh/t",
              "W = 10·Wi·(1/√P80 − 1/√F80), F80 = 0.7 × top size, P80 = 0.72 × OSS (assumed), µm (Bond)", True)
    p = r.put("Power", "power", "Crushing power", round(w * max(cap, Q) / 0.75, 1), "kW", "P = W·Q / 0.75 (chamber and drive efficiency, assumed)", True)
    m = pin.get("motor_kw") or t.at_least(list(t.MOTOR), 1.15 * p)
    r.put("Power", "motor_kw", "Motor", m, "kW", "next 4-pole IEC size ≥ 1.15 × crushing power" if "motor_kw" not in pin else "pinned")
    r.check("Motor covers the crushing power", m, p, "kW", False)
    r.jaw = {"G": G, "W": W, "H": H, "s": s, "nip": nip, "css": css}


def _drive(r, b, pin):
    j, m = r.jaw, _v(r, "motor_kw")
    D2 = pin.get("flywheel_d") or t.at_least(t.SHEAVE, 1.9 * j["G"])
    r.put("Drive", "flywheel_d", "Flywheel and sheave diameter", D2, "mm", "≈ 1.9 × gape, series" if "flywheel_d" not in pin else "pinned")
    want = D2 * _v(r, "n_target") / t.MOTOR_RPM / 0.985
    D1 = pin.get("pulley_d") or min(t.SPC, key=lambda d: abs(d - want))
    r.put("Drive", "pulley_d", "Motor pulley diameter", D1, "mm", "SPC size nearest to D2·n / n_motor" if "pulley_d" not in pin else "pinned")
    n = r.put("Drive", "n", "Eccentric shaft speed", round(t.MOTOR_RPM * D1 / D2 * 0.985, 1), "rpm", f"n = {t.MOTOR_RPM}·D1/D2 × 0.985 belt slip")
    r.put("Drive", "ratio", "Belt ratio", round(D2 / D1, 3), "", "D2 / D1")
    v = r.put("Drive", "belt_v", "Belt speed", round(pi * D1 * t.MOTOR_RPM / 60000, 2), "m/s", "v = π·D1·n_motor")
    r.check("Belt speed", v, 30, "m/s", True)
    per = t.SPC[D1] * 0.95 * 0.95
    z = ceil(1.4 * m / per)
    r.put("Drive", "belts", "Number of SPC belts", z, "", f"z = 1.4 (heavy shock service) × P / ({t.SPC[D1]} kW × 0.95 × 0.95), approximate rating", True)
    r.check("Belt capacity", z * per, 1.4 * m, "kW", False)
    tq = r.put("Drive", "torque", "Shaft torque at motor rating", round(m * 9549 / n, 1), "N·m", "T = 9549·P/n")
    r.jaw.update(D1=D1, D2=D2, n=n, z=z, T=tq)


# ---------------------------------------------------------------- linkage

def _linkage(r, b, pin):
    j = r.jaw
    G, W, H, s, css, nip = j["G"], j["W"], j["H"], j["s"], j["css"], j["nip"]
    tl = r.put("Chamber", "liner_t", "Liner thickness", t.round_to(0.09 * G + 35, 5), "mm", "0.09·gape + 35 (layout rule)", True)
    p = r.put("Chamber", "tooth_pitch", "Tooth pitch", t.round_to(0.14 * G, 5), "mm", "0.14·gape (layout rule)", True)
    ht = round(min(0.3 * p, 0.4 * css), 1)
    # nominal pose = crank angle 0; the face is shifted until the smallest gap equals the CSS
    c0 = css + s / 2
    face = [[c0, 0.0], [G, float(H)]]
    bm = _bearing_pick(r, pin, "bearing_pitman", None)  # provisional, refined in _shaft
    Rh = _housing_r(bm, G)
    dx, dz = face[1][0] - face[0][0], face[1][1] - face[0][1]
    L = hypot(dx, dz)
    nrm = (dz / L, -dx / L)  # into the pitman
    back = lambda z: face[0][0] + (z - face[0][1]) * dx / dz + tl / nrm[0]
    tt = t.round_to(0.08 * G, 5)
    T0 = (c0 + tl + 0.36 * G, 0.12 * G)
    Lt = t.round_to(0.6 * G, 10)
    beta = radians(25)
    B = (T0[0] + Lt * cos(beta), T0[1] - Lt * sin(beta))
    e = 0.8 * s
    for _ in range(4):
        ez = H + max(0.35 * Rh, 0.6 * t.BEARING[bm][0])
        E0 = (back(ez) + (Rh + 8) / nrm[0], ez)
        for _ in range(8):
            O = (E0[0] - e, E0[1])
            L_ = kin.linkage(O, e, B, Lt, E0, T0)
            sw = kin.sweep(L_, face[0], face[1])
            gaps = [q["gap"] for q in sw]
            thr = max(gaps) - min(gaps)
            e *= s / thr
            sh = css - min(gaps)
            face = [[face[0][0] + sh, 0.0], [face[1][0] + sh, float(H)]]
        bm = _bearing_pick(r, pin, "bearing_pitman", None, e=e)
        Rh = _housing_r(bm, G)
    e = round(e, 2)
    O = (E0[0] - e, E0[1])
    L_ = kin.linkage(O, e, B, Lt, E0, T0)
    sw = kin.sweep(L_, face[0], face[1])
    gaps, tops, nips = [q["gap"] for q in sw], [q["top"] for q in sw], [q["nip"] for q in sw]
    e = r.put("Linkage", "ecc", "Eccentricity", round(e, 2), "mm", "solved on the four-bar so the discharge stroke equals the throw")
    r.check("Throw at discharge", round(max(gaps) - min(gaps), 2), s - 0.05, "mm", False)
    r.put("Linkage", "throw_top", "Stroke at the feed opening", round(max(tops) - min(tops), 1), "mm", "four-bar sweep, 360 crank positions")
    r.put("Linkage", "nip", "Nip angle, largest over the cycle", round(max(nips), 2), "°", "four-bar sweep")
    r.check("Nip angle over the cycle", round(max(nips), 2), 24, "°", True)
    r.put("Linkage", "lp", "Pitman length E–T", round(L_["lp"], 1), "mm", "layout")
    r.put("Linkage", "toggle_l", "Toggle plate length", Lt, "mm", "0.6 × gape (layout rule)", True)
    r.put("Linkage", "toggle_t", "Toggle plate thickness", tt, "mm", "0.08 × gape (layout rule)", True)
    j.update(tl=tl, p=p, ht=ht, face=face, nrm=nrm, Rh=Rh, tt=tt, T0=T0, B=B, Lt=Lt, beta=beta, E0=E0, O=O, e=e, L=L_,
             curve=[[round(degrees(q["th"]), 1), round(q["gap"], 2), round(q["top"], 2)] for q in sw[::4]])


def _housing_r(bearing, G):
    return t.BEARING[bearing][1] / 2 + 0.05 * G + 15


def _bearing_pick(r, pin, key, load, e=0.0, d_min=0.0):
    if key in pin:
        return pin[key]
    if load is None:  # first guess from size alone
        d_min = max(d_min, 0.2 * r.jaw["G"] + 2 * e + 20)
        k = next((k for k, v in t.BEARING.items() if v[0] >= d_min), None)
        if k is None:
            raise ValueError(f"no spherical roller bearing in the table has a bore of {d_min:.0f} mm or more")
        return k
    n, life = r.jaw["n"], r["brief"]["life_h"]
    for k, (d, D, B, C) in t.BEARING.items():
        if d >= d_min and (C / load) ** (10 / 3) * 1e6 / (60 * n) >= life:
            return k
    raise ValueError(f"no spherical roller bearing in the table carries {load:.0f} kN for {life} h")


# ---------------------------------------------------------------- forces

def _forces(r, b, pin):
    j = r.jaw
    m, n, s = _v(r, "motor_kw"), j["n"], j["s"]
    fa = m * 1000 * 60 / (n * s / 1000) / 1000  # kN, work per stroke
    r.put("Forces", "f_avg", "Average crushing force", round(fa, 1), "kN", "F = P·60 / (n·s): motor work spread over one stroke")
    fp = r.put("Forces", "f_peak", "Peak crushing force", round(2.0 * fa, 1), "kN", "2 × average (assumed peak factor)", True)
    # three-force equilibrium of the pitman in the nominal pose
    (x0, z0), (x1, z1) = j["face"]
    P = (x0 + 0.4 * (x1 - x0), z0 + 0.4 * (z1 - z0))  # resultant 0.4 of the depth up from the discharge (assumed)
    nx, nz = j["nrm"]
    E0, T0, B = j["E0"], j["T0"], j["B"]
    ut = ((B[0] - T0[0]) / j["Lt"], (B[1] - T0[1]) / j["Lt"])
    cr = lambda a, c: a[0] * c[1] - a[1] * c[0]
    Fc = (fp * nx, fp * nz)
    ft = cr((P[0] - E0[0], P[1] - E0[1]), Fc) / cr((T0[0] - E0[0], T0[1] - E0[1]), ut)  # toggle pushes the pitman along B→T; > 0 is compression
    fe = (-(Fc[0] - ft * ut[0]), -(Fc[1] - ft * ut[1]))
    r.put("Forces", "f_toggle", "Toggle plate thrust at peak", round(ft, 1), "kN", "moment balance of the pitman about the eccentric")
    r.put("Forces", "f_ecc", "Eccentric bearing load at peak", round(hypot(*fe), 1), "kN", "force balance of the pitman")
    tt, W = j["tt"], j["W"]
    sy = t.MATERIAL["toggle"]["sy"]
    sig = r.put("Forces", "sigma_toggle", "Toggle plate stress at peak", round(ft * 1000 / ((W - 10) * tt), 1), "MPa", "σ = F / (width × thickness)")
    r.check("Toggle plate stress at peak load", sig, 0.6 * sy, "MPa", True)
    fb = r.put("Forces", "f_break", "Toggle breaking thrust (fuse)", round(1.6 * ft, 1), "kN", "toggle specified to fail at 1.6 × peak thrust (design rule, confirm with the foundry)", True)
    j.update(fa=fa, fp=fp, ft=ft, fe=hypot(*fe), fb=fb, P=P)


# ---------------------------------------------------------------- eccentric shaft and bearings

def _shaft(r, b, pin):
    j = r.jaw
    G, W, e, n, tq = j["G"], j["W"], j["e"], j["n"], j["T"]
    fe_avg = j["fe"] / 2  # bearing load in service ~ half the peak (peak factor 2)
    tp = r.put("Frame", "tp", "Side plate thickness", t.round_to(0.07 * G + 20, 5), "mm", "0.07·gape + 20 (layout rule)", True)
    tc = r.put("Frame", "cheek_t", "Cheek plate thickness", t.round_to(0.03 * G + 10, 5), "mm", "layout rule", True)
    yi = W / 2 + tc
    guess = 0.6e-3 * j["D2"] ** 2 * 9.81 / 1000 + 1.8 * 2 * tq / j["D2"]  # rough flywheel weight + belt pull, kN; checked later
    main_load = 1.15 * (fe_avg / 2 + guess)
    bm = pin.get("bearing_main") or _bearing_pick(r, pin, "bearing_main", main_load, d_min=0.2 * G)
    d_main, D_main, B_main, C_main = t.BEARING[bm]
    bp = pin.get("bearing_pitman") or _bearing_pick(r, pin, "bearing_pitman", fe_avg / 2, d_min=d_main + 20 + 2 * e)
    d_ecc, D_p, B_p, C_p = t.BEARING[bp]
    r.put("Bearings", "bearing_main", "Main bearing", bm, "", f"spherical roller 223 series: d {d_main}, D {D_main}, B {B_main} mm, C {C_main} kN (approximate)")
    r.put("Bearings", "bearing_pitman", "Pitman bearing", bp, "", f"spherical roller 223 series: d {d_ecc}, D {D_p}, B {B_p} mm, C {C_p} kN (approximate)")
    r.put("Bearings", "r_pitman", "Pitman bearing load in service", round(fe_avg / 2, 1), "kN", "half the eccentric load at average force, per bearing")
    r.check("Eccentric journal covers the main journal", d_ecc, d_main + 20 + 2 * e, "mm", False)
    d_fw = 10 * int((d_main - 20) / 10)
    d_c = d_main + 20
    ym = yi + B_main / 2
    yp = W / 2 - 5 - B_p / 2
    hub = t.round_to(1.8 * d_fw, 10)
    ys0 = yi + B_main + 45  # flywheel hub inner face
    m_c = r.put("Shaft", "m_center", "Bending moment at the eccentric, peak", round(j["fe"] / 2 * (ym - yp) / 1000, 1), "kN·m", "M = F/2 · (main − pitman bearing span)")
    j.update(bm=bm, bp=bp, d_main=d_main, D_main=D_main, B_main=B_main, d_ecc=d_ecc, D_p=D_p, B_p=B_p, d_fw=d_fw, d_c=d_c, yi=yi, tp=tp, tc=tc,
             ym=ym, yp=yp, hub=hub, ys0=ys0, C_main=C_main, C_p=C_p)
    r.put("Shaft", "d_ecc", "Eccentric journal diameter", d_ecc, "mm", "pitman bearing bore")
    r.put("Shaft", "d_main", "Main journal diameter", d_main, "mm", "main bearing bore")
    r.put("Shaft", "d_fw", "Flywheel seat diameter", d_fw, "mm", "main journal − 20, rounded down to 10")
    mat = t.MATERIAL["shaft"]
    sb, sy = 900, mat["sy"]
    s1, t1 = 0.45 * sb, 0.45 * sb * 0.58

    def fatigue(d, M, T, k_s, k_t):
        eps = max(0.55, 0.75 - 0.0011 * d)  # size factor, large shafts (approximate)
        w, w0 = pi * d ** 3 / 32, pi * d ** 3 / 16
        sa, ta = M * 1e6 / w, T * 1e3 / (2 * w0)
        ss = s1 * eps * 0.9 / (k_s * sa) if sa else 99
        st = t1 * eps / (k_t * ta + 0.05 * ta * eps) if ta else 99
        return ss * st / sqrt(ss ** 2 + st ** 2)

    r.put("Shaft", "material", "Shaft material", mat["name"], "", f"σb {sb} MPa, σy {sy} MPa, {mat['note']}")
    sf = r.put("Shaft", "s_ecc", "Fatigue safety at the eccentric", round(fatigue(d_ecc, m_c, 2 * tq / 1000, 2.0, 1.6), 2), "",
               "rotating bending at peak force, torsion 2 × motor torque; Kσ 2.0 (fit), size factor (approximate)")
    r.check("Shaft fatigue safety at the eccentric", sf, 1.5, "", False)
    j.update(sf=sf, fatigue=fatigue, s_mat=(sb, sy))


def _flywheels(r, b, pin):
    j = r.jaw
    D2, n, m = j["D2"], j["n"], _v(r, "motor_kw")
    w = 2 * pi * n / 60
    dE = 0.5 * m * 1000 * 60 / n  # J, half of one cycle's work is stored and given back
    I = r.put("Flywheel", "inertia", "Flywheel inertia needed, both wheels", round(dE / (0.2 * w ** 2), 1), "kg·m²",
              "I = ΔE / (Cs·ω²), ΔE = ½ × work per cycle, Cs = 0.2 (assumed)", True)
    R = D2 / 2 + 6  # rim outside radius: pitch radius + 6 mm (SPC groove)
    tr = t.round_to(0.06 * D2, 5)
    g = t.GROOVE
    sheave_w = (j["z"] - 1) * g["pitch"] + 2 * g["edge"]
    rho = t.DENSITY["iron"]
    ring_i = lambda ro, ri, wdt: 0.5 * rho * pi * wdt * (ro ** 4 - ri ** 4) * 1e-6  # kg·m², mm in
    web_t = t.round_to(0.03 * D2, 5)
    hub_r = 0.9 * j["d_fw"]
    hub_i = ring_i(hub_r, j["d_fw"] / 2, j["hub"]) + ring_i(R - tr, hub_r, web_t)
    need_w = max((I / 2 - hub_i) / ring_i(R, R - tr, 1), 0)
    rim = t.round_to(max(need_w, sheave_w, 0.12 * D2), 5)
    grooves = j["z"] * ring_i(R, R - g["depth"], g["width"])
    I_fly, I_sh = ring_i(R, R - tr, rim) + hub_i, ring_i(R, R - tr, rim) + hub_i - grooves
    r.put("Flywheel", "rim_w", "Rim width", rim, "mm", f"width for the inertia, ≥ belt grooves ({round(sheave_w)} mm), rim {tr} mm thick")
    r.check("Flywheel inertia", round(I_fly + I_sh, 1), I, "kg·m²", False)
    v = r.put("Flywheel", "rim_speed", "Rim speed", round(pi * D2 * n / 60000, 2), "m/s", "v = π·D·n")
    r.check("Flywheel rim speed", v, 30, "m/s", True)
    j.update(tr=tr, rim=rim, web_t=web_t, hub_r=hub_r)
    # shaft: flywheel seat and the bearings, now that the flywheel weight is known
    mass_fw = _wheel_mass(j, grooves=False)
    mass_sh = _wheel_mass(j, grooves=True)
    yf = j["ys0"] + max(j["hub"], rim) / 2
    over = yf - j["ym"]
    Fe = 2 * j["T"] / (j["D2"] / 1000) / 1000  # kN effective pull
    fb = 1.8 * Fe
    r.put("Drive", "f_belt", "Belt pull on the sheave", round(fb, 2), "kN", "1.8 × effective pull 2T/D2 (assumed)", True)
    m_ov = r.put("Shaft", "m_overhang", "Bending moment at the sheave side bearing", round(hypot(mass_sh * 9.81 / 1000, fb) * over / 1000, 2), "kN·m",
                 "(sheave weight ⊕ belt pull) × overhang")
    sb, sy = j["s_mat"]
    kb, kh, kt1 = t.key_for(j["d_fw"])
    sf2 = r.put("Shaft", "s_fw", "Fatigue safety at the flywheel seat", round(j["fatigue"](j["d_fw"], m_ov, 2 * j["T"] / 1000, 2.2, 2.0), 2), "",
                "keyway Kσ 2.2; torsion 2 × motor torque (start and stall)")
    r.check("Shaft fatigue safety at the flywheel seat", sf2, 1.5, "", False)
    # toggle breaks: the shaft must still be elastic
    m_brk = _v(r, "m_center") * j["fb"] / j["ft"]
    sig = m_brk * 1e6 / (pi * j["d_ecc"] ** 3 / 32)
    r.put("Shaft", "sigma_break", "Shaft stress when the toggle breaks", round(sig, 1), "MPa", "moment scaled to the toggle breaking thrust")
    r.check("Shaft stays elastic when the toggle breaks", round(sig, 1), 0.8 * sy, "MPa", True)
    main = (j["fe"] / 2 / 2) + max(mass_sh * 9.81 / 1000 + fb, mass_fw * 9.81 / 1000) * (yf + j["ym"]) / (2 * j["ym"])
    r.put("Bearings", "r_main", "Main bearing load in service", round(main, 1), "kN", "half the eccentric load at average force + flywheel and belt, lever rule")
    life = lambda C, P: round((C / P) ** (10 / 3) * 1e6 / (60 * j["n"]))
    r.check("Main bearing life L10h", life(j["C_main"], main), b["life_h"], "h", False)
    r.check("Pitman bearing life L10h", life(j["C_p"], j["fe"] / 4), b["life_h"], "h", False)
    lk = t.round_to(0.8 * j["hub"], 10)
    p_key = 2 * 1.5 * j["T"] * 1000 / (j["d_fw"] * (lk - kb) * (kh - kt1) * 1.5)
    r.put("Shaft", "p_key", "Key pressure at the sheave", round(p_key, 1), "MPa", "two keys at 180° (load share 1.5), torque 1.5 × rated, p = 2T / (d·(l − b)·(h − t1))")
    r.check("Key crushing at the sheave", round(p_key, 1), 90, "MPa", True)
    j.update(mass_fw=mass_fw, mass_sh=mass_sh, yf=yf, fb=fb, key=(kb, kh, kt1, lk))
    r.put("Flywheel", "m_flywheel", "Flywheel mass", round(mass_fw, 1), "kg", "volume × 7.2 kg/dm³ (grey iron)")
    r.put("Flywheel", "m_sheave", "Sheave mass", round(mass_sh, 1), "kg", "volume × 7.2 kg/dm³, grooves removed")


def _wheel_mass(j, grooves):
    rho, R, tr, rim, g = t.DENSITY["iron"], j["D2"] / 2 + 6, j["tr"], j["rim"], t.GROOVE
    ring = lambda ro, ri, w: pi * (ro ** 2 - ri ** 2) * w
    v = ring(R, R - tr, rim) + ring(R - tr, j["hub_r"], j["web_t"]) + ring(j["hub_r"], j["d_fw"] / 2, j["hub"]) - _web_holes(j)
    if grooves:
        v -= j["z"] * ring(R, R - g["depth"], g["width"])
    return v * rho


def _web_holes(j):
    """Six lightening holes in the web."""
    R, tr, hub_r = j["D2"] / 2 + 6, j["tr"], j["hub_r"]
    d = 0.55 * (R - tr - hub_r)
    j["holes"] = (6, d, (R - tr + hub_r) / 2)
    return 6 * pi * d ** 2 / 4 * j["web_t"]


# ---------------------------------------------------------------- tension rods and springs

def _tension(r, b, pin):
    j = r.jaw
    f = 0.06 * j["fa"] / 2  # kN per rod
    r.put("Tension", "f_spring", "Spring preload per rod", round(f, 2), "kN", "6 % of the average crushing force over two rods (assumed)", True)
    stroke = j["s"] * 1.2
    sy = t.MATERIAL["shaft"]["sy"]
    rods = [20, 24, 30, 36, 42, 48, 56, 64]
    C = 6.0
    tau_allow = 0.6 * t.MATERIAL["spring"]["tau"]
    Gm = 79000
    for d in [8, 10, 12, 14, 16, 18, 20, 22, 25, 28, 32, 36, 40, 45, 50]:
        D = C * d
        n = max(5, ceil(Gm * d ** 4 * stroke / (8 * D ** 3 * 0.35 * f * 1000)))
        k = Gm * d ** 4 / (8 * D ** 3 * n)
        fmax = f * 1000 + k * stroke
        kw = (4 * C - 1) / (4 * C - 4) + 0.615 / C
        tau = 8 * fmax * D * kw / (pi * d ** 3)
        if tau <= tau_allow:
            break
    rod = next(x for x in rods if fmax / (pi * (0.85 * x) ** 2 / 4) <= sy / 2.5 and x >= 0.05 * j["G"] and x < D - d - 8)
    r.put("Tension", "rod_d", "Tension rod thread", rod, "mm", "M-thread, core 0.85·d, σ ≤ σy / 2.5")
    r.put("Tension", "spring_d", "Spring mean coil diameter", D, "mm", "index D/d = 6")
    r.put("Tension", "spring_wire", "Spring wire diameter", d, "mm", "smallest wire with τ ≤ 0.6·τ allowable (51CrV4)")
    r.put("Tension", "spring_n", "Active coils", n, "", "extra force over the stroke ≤ 35 % of preload")
    r.check("Tension spring shear stress", round(tau, 1), tau_allow, "MPa", True)
    solid = (n + 2) * d
    free = round(solid + f * 1000 / k + stroke + 0.15 * D + 2 * d, 1)
    inst = free - f * 1000 / k
    r.check("Tension spring does not go solid", round(inst - stroke, 1), solid + 0.1 * d, "mm", False)
    r.check("Tension rod stress", round(fmax / (pi * (0.85 * rod) ** 2 / 4), 1), sy / 2.5, "MPa", True)
    j.update(rod=rod, sp_D=D, sp_d=d, sp_n=n, sp_free=free, sp_inst=inst, sp_k=k)


# ---------------------------------------------------------------- layout, geometry, masses, parts list

def _layout(r, b, pin):
    j = r.jaw
    G, W, H, tl = j["G"], j["W"], j["H"], j["tl"]
    face, nrm = j["face"], j["nrm"]
    g = {}
    # liners: tooth tips on the fixed face (x = 0), valleys on the swing face; tips of one face meet valleys of the other
    p, ht = j["p"], j["ht"]
    zs = [0.0]
    while zs[-1] + p / 2 < H - 1e-6:
        zs.append(min(zs[-1] + p / 2, float(H)))
    if zs[-1] < H:
        zs.append(float(H))
    fixed = [(-tl, 0.0)] + [(0.0 if i % 2 == 0 else -ht, z) for i, z in enumerate(zs)] + [(-tl, float(H))]
    (x0, z0), (x1, z1) = face
    dx, dz = x1 - x0, z1 - z0
    L = hypot(dx, dz)
    at = lambda z, off: (x0 + (z - z0) * dx / dz + off * nrm[0] / 1, z + off * nrm[1])
    swing = [at(0, tl)] + [at(z, 0.0 if i % 2 else -ht) for i, z in enumerate(zs)][::1]
    swing = [at(0, tl), at(0, 0.0)] + [at(z, -ht if i % 2 else 0.0) for i, z in enumerate(zs) if 0 < i < len(zs) - 1] + [at(float(H), 0.0), at(float(H), tl)]
    g["fixed"], g["swing"] = _ccw(fixed), _ccw(swing)
    # pitman: hull of the liner back, the bearing housing, the toggle seat and the rod lug
    E0, T0, B, beta, tt = j["E0"], j["T0"], j["B"], j["beta"], j["tt"]
    ut, nt = (cos(beta), -sin(beta)), (sin(beta), cos(beta))
    hs = tt + 0.05 * G
    hb = tt + 0.08 * G
    rod_z = B[1] - hb / 2 - j["rod"] / 2 - 25
    lug_x = T0[0] - (T0[1] - rod_z) * tan(beta)  # rod lug face lies on the seat plane
    boss = [(E0[0] + j["Rh"] * cos(a * pi / 36), E0[1] + j["Rh"] * sin(a * pi / 36)) for a in range(72)]
    pts = [at(0, tl), at(float(H), tl)] + boss
    pts += [(T0[0] + k * hs / 2 * nt[0], T0[1] + k * hs / 2 * nt[1]) for k in (-1, 1)] + [(lug_x, rod_z + k * (j["rod"] / 2 + 18)) for k in (-1, 1)]
    # the toggle seat face is the plane through T0 normal to the toggle: below the toggle nothing of the pitman passes it;
    # above the toggle (with room for its swing) the pitman runs on to keep the bearing boss whole
    full, up = _hull(pts), (T0[0] + (hs / 2 + 40) * nt[0], T0[1] + (hs / 2 + 40) * nt[1])
    g["pitman"] = _join(_clip(full, T0, ut), _clip(_clip(full, T0, (-ut[0], -ut[1])), up, (-nt[0], -nt[1])), T0, ut)
    g["pitman_bore"] = (E0, j["D_p"] / 2)
    # toggle plate with round ends centred on the pivots T0 and B: it rolls in round seats 0.5 mm larger, so it never digs in
    rt = tt / 2
    g["toggle"] = _ccw([(T0[0] + rt * (cos(a) * nt[0] - sin(a) * ut[0]), T0[1] + rt * (cos(a) * nt[1] - sin(a) * ut[1])) for a in _arc(0, pi)]
                       + [(B[0] + rt * (cos(a) * nt[0] + sin(a) * ut[0]), B[1] + rt * (cos(a) * nt[1] + sin(a) * ut[1])) for a in _arc(pi, 0)])
    g["pitman"] = _pocket(g["pitman"], T0, nt, (-ut[0], -ut[1]), rt + 0.5)
    tb = t.round_to(0.12 * G, 5)
    tw = t.round_to(0.1 * G, 5)
    trw = t.round_to(0.1 * G + 20, 5)
    # the toggle block face is perpendicular to the toggle; keep it simple: a block behind B
    xb = B[0] + tt / 2 * sin(beta) + 0.5
    g["toggle_block"] = [(xb, B[1] - hb / 2), (xb + tb, B[1] - hb / 2), (xb + tb, B[1] + hb / 2), (xb, B[1] + hb / 2)]
    g["toggle_block"] = _pocket(_hull([(B[0] + k * hs / 2 * nt[0], B[1] + k * hs / 2 * nt[1]) for k in (-1, 1)]
                                      + [(xb + tb, B[1] - hb / 2), (xb + tb, B[1] + hb / 2)]), B, nt, ut, rt + 0.5)
    xw = xb + tb
    g["wedges"] = [[(xw, B[1] - hb / 2), (xw + tw, B[1] - hb / 2), (xw, B[1] + hb / 2)],
                   [(xw + tw, B[1] - hb / 2), (xw + tw, B[1] + hb / 2), (xw, B[1] + hb / 2)]]
    xr0, xr1 = xw + tw, xw + tw + trw
    zg = rod_z - 0.25 * G
    zr0, zr1 = rod_z - 0.12 * G, B[1] + hb / 2 + 0.25 * G
    g["rear_wall"] = (xr0, xr1, zr0, zr1)
    tf = t.round_to(0.1 * G + 20, 5)
    g["front_wall"] = (-tl - tf, -tl, -0.04 * G, H + 0.06 * G)
    # side plates: hull of the box and the bearing boss, minus the bore and a notch between the feet
    O = j["O"]
    Rb = j["D_main"] / 2 + 0.05 * G + 40
    top = H + 0.06 * G
    side = _hull([(-tl - tf, zg), (xr1, zg), (xr1, zr1), (-tl - tf, top)] + [(O[0] + Rb * cos(a * pi / 36), O[1] + Rb * sin(a * pi / 36)) for a in range(72)])
    g["side"] = side
    g["side_bore"] = (O, j["D_main"] / 2)
    g["side_notch"] = (0.15 * G, xr0 - 0.25 * G, zg, zg + 0.12 * G)
    # cheek plates, upper and lower
    zc = H / 2
    g["cheeks"] = [[(-tl, 0.0), (at(0, 0)[0] + 0.5 * tl, 0.0), (at(zc, 0)[0] + 0.5 * tl, zc), (-tl, zc)],
                   [(-tl, zc), (at(zc, 0)[0] + 0.5 * tl, zc), (at(H, 0)[0] + 0.5 * tl, float(H)), (-tl, float(H))]]
    # shaft steps along y (symmetric about y = 0), outward from the eccentric
    yi, Bm, d_main, d_fw, hub, yf = j["yi"], j["B_main"], j["d_main"], j["d_fw"], j["hub"], j["yf"]
    end = yf + hub / 2
    steps = [{"role": "ecc", "y0": 0.0, "y1": W / 2 - 5, "d": j["d_ecc"], "off": j["e"]},
             {"role": "collar", "y0": W / 2 - 5, "y1": yi, "d": j["d_c"], "off": 0},
             {"role": "main", "y0": yi, "y1": yi + Bm, "d": d_main, "off": 0},
             {"role": "neck", "y0": yi + Bm, "y1": yf - hub / 2, "d": d_main - 10, "off": 0},
             {"role": "seat", "y0": yf - hub / 2, "y1": end, "d": d_fw, "off": 0}]
    fits = {"ecc": "n6", "main": "m6", "seat": "m6"}  # rotating inner rings and a keyed hub under shock: interference fits
    for s in steps:
        s["l"] = round(s["y1"] - s["y0"], 2)
        s["fit"] = fits.get(s["role"], "")
        s["dev"] = list(t.shaft_fit(s["d"], s["fit"])) if s["fit"] else None
    g["shaft"] = steps
    kb, kh, kt1, lk = j["key"]
    g["key"] = {"b": kb, "h": kh, "t1": kt1, "l": lk}
    # motor behind the springs on its slide base, same plane as the sheave
    mk = _v(r, "motor_kw")
    Hm, dm, lm, mm = t.MOTOR[mk]
    base_h = t.round_to(0.6 * Hm, 5)
    Rm = 0.95 * Hm
    rod_end = xr1 + j["sp_inst"] + 12 + 1.2 * j["rod"] + 30
    mx = rod_end + Rm + 0.25 * G
    mz = zg + base_h + Hm
    C = hypot(mx - O[0], mz - O[1])
    D1, D2, z = j["D1"], j["D2"], j["z"]
    Lb = 2 * C + pi / 2 * (D1 + D2) + (D2 - D1) ** 2 / (4 * C)
    r.put("Drive", "centre", "Belt centre distance", round(C, 1), "mm", "from the layout: motor behind the tension springs")
    r.put("Drive", "belt_len", "Belt pitch length", round(Lb, 0), "mm", "L = 2C + π(D1+D2)/2 + (D2−D1)²/4C")
    wrap = r.put("Drive", "wrap", "Wrap angle on the motor pulley", round(180 - 57.3 * (D2 - D1) / C, 1), "°", "180 − 57.3·(D2 − D1)/C")
    r.check("Wrap angle on the motor pulley", wrap, 120, "°", False)
    g["motor"] = {"x": mx, "z": mz, "H": Hm, "R": Rm, "len": round(3.6 * Hm), "d": dm, "l": lm, "base_h": base_h, "mass": mm}
    g["zg"] = zg
    g["rod"] = {"z": rod_z, "x0": lug_x + j["rod"] / 2 * tan(beta) + 0.5, "wall": (xr0, xr1), "end": rod_end, "y": W / 4, "d": j["rod"]}
    g["spring"] = {"x0": xr1, "D": j["sp_D"], "d": j["sp_d"], "n": j["sp_n"], "len": j["sp_inst"]}
    g["frame_y"] = {"yi": yi, "tp": j["tp"], "W": W}
    g["housing"] = {"r": Rb - 30, "y0": yi + j["tp"], "y1": yi + Bm + 15, "cap": 12}
    sb = (z - 1) * t.GROOVE["pitch"] + 2 * t.GROOVE["edge"]
    g["wheel"] = {"D": D2, "tr": j["tr"], "rim": j["rim"], "web": j["web_t"], "hub_r": j["hub_r"], "hub": hub, "bore": d_fw, "y": yf, "holes": j["holes"],
                  "grooves": z, "sheave_w": sb, "bore_dev": list(t.h7(d_fw))}
    g["pulley"] = {"D": D1, "w": sb, "bore": dm, "y": yf}
    g["toggle_seat"] = {"hs": hs, "hb": hb}
    size = {"length": round(mx + 1.3 * Rm + tl + tf, 1), "width": round(2 * yf + max(j["rim"], hub, sb), 1), "height": round(O[1] + D2 / 2 + max(6, t.GROOVE["belt_h"] / 2) - zg, 1)}  # the belts ride 1 mm proud of the rim
    g["size"], g["x0"] = size, -tl - tf
    for k, n in (("length", "Overall length"), ("width", "Overall width"), ("height", "Overall height")):
        r.put("Frame", "size_" + k[0], n, size[k], "mm", "layout, motor and wheels included")
    r["geo"] = g
    # masses (exact for the modelled prisms and solids of revolution)
    st = t.DENSITY["steel"]
    yl = W - 10
    m_fixed = r.put("Mass", "m_fixed", "Fixed jaw liner mass", round(_area(fixed) * yl * st, 1), "kg", "profile area × width × 7.85")
    m_swing = r.put("Mass", "m_swing", "Swing jaw liner mass", round(_area(g["swing"]) * yl * st, 1), "kg", "profile area × width × 7.85")
    m_p = r.put("Mass", "m_pitman", "Pitman mass", round((_area(g["pitman"]) - pi * (j["D_p"] / 2) ** 2) * yl * st, 1), "kg", "(profile − bore) × width × 7.85")
    sh = sum(pi * s["d"] ** 2 / 4 * s["l"] for s in steps) * 2 - 4 * kb * kt1 * lk
    m_s = r.put("Mass", "m_shaft", "Eccentric shaft mass", round(sh * st, 1), "kg", "steps × 7.85, keyways removed")
    nx0, nx1, nz0, nz1 = g["side_notch"]
    m_side = (_area(side) - pi * (j["D_main"] / 2) ** 2 - (nx1 - nx0) * (nz1 - nz0)) * j["tp"] * st * 2
    m_side = r.put("Mass", "m_side", "Side plates mass, both", round(m_side, 1), "kg", "(profile − bore − notch) × thickness × 7.85")
    r.put("Frame", "sigma_side", "Side plate tension at peak", round(j["fp"] * 1000 / (2 * j["tp"] * (H * 0.8)), 1), "MPa", "peak force over two plates, 0.8 × depth effective")
    r.check("Side plate tension at peak load", _v(r, "sigma_side"), t.MATERIAL["frame"]["sy"] / 3, "MPa", True)
    r.put("Linkage", "css_range", "CSS adjustment range", f"{max(30, round(0.7 * j['css']))}…{round(1.3 * j['css'])}", "mm", "wedge travel, ± 30 % of the set CSS")
    r.put("Linkage", "wedge_travel", "Wedge travel for ± 30 % CSS", round(0.6 * j["css"] * hb / tw, 1), "mm",
          "ΔCSS × wedge height / wedge depth (seat shift ≈ CSS change, assumed)", True)
    # parts list: part key, name, quantity, material
    bom = [("frame", "Side plate", 2, t.MATERIAL["frame"]["name"]), ("frame", "Front wall", 1, t.MATERIAL["frame"]["name"]),
           ("frame", "Rear wall", 1, t.MATERIAL["frame"]["name"]), ("fixed_jaw", "Fixed jaw liner", 1, t.MATERIAL["liner"]["name"]),
           ("swing_jaw", "Swing jaw liner", 1, t.MATERIAL["liner"]["name"]), ("cheeks", "Cheek plate", 4, t.MATERIAL["liner"]["name"]),
           ("pitman", "Pitman", 1, t.MATERIAL["pitman"]["name"]), ("ecc_shaft", "Eccentric shaft", 1, t.MATERIAL["shaft"]["name"]),
           ("brg_main", f"Main bearing {j['bm']}", 2, "Bearing steel"), ("brg_pitman", f"Pitman bearing {j['bp']}", 2, "Bearing steel"),
           ("housings", "Main bearing housing", 2, t.MATERIAL["pitman"]["name"]), ("housings", "Bearing end cap", 2, t.MATERIAL["frame"]["name"]),
           ("flywheel", "Flywheel", 1, t.MATERIAL["flywheel"]["name"]), ("sheave", "Sheave", 1, t.MATERIAL["flywheel"]["name"]),
           ("keys", f"Key {kb} × {kh} × {lk}", 4, "C45 steel"), ("toggle", "Toggle plate", 1, t.MATERIAL["toggle"]["name"]),
           ("toggle_block", "Toggle block", 1, t.MATERIAL["toggle"]["name"]), ("wedges", "Adjustment wedge", 2, t.MATERIAL["frame"]["name"]),
           ("tension", f"Tension rod M{j['rod']}", 2, t.MATERIAL["shaft"]["name"]), ("tension", "Tension spring", 2, t.MATERIAL["spring"]["name"]),
           ("tension", "Spring washer", 2, "C45 steel"), ("tension", f"Nut M{j['rod']}", 2, "Steel 8"),
           ("motor", f"Motor {mk} kW, 4-pole", 1, "Purchased"), ("pulley", f"Pulley SPC {D1} × {z}", 1, t.MATERIAL["flywheel"]["name"]),
           ("belts", f"V-belt SPC {round(Lb, -1):.0f}", z, "Rubber"), ("motor_base", "Motor slide base", 1, t.MATERIAL["frame"]["name"])]
    r["bom"] = [{"n": i + 1, "part": p, "name": n, "qty": q, "material": m} for i, (p, n, q, m) in enumerate(bom)]
    r["kin"] = {"O": list(O), "e": j["e"], "B": list(B), "lt": j["Lt"], "lp": j["L"]["lp"], "E0": list(E0), "T0": list(T0), "n": j["n"],
                "ratio": D2 / D1, "face": face, "rod": [lug_x + j["rod"] / 2 * tan(beta) + 0.5, rod_z], "anchor": [xr1, rod_z], "spring_x0": xr1, "curve": j["curve"]}
    r["machine"] = "jaw"


def _clip(poly, p0, u):
    """Keep the part of a convex polygon where (p − p0)·u ≤ 0."""
    f = lambda p: (p[0] - p0[0]) * u[0] + (p[1] - p0[1]) * u[1]
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        fa, fb = f(a), f(b)
        if fa <= 0:
            out.append(a)
        if fa * fb < 0:
            k = fa / (fa - fb)
            out.append((a[0] + k * (b[0] - a[0]), a[1] + k * (b[1] - a[1])))
    return out


def _arc(a0, a1, n=24):
    return [a0 + (a1 - a0) * k / n for k in range(n + 1)]


def _pocket(poly, c, n, into, r):
    """Cut a half-round seat of radius r centred on c into the edge of `poly` that lies on the line through c along n."""
    poly = _ccw(poly)
    on = lambda p: abs((p[0] - c[0]) * into[0] + (p[1] - c[1]) * into[1]) < 1e-4
    s = lambda p: (p[0] - c[0]) * n[0] + (p[1] - c[1]) * n[1]
    for k, p in enumerate(poly):
        q = poly[(k + 1) % len(poly)]
        if on(p) and on(q) and min(s(p), s(q)) < -r and max(s(p), s(q)) > r:
            d = 1 if s(q) > s(p) else -1  # walk from the -r end to the +r end in the direction of the edge
            arc = [(c[0] + r * (cos(a) * d * n[0] + sin(a) * into[0]), c[1] + r * (cos(a) * d * n[1] + sin(a) * into[1])) for a in _arc(pi, 0)]
            return _ccw(poly[:k + 1] + arc + poly[k + 1:])
    raise ValueError("no seat face found for the pocket")


def _join(a, b, p0, u):
    """Merge two CCW polygons that meet along the line through p0 normal to u: `a` on the side (p − p0)·u ≤ 0, `b` beyond it."""
    on = lambda p: abs((p[0] - p0[0]) * u[0] + (p[1] - p0[1]) * u[1]) < 1e-6
    a, b = _ccw(a), _ccw(b)
    i = next(k for k in range(len(a)) if on(a[k]) and on(a[(k + 1) % len(a)]))
    j = next(k for k in range(len(b)) if on(b[k]) and on(b[(k + 1) % len(b)]))
    a = a[i + 1:] + a[:i + 1]  # now ends with the lower point on the line, starts with the upper one
    b = b[j + 1:] + b[:j + 1]  # starts at the lower point of b on the line, ends at its upper point
    return a + b[:-1] if hypot(b[-1][0] - a[0][0], b[-1][1] - a[0][1]) < 1e-6 else a + b


def _area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def _ccw(poly):
    s = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    return [tuple(map(float, p)) for p in (poly if s > 0 else poly[::-1])]


def _hull(pts):
    pts = sorted(set((round(x, 6), round(z, 6)) for x, z in pts))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]
