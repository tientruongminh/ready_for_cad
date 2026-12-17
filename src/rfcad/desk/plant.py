"""The made-up sample: head end of transfer conveyor CV-204, as a 3D model and as the facts its drawings state.

The gear reducer is designed by ready_for_cad itself from {power, speed, ratio, life}. Everything else is sized here.
x runs with the belt, y across it, z up from the top of concrete. Units are mm.
"""
import json
from math import pi
from pathlib import Path

import cadquery as cq

from ..model import box, ring, rod

REDUCER = {"p_out_kw": 15, "n_in_rpm": 735, "ratio": 6, "life_h": 40000}
UB = dict(d=252, b=146, tf=8.6, tw=6.1, kgm=31.4)   # 250UB31.4
UC = dict(d=158, b=153, tf=9.4, tw=6.6, kgm=30.0)   # 150UC30.0
Z = 2400                                            # pulley centre above concrete
BEARING_Y, RHO = 600, 7.85e-6
CENTRE = 130                                        # plummer block centre height
GREY, BLUE, ORANGE, DARK, RUBBER, SAND = (.58, .63, .68), (.22, .42, .62), (.80, .47, .16), (.25, .28, .32), (.16, .17, .19), (.78, .70, .52)


def facts():
    """What the approved design says. Faults are applied to copies of this."""
    return dict(plate_t=20, plate_w=300, bolt_d=20, bolts=4, shell_od=500, shell_t=12, face=950, disc_t=25,
                shaft=[("drive end", 90, 140), ("seal, drive side", 100, 50), ("bearing seat, drive side", 110, 150), ("hub seat", 125, 1050),
                       ("bearing seat, free side", 110, 150)], ties=4, guard=False)


def beam(sec, length, at, axis):
    """I section with its web vertical; `at` is the start of the beam at mid width and underside."""
    d, b, tf, tw = (sec[k] for k in ("d", "b", "tf", "tw"))
    pts = [(-b / 2, 0), (b / 2, 0), (b / 2, tf), (tw / 2, tf), (tw / 2, d - tf), (b / 2, d - tf), (b / 2, d), (-b / 2, d), (-b / 2, d - tf), (-tw / 2, d - tf), (-tw / 2, tf), (-b / 2, tf)]
    if axis == "z":
        return cq.Workplane("XY").polyline([(x, y - d / 2) for x, y in pts]).close().extrude(length).translate(at)
    s = cq.Workplane("XZ").polyline(pts).close().extrude(-length)  # along +y
    return (s.rotate((0, 0, 0), (0, 0, 1), -90) if axis == "x" else s).translate(at)


def _cut(solid, others):
    """Remove what the keys and shaft ends of the reducer occupy."""
    b = solid.val().BoundingBox()
    for o in others:
        a = o.val().BoundingBox()
        if all(min(getattr(a, k + "max"), getattr(b, k + "max")) > max(getattr(a, k + "min"), getattr(b, k + "min")) for k in "xyz"):
            solid = solid.cut(o)
    return solid


def shaft_start(f):
    """The free-side bearing is centred on its seat, which fixes where the shaft starts."""
    lengths = [l for _, _, l in f["shaft"]]
    return BEARING_Y + lengths[-1] / 2 - sum(lengths)


def build(f, reducer):
    """-> list of (item, instance, name, colour, solid). `reducer` is the output folder of the ready_for_cad run."""
    rec = json.loads((Path(reducer) / "record.json").read_text())
    case, out = rec["case"], []
    add = lambda item, n, name, c, s: out.append((str(item), n, name, c, s))
    up = lambda s: s.translate((0, 0, Z))
    r0, r = f["shell_od"] / 2 - f["shell_t"], f["shell_od"] / 2
    y = shaft_start(f)
    shaft, at = None, y
    for _, d, l in f["shaft"]:
        s = ring(0, d / 2, at, at + l)
        shaft, at = s if shaft is None else shaft.union(s), at + l
    hub = f["shaft"][3][1] / 2
    half = f["face"] / 2
    add(1, 1, "Pulley shell", BLUE, up(ring(r0, r, -half, half)))
    for n, e in enumerate((-1, 1), 1):
        disc = sorted((e * (half - 40), e * (half - 40 - f["disc_t"])))
        add(2, n, "Pulley end disc", BLUE, up(ring(hub + 40, r0, *disc)))
        add(3, n, "Pulley hub", BLUE, up(ring(hub, hub + 40, *sorted((e * (half - 10), e * (half - 90))))))
    add(4, 1, "Head shaft", ORANGE, up(shaft))

    foot = Z - case["height"]                         # reducer feet
    top = Z - CENTRE                                  # stringer top
    beam_top = top - UB["d"]                          # drive beams are bolted under the stringers
    seat = f["shaft"][2][1] / 2
    for n, e in enumerate((-1, 1), 1):
        h = Z - top
        b = box(-190, 190, -55, 55, -h, -h + 45).union(box(-110, 110, -55, 55, -h + 45, 0)).union(ring(0, 110, -55, 55)).cut(ring(0, seat, -56, 56))
        add(5, n, "Plummer block", DARK, up(b).translate((0, e * BEARING_Y, 0)))

    # drive train, towards -y
    length_out, axial = rec["shaft"]["length"], case["axial_out"]
    ry = y - 8 - (length_out - axial)                 # reducer centre plane
    x_in = -case["aw"]
    for n, c in enumerate(cq.Assembly.importStep(str(Path(reducer) / "hop-giam-toc.step")).children):
        s = cq.Workplane(obj=cq.Workplane(obj=c.obj).val().moved(c.loc)).translate((x_in, ry, Z))
        add(13, 1, f"Gear reducer part {n + 1}", c.color.toTuple()[:3] if c.color else GREY, s)
    d_out, d_in = rec["shaft"]["steps"][-1]["d"], rec["input"]["shaft"]["steps"]
    inp = min((d_in[0], d_in[-1]), key=lambda s: s["d"])["d"]
    in_end = ry - (rec["input"]["shaft"]["length"] - case["axial_in"])
    half_c = lambda bore, od, y0, y1, x: ring(bore / 2, od / 2, y0, y1, x)
    out_c = half_c(f["shaft"][0][1], 210, y, y + 105, 0).union(half_c(d_out, 210, y - 8 - 105, y - 8, 0)).union(ring(60, 100, y - 8, y))
    keys = [s for i, _, _, _, s in out if i == "13"]
    fit = lambda c: _cut(c, keys)
    add(15, 1, "Output coupling", SAND, fit(up(out_c)))
    motor_end = in_end - 6
    in_c = half_c(inp, 150, in_end, in_end + 70, x_in).union(half_c(60, 150, motor_end - 70, motor_end, x_in)).union(ring(40, 70, motor_end, in_end, x_in))
    add(16, 1, "Input coupling", SAND, fit(up(in_c)))
    my = motor_end - 140                              # motor flange face
    m = ring(0, 215, my - 640, my, x_in).union(ring(0, 30, my, motor_end, x_in)).union(ring(0, 190, my - 720, my - 640, x_in))
    m = m.union(box(x_in - 178, x_in + 178, my - 520, my - 120, -225, -150)).union(box(x_in - 90, x_in + 90, my - 420, my - 240, 200, 300))
    add(14, 1, "Electric motor", (.20, .45, .42), up(m))
    stool = case["height"] - 225
    add(17, 1, "Motor stool", GREY, box(x_in - 200, x_in + 200, my - 540, my - 100, foot, foot + stool))

    far = my - 720 - 60 - 130                         # outer support line
    x0, x1 = -1500, 420
    lines = [BEARING_Y, -BEARING_Y, far]
    x_drive = (x_in - 170, 170)
    for n, yy in enumerate(lines, 1):
        add(6, n, "Stringer", GREY, beam(UB, x1 - x0 + 160, (x0 - 80, yy, top - UB["d"]), "x"))
    for n, xx in enumerate(x_drive, 1):
        add(12, n, "Drive beam", GREY, beam(UB, -BEARING_Y + 75 - (far - 75), (xx, far - 75, beam_top - UB["d"]), "y"))
    b0, b1 = my - 600, ry + case["face"] + 40
    base = box(x_drive[0] - 80, x_drive[1] + 80, b0, b1, foot - 25, foot)
    for xx in x_drive:
        base = base.union(box(xx - 70, xx + 70, b0, b1, beam_top, foot - 25))
    add(11, 1, "Drive base", (.48, .53, .58), base)
    t, k, w = f["plate_t"], 0, f["plate_w"] / 2
    for xx in (x0, x1):
        for yy in lines:
            k += 1
            add(7, k, "Column", GREY, beam(UC, top - UB["d"] - t, (xx, yy, t), "z"))
            p = box(xx - w, xx + w, yy - w, yy + w, 0, t)
            for b in range(4):
                bx, by = xx + (w - 45) * (-1 if b % 2 else 1), yy + (w - 45) * (-1 if b > 1 else 1)
                p = p.cut(rod(f["bolt_d"] + 4, bx, by, -1, t + 1))
                if b < f["bolts"]:
                    add(9, 4 * (k - 1) + b + 1, "Anchor bolt", DARK, rod(f["bolt_d"], bx, by, -180, t + 50).union(rod(f["bolt_d"] * 1.7, bx, by, t, t + 18)))
            add(8, k, "Base plate", (.48, .53, .58), p)
    spans = [(xx, a, b) for xx in (x0, x1) for a, b in ((-BEARING_Y, BEARING_Y), (far, -BEARING_Y))][:f["ties"]]
    for n, (xx, a, b) in enumerate(spans, 1):
        add(10, n, "Tie beam", GREY, beam(UC, b - a - UC["d"], (xx, a + UC["d"] / 2, 950), "y"))
    for n, e in enumerate((-1, 1), 1):
        add(18, n, "Chute side plate", (.70, .73, .76), box(70, 760, *sorted((e * 510, e * 520)), 1500, 2800))
    add(19, 1, "Chute front plate", (.70, .73, .76), box(760, 770, -520, 520, 1500, 2800))
    belt = ring(r, r + 12, -400, 400).intersect(box(0, 400, -400, 400, -400, 400)).union(box(-1650, 0, -400, 400, r, r + 12)).union(box(-1650, 0, -400, 400, -r - 12, -r))
    add(20, 1, "Conveyor belt", RUBBER, up(belt))
    if f["guard"]:
        g = box(-135, 135, y - 130, y + 125, -135, 135).cut(box(-131, 131, y - 131, y + 126, -136, 131))
        add("21", 1, "Coupling guard", ORANGE, up(g))
    return out, dict(case=case, top=top, far=far, foot=foot, ry=ry, my=my, start=y, x0=x0, x1=x1, x_in=x_in, beam_top=beam_top)


def mass(solid):
    return solid.val().Volume() * RHO


def bom(f, geo):
    """Rows as the approved drawing lists them: item, qty, description, material, mass each in kg (None when bought in)."""
    top, far, t = geo["top"], geo["far"], f["plate_t"]
    sl, dl = geo["x1"] - geo["x0"] + 160, -BEARING_Y + 75 - (far - 75)
    cl, tie = top - UB["d"] - t, (2 * BEARING_Y - UC["d"], -BEARING_Y - far - UC["d"])
    r, hub = f["shell_od"] / 2, f["shaft"][3][1] / 2
    plate = lambda *q: "PL" + " x ".join(f"{v:g}" for v in q)
    w = f["plate_w"]
    tube = lambda a, b, l: pi * (b * b - a * a) * l * RHO
    q = geo["case"]
    drive = (geo["x_in"] * -1 + 340 + 160, round(geo["ry"] + q["face"] + 40 - (geo["my"] - 600)))
    pack = geo["foot"] - 25 - geo["beam_top"]
    return [
        (1, 1, f"PULLEY SHELL Ø{f['shell_od']} x {f['shell_t']} x {f['face']} LG", "AS/NZS 3678-250", tube(r - f["shell_t"], r, f["face"])),
        (2, 2, f"PULLEY END DISC {plate(f['disc_t'])}", "AS/NZS 3678-250", tube(hub + 40, r - f["shell_t"], f["disc_t"])),
        (3, 2, "PULLEY HUB", "AS/NZS 3678-250", tube(hub, hub + 40, 80)),
        (4, 1, "HEAD SHAFT, SEE 204-M-010", "AS 1444-4140", sum(pi * d * d / 4 * l for _, d, l in f["shaft"]) * RHO),
        (5, 2, f"PLUMMER BLOCK, Ø{f['shaft'][2][1]} BORE", "BOUGHT IN", None),
        (6, 3, f"STRINGER 250UB31.4 x {sl:g} LG", "AS/NZS 3679.1-300", UB["kgm"] * sl / 1000),
        (7, 6, f"COLUMN 150UC30.0 x {cl:g} LG", "AS/NZS 3679.1-300", UC["kgm"] * cl / 1000),
        (8, 6, f"BASE PLATE {plate(t, w, w)}", "AS/NZS 3678-250", (w * w - 4 * pi * (f["bolt_d"] + 4) ** 2 / 4) * t * RHO),
        (9, 24, f"ANCHOR BOLT M{f['bolt_d']}, GALV", "GRADE 8.8", None),
        (10, 4, "TIE BEAM 150UC30.0", "AS/NZS 3679.1-300", UC["kgm"] * sum(tie) / 2000),
        (11, 1, f"DRIVE BASE {plate(25, *drive)} ON PACKERS", "AS/NZS 3678-250", (25 * drive[0] + 280 * pack) * drive[1] * RHO),
        (12, 2, f"DRIVE BEAM 250UB31.4 x {dl:g} LG", "AS/NZS 3679.1-300", UB["kgm"] * dl / 1000),
        (13, 1, "GEAR REDUCER, SEE 204-D-001", "BOUGHT IN", None),
        (14, 1, "ELECTRIC MOTOR 18.5 kW, 8 POLE", "BOUGHT IN", None),
        (15, 1, "OUTPUT COUPLING", "BOUGHT IN", None),
        (16, 1, "INPUT COUPLING", "BOUGHT IN", None),
        (17, 1, "MOTOR STOOL", "FABRICATED", None),
        (18, 2, f"CHUTE SIDE PLATE {plate(10, 690, 1300)}", "AS/NZS 3678-250", 10 * 690 * 1300 * RHO),
        (19, 1, f"CHUTE FRONT PLATE {plate(10, 1040, 1300)}", "AS/NZS 3678-250", 10 * 1040 * 1300 * RHO),
        (20, 1, "CONVEYOR BELT, 800 WIDE", "BOUGHT IN", None)]


def export(parts, step, glb=None):
    asm = cq.Assembly(name="CV-204")
    for k, (item, n, name, c, s) in enumerate(parts):
        asm.add(s, name=f"{item}|{n}|{name}|{k}", color=cq.Color(*c))
    asm.export(str(step))
    if glb:
        asm.export(str(glb), tolerance=0.6, angularTolerance=0.4)
