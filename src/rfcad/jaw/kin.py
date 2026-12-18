"""Single-toggle linkage: crank (eccentric), coupler (pitman with the swing jaw), rocker (toggle plate).

Plane x-z: x from the fixed jaw face toward the rear, z up, 0 at the discharge. The page runs the same equations in JavaScript.
"""
from math import atan2, cos, degrees, hypot, pi, radians, sin, sqrt

STEPS = 360


def pose(L, th):
    """Crank angle th (rad) -> eccentric centre E, toggle point T, pitman turn phi from the nominal pose."""
    O, e, B, lt, lp, E0, T0 = L["O"], L["e"], L["B"], L["lt"], L["lp"], L["E0"], L["T0"]
    E = (O[0] + e * cos(th), O[1] + e * sin(th))
    dx, dz = B[0] - E[0], B[1] - E[1]
    d = hypot(dx, dz)
    a = (lp * lp - lt * lt + d * d) / (2 * d)
    h = sqrt(max(lp * lp - a * a, 0))
    px, pz = E[0] + a * dx / d, E[1] + a * dz / d
    cands = [(px - h * dz / d, pz + h * dx / d), (px + h * dz / d, pz - h * dx / d)]
    T = min(cands, key=lambda q: hypot(q[0] - T0[0], q[1] - T0[1]))
    phi = atan2(T[1] - E[1], T[0] - E[0]) - atan2(T0[1] - E0[1], T0[0] - E0[0])
    return E, T, phi


def move(L, p, E, phi):
    """Point of the pitman given in the nominal pose -> its place in the pose (E, phi)."""
    x, z = p[0] - L["E0"][0], p[1] - L["E0"][1]
    c, s = cos(phi), sin(phi)
    return (E[0] + c * x - s * z, E[1] + s * x + c * z)


def sweep(L, F0, F1):
    """Gap at the discharge and at the feed opening, and nip angle, over one turn."""
    out = []
    for i in range(STEPS):
        th = 2 * pi * i / STEPS
        E, T, phi = pose(L, th)
        b, t = move(L, F0, E, phi), move(L, F1, E, phi)
        out.append({"th": th, "gap": b[0], "top": t[0], "nip": degrees(atan2(t[0] - b[0], t[1] - b[1])), "E": E, "T": T, "phi": phi})
    return out


def linkage(O, e, B, lt, E0, T0):
    return {"O": O, "e": e, "B": B, "lt": lt, "lp": hypot(T0[0] - E0[0], T0[1] - E0[1]), "E0": E0, "T0": T0}


def unit(deg):
    return cos(radians(deg)), sin(radians(deg))
